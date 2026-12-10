# -*- coding: utf-8 -*-
"""
Dịch vụ Dịch Thuật AI & Sinh Ảnh Minh Họa:
- Dịch Raw (tiếng Nhật / convert) sang tiếng Việt văn phong Light Novel
- Đồng bộ Glossary tự động trong quá trình dịch
- Sinh ảnh minh họa Anime FLUX/Imagen cho từng chương
"""
import os
import re
import json
import time
import asyncio
import threading
from datetime import datetime
from pathlib import Path
from typing import Tuple, Optional, Dict, Any, List
from rich.console import Console

from tools.src.core.paths import MASTER_STYLE_GUIDE_FILE, TRANSLATOR_PROMPT_FILE
from tools.src.core.safe_io import atomic_write_text, parse_complete_json_object
from tools.src.core.novel_context import NovelContext
from tools.src.core.ai_client import AIClient
from tools.src.services.smart_filter import build_smart_canon_context
from tools.src.services.canon_audit import lint_and_autofix_translation
from tools.src.services.snapshot_history import glossary_write_lock as _glossary_write_lock

console = Console()

_DEATH_TAG_RE = re.compile(r'\[(?:chết|tử\s*trận)\]\s*:?\s*(.+)$', re.IGNORECASE)
_DEATH_EMPTY_VALUES = {"không", "không có", "none", "n/a", "chưa có", "tên nhân vật", "rỗng"}


def auto_update_character_status(novel: NovelContext, chapter_num: int, text: str):
    """Chỉ cập nhật trạng thái chết trong characters.md khi AI xuất thẻ tường minh [CHẾT] (hoặc [TỬ TRẬN])."""
    chars_file = novel.glossary_dir / "characters.md"
    if not text or not chars_file.exists():
        return

    dead_names_raw: List[str] = []
    for line in text.splitlines():
        m_tag = _DEATH_TAG_RE.search(line.strip())
        if not m_tag:
            continue
        payload = m_tag.group(1).strip()
        for part in re.split(r'[,;、/]+', payload):
            cleaned = re.sub(r'^[\s\-•*]+', '', part).strip().strip('『』「」"').strip()
            if not cleaned or cleaned.lower() in _DEATH_EMPTY_VALUES:
                continue
            dead_names_raw.append(cleaned)

    if not dead_names_raw:
        return

    with _glossary_write_lock:
        content = chars_file.read_text(encoding="utf-8")
        from tools.src.services.pronoun_memory import NameResolver
        resolver = NameResolver(content)

        canonical_by_low: Dict[str, str] = {
            e.canonical.lower(): e.canonical for e in resolver.entries if e.canonical
        }
        target_canonicals = set()
        for raw_name in dead_names_raw:
            cand = resolver.resolve(raw_name)
            if cand.lower() not in canonical_by_low:
                base_name = re.sub(r'\s*[\(（][^)）]*[\)）]\s*$', '', raw_name).strip()
                if base_name and base_name != raw_name:
                    cand = resolver.resolve(base_name)
            if cand.lower() in canonical_by_low:
                target_canonicals.add(cand.lower())

        if not target_canonicals:
            return

        blocks = re.split(r'(?=^##\s*\[)', content, flags=re.M)
        updated = False
        for i, blk in enumerate(blocks):
            m_hdr = re.match(r'^##\s*\[(CHAR-\d+)\]\s*([^\n]+)', blk)
            if not m_hdr:
                continue
            m_canon = re.search(r'^-\s*\*\*tên_chuẩn:\*\*\s*([^\n]+)', blk, flags=re.M)
            if m_canon:
                card_canon = m_canon.group(1).strip().strip('『』')
            else:
                card_canon = re.sub(r'\(.*?\)', '', m_hdr.group(2)).strip().strip('『』')

            if card_canon.lower() not in target_canonicals:
                continue

            m_status = re.search(r'(^-\s*\*\*trạng_thái_nhân_vật:\*\*\s*)([^\n]+)', blk, flags=re.M)
            if m_status and "ĐÃ CHẾT" not in m_status.group(2).upper():
                new_status = f"✝️ ĐÃ CHẾT (Tập {chapter_num})"
                blocks[i] = re.sub(
                    r'(^-\s*\*\*trạng_thái_nhân_vật:\*\*\s*)[^\n]+',
                    rf'\g<1>{new_status}',
                    blk,
                    count=1,
                    flags=re.M,
                )
                updated = True

        if updated:
            atomic_write_text(chars_file, "".join(blocks), encoding="utf-8")
            from tools.src.services.reorganize_glossary import rebuild_entity_index
            rebuild_entity_index(novel.folder)

_ENTITY_SPLIT_RE = re.compile(
    r';(?=\s*(?:(?:CHAR|FACTION|ORG|SKILL|ITEM|MONSTER|PLACE|TERM)\s*[|:]|[^;|=]+[|=]))',
    re.IGNORECASE,
)


def _split_entity_items(text: str) -> List[str]:
    if "|" not in text:
        return [p.strip() for p in text.split(";") if p.strip()]
    return [p.strip() for p in _ENTITY_SPLIT_RE.split(text) if p.strip()]


def _collect_tagged_block_items(summary_text: str, tag: str) -> List[str]:
    """Thu thập item từ khối [TAG] hỗ trợ cả 1 dòng (ngăn cách `;`) lẫn nhiều dòng con thụt lề."""
    if not summary_text or f"[{tag.lower()}]" not in summary_text.lower():
        return []
    items: List[str] = []
    tag_re = re.compile(rf'^.*?\[{re.escape(tag)}\]\s*:?\s*', re.IGNORECASE)
    in_block = False
    for line in summary_text.splitlines():
        stripped = line.strip()
        if not stripped:
            in_block = False
            continue
        if f"[{tag.lower()}]" in stripped.lower():
            inline = tag_re.sub("", line).strip()
            if inline:
                items.extend(_split_entity_items(inline))
            in_block = True
            continue
        if in_block:
            # Thoát khối nếu gặp một tag khác hoặc gạch đầu dòng cấp 1 (không thụt lề) không có dấu `=`/`|`
            if re.search(r'\[(?:new_entities|entity_update|chết|tử\s*trận)\]', stripped, re.IGNORECASE):
                in_block = False
                continue
            is_indented = len(line) > len(line.lstrip())
            if is_indented or "=" in stripped or "|" in stripped:
                cleaned = re.sub(r'^[-•*]\s*', '', stripped).strip()
                if cleaned:
                    items.extend(_split_entity_items(cleaned))
            else:
                in_block = False
    return items


def _strip_entity_blocks_from_summary(summary_text: str) -> str:
    """Loại bỏ hoàn toàn khối [NEW_ENTITIES] và [ENTITY_UPDATE] (cả dòng con) trước khi ghi events.md."""
    if not summary_text:
        return ""
    kept: List[str] = []
    skip_children = False
    for line in summary_text.splitlines():
        low = line.lower()
        if "[new_entities]" in low or "[entity_update]" in low:
            skip_children = True
            continue
        if skip_children:
            stripped = line.strip()
            is_indented = len(line) > len(line.lstrip())
            if stripped and (is_indented or re.match(r'^[-•*]\s*(?:CHAR|FACTION|ORG|SKILL|ITEM|MONSTER|PLACE|TERM)\s*[|:]', stripped, re.IGNORECASE)):
                continue
            skip_children = False
        kept.append(line)
    return "\n".join(kept).strip()


def _normalize_entity_key(text: str) -> str:
    """Chuẩn hóa khóa định danh thực thể: NFKC, chữ thường, gộp khoảng trắng và gỡ ngoặc bao ngoài."""
    import unicodedata
    s = unicodedata.normalize("NFKC", str(text or ""))
    s = re.sub(r'[『』【】〈〉《》≪≫［］\[\]]+', '', s)
    s = re.sub(r'\s+', ' ', s).strip().lower()
    return s


def _extract_glossary_identity_keys(md_text: str) -> Tuple[set, set]:
    """Chỉ trích xuất khóa định danh (tiêu đề, tên_chuẩn, tên_khác, tên_gốc) — loại trừ hoàn toàn mô_tả/ghi chú."""
    vi_keys, jp_keys = set(), set()
    if not md_text:
        return vi_keys, jp_keys
    for block in re.split(r'(?m)(?=^##\s*\[)', md_text):
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if not lines:
            continue
        m_hdr = re.match(r'^##\s*\[[^\]]+\]\s*(.+)$', lines[0])
        if not m_hdr:
            continue
        hdr_body = m_hdr.group(1).strip()
        m_tail_paren = re.search(r'\(([^()]+)\)\s*$', hdr_body)
        if m_tail_paren:
            paren_val = m_tail_paren.group(1).strip()
            if re.search(r'[\u3040-\u30ff\u4e00-\u9fff]', paren_val):
                nk = _normalize_entity_key(paren_val)
                if nk:
                    jp_keys.add(nk)
            hdr_vi = hdr_body[:m_tail_paren.start()].strip()
        else:
            hdr_vi = hdr_body
        nk_hdr = _normalize_entity_key(hdr_vi)
        if nk_hdr:
            vi_keys.add(nk_hdr)

        for ln in lines[1:]:
            fm = re.match(r'^-\s*\*\*([^:*]+):\*\*\s*(.+)$', ln)
            if not fm:
                continue
            k = fm.group(1).strip().lower()
            v = fm.group(2).strip()
            if k in ("tên_chuẩn", "ten_chuan"):
                nk = _normalize_entity_key(v)
                if nk:
                    vi_keys.add(nk)
            elif k in ("tên_khác", "ten_khac", "alias", "bí_danh"):
                for part in re.split(r'[,/|;]', v):
                    nk = _normalize_entity_key(part)
                    if nk:
                        if re.search(r'[\u3040-\u30ff\u4e00-\u9fff]', part):
                            jp_keys.add(nk)
                        else:
                            vi_keys.add(nk)
            elif k in ("tên_gốc", "tên_gốc_jp"):
                nk_full = _normalize_entity_key(v)
                if nk_full:
                    jp_keys.add(nk_full)
                for part in re.split(r'[/,;、\(\)（）]', v):
                    nk = _normalize_entity_key(part)
                    if nk:
                        jp_keys.add(nk)
    return vi_keys, jp_keys


def _build_char_index_from_blocks(blocks: List[str]) -> List[Dict[str, Any]]:
    """Dựng chỉ mục đối chiếu nhân vật từ danh sách block của characters.md."""
    from tools.src.services.pronoun_memory import (
        _extract_jp_variants,
        _extract_latin_outer_names,
        extract_vi_name_tokens,
        split_jp_name_segments,
        strip_jp_honorifics,
        strip_vi_titles,
    )

    index: List[Dict[str, Any]] = []
    for idx, blk in enumerate(blocks):
        s = blk.strip()
        if not s.startswith("## ["):
            continue
        lines = s.splitlines()
        m_hdr = re.match(r'^##\s*\[([A-Za-z0-9_-]+)\]\s*(.+)$', lines[0].strip())
        if not m_hdr:
            continue
        cid = m_hdr.group(1).strip()
        hdr_rest = m_hdr.group(2).strip()
        hdr_jp = ""
        m_hjp = re.match(r'^(.*?)\s*[（(]([^()（）]+)[)）]\s*$', hdr_rest)
        if m_hjp and re.search(r'[\u3040-\u30ff\u4e00-\u9faf]', m_hjp.group(2)):
            hdr_name = m_hjp.group(1).strip().strip("『』").strip()
            hdr_jp = m_hjp.group(2).strip()
        else:
            hdr_name = hdr_rest.strip("『』").strip()

        fields: Dict[str, str] = {}
        for ln in lines[1:]:
            fm = re.match(r'^-\s*\*\*([^:*]+):\*\*\s*(.*)$', ln.strip())
            if fm:
                fields[fm.group(1).strip().lower()] = fm.group(2).strip()

        canonical = (fields.get("tên_chuẩn") or fields.get("ten_chuan") or hdr_name).strip().strip("『』").strip()
        if not canonical:
            continue

        explicit_vi: set = set()
        vi_token_sets: List[set] = []

        def _reg_vi(v: str) -> None:
            nk = _normalize_entity_key(v)
            if nk:
                explicit_vi.add(nk)
            nk_stripped = _normalize_entity_key(strip_vi_titles(v))
            if nk_stripped:
                explicit_vi.add(nk_stripped)
            toks = {t.casefold() for t in extract_vi_name_tokens(v)}
            if toks and toks not in vi_token_sets:
                vi_token_sets.append(toks)

        _reg_vi(canonical)
        m_cp = re.match(r'^(.*?)\s*[（(]([^()（）]+)[)）]\s*$', canonical)
        if m_cp:
            if m_cp.group(1).strip():
                _reg_vi(m_cp.group(1).strip())
            for sub in re.split(r'[/,;]', m_cp.group(2)):
                if sub.strip() and not re.search(r'[\u3040-\u30ff\u4e00-\u9faf]', sub):
                    _reg_vi(sub.strip())
        if hdr_name and hdr_name != canonical:
            _reg_vi(hdr_name)

        jp_raw = fields.get("tên_gốc") or fields.get("tên_gốc_jp") or hdr_jp
        for lo in _extract_latin_outer_names(jp_raw):
            _reg_vi(lo)

        for ak in ("bí_danh", "tên_khác", "ten_khac", "alias", "biệt_danh"):
            av = fields.get(ak, "")
            if av:
                for part in re.split(r'[,/|;]', av):
                    p = part.strip()
                    if p and not re.search(r'[\u3040-\u30ff\u4e00-\u9faf]', p):
                        _reg_vi(p)

        jp_variants: List[str] = []
        for raw_j in (jp_raw, hdr_jp):
            for jv in _extract_jp_variants(raw_j):
                sj = strip_jp_honorifics(jv)
                if sj and sj not in jp_variants:
                    jp_variants.append(sj)
        jp_compact = {re.sub(r'[・･＝=\s\u3000]+', '', j) for j in jp_variants if j}
        jp_segs = {seg for j in jp_variants for seg in split_jp_name_segments(j)}

        index.append({
            "idx": idx,
            "cid": cid,
            "canonical": canonical,
            "explicit_vi": explicit_vi,
            "vi_token_sets": vi_token_sets,
            "jp_variants": jp_variants,
            "jp_compact": jp_compact,
            "jp_segs": jp_segs,
        })
    return index


def _match_char_card(vi_name: str, jp_name: str, char_index: List[Dict[str, Any]]) -> Tuple[str, List[str]]:
    """Đối chiếu 1 mục CHAR theo quy tắc Bao hàm Toàn phần + Duy nhất (Strict Subset + Uniqueness)."""
    from tools.src.services.pronoun_memory import (
        _extract_jp_variants,
        extract_vi_name_tokens,
        split_jp_name_segments,
        strip_jp_honorifics,
        strip_vi_titles,
    )

    cand_vi_raw = _normalize_entity_key(vi_name)
    cand_vi_str = _normalize_entity_key(strip_vi_titles(vi_name))
    cand_vi_tokens = {t.casefold() for t in extract_vi_name_tokens(vi_name)}

    cand_jp_vars = [strip_jp_honorifics(v) for v in _extract_jp_variants(jp_name)]
    if not cand_jp_vars and jp_name and re.search(r'[\u3040-\u30ff\u4e00-\u9faf]', jp_name):
        sj = strip_jp_honorifics(jp_name)
        if sj:
            cand_jp_vars = [sj]
    cand_jp_compact = {re.sub(r'[・･＝=\s\u3000]+', '', j) for j in cand_jp_vars if j}
    cand_jp_segs = {seg for j in cand_jp_vars for seg in split_jp_name_segments(j)}

    def _jp_status(card: Dict[str, Any]) -> Tuple[bool, bool]:
        if not cand_jp_compact or not card["jp_compact"]:
            return False, False
        if cand_jp_compact & card["jp_compact"]:
            return True, False
        if (cand_jp_segs & card["jp_segs"]) or (cand_jp_segs & card["jp_compact"]) or (cand_jp_compact & card["jp_segs"]):
            return True, False
        for c in cand_jp_compact:
            for k in card["jp_compact"]:
                if len(c) >= 2 and (k.startswith(c) or k.endswith(c)):
                    return True, False
                if len(k) >= 2 and (c.startswith(k) or c.endswith(k)):
                    return True, False
        return False, True

    explicit_matches: List[str] = []
    homonym_cids: List[str] = []
    for card in char_index:
        vi_hit = (cand_vi_raw and cand_vi_raw in card["explicit_vi"]) or (cand_vi_str and cand_vi_str in card["explicit_vi"])
        jp_hit = bool(cand_jp_compact and (cand_jp_compact & card["jp_compact"]))
        _, jp_conflict = _jp_status(card)
        if vi_hit and jp_conflict:
            homonym_cids.append(card["cid"])
            continue
        if (vi_hit or jp_hit) and not jp_conflict:
            explicit_matches.append(card["cid"])

    if len(explicit_matches) == 1:
        return "match", explicit_matches
    if len(explicit_matches) >= 2:
        return "ambiguous", explicit_matches

    subset_matches: List[str] = []
    for card in char_index:
        jp_ok, jp_conflict = _jp_status(card)
        if jp_conflict:
            continue
        vi_ok = bool(cand_vi_tokens) and any(
            cand_vi_tokens <= vts or vts <= cand_vi_tokens
            for vts in card["vi_token_sets"]
        )
        if vi_ok and (jp_ok or not cand_jp_compact or not card["jp_compact"]):
            subset_matches.append(card["cid"])

    if len(subset_matches) == 1:
        return "match", subset_matches
    if len(subset_matches) >= 2:
        return "ambiguous", subset_matches
    if homonym_cids:
        return "homonym", homonym_cids
    return "new", []


def _merge_char_block_in_ram(
    blk: str,
    vi_name: str,
    jp_name: str,
    extra: List[str],
) -> Tuple[str, bool, str]:
    """Gộp trực tiếp vi_name (vào bí_danh), jp_name (vào tên_gốc) và vai_trò/xưng_hô vào block CHAR trong RAM."""
    from tools.src.services.pronoun_memory import _extract_jp_variants, strip_jp_honorifics, strip_vi_titles

    lines = blk.splitlines()
    if not lines:
        return blk, False, ""
    m_hdr = re.match(r'^##\s*\[([A-Za-z0-9_-]+)\]\s*(.+)$', lines[0].strip())
    cid = m_hdr.group(1).strip() if m_hdr else ""
    canonical = ""
    for ln in lines[1:]:
        fm = re.match(r'^-\s*\*\*tên_chuẩn:\*\*\s*(.*)$', ln.strip(), re.IGNORECASE)
        if fm:
            canonical = fm.group(1).strip()
            break

    changed = False

    def _find_line(key: str) -> int:
        pat = re.compile(rf'^-\s*\*\*{re.escape(key)}:\*\*', re.IGNORECASE)
        for i, ln in enumerate(lines):
            if pat.match(ln.strip()):
                return i
        return -1

    # 1. Bổ sung bí_danh nếu vi_name khác canonical
    vi_clean = strip_vi_titles(vi_name) or vi_name.strip()
    if vi_clean and _normalize_entity_key(vi_clean) != _normalize_entity_key(canonical):
        idx_bd = _find_line("bí_danh")
        if idx_bd >= 0:
            cur_val = lines[idx_bd].split(":**", 1)[1].strip() if ":**" in lines[idx_bd] else ""
            existing_parts = [p.strip() for p in re.split(r'[,/|;]', cur_val) if p.strip()]
            if not any(_normalize_entity_key(p) == _normalize_entity_key(vi_clean) for p in existing_parts):
                lines[idx_bd] = f"- **bí_danh:** {cur_val}, {vi_clean}" if cur_val else f"- **bí_danh:** {vi_clean}"
                changed = True
        else:
            ins_idx = _find_line("tên_gốc")
            if ins_idx < 0:
                ins_idx = _find_line("tên_chuẩn")
            lines.insert((ins_idx + 1) if ins_idx >= 0 else 1, f"- **bí_danh:** {vi_clean}")
            changed = True

    # 2. Bổ sung tên_gốc mới ngăn cách bằng ' / '
    if jp_name:
        idx_jp = _find_line("tên_gốc")
        if idx_jp >= 0:
            cur_jp = lines[idx_jp].split(":**", 1)[1].strip() if ":**" in lines[idx_jp] else ""
            existing_jp = {
                re.sub(r'[・･＝=\s\u3000]+', '', strip_jp_honorifics(v))
                for v in _extract_jp_variants(cur_jp)
            }
            new_jp_norm = re.sub(r'[・･＝=\s\u3000]+', '', strip_jp_honorifics(jp_name))
            if new_jp_norm and new_jp_norm not in existing_jp:
                lines[idx_jp] = f"- **tên_gốc:** {cur_jp} / {jp_name}" if cur_jp else f"- **tên_gốc:** {jp_name}"
                changed = True
        else:
            lines.insert(2 if len(lines) >= 2 else 1, f"- **tên_gốc:** {jp_name}")
            changed = True

    # 3. Bổ sung vai_trò? / xưng_hô_chi_tiết
    role_val = extra[0].strip() if len(extra) >= 1 else ""
    pron_val = extra[1].strip() if len(extra) >= 2 else ""
    if role_val and role_val.lower() not in ("chưa rõ", "chua ro"):
        idx_r = _find_line("vai_trò")
        if idx_r < 0:
            lines.append(f"- **vai_trò:** {role_val}")
            changed = True
        else:
            cur_r = lines[idx_r].split(":**", 1)[1].strip() if ":**" in lines[idx_r] else ""
            if not cur_r or cur_r.lower() in ("chưa rõ", "chua ro"):
                lines[idx_r] = f"- **vai_trò:** {role_val}"
                changed = True
    if pron_val and pron_val.lower() not in ("chưa rõ", "chua ro"):
        idx_p = _find_line("xưng_hô_chi_tiết")
        if idx_p < 0:
            lines.append(f"- **xưng_hô_chi_tiết:** {pron_val}")
            changed = True
        else:
            cur_p = lines[idx_p].split(":**", 1)[1].strip() if ":**" in lines[idx_p] else ""
            if not cur_p or "chưa rõ" in cur_p.lower() or "chua ro" in cur_p.lower():
                lines[idx_p] = f"- **xưng_hô_chi_tiết:** {pron_val}"
                changed = True
            elif pron_val.lower() not in cur_p.lower():
                lines[idx_p] = f"- **xưng_hô_chi_tiết:** {cur_p} | {pron_val}"
                changed = True

    return "\n".join(lines).rstrip() + "\n", changed, f"[{cid}] {canonical or vi_name}"


def register_new_entities_from_summary(novel: NovelContext, summary_text: str, source_label: str = "AI Dịch") -> int:
    """Trích xuất thực thể từ [NEW_ENTITIES] (hỗ trợ cả cú pháp `;` cũ lẫn mỗi thực thể 1 dòng mới) và ghi đúng file Glossary."""
    raw_items = _collect_tagged_block_items(summary_text, "NEW_ENTITIES")
    if not raw_items:
        return 0

    from tools.src.services.reorganize_glossary import is_noise_term
    # entries: (kind, vi_name, jp_name, extra_parts)
    entries = []
    valid_kinds = {"CHAR", "FACTION", "SKILL", "ITEM", "MONSTER", "PLACE", "TERM"}
    kind_aliases = {
        "ORG": "FACTION",
        "MAGIC": "SKILL",
        "SPELL": "SKILL",
        "WEAPON": "ITEM",
        "EQUIPMENT": "ITEM",
        "ARTIFACT": "ITEM",
        "LOC": "PLACE",
        "AREA": "PLACE",
        "REGION": "PLACE",
        "BEAST": "MONSTER",
        "CREATURE": "MONSTER",
    }
    for item in raw_items:
        if "=" not in item:
            continue
        kind = "TERM"
        unknown_tag_note = ""
        # Bước 1: Tách tiền tố TAG | (hoặc TAG/TAG |) trước khi làm sạch tên
        m_prefix = re.match(r'^\s*([A-Z0-9_-]+(?:/[A-Z0-9_-]+)?)\s*\|\s*(.+)$', item)
        if not m_prefix:
            m_prefix = re.match(r'^\s*([A-Za-z]+(?:/[A-Za-z]+)?)\s*:\s*(.+)$', item)
        if m_prefix:
            raw_tag = m_prefix.group(1).strip().upper()
            primary_tag = raw_tag.split("/", 1)[0]
            mapped_kind = kind_aliases.get(primary_tag, primary_tag)
            item = m_prefix.group(2).strip()
            if mapped_kind in valid_kinds:
                kind = mapped_kind
            else:
                kind = "TERM"
                unknown_tag_note = f"[Phân loại: {raw_tag}]"

        if "=" not in item:
            continue
        vi, rest = item.split("=", 1)
        parts = [p.strip() for p in rest.split("|")]
        # Bước 2: Làm sạch dấu ngoặc lồng / thiếu ngoặc đóng sau khi đã tách tiền tố
        jp_clean = re.sub(r'^[『』【】*\s]+|[『』【】*\s]+$', '', parts[0]).strip()
        extra = [p for p in parts[1:] if p]
        if unknown_tag_note:
            if extra:
                if unknown_tag_note not in extra[0]:
                    extra[0] = f"{extra[0]} {unknown_tag_note}".strip()
            else:
                extra = [unknown_tag_note]
        vi_no_bracket = re.sub(r'^[『』【】*\s]+|[『』【】*\s]+$', '', vi.strip()).strip()
        vi_clean = re.sub(r'-(?:san|kun|chan|sama|dono|sensei)\b', '', vi_no_bracket, flags=re.IGNORECASE).strip()
        if len(vi_clean) >= 2 and len(jp_clean) >= 1 and not is_noise_term(vi_clean):
            entries.append((kind, vi_clean, jp_clean, extra))
    if not entries:
        return 0

    added = 0
    created_labels: List[str] = []
    merged_labels: List[str] = []
    fallback_updates: List[Tuple[str, str, List[Tuple[str, str]]]] = []

    with _glossary_write_lock:
        chars_file = novel.glossary_dir / "characters.md"
        factions_file = novel.glossary_dir / "factions_orgs.md"
        terms_file = novel.glossary_dir / "terms.md"

        chars_txt = chars_file.read_text(encoding="utf-8") if chars_file.exists() else ""
        factions_txt = factions_file.read_text(encoding="utf-8") if factions_file.exists() else ""
        terms_txt = terms_file.read_text(encoding="utf-8") if terms_file.exists() else ""

        def _next_num(prefix: str, txt: str) -> int:
            nums = [int(n) for n in re.findall(rf'\[{re.escape(prefix)}-(\d+)\]', txt)]
            return (max(nums) + 1) if nums else 1

        next_ids = {
            "CHAR": _next_num("CHAR", chars_txt),
            "FACTION": _next_num("FACTION", factions_txt),
            "SKILL": _next_num("SKILL", terms_txt),
            "ITEM": _next_num("ITEM", terms_txt),
            "MONSTER": _next_num("MONSTER", terms_txt),
            "PLACE": _next_num("PLACE", terms_txt),
            "TERM": _next_num("TERM", terms_txt),
        }

        # --- Xử lý CHAR nguyên tử trong RAM (sắp theo độ dài tên giảm dần để tên đầy đủ xét trước) ---
        char_entries = [e for e in entries if e[0] == "CHAR"]
        char_entries.sort(key=lambda e: len(e[1]), reverse=True)
        if char_entries:
            char_parts = re.split(r'(?=^##\s*\[)', chars_txt, flags=re.M) if chars_txt.strip() else []
            preamble = ""
            char_blocks: List[str] = []
            for cp in char_parts:
                if cp.strip().startswith("## ["):
                    char_blocks.append(cp.strip() + "\n")
                elif cp.strip():
                    preamble = (preamble + "\n" + cp.strip()).strip() if preamble else cp.strip()
            if not preamble:
                preamble = f"# 👥 DANH SÁCH NHÂN VẬT & MA TRẬN XƯNG HÔ\n*Bộ truyện: {novel.name}*"

            char_index = _build_char_index_from_blocks(char_blocks)
            chars_changed = False

            for _, vi_name, jp_name, extra in char_entries:
                status, matched_cids = _match_char_card(vi_name, jp_name, char_index)
                if status == "match":
                    target_cid = matched_cids[0]
                    target_idx = next(c["idx"] for c in char_index if c["cid"] == target_cid)
                    new_blk, blk_changed, mlabel = _merge_char_block_in_ram(char_blocks[target_idx], vi_name, jp_name, extra)
                    if blk_changed:
                        char_blocks[target_idx] = new_blk
                        char_index = _build_char_index_from_blocks(char_blocks)
                        chars_changed = True
                        merged_labels.append(mlabel)
                        added += 1
                elif status == "ambiguous":
                    try:
                        console.print(f"[yellow]⚠️ Bỏ qua CHAR mơ hồ '{vi_name} ({jp_name})' (khớp nhiều thẻ: {', '.join(matched_cids)})[/yellow]")
                    except Exception:
                        pass
                else:
                    eid = f"CHAR-{next_ids['CHAR']:03d}"
                    next_ids["CHAR"] += 1
                    lines = [
                        f"## [{eid}] {vi_name} ({jp_name})",
                        f"- **tên_chuẩn:** {vi_name}",
                        f"- **tên_gốc:** {jp_name}",
                        "- **trạng_thái_nhân_vật:** CÒN SỐNG",
                        "- **trạng_thái:** chưa_duyệt",
                    ]
                    if status == "homonym":
                        lines.append(f"- **ghi_chú:** ⚠️ Trùng tên Việt với {', '.join(matched_cids)} nhưng khác tên gốc")
                    if len(extra) >= 1:
                        lines.append(f"- **vai_trò:** {extra[0]}")
                    if len(extra) >= 2:
                        lines.append(f"- **xưng_hô_chi_tiết:** {extra[1]}")
                    char_blocks.append("\n".join(lines) + "\n")
                    char_index = _build_char_index_from_blocks(char_blocks)
                    created_labels.append(f"[{eid}] {vi_name}")
                    chars_changed = True
                    added += 1

            if chars_changed:
                chars_file.parent.mkdir(parents=True, exist_ok=True)
                atomic_write_text(chars_file, preamble.rstrip() + "\n\n" + "\n".join(char_blocks), encoding="utf-8")

        # --- Xử lý các loại phi-CHAR (FACTION, SKILL, ITEM, MONSTER, PLACE, TERM) ---
        non_char_entries = [e for e in entries if e[0] != "CHAR"]
        if non_char_entries:
            fac_vi, fac_jp = _extract_glossary_identity_keys(factions_txt)
            trm_vi, trm_jp = _extract_glossary_identity_keys(terms_txt)
            new_faction_cards, new_term_cards = [], []

            for kind, vi_name, jp_name, extra in non_char_entries:
                vi_key = _normalize_entity_key(vi_name)
                jp_key = _normalize_entity_key(jp_name)
                if kind == "FACTION":
                    e_vi, e_jp = fac_vi, fac_jp
                else:
                    e_vi, e_jp = trm_vi, trm_jp

                if (vi_key and vi_key in e_vi) or (jp_key and jp_key in e_jp):
                    if extra and extra[0]:
                        fallback_updates.append((vi_name, jp_name, [("mô_tả?", extra[0])]))
                    continue

                eid = f"{kind}-{next_ids[kind]:03d}"
                next_ids[kind] += 1
                lines = [
                    f"## [{eid}] 『{vi_name}』 ({jp_name})",
                    f"- **tên_chuẩn:** 『{vi_name}』",
                    f"- **tên_gốc:** {jp_name}",
                    "- **trạng_thái:** chưa_duyệt",
                ]
                if extra:
                    lines.append(f"- **mô_tả:** {extra[0]}")
                card = "\n".join(lines) + "\n"
                if kind == "FACTION":
                    new_faction_cards.append(card)
                else:
                    new_term_cards.append(card)
                created_labels.append(f"[{eid}] 『{vi_name}』")
                added += 1
                if vi_key:
                    e_vi.add(vi_key)
                if jp_key:
                    e_jp.add(jp_key)

            def _append_cards_to_file(fpath: Path, existing_txt: str, default_header: str, cards: List[str]) -> None:
                if not cards:
                    return
                fpath.parent.mkdir(parents=True, exist_ok=True)
                base = existing_txt.rstrip() or f"{default_header}\n*Bộ truyện: {novel.name}*"
                atomic_write_text(fpath, base + "\n\n" + "\n".join(cards), encoding="utf-8")

            _append_cards_to_file(factions_file, factions_txt, "# 🏰 PHE PHÁI & TỔ CHỨC (FACTIONS & ORGS)", new_faction_cards)
            _append_cards_to_file(terms_file, terms_txt, "# 📖 TỪ ĐIỂN THUẬT NGỮ & CANON DATABASE", new_term_cards)

        if added > 0:
            from tools.src.services.reorganize_glossary import rebuild_entity_index
            rebuild_entity_index(novel.folder)
            from tools.src.services.snapshot_history import append_glossary_changelog
            if created_labels:
                append_glossary_changelog(
                    novel.glossary_dir,
                    source_label,
                    "add",
                    f"+ Thêm {len(created_labels)} thẻ mới: {', '.join(created_labels[:8])}" + ("..." if len(created_labels) > 8 else ""),
                )
            if merged_labels:
                append_glossary_changelog(
                    novel.glossary_dir,
                    source_label,
                    "merge",
                    f"~ Gộp thẻ CHAR trùng từ [NEW_ENTITIES]: {', '.join(merged_labels[:8])}" + ("..." if len(merged_labels) > 8 else ""),
                )

    if fallback_updates:
        merged_count, fb_labels = _apply_updates_to_glossary_files(novel, fallback_updates)
        if merged_count > 0:
            from tools.src.services.snapshot_history import append_glossary_changelog
            append_glossary_changelog(
                novel.glossary_dir,
                source_label,
                "merge",
                f"~ Gộp bổ sung từ [NEW_ENTITIES]: {', '.join(fb_labels[:8])}" + ("..." if len(fb_labels) > 8 else ""),
            )
            added += merged_count
    return added


_ENTITY_FIELD_ALIASES = {
    "xưng_hô": "xưng_hô_chi_tiết",
    "xung_ho": "xưng_hô_chi_tiết",
    "xưng_hô_chi_tiết": "xưng_hô_chi_tiết",
    "trạng_thái": "trạng_thái_nhân_vật",
    "trang_thai": "trạng_thái_nhân_vật",
    "trạng_thái_nhân_vật": "trạng_thái_nhân_vật",
    "vai_trò": "vai_trò",
    "vai_tro": "vai_trò",
    "mô_tả": "mô_tả",
    "mo_ta": "mô_tả",
    "tên_gốc": "tên_gốc",
    "ten_goc": "tên_gốc",
}


def _normalize_entity_field_key(raw_key: str) -> str:
    cleaned = re.sub(r'\s+', '_', raw_key.strip().lower())
    cleaned = re.sub(r'[^\w]', '', cleaned, flags=re.UNICODE).strip('_')
    return _ENTITY_FIELD_ALIASES.get(cleaned, cleaned)


def _parse_entity_updates(summary_text: str) -> List[Tuple[str, str, List[Tuple[str, str]]]]:
    updates: List[Tuple[str, str, List[Tuple[str, str]]]] = []
    for item in _collect_tagged_block_items(summary_text, "ENTITY_UPDATE"):
        if not item or "|" not in item:
            continue
        parts = [p.strip() for p in item.split("|") if p.strip()]
        if len(parts) < 2:
            continue
        name_part = parts[0]
        if "=" in name_part:
            vi_name, jp_name = [x.strip() for x in name_part.split("=", 1)]
        else:
            vi_name, jp_name = name_part, ""
        vi_name = vi_name.strip("『』 ").strip()
        if not vi_name:
            continue

        fields: List[Tuple[str, str]] = []
        for seg in parts[1:]:
            if ":" not in seg:
                continue
            k_raw, v_raw = seg.split(":", 1)
            field_key = _normalize_entity_field_key(k_raw)
            field_val = v_raw.strip()
            if field_key and field_val:
                fields.append((field_key, field_val))
        if fields:
            updates.append((vi_name, jp_name, fields))
    return updates


def _card_matches_entity(card_block: str, vi_name: str, jp_name: str) -> bool:
    vi_low = vi_name.lower()
    jp_low = jp_name.lower()
    for ln in card_block.splitlines():
        s = ln.strip()
        s_low = s.lower()
        if s.startswith("## ["):
            title_body = re.sub(r'^##\s*\[[^\]]+\]\s*', '', s_low).strip()
            clean_title = re.sub(r'\(.*?\)', '', title_body).strip("『』 ").strip()
            if clean_title == vi_low or vi_low in title_body or (jp_low and jp_low in title_body):
                return True
        elif "**tên_chuẩn:**" in s_low:
            val = s.split(":", 1)[1].strip().strip("`『』 ").lower()
            clean_val = re.sub(r'\(.*?\)', '', val).strip()
            if val == vi_low or clean_val == vi_low:
                return True
        elif jp_low and "**tên_gốc:**" in s_low and jp_low in s_low:
            return True
    return False


def _upsert_card_fields(card_block: str, field_updates: List[Tuple[str, str]]) -> Tuple[str, bool]:
    lines = card_block.splitlines()
    trailing_sep: List[str] = []
    while lines and (lines[-1].strip() == "" or lines[-1].strip() == "---"):
        trailing_sep.insert(0, lines.pop())

    changed = False
    for raw_field_key, new_val in field_updates:
        only_if_missing = raw_field_key.endswith("?")
        field_key = raw_field_key.rstrip("?")
        if field_key == "trạng_thái_nhân_vật":
            nv_low = new_val.lower()
            if ("đã chết" in nv_low or "tử trận" in nv_low) and any(
                neg in nv_low for neg in ("chưa chết", "không chết", "còn sống", "suýt chết")
            ):
                continue

        prefix = f"- **{field_key}:**"
        prefix_low = prefix.lower()
        found_idx = -1
        for i, ln in enumerate(lines):
            if ln.strip().lower().startswith(prefix_low):
                found_idx = i
                break

        if found_idx >= 0:
            old_val = re.sub(r'^-\s*\*\*[^*]+:\*\*\s*', '', lines[found_idx].strip()).strip()
            if only_if_missing and old_val and "chưa rõ" not in old_val.lower():
                continue
            if field_key == "xưng_hô_chi_tiết":
                if not old_val or ("chưa rõ" in old_val.lower() and "chưa rõ" not in new_val.lower()):
                    final_val = new_val
                elif new_val.lower() in old_val.lower():
                    continue
                else:
                    final_val = f"{old_val} | {new_val}"
            else:
                if old_val == new_val:
                    continue
                final_val = new_val
            lines[found_idx] = f"{prefix} {final_val}"
            changed = True
        else:
            lines.append(f"{prefix} {new_val}")
            changed = True

    return "\n".join(lines + trailing_sep), changed


def _apply_updates_to_glossary_files(
    novel: NovelContext,
    updates: List[Tuple[str, str, List[Tuple[str, str]]]],
) -> Tuple[int, List[str]]:
    if not updates:
        return 0, []
    updated_count = 0
    labels: List[str] = []
    with _glossary_write_lock:
        for target_name in ("characters.md", "factions_orgs.md", "terms.md"):
            fpath = novel.glossary_dir / target_name
            if not fpath.exists() or not updates:
                continue
            content = fpath.read_text(encoding="utf-8")
            blocks = re.split(r'(?m)(?=^##\s*\[)', content)
            file_changed = False
            remaining = []

            for vi_name, jp_name, fields in updates:
                matched = False
                for idx, blk in enumerate(blocks):
                    if not blk.lstrip().startswith("## ["):
                        continue
                    if _card_matches_entity(blk, vi_name, jp_name):
                        new_blk, blk_changed = _upsert_card_fields(blk, fields)
                        if blk_changed:
                            blocks[idx] = new_blk if new_blk.endswith("\n") else (new_blk + "\n")
                            file_changed = True
                            updated_count += 1
                            fnames = ", ".join(k.rstrip("?") for k, _ in fields)
                            labels.append(f"{vi_name} ({fnames})")
                        matched = True
                        break
                if not matched:
                    remaining.append((vi_name, jp_name, fields))

            if file_changed:
                atomic_write_text(fpath, "".join(blocks), encoding="utf-8")
            updates = remaining

    return updated_count, labels


def apply_entity_updates_from_summary(novel: NovelContext, summary_text: str, source_label: str = "AI Dịch") -> int:
    """Cập nhật tại chỗ các trường thay đổi từ [ENTITY_UPDATE] (xưng_hô, trạng_thái, lv, quan_hệ...) trên thẻ cũ."""
    updates = _parse_entity_updates(summary_text)
    updated_count, labels = _apply_updates_to_glossary_files(novel, updates)
    if updated_count > 0 and labels:
        from tools.src.services.snapshot_history import append_glossary_changelog
        append_glossary_changelog(
            novel.glossary_dir,
            source_label,
            "update",
            f"~ Cập nhật {updated_count} thẻ: {', '.join(labels[:8])}" + ("..." if len(labels) > 8 else ""),
        )
    return updated_count

def audit_translated_chapter(novel: NovelContext, translated_text: str) -> Dict[str, Any]:
    """Hậu kiểm tự động bản dịch: sót Hiragana/Katakana, lệch ngoặc 『...』/“...”, hoặc dính từ cấm (tránh_dịch_thành)."""
    warnings = []
    leftover_jp = list(dict.fromkeys(re.findall(r'[\u3040-\u30ff]{2,}', translated_text)))
    if leftover_jp:
        warnings.append(f"Sót tiếng Nhật: {', '.join(leftover_jp[:5])}")

    o_br, c_br = translated_text.count("『"), translated_text.count("』")
    if o_br != c_br:
        warnings.append(f"Lệch ngoặc 『』 ({o_br}/{c_br})")

    o_q, c_q = translated_text.count("“"), translated_text.count("”")
    if o_q != c_q:
        warnings.append(f"Lệch ngoặc “” ({o_q}/{c_q})")

    forbidden_hits = []
    for fname in ("characters.md", "factions_orgs.md", "terms.md"):
        fpath = novel.glossary_dir / fname
        if not fpath.exists():
            continue
        txt = fpath.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r'-\s*\*\*tránh_dịch_thành:\*\*\s*(.+)', txt):
            for bad in re.split(r'[,/|;]', m.group(1)):
                b = bad.strip().strip('『』*')
                if len(b) >= 2 and re.search(rf'(?<!\w){re.escape(b)}(?!\w)', translated_text):
                    forbidden_hits.append(b)
    if "[CHAPTER_SUMMARY]" in translated_text or "[/CHAPTER_SUMMARY]" in translated_text:
        warnings.append("Sót thẻ [CHAPTER_SUMMARY] chưa tách")
    if "[PRONOUN_UPDATES]" in translated_text or "[/PRONOUN_UPDATES]" in translated_text:
        warnings.append("Sót thẻ [PRONOUN_UPDATES] chưa tách")

    if forbidden_hits:
        uniq = list(dict.fromkeys(forbidden_hits))
        warnings.append(f"Dính từ cấm: {', '.join(uniq[:5])}")

    return {
        "ok": len(warnings) == 0,
        "warnings": warnings,
        "leftover_jp": leftover_jp,
        "forbidden_hits": forbidden_hits,
    }


def strip_leaked_meta_preface(text: str) -> str:
    """Loại bỏ lời dẫn/suy nghĩ của AI bị rò ở đầu bản dịch (kể cả khi dính liền trước tiêu đề #)."""
    if not text:
        return ""
    cleaned = text.strip()
    head = cleaned[:700]
    m = re.search(r'(?:^|\n|(?<=[.!?。…]))\s*(#\s+[^\n]+)', head)
    if m and m.start(1) > 0:
        prefix = cleaned[:m.start(1)].strip().lower()
        meta_markers = (
            "mình sẽ", "tôi sẽ", "dưới đây là", "đây là bản", "bản dịch",
            "glossary", "chuyển ngữ", "tóm tắt", "raw", "ghi chú",
        )
        if any(mk in prefix for mk in meta_markers):
            cleaned = cleaned[m.start(1):].strip()
    cleaned = re.sub(r'^(?:dưới đây là|đây là bản|bản dịch)[^\n]*\n+', '', cleaned, flags=re.IGNORECASE).strip()
    return cleaned


def _prune_novel_log_history(history_dir: Path, keep_max: int = 30) -> None:
    """Chỉ giữ tối đa keep_max file tap_*.json gần nhất trong logs/history/."""
    files = []
    for p in history_dir.glob("tap_*.json"):
        m = re.match(r'^tap_(\d+)\.json$', p.name)
        if m:
            files.append((int(m.group(1)), p))
    if len(files) <= keep_max:
        return
    files.sort(key=lambda x: x[0])
    for _, old_p in files[:-keep_max]:
        try:
            old_p.unlink()
        except Exception:
            pass


def write_novel_prompt_log(novel: NovelContext, ep: int, payload: Dict[str, Any]) -> None:
    """Ghi thụ động log prompt/canon/response riêng của từng bộ truyện (an toàn đa luồng, không ảnh hưởng dịch)."""
    try:
        logs_dir = getattr(novel, "logs_dir", None) or (novel.folder / "logs")
        history_dir = logs_dir / "history"
        history_dir.mkdir(parents=True, exist_ok=True)

        ep_file = history_dir / f"tap_{ep}.json"
        json_text = json.dumps(payload, ensure_ascii=False, indent=2)
        atomic_write_text(ep_file, json_text)

        canon_raw = (payload.get("parts") or {}).get("canon_database", "")
        with _glossary_write_lock:
            latest_file = logs_dir / "latest.json"
            should_update_latest = True
            if latest_file.exists():
                try:
                    prev_ep = int(json.loads(latest_file.read_text(encoding="utf-8")).get("ep", 0))
                    if prev_ep > ep:
                        should_update_latest = False
                except Exception:
                    pass
            if should_update_latest or ep == 0:
                atomic_write_text(latest_file, json_text)
                if canon_raw:
                    atomic_write_text(logs_dir / "canon_database_latest.txt", canon_raw)
            _prune_novel_log_history(history_dir, keep_max=30)
    except Exception:
        pass


def extract_and_strip_pronoun_updates(text: str) -> Tuple[str, str]:
    """Bóc và gỡ sạch mọi khối [PRONOUN_UPDATES] (có/không thẻ đóng, trong/ngoài summary, bọc fence ```json)."""
    if not text:
        return "", ""
    blobs: List[str] = []
    cleaned = text

    closed_pat = re.compile(
        r'(?:^|\n)\s*(?:---?\s*)?\[PRONOUN_UPDATES\](.*?)\[/PRONOUN_UPDATES\]',
        re.DOTALL | re.IGNORECASE,
    )
    for m in closed_pat.finditer(cleaned):
        if m.group(1).strip():
            blobs.append(m.group(1).strip())
    cleaned = closed_pat.sub("", cleaned)

    inline_closed_pat = re.compile(
        r'\[PRONOUN_UPDATES\](.*?)\[/PRONOUN_UPDATES\]',
        re.DOTALL | re.IGNORECASE,
    )
    for m in inline_closed_pat.finditer(cleaned):
        if m.group(1).strip():
            blobs.append(m.group(1).strip())
    cleaned = inline_closed_pat.sub("", cleaned)

    unclosed_pat = re.compile(
        r'(?:^|\n)\s*(?:---?\s*)?\[PRONOUN_UPDATES\](.*)$',
        re.DOTALL | re.IGNORECASE,
    )
    m_un = unclosed_pat.search(cleaned)
    if m_un:
        if m_un.group(1).strip():
            blobs.append(m_un.group(1).strip())
        cleaned = unclosed_pat.sub("", cleaned)
    elif "[PRONOUN_UPDATES]" in cleaned.upper():
        idx = cleaned.upper().find("[PRONOUN_UPDATES]")
        tail = cleaned[idx + len("[PRONOUN_UPDATES]"):].strip()
        if tail:
            blobs.append(tail)
        cleaned = cleaned[:idx]

    return cleaned.strip(), "\n".join(blobs).strip()


def build_translation_prompt_parts(novel: NovelContext, raw_text: str, glossary_mode: str = "full_cache", chapter_num: int = 0) -> Dict[str, str]:
    """Tách và dựng đầy đủ từng thành phần của System Prompt dịch thuật."""
    master_rules = MASTER_STYLE_GUIDE_FILE.read_text(encoding="utf-8") if MASTER_STYLE_GUIDE_FILE.exists() else (
        "QUY TẮC DỊCH THUẬT BẮT BUỘC: Dịch tự nhiên sang tiếng Việt, bảo toàn 100% tình tiết, tuân thủ Glossary."
    )
    style_ctx = novel.get_style_guide_text(include_master=False)

    if glossary_mode == "full_cache":
        canon_text = novel.get_full_canon_text()
    else:
        canon_text = build_smart_canon_context(novel, raw_text, chapter_num=chapter_num)

    from tools.src.services.pronoun_memory import format_pronoun_context
    pronoun_ctx = format_pronoun_context(novel, raw_text, chapter_num=chapter_num)

    if TRANSLATOR_PROMPT_FILE.exists():
        template = TRANSLATOR_PROMPT_FILE.read_text(encoding="utf-8")
        full_prompt = template.replace("{{MASTER_RULES}}", master_rules)
        full_prompt = full_prompt.replace("{{STYLE_GUIDE}}", style_ctx)
        if "{{CANON_DATABASE}}" in full_prompt:
            full_prompt = full_prompt.replace("{{CANON_DATABASE}}", "")
    else:
        full_prompt = (
            "Bạn là Chuyên gia Dịch thuật Cao cấp chuyên chuyển ngữ Light Novel tiếng Nhật sang tiếng Việt.\n\n"
            f"{master_rules}\n\n"
            f"--- ĐỊNH HƯỚNG PHONG CÁCH RIÊNG CỦA BỘ TRUYỆN ---\n{style_ctx}\n"
        )

    ep_label = f" (Tập {chapter_num})" if chapter_num else ""
    canon_block = canon_text.strip() or "(Chưa có dữ liệu Canon)"
    if pronoun_ctx:
        canon_block = f"{canon_block}\n\n{pronoun_ctx}"
    user_prompt = (
        f"## CANON DATABASE & NGỮ CẢNH LIỀN KỀ\n{canon_block}\n\n"
        f"---\n\n"
        f"## NGUYÊN TÁC TIẾNG NHẬT CẦN DỊCH{ep_label}\n{raw_text}"
    )

    return {
        "full_system_prompt": full_prompt,
        "user_prompt": user_prompt,
        "master_rules": master_rules,
        "canon_database": canon_text,
        "pronoun_context": pronoun_ctx,
        "style_guide": style_ctx,
    }


def build_translation_system_prompt(novel: NovelContext, raw_text: str, glossary_mode: str = "full_cache", chapter_num: int = 0) -> str:
    """Xây dựng System Prompt dịch thuật chuẩn chỉ nạp Canon Database."""
    return build_translation_prompt_parts(novel, raw_text, glossary_mode=glossary_mode, chapter_num=chapter_num)["full_system_prompt"]

def make_translated_filename(chapter_num: int, raw_path: Path, translated_text: str) -> str:
    """Tạo tên file markdown dịch chuẩn theo số chương và tiêu đề tiếng Việt."""
    first_line = ""
    for line in translated_text.splitlines():
        line = line.strip()
        if line:
            first_line = line
            break

    title = ""
    if first_line.startswith("#"):
        title = first_line.lstrip("#").strip()

    def slugify(s: str) -> str:
        s = s.lower().strip()
        s = re.sub(r'[àáạảãâầấậẩẫăằắặẳẵ]', 'a', s)
        s = re.sub(r'[èéẹẻẽêềếệểễ]', 'e', s)
        s = re.sub(r'[ìíịỉĩ]', 'i', s)
        s = re.sub(r'[òóọỏõôồốộổỗơờớợởỡ]', 'o', s)
        s = re.sub(r'[ùúụủũưừứựửữ]', 'u', s)
        s = re.sub(r'[ỳýỵỷỹ]', 'y', s)
        s = re.sub(r'[đ]', 'd', s)
        s = re.sub(r'[^a-z0-9\s_-]', '', s)
        s = re.sub(r'[\s-]+', '_', s).strip('_')
        return s

    slug = slugify(title) if title else ""
    if slug:
        slug = re.sub(r'^(?:tap|chuong|hoi)_\d+_?', '', slug).strip('_')
    if not slug:
        raw_clean = re.sub(r'^chuong_\d+_?', '', raw_path.stem, flags=re.IGNORECASE)
        raw_clean = re.sub(r'_raw$', '', raw_clean, flags=re.IGNORECASE)
        slug = slugify(raw_clean)

    return f"chuong_{chapter_num}_{slug}.md" if slug else f"chuong_{chapter_num}.md"

async def translate_chapter(
    raw_path: Path,
    novel: NovelContext,
    ai: AIClient,
    chapter_num: int,
    sem: asyncio.Semaphore,
    sandbox_retranslate: bool = False,
    sandbox_if_exists: bool = True
) -> Tuple[bool, int, Path, str]:
    """Dịch 1 chương raw sang tiếng Việt. Nếu chương đã có và bật sandbox_if_exists, lưu vào retranslated/ không tác động Glossary/Web."""
    async with sem:
        log_payload = None
        t_start = time.perf_counter()
        try:
            raw_text = raw_path.read_text(encoding="utf-8").strip()
            if not raw_text:
                return (False, chapter_num, raw_path, "File raw rỗng")

            already_exists = any(ep == chapter_num for ep, _ in novel.list_translated_chapters())
            is_sandbox = sandbox_retranslate or (sandbox_if_exists and already_exists)

            glossary_mode = ai.config.get("glossary_mode", "full_cache")
            prompt_parts = build_translation_prompt_parts(novel, raw_text, glossary_mode, chapter_num=chapter_num)
            sys_prompt = prompt_parts["full_system_prompt"]
            user_prompt = prompt_parts["user_prompt"]

            # Nhịp 1 (Thụ động): Ghi sẵn phần gửi đi trước khi gọi API
            t_start = time.perf_counter()
            log_payload = {
                "ep": chapter_num,
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "model": f"{getattr(ai, 'provider', '')} / {getattr(ai, 'model', '')}",
                "glossary_mode": glossary_mode,
                "sandbox": bool(is_sandbox),
                "elapsed_s": 0.0,
                "error": "",
                "parts": {
                    **prompt_parts,
                    "user_prompt": user_prompt,
                    "ai_response": "",
                },
            }
            write_novel_prompt_log(novel, chapter_num, log_payload)

            # 1. Thử dịch toàn bộ chương (chuẩn)
            translated = await ai.generate(
                sys_prompt,
                user_prompt,
                temperature=0.3,
                chapter_title=f"Tập {chapter_num}",
                chapter_ep=chapter_num
            )

            # 2. Nếu AI chặn Safety Filter, kích hoạt Smart Chunking (tách đoạn sạch không lặp tiêu đề/summary)
            if not translated or len(translated.strip()) < 100:
                lines = raw_text.splitlines()
                num_lines = len(lines)
                if num_lines >= 20:
                    for num_splits in [2, 3]:
                        chunk_size = (num_lines + num_splits - 1) // num_splits
                        parts = []
                        all_ok = True
                        for i in range(num_splits):
                            chunk_lines = lines[i * chunk_size : (i + 1) * chunk_size]
                            if not chunk_lines:
                                continue
                            chunk_text = "\n".join(chunk_lines)
                            if i == 0:
                                chunk_note = "Đây là phần ĐẦU của chương. Hãy dịch kèm tiêu đề `# ...` nhưng TUYỆT ĐỐI KHÔNG xuất khối [CHAPTER_SUMMARY] hay [PRONOUN_UPDATES]."
                            elif i < num_splits - 1:
                                chunk_note = "Đây là phần GIỮA nối tiếp. CHỈ dịch nội dung tiếp nối, KHÔNG viết lại tiêu đề `# ...` và KHÔNG xuất [CHAPTER_SUMMARY] hay [PRONOUN_UPDATES]."
                            else:
                                chunk_note = "Đây là phần CUỐI của chương. KHÔNG viết lại tiêu đề `# ...`, chỉ dịch phần tiếp nối rồi xuất 1 khối [CHAPTER_SUMMARY]...[/CHAPTER_SUMMARY] và 1 khối [PRONOUN_UPDATES]...[/PRONOUN_UPDATES] ở cuối."
                            part_prompt = f"Dịch trích đoạn {i+1}/{num_splits} của chương {chapter_num} sang tiếng Việt.\n({chunk_note})\n\n{chunk_text}"
                            part_trans = await ai.generate(
                                sys_prompt,
                                part_prompt,
                                temperature=0.3,
                                chapter_title=f"Tập {chapter_num} (P{i+1})",
                                chapter_ep=chapter_num
                            )
                            if not part_trans or len(part_trans.strip()) < 20:
                                all_ok = False
                                break
                            parts.append(part_trans.strip())

                        if all_ok and parts:
                            translated = "\n\n".join(parts)
                            break

            if not translated or len(translated.strip()) < 50:
                log_payload["elapsed_s"] = round(time.perf_counter() - t_start, 2)
                log_payload["error"] = "Không nhận được bản dịch hợp lệ từ AI (Bị chặn bộ lọc an toàn)"
                log_payload["parts"]["ai_response"] = translated or ""
                write_novel_prompt_log(novel, chapter_num, log_payload)
                return (False, chapter_num, raw_path, "Không nhận được bản dịch hợp lệ từ AI (Bị chặn bộ lọc an toàn)")

            # Nhịp 2 (Thụ động): Ghi nguyên văn AI trả về thô (bao gồm [CHAPTER_SUMMARY] & [NEW_ENTITIES]) trước khi cắt
            log_payload["elapsed_s"] = round(time.perf_counter() - t_start, 2)
            log_payload["parts"]["ai_response"] = translated
            write_novel_prompt_log(novel, chapter_num, log_payload)

            translated = strip_leaked_meta_preface(translated)

            # Bóc tách toàn bộ khối [CHAPTER_SUMMARY] & [PRONOUN_UPDATES]
            summary_matches = re.findall(r'\[CHAPTER_SUMMARY\](.*?)\[/CHAPTER_SUMMARY\]', translated, re.DOTALL)
            summary_text = "\n".join(s.strip() for s in summary_matches if s.strip()).strip()
            if summary_matches:
                translated = re.sub(r'---?\s*\[CHAPTER_SUMMARY\].*?\[/CHAPTER_SUMMARY\]', '', translated, flags=re.DOTALL).strip()
                translated = re.sub(r'\[CHAPTER_SUMMARY\].*?\[/CHAPTER_SUMMARY\]', '', translated, flags=re.DOTALL).strip()

            translated, pronoun_blob_outer = extract_and_strip_pronoun_updates(translated)
            summary_text, pronoun_blob_inner = extract_and_strip_pronoun_updates(summary_text)
            pronoun_blob = pronoun_blob_outer or pronoun_blob_inner

            # Hậu kiểm 2 chiều Raw ↔ Bản dịch & Auto-Fix các lỗi tránh_dịch_thành trước khi lưu
            translated, autofixed_glossary, lint_warnings = lint_and_autofix_translation(
                novel, raw_text, translated, apply_autofix=True
            )
            lint_notes = []
            if autofixed_glossary:
                lint_notes.append(f"🔧 Auto-Fix Glossary: {', '.join(autofixed_glossary[:3])}")
            if lint_warnings:
                lint_notes.append(f"⚠️ Lint: {'; '.join(lint_warnings[:2])}")
            lint_suffix = (" | " + " | ".join(lint_notes)) if lint_notes else ""

            out_name = make_translated_filename(chapter_num, raw_path, translated)

            # Chế độ Dịch Lại An Toàn (Sandbox): xuất ra thư mục retranslated/, tuyệt đối không chạm Glossary/events/translated
            if is_sandbox:
                retrans_dir = novel.folder / "retranslated"
                retrans_dir.mkdir(parents=True, exist_ok=True)
                out_path = retrans_dir / out_name
                if out_path.exists():
                    ts = datetime.now().strftime("%H%M%S")
                    out_path = retrans_dir / f"{out_path.stem}_{ts}.md"
                atomic_write_text(out_path, translated, encoding="utf-8")
                return (True, chapter_num, out_path, f"🧪 Dịch lại an toàn -> retranslated/{out_path.name} ({len(translated)} ký tự, không đụng Glossary{lint_suffix})")

            # Tự động lưu tên gốc Nhật (Kanji/Katakana) từ [NEW_ENTITIES], cập nhật thẻ in-place từ [ENTITY_UPDATE] & trạng thái
            try:
                from tools.src.services.snapshot_history import SnapshotHistory
                g_files = {
                    name: novel.glossary_dir / name
                    for name in ("terms.md", "characters.md", "factions_orgs.md", "events.md", "ENTITY_INDEX.md", "pronouns.md")
                }
                g_hist = SnapshotHistory(novel.glossary_dir / ".history")
                g_snap = g_hist.capture(f"Dịch Tập {chapter_num}", g_files)
                clean_summary = _strip_entity_blocks_from_summary(summary_text)
                if clean_summary:
                    events_file = novel.glossary_dir / "events.md"
                    entry = f"\n\n### Tập {chapter_num}:\n{clean_summary}\n"
                    try:
                        with _glossary_write_lock:
                            existing_ev = events_file.read_text(encoding="utf-8") if events_file.exists() else ""
                            atomic_write_text(events_file, existing_ev + entry, encoding="utf-8")
                    except Exception:
                        pass
                register_new_entities_from_summary(novel, summary_text, source_label=f"Tập {chapter_num}")
                apply_entity_updates_from_summary(novel, summary_text, source_label=f"Tập {chapter_num}")
                auto_update_character_status(novel, chapter_num, summary_text or translated)
                if pronoun_blob:
                    parsed_pronouns = parse_complete_json_object(pronoun_blob, required_keys=("character_pairs",))
                    if parsed_pronouns is not None:
                        from tools.src.services.pronoun_memory import update_pronouns_from_chapter
                        p_res = update_pronouns_from_chapter(novel, chapter_num, parsed_pronouns)
                        log_payload["pronoun_audit"] = {
                            "updated": p_res.get("updated", 0),
                            "lock_violations": p_res.get("lock_violations", []),
                            "sudden_changes": p_res.get("sudden_changes", []),
                        }
                        write_novel_prompt_log(novel, chapter_num, log_payload)
                        if p_res.get("lock_violations") or p_res.get("sudden_changes"):
                            p_warns = p_res.get("lock_violations", []) + p_res.get("sudden_changes", [])
                            lint_suffix += " | " + "; ".join(p_warns[:2])
                g_hist.discard_if_unchanged(g_snap, g_files)
            except Exception as g_err:
                print(f"⚠️ Lỗi cập nhật Glossary sau dịch Tập {chapter_num}: {g_err}")

            # Lưu file dịch chuẩn markdown với slug tiếng Việt
            out_path = novel.translated_dir / out_name
            atomic_write_text(out_path, translated, encoding="utf-8")

            # Dọn dẹp file .txt cũ nếu có
            old_raw_txt = novel.translated_dir / f"chuong_{chapter_num}_raw.txt"
            if old_raw_txt.exists():
                try: old_raw_txt.unlink()
                except Exception: pass

            audit = audit_translated_chapter(novel, translated)
            audit_note = " | ✅ Hậu kiểm sạch" if audit["ok"] else " | ⚠️ Hậu kiểm: " + "; ".join(audit["warnings"])
            return (True, chapter_num, out_path, f"Dịch thành công ({len(translated)} ký tự{audit_note}{lint_suffix})")
        except Exception as e:
            err_msg = str(e).strip() or f"{type(e).__name__}"
            if log_payload is not None:
                log_payload["elapsed_s"] = round(time.perf_counter() - t_start, 2)
                log_payload["error"] = err_msg
                write_novel_prompt_log(novel, chapter_num, log_payload)
            return (False, chapter_num, raw_path, err_msg)
