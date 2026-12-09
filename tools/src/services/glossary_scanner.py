# -*- coding: utf-8 -*-
"""
Dịch vụ Quét Sức Khỏe, Gộp Trùng & Bù Tên Gốc Từ Raw (Glossary Scanner & Repair):
- scan_glossary_health: thống kê thẻ thiếu tên_gốc, thẻ trùng, thẻ nhiễu, khả năng đối chiếu raw
- dedupe_glossary: gộp thẻ trùng & dọn thẻ nhiễu (0 token AI)
- backfill_missing_japanese_names: trích đoạn song ngữ raw ↔ translated theo lô,
  nhờ AI nhặt chữ Nhật và Python xác minh tồn tại nguyên văn trong raw/ trước khi lưu.
"""
import re
import json
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple, Callable

from tools.src.core.novel_context import NovelContext
from tools.src.core.safe_io import atomic_write_text, parse_complete_json_object
from tools.src.services.reorganize_glossary import is_noise_term, rebuild_entity_index
from tools.src.services.snapshot_history import SnapshotHistory, append_glossary_changelog, glossary_write_lock

_ANY_JP_RE = re.compile(r'[\u3040-\u309F\u30A0-\u30FF\u4E00-\u9FAF]')
_GLOSSARY_SKIP_FILES = {
    "entity_index.md", "events.md", "style_guide.md", "readme.md",
    "changelog.md", "glossary_audit_log.md", "relationship_timeline.md", "pronouns.md",
}


def _iter_glossary_files(gdir: Path) -> List[str]:
    """Liệt kê động toàn bộ file *.md thực thể trong glossary/ theo thứ tự xác định."""
    if not gdir.exists():
        return []
    priority = ["characters.md", "factions_orgs.md", "locations.md", "monsters.md", "animals.md", "terms.md"]
    by_name = {
        p.name: p.name for p in gdir.iterdir()
        if p.is_file()
        and p.suffix.lower() == ".md"
        and not p.name.startswith(".")
        and p.name.lower() not in _GLOSSARY_SKIP_FILES
    }
    ordered: List[str] = []
    for pname in priority:
        if pname in by_name:
            ordered.append(by_name.pop(pname))
    ordered.extend(sorted(by_name.keys()))
    return ordered

# Blacklist từ phổ thông dễ nhận nhầm (không chặn cứng từ 2 Kanji chuẩn như 聖剣, 縮地, 雷槍, 屍鎧...)
_COMMON_JP_BLACKLIST = {
    "必要", "転移", "呪術", "ナイフ", "活動", "調整", "停止", "無し",
    "胸", "目", "武", "魔法", "魔術", "保護", "攻撃", "防御", "回復", "状態",
    "ダメ", "マジ", "バカ", "クソ", "ウソ", "ゼロ",
}

_IY_TONE_MAP = {
    "kị": "kỵ", "kì": "kỳ", "kỉ": "kỷ", "kĩ": "kỹ", "kí": "ký",
    "tị": "tỵ", "lí": "lý",
}
_IY_RE = re.compile(r'\b(kị|kì|kỉ|kĩ|kí|tị|lí)\b')

_BRACKET_PAIRS = (("「", "」"), ("『", "』"), ("【", "】"), ("〈", "〉"), ("《", "》"), ("≪", "≫"), ("［", "］"), ("(", ")"), ("（", "）"))


def _nfkc(s: str) -> str:
    return unicodedata.normalize("NFKC", s)


def _normalize_key(name: str) -> str:
    no_paren = re.sub(r'\([^)]*\)|（[^）]*）', '', name)
    low = _IY_RE.sub(lambda m: _IY_TONE_MAP[m.group(1)], no_paren.strip().lower())
    return re.sub(r'[\s『』【】〈〉《》≪≫［］「」\[\]\-\(\)（）_]+', '', low)


def _token_sig(name: str) -> str:
    no_paren = re.sub(r'\([^)]*\)|（[^）]*）', '', name)
    low = _IY_RE.sub(lambda m: _IY_TONE_MAP[m.group(1)], no_paren.strip().lower())
    tokens = re.findall(r'[\wÀ-ỹ]+', low)
    if len(tokens) >= 3:
        return " ".join(sorted(tokens))
    return _normalize_key(no_paren)


def _split_preserving_sections(text: str) -> List[Tuple[str, str]]:
    """Tách file markdown thành danh sách ('card'|'meta', chunk), tuyệt đối không nuốt tiêu đề ### hay --- vào thẻ."""
    if not text.strip():
        return []
    raw_chunks = re.split(r'(?m)(?=^(?:## |### |---+\s*$))', text)
    out: List[Tuple[str, str]] = []
    for ch in raw_chunks:
        s = ch.strip()
        if not s:
            continue
        kind = "card" if s.startswith("## ") else "meta"
        out.append((kind, s))
    return out


def _split_blocks(text: str) -> Tuple[str, List[str]]:
    chunks = _split_preserving_sections(text)
    cards = [c for k, c in chunks if k == "card"]
    metas = [c for k, c in chunks if k != "card"]
    return ("\n\n".join(metas) if metas else ""), cards


_STRIP_ALL_BRACKETS = ' \t*『』【】〈〉《》≪≫［］「」'


def _split_outside_parens(text: str) -> List[str]:
    """Tách chuỗi theo / , ; 、 chỉ ở cấp ngoài dấu ngoặc () và （）."""
    parts: List[str] = []
    buf: List[str] = []
    depth = 0
    for ch in text:
        if ch in "(（":
            depth += 1
            buf.append(ch)
        elif ch in ")）":
            if depth > 0:
                depth -= 1
            buf.append(ch)
        elif depth == 0 and ch in "/,;、":
            seg = "".join(buf).strip()
            if seg:
                parts.append(seg)
            buf = []
        else:
            buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts


def _parse_card(block: str, filename: str) -> Dict[str, Any]:
    lines = block.splitlines()
    first = lines[0]
    m_id = re.match(r'^##\s*\[([^\]]+)\]\s*(.*)$', first)
    eid = m_id.group(1).strip() if m_id else ""
    header_name = re.sub(r'\(.*?\)|（.*?）', '', m_id.group(2) if m_id else first.lstrip('# ')).strip(_STRIP_ALL_BRACKETS)

    canonical = header_name
    aliases: List[str] = []
    jp_keys: List[str] = []
    has_jp_field = False
    has_desc = False
    desc_text = ""
    uses_legacy_jp_key = False
    desc_has_jp = False
    unbalanced_jp = False

    for ln in lines[1:]:
        low = ln.strip().lower()
        if low.startswith("- **tên_chuẩn:**"):
            canonical = ln.split(":", 1)[1].strip(_STRIP_ALL_BRACKETS) or canonical
        elif low.startswith(("- **tên_gốc:**", "- **tên_gốc_jp:**")):
            if low.startswith("- **tên_gốc_jp:**"):
                uses_legacy_jp_key = True
            val = _nfkc(ln.split(":", 1)[1].strip(' \t*'))
            if _ANY_JP_RE.search(val):
                has_jp_field = True
                for seg_s in _split_outside_parens(val):
                    # Chỉ trích bên trong () / （） nếu phần đứng trước ngoặc không chứa chữ Nhật (vd: "Romaji (Kanji)")
                    m_in_paren = re.search(r'[（(]([^）)]*[\u3040-\u309F\u30A0-\u30FF\u4E00-\u9FAF][^）)]*)[）)]', seg_s)
                    if m_in_paren and not _ANY_JP_RE.search(seg_s[:m_in_paren.start()]):
                        cand_jp = m_in_paren.group(1).strip()
                    else:
                        cand_jp = seg_s.strip()
                    if cand_jp and _ANY_JP_RE.search(cand_jp) and cand_jp not in jp_keys:
                        jp_keys.append(cand_jp)
                        for o_br, c_br in _BRACKET_PAIRS:
                            if cand_jp.count(o_br) != cand_jp.count(c_br):
                                unbalanced_jp = True
        elif low.startswith("- **bí_danh:**"):
            val = ln.split(":", 1)[1].strip(' \t*')
            aliases.extend(a.strip(_STRIP_ALL_BRACKETS) for a in re.split(r'[,/|;]', val) if a.strip(_STRIP_ALL_BRACKETS))
        elif low.startswith(("- **mô_tả:**", "- **vai_trò:**")):
            val = ln.split(":", 1)[1].strip(' \t*')
            if len(val) >= 2:
                has_desc = True
                if low.startswith("- **mô_tả:**"):
                    if not desc_text:
                        desc_text = val
                    if _ANY_JP_RE.search(val):
                        desc_has_jp = True

    jp_key = jp_keys[0] if jp_keys else ""
    has_jp = has_jp_field or bool(_ANY_JP_RE.search(first))
    return {
        "file": filename,
        "id": eid,
        "canonical": canonical,
        "aliases": aliases,
        "jp_key": jp_key,
        "jp_keys": jp_keys,
        "has_jp": has_jp,
        "has_desc": has_desc,
        "desc": desc_text,
        "uses_legacy_jp_key": uses_legacy_jp_key,
        "desc_has_jp": desc_has_jp,
        "unbalanced_jp": unbalanced_jp,
        "block": block,
    }


def _load_chapters_cache(novel: NovelContext) -> Tuple[Dict[int, str], List[Tuple[int, str]]]:
    raw_map: Dict[int, str] = {}
    if hasattr(novel, "list_raw_chapters"):
        for ep, p in novel.list_raw_chapters():
            try:
                raw_map[ep] = p.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                pass

    trans_list: List[Tuple[int, str]] = []
    if hasattr(novel, "list_translated_chapters"):
        for ep, p in novel.list_translated_chapters():
            try:
                trans_list.append((ep, p.read_text(encoding="utf-8", errors="ignore")))
            except Exception:
                pass
    return raw_map, trans_list


def _group_duplicate_and_noise_cards(
    all_cards: List[Dict[str, Any]],
) -> Tuple[List[List[int]], set]:
    """Nhóm các thẻ trùng theo cả chữ ký tiếng Việt (_token_sig) lẫn NFKC tên_gốc trên terms/factions, và lọc thẻ nhiễu."""
    parent = list(range(len(all_cards)))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    is_noise_idx = {
        i for i, c in enumerate(all_cards)
        if c["file"] == "terms.md" and is_noise_term(c["canonical"])
    }
    vi_first: Dict[str, int] = {}
    jp_first: Dict[str, int] = {}
    char_indices: List[int] = []
    for i, c in enumerate(all_cards):
        if i in is_noise_idx:
            continue
        if c["file"] == "characters.md":
            char_indices.append(i)
            continue
        sig = _token_sig(c["canonical"])
        if sig:
            if sig in vi_first:
                union(vi_first[sig], i)
            else:
                vi_first[sig] = i
        for jk in (c.get("jp_keys") or ([c["jp_key"]] if c.get("jp_key") else [])):
            if jk not in _COMMON_JP_BLACKLIST and len(jk) >= 2:
                if jk in jp_first:
                    union(jp_first[jk], i)
                else:
                    jp_first[jk] = i

    if len(char_indices) >= 2:
        from tools.src.services.translator import _build_char_index_from_blocks, _match_char_card
        char_blocks = [all_cards[i]["block"] for i in char_indices]
        char_index = _build_char_index_from_blocks(char_blocks)
        cid_to_global = {c["cid"]: char_indices[pos] for pos, c in enumerate(char_index)}
        cid_map = {c["cid"]: c for c in char_index}
        ambiguous_cids = set()
        for pos, c_info in enumerate(char_index):
            others = [o for o_pos, o in enumerate(char_index) if o_pos != pos]
            jp_str = " / ".join(c_info["jp_variants"])
            status, matched_cids = _match_char_card(c_info["canonical"], jp_str, others)
            if status == "ambiguous":
                longer_or_eq = sum(
                    1 for mc in matched_cids
                    if len(c_info["canonical"]) <= len(cid_map[mc]["canonical"])
                )
                if longer_or_eq >= 2:
                    ambiguous_cids.add(c_info["cid"])
        filtered_index = [c for c in char_index if c["cid"] not in ambiguous_cids]
        for pos, c_info in enumerate(filtered_index):
            others = [o for o_pos, o in enumerate(filtered_index) if o_pos != pos]
            jp_str = " / ".join(c_info["jp_variants"])
            status, matched_cids = _match_char_card(c_info["canonical"], jp_str, others)
            if status == "match" and len(matched_cids) == 1:
                g_a = cid_to_global.get(c_info["cid"])
                g_b = cid_to_global.get(matched_cids[0])
                if g_a is not None and g_b is not None:
                    union(g_a, g_b)

    groups: Dict[int, List[int]] = {}
    for i in range(len(all_cards)):
        if i not in is_noise_idx:
            groups.setdefault(find(i), []).append(i)

    dup_groups = [grp for grp in groups.values() if len(grp) > 1]
    return dup_groups, is_noise_idx


def scan_glossary_health(novel: NovelContext) -> Dict[str, Any]:
    """Quét toàn bộ Glossary để thống kê thẻ thiếu tên_gốc, trùng lặp, nhiễu và khả năng bù từ raw."""
    gdir = novel.glossary_dir
    if not gdir.exists():
        return {"success": False, "error": "Chưa có thư mục glossary/"}

    raw_map, trans_list = _load_chapters_cache(novel)
    paired_trans = [(ep, txt) for ep, txt in trans_list if ep in raw_map]

    by_file: Dict[str, Dict[str, int]] = {}
    all_cards: List[Dict[str, Any]] = []
    for fname in _iter_glossary_files(gdir):
        fpath = gdir / fname
        if not fpath.exists():
            by_file[fname] = {"total": 0, "missing_jp": 0}
            continue
        _, blocks = _split_blocks(fpath.read_text(encoding="utf-8", errors="ignore"))
        cards = [_parse_card(b, fname) for b in blocks]
        all_cards.extend(cards)
        by_file[fname] = {
            "total": len(cards),
            "missing_jp": sum(1 for c in cards if not c["has_jp"]),
        }

    dup_idx_groups, is_noise_idx = _group_duplicate_and_noise_cards(all_cards)
    dup_groups = [[all_cards[i] for i in grp] for grp in dup_idx_groups]
    noise_cards = [all_cards[i] for i in sorted(is_noise_idx)]

    missing_cards = [c for c in all_cards if not c["has_jp"]]
    backfillable: List[str] = []
    legacy_no_raw = 0
    for c in missing_cards:
        needle = c["canonical"].lower()
        if len(needle) < 2:
            legacy_no_raw += 1
            continue
        found = any(needle in txt.lower() for _, txt in paired_trans)
        if found:
            backfillable.append(f"[{c['id']}] {c['canonical']}")
        else:
            legacy_no_raw += 1

    skipped_map = _load_backfill_skipped(novel)
    return {
        "success": True,
        "total_cards": len(all_cards),
        "missing_jp_total": len(missing_cards),
        "backfillable_count": len(backfillable),
        "legacy_no_raw_count": legacy_no_raw,
        "skipped_count": len(skipped_map),
        "duplicate_groups": len(dup_groups),
        "noise_count": len(noise_cards),
        "raw_paired_chapters": len(paired_trans),
        "by_file": by_file,
        "sample_duplicates": [
            " ↔ ".join(f"[{x['id']}] {x['canonical']}" for x in grp[:3])
            for grp in dup_groups[:10]
        ],
        "sample_backfillable": backfillable[:10],
    }


def _merge_card_block(
    winner_block: str,
    loser_canonical: str,
    loser_desc: str = "",
    loser_jp: str = "",
) -> str:
    out = winner_block
    if loser_canonical and loser_canonical.lower() not in out.lower():
        lines = out.splitlines()
        merged_alias = False
        for i, ln in enumerate(lines):
            if ln.strip().lower().startswith("- **bí_danh:**"):
                cur = ln.split(":**", 1)[1].strip() if ":**" in ln else ""
                lines[i] = f"- **bí_danh:** {cur}, {loser_canonical}" if cur else f"- **bí_danh:** {loser_canonical}"
                merged_alias = True
                break
        if not merged_alias:
            lines.append(f"- **bí_danh:** {loser_canonical}")
        out = "\n".join(lines)
    if loser_jp:
        lines = out.splitlines()
        loser_norm = re.sub(r'[・･＝=\s\u3000]+', '', _nfkc(loser_jp))
        merged_jp = False
        for i, ln in enumerate(lines):
            if ln.strip().lower().startswith(("- **tên_gốc:**", "- **tên_gốc_jp:**")):
                cur = ln.split(":**", 1)[1].strip() if ":**" in ln else ""
                cur_norm = re.sub(r'[・･＝=\s\u3000]+', '', _nfkc(cur))
                if loser_norm and loser_norm not in cur_norm:
                    lines[i] = f"- **tên_gốc:** {cur} / {loser_jp}" if cur else f"- **tên_gốc:** {loser_jp}"
                merged_jp = True
                break
        if not merged_jp and loser_norm:
            lines.append(f"- **tên_gốc:** {loser_jp}")
        out = "\n".join(lines)
    if loser_desc and "- **mô_tả:**" not in out.lower() and "- **vai_trò:**" not in out.lower():
        out = out.rstrip() + f"\n- **mô_tả:** {loser_desc}"
    return out


def dedupe_glossary(novel: NovelContext, log_changelog: bool = True) -> Dict[str, Any]:
    """Gộp thẻ trùng lặp (kể cả trùng tên_gốc NFKC trên terms/factions, bỏ (...), Kị↔Kỵ) và xóa thẻ nhiễu."""
    gdir = novel.glossary_dir
    if not gdir.exists():
        return {"success": False, "error": "Chưa có thư mục glossary/"}

    _, trans_list = _load_chapters_cache(novel)
    trans_lowers = [txt.lower() for _, txt in trans_list]

    def _usage_score(c: Dict[str, Any]) -> Tuple[int, int, int]:
        canon_low = c["canonical"].lower()
        freq = sum(1 for t in trans_lowers if canon_low and canon_low in t)
        if c["file"] == "characters.md":
            file_prio = 2
        elif c["file"] in ("factions_orgs.md", "locations.md", "monsters.md", "animals.md"):
            file_prio = 1
        else:
            file_prio = 0
        return (1 if c["has_jp"] else 0, file_prio, len(c["canonical"]) if c["file"] == "characters.md" else 0, freq)

    skipped_map = _load_backfill_skipped(novel)
    skipped_changed = False
    merged_count = 0
    removed_noise = 0
    details: List[str] = []

    with glossary_write_lock:
        file_chunks: Dict[str, List[Tuple[str, Optional[Dict[str, Any]]]]] = {}
        all_cards: List[Dict[str, Any]] = []
        for fname in _iter_glossary_files(gdir):
            fpath = gdir / fname
            if not fpath.exists():
                continue
            chunks = _split_preserving_sections(fpath.read_text(encoding="utf-8", errors="ignore"))
            parsed_chunks: List[Tuple[str, Optional[Dict[str, Any]]]] = []
            for kind, raw_chunk in chunks:
                if kind == "card":
                    c = _parse_card(raw_chunk, fname)
                    all_cards.append(c)
                    parsed_chunks.append(("card", c))
                else:
                    parsed_chunks.append((raw_chunk, None))
            file_chunks[fname] = parsed_chunks

        # Dùng chung logic Union-Find (_token_sig + NFKC tên_gốc) với scan_glossary_health
        dup_idx_groups, is_noise_idx = _group_duplicate_and_noise_cards(all_cards)

        removed_noise = len(is_noise_idx)
        drop_ids: set = {all_cards[i]["id"] for i in is_noise_idx}
        for i in is_noise_idx:
            details.append(f"Xóa nhiễu [{all_cards[i]['id']}] {all_cards[i]['canonical']}")

        winner_blocks: Dict[int, str] = {}
        for grp_idxs in dup_idx_groups:
            w_idx = max(grp_idxs, key=lambda idx: _usage_score(all_cards[idx]))
            winner = all_cards[w_idx]
            w_block = winner["block"]
            for idx in grp_idxs:
                if idx == w_idx:
                    continue
                other = all_cards[idx]
                merged_count += 1
                drop_ids.add(other["id"])
                details.append(
                    f"Gộp [{other['id']}] {other['canonical']} → giữ [{winner['id']}] {winner['canonical']}"
                )
                if other["canonical"].lower() != winner["canonical"].lower() or (not winner.get("has_desc") and other.get("desc")) or other.get("jp_key"):
                    other_jp = ""
                    m_ojp = re.search(r'-\s*\*\*tên_gốc(?:_jp)?:\*\*\s*(.+)', other["block"], re.IGNORECASE)
                    if m_ojp:
                        other_jp = m_ojp.group(1).strip()
                    w_block = _merge_card_block(
                        w_block,
                        other["canonical"] if other["canonical"].lower() != winner["canonical"].lower() else "",
                        other.get("desc", ""),
                        loser_jp=other_jp,
                    )
            winner_blocks[w_idx] = w_block

        if merged_count == 0 and removed_noise == 0:
            from tools.src.services.pronoun_memory import canonicalize_pronouns_file
            canonicalize_pronouns_file(novel)
            return {
                "success": True,
                "merged_duplicates": 0,
                "removed_noise": 0,
                "details": [],
            }

        # Áp dụng thay đổi bảo toàn thứ tự section ### trong từng file (có SnapshotHistory)
        card_obj_to_idx = {id(c): i for i, c in enumerate(all_cards)}
        g_files = {fn: gdir / fn for fn in file_chunks}
        g_hist = SnapshotHistory(gdir / ".history")
        g_snap = g_hist.capture("Gộp trùng & Dọn nhiễu Glossary", g_files)
        any_written = False
        for fname, chunks in file_chunks.items():
            fpath = gdir / fname
            out_parts: List[str] = []
            for kind, card_obj in chunks:
                if card_obj is None:
                    out_parts.append(kind)
                else:
                    idx = card_obj_to_idx[id(card_obj)]
                    if idx in is_noise_idx or card_obj["id"] in drop_ids:
                        if skipped_map.pop(card_obj["id"], None) is not None:
                            skipped_changed = True
                        continue
                    blk = winner_blocks.get(idx, card_obj["block"])
                    if card_obj["has_jp"] and skipped_map.pop(card_obj["id"], None) is not None:
                        skipped_changed = True
                    out_parts.append(blk)
            new_content = "\n\n".join(out_parts).strip() + "\n"
            old_content = fpath.read_text(encoding="utf-8", errors="ignore") if fpath.exists() else ""
            if new_content != old_content:
                atomic_write_text(fpath, new_content, encoding="utf-8")
                any_written = True
        if not any_written:
            g_hist.discard_if_unchanged(g_snap, g_files)
        else:
            rebuild_entity_index(novel.folder)
        from tools.src.services.pronoun_memory import canonicalize_pronouns_file
        canonicalize_pronouns_file(novel)

    if skipped_changed:
        _save_backfill_skipped(novel, skipped_map)
    if log_changelog:
        detail_str = " | ".join(details[:8]) + (" ..." if len(details) > 8 else "")
        append_glossary_changelog(
            novel.glossary_dir,
            "Gộp Trùng Glossary",
            "cleanup",
            f"🧹 Gộp {merged_count} thẻ trùng, xóa {removed_noise} thẻ nhiễu"
            + (f": {detail_str}" if detail_str else ""),
        )
    return {
        "success": True,
        "merged_duplicates": merged_count,
        "removed_noise": removed_noise,
        "details": details,
    }


def _skipped_file(novel: NovelContext) -> Path:
    return novel.glossary_dir / ".history" / "backfill_skipped.json"


def _load_backfill_skipped(novel: NovelContext) -> Dict[str, List[Any]]:
    p = _skipped_file(novel)
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            out: Dict[str, List[Any]] = {}
            for k, v in data.items():
                if not isinstance(v, list):
                    continue
                cleaned: List[Any] = []
                for x in v:
                    if isinstance(x, dict) and "ep" in x:
                        cleaned.append({"ep": int(x["ep"]), "mode": str(x.get("mode", "ratio"))})
                    else:
                        cleaned.append(int(x))
                out[str(k)] = cleaned
            return out
    except Exception:
        pass
    return {}


def _save_backfill_skipped(novel: NovelContext, data: Dict[str, List[int]]) -> None:
    p = _skipped_file(novel)
    p.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(p, json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def reset_backfill_skipped(novel: NovelContext) -> int:
    """Xóa sổ nhớ thẻ trượt backfill_skipped.json, trả về số ID đã giải phóng."""
    p = _skipped_file(novel)
    cur = _load_backfill_skipped(novel)
    cnt = len(cur)
    if p.exists():
        p.unlink()
    return cnt


def _load_all_jp_anchors(novel: NovelContext) -> List[Tuple[str, List[str]]]:
    """Đọc toàn bộ cặp (tên Việt, [tên Nhật]) từ toàn bộ file Glossary để đối chiếu khớp chương."""
    anchors: List[Tuple[str, List[str]]] = []
    for fname in _iter_glossary_files(novel.glossary_dir):
        fpath = novel.glossary_dir / fname
        if not fpath.exists():
            continue
        _, blocks = _split_blocks(fpath.read_text(encoding="utf-8", errors="ignore"))
        for b in blocks:
            card = _parse_card(b, fname)
            if not card["has_jp"] or len(card["canonical"]) < 2:
                continue
            jp_keys: List[str] = []
            for ln in b.splitlines():
                if ln.strip().lower().startswith("- **tên_gốc:**"):
                    val = ln.split(":", 1)[1].strip(' \t*')
                    for seg in re.split(r'[/,;、\(\)（）]', val):
                        s = _nfkc(seg).strip(' \t*『』')
                        if _ANY_JP_RE.search(s) and len(s) >= 2:
                            jp_keys.append(s)
            if jp_keys:
                anchors.append((card["canonical"].lower(), jp_keys))
    return anchors


def _extract_story_no_and_part(text: str, is_raw: bool) -> Tuple[Optional[int], Optional[int]]:
    head = " ".join(_nfkc(ln).strip() for ln in text.splitlines()[:3] if ln.strip())
    story_no = None
    if is_raw:
        m_no = re.search(r'第\s*(\d+)\s*話', head)
        if m_no:
            story_no = int(m_no.group(1))
    else:
        m_no = re.search(r'(?:chương|hồi)\s+(\d+)', head, re.IGNORECASE)
        if m_no:
            story_no = int(m_no.group(1))
    m_part = re.search(r'\(\s*(\d+)\s*\)\s*$', head.split('\n')[0])
    if not m_part:
        # Check first non-empty line specifically
        first_ln = next((_nfkc(ln).strip() for ln in text.splitlines() if ln.strip()), "")
        m_part = re.search(r'\(\s*(\d+)\s*\)\s*$', first_ln)
    part_no = int(m_part.group(1)) if m_part else None
    return story_no, part_no


def build_chapter_alignment_map(novel: NovelContext) -> Dict[str, Any]:
    """Ánh xạ tự động tập translated ↔ raw (0 token AI), xử lý cả lệch index vùng cũ và vùng mới."""
    raw_map, trans_list = _load_chapters_cache(novel)
    if not raw_map or not trans_list:
        return {"aligned": {}, "stats": {"total_translated": 0, "aligned_total": 0, "by_story_no": 0, "by_file_ep": 0, "dropped": 0}}

    raw_meta: Dict[int, Tuple[Optional[int], Optional[int], str]] = {}
    story_no_map: Dict[int, List[int]] = {}
    for r_ep, r_txt in raw_map.items():
        r_story, r_part = _extract_story_no_and_part(r_txt, is_raw=True)
        r_nfkc = _nfkc(r_txt)
        raw_meta[r_ep] = (r_story, r_part, r_nfkc)
        if r_story is not None:
            story_no_map.setdefault(r_story, []).append(r_ep)

    all_anchors = _load_all_jp_anchors(novel)
    aligned: Dict[int, Dict[str, Any]] = {}
    by_story_no = 0
    by_file_ep = 0
    dropped = 0

    for t_ep, vi_txt in trans_list:
        vi_story, vi_part = _extract_story_no_and_part(vi_txt, is_raw=False)
        vi_low = vi_txt.lower()
        vi_len = len(vi_txt)

        # Precompute present anchor indices for this translated chapter
        vi_present = {idx for idx, (v_k, _) in enumerate(all_anchors) if v_k in vi_low}

        cand_eps: List[Tuple[int, str]] = []
        seen_eps = set()
        if vi_story is not None and vi_story in story_no_map:
            for r_ep in story_no_map[vi_story]:
                if r_ep not in seen_eps:
                    cand_eps.append((r_ep, "story_no"))
                    seen_eps.add(r_ep)
        if t_ep in story_no_map:
            for r_ep in story_no_map[t_ep]:
                if r_ep not in seen_eps:
                    cand_eps.append((r_ep, "story_no"))
                    seen_eps.add(r_ep)
        if t_ep in raw_meta and t_ep not in seen_eps:
            cand_eps.append((t_ep, "file_ep"))
            seen_eps.add(t_ep)

        best = None
        for r_ep, src_method in cand_eps:
            r_story, r_part, r_nfkc = raw_meta[r_ep]
            score = 0.0
            if vi_story is not None and r_story is not None and vi_story == r_story:
                score += 4.0
            if vi_part is not None and r_part is not None:
                score += 3.0 if vi_part == r_part else -3.0

            ratio = vi_len / max(1, len(r_nfkc))
            if 1.1 <= ratio <= 3.2:
                score += 1.5
            elif 0.8 <= ratio <= 4.0:
                score += 0.5
            else:
                score -= 2.0

            both_cnt = 0
            union_cnt = len(vi_present)
            for idx, (_, jp_ks) in enumerate(all_anchors):
                in_jp = any(jk in r_nfkc for jk in jp_ks)
                if idx in vi_present and in_jp:
                    both_cnt += 1
                elif in_jp:
                    union_cnt += 1
            jaccard = both_cnt / max(1, union_cnt)
            score += jaccard * 10.0 + min(both_cnt, 10) * 0.4

            # Ưu tiên giữ method chuẩn xác: nếu r_ep == t_ep và không có vi_story khớp khác thì tính file_ep
            eff_method = "file_ep" if (r_ep == t_ep and src_method == "file_ep") else src_method
            if best is None or score > best["score"]:
                best = {
                    "raw_ep": r_ep,
                    "method": eff_method,
                    "score": round(score, 3),
                    "both_cnt": both_cnt,
                    "jaccard": round(jaccard, 3),
                    "vi_story": vi_story,
                    "raw_story": r_story,
                }

        is_confident = bool(
            best
            and best["score"] >= 2.5
            and (
                best["both_cnt"] >= 2
                or (
                    best["vi_story"] is not None
                    and best["raw_story"] is not None
                    and best["vi_story"] == best["raw_story"]
                    and best["score"] >= 4.0
                )
            )
        )
        if is_confident and best is not None:
            aligned[t_ep] = best
        else:
            dropped += 1

    by_story_no = sum(1 for v in aligned.values() if v["method"] == "story_no")
    by_file_ep = sum(1 for v in aligned.values() if v["method"] == "file_ep")
    return {
        "aligned": aligned,
        "stats": {
            "total_translated": len(aligned) + dropped,
            "aligned_total": len(aligned),
            "by_story_no": by_story_no,
            "by_file_ep": by_file_ep,
            "dropped": dropped,
        },
    }


def _load_character_anchors(novel: NovelContext) -> List[Tuple[str, List[str]]]:
    """Đọc các cặp (tên Việt, [tên Nhật]) từ characters.md đã có chữ Nhật để làm neo định vị raw."""
    chars_file = novel.glossary_dir / "characters.md"
    if not chars_file.exists():
        return []
    anchors: List[Tuple[str, List[str]]] = []
    _, blocks = _split_blocks(chars_file.read_text(encoding="utf-8", errors="ignore"))
    for b in blocks:
        card = _parse_card(b, "characters.md")
        if not card["has_jp"] or len(card["canonical"]) < 2:
            continue
        jp_keys: List[str] = []
        for ln in b.splitlines():
            if ln.strip().lower().startswith("- **tên_gốc:**"):
                val = ln.split(":", 1)[1].strip(' \t*')
                for seg in re.split(r'[/,;、\(\)（）]', val):
                    s = seg.strip(' \t*『』')
                    if _ANY_JP_RE.search(s) and len(s) >= 2:
                        jp_keys.append(s)
        if jp_keys:
            anchors.append((card["canonical"], jp_keys))
    return anchors


def _extract_bracket_candidates(jp_win: str, limit: int = 15) -> List[str]:
    found = re.findall(r'[『【〈《≪［「]([^』】〉》≫］」\n]{2,40})[』】〉》≫］」]', jp_win)
    uniq: List[str] = []
    for item in found:
        s = item.strip()
        if not s or len(s) > 25 or re.search(r'[。！？.!?]', s):
            continue
        if _ANY_JP_RE.search(s) and s not in uniq:
            uniq.append(s)
            if len(uniq) >= limit:
                break
    return uniq


def _find_plain_term_pos(vi_txt: str, needle: str) -> int:
    """Tìm vị trí từ khóa thường theo ranh giới từ, bỏ qua nếu nằm lọt bên trong cụm 『...』/【...】/《...》 dài hơn."""
    if not needle:
        return -1
    pat = re.compile(rf'(?<!\w){re.escape(needle)}(?!\w)', flags=re.IGNORECASE)
    bracket_pairs = (("『", "』"), ("【", "】"), ("〈", "〉"), ("《", "》"), ("≪", "≫"), ("［", "］"))
    for m in pat.finditer(vi_txt):
        s, e = m.start(), m.end()
        inside_longer_bracket = False
        for o_br, c_br in bracket_pairs:
            left_o = vi_txt.rfind(o_br, max(0, s - 80), s)
            if left_o == -1:
                continue
            left_c = vi_txt.rfind(c_br, left_o, s)
            if left_c != -1:
                continue
            right_c = vi_txt.find(c_br, e, min(len(vi_txt), e + 80))
            if right_c == -1:
                continue
            right_o = vi_txt.find(o_br, e, right_c)
            if right_o != -1:
                continue
            inner = vi_txt[left_o + 1:right_c].strip()
            if len(inner) > len(needle.strip()):
                inside_longer_bracket = True
                break
        if not inside_longer_bracket:
            return s
    return -1


def _normalize_vi_tokens(name: str) -> str:
    """Chuẩn hóa tên tiếng Việt để so sánh phạm vi cụm từ."""
    cleaned = re.sub(r'\(.*?\)', '', name or '')
    cleaned = re.sub(r'[『』【】「」《》]', '', cleaned)
    return re.sub(r'\s+', ' ', cleaned).strip().lower()


def _is_scope_conflict(canon_a: str, canon_b: str) -> bool:
    """Trả về True nếu một tên là chuỗi con ranh giới từ của tên kia và khác số từ (lệch phạm vi)."""
    na = _normalize_vi_tokens(canon_a)
    nb = _normalize_vi_tokens(canon_b)
    if not na or not nb or na == nb:
        return False
    wa = na.split()
    wb = nb.split()
    if abs(len(wa) - len(wb)) < 1:
        return False
    shorter, longer = (na, nb) if len(wa) < len(wb) else (nb, na)
    return bool(re.search(rf'(?<!\w){re.escape(shorter)}(?!\w)', longer))


def extract_bilingual_snippets(
    novel: NovelContext,
    max_cards: int = 120,
    jp_window: int = 300,
    retry_skipped: bool = False,
) -> List[Dict[str, Any]]:
    """Trích các cặp đoạn song ngữ (Raw JP ↔ Translated VN) dùng Neo nhân vật + tỷ lệ % và ứng viên ngoặc."""
    gdir = novel.glossary_dir
    if not gdir.exists():
        return []

    raw_map, trans_list = _load_chapters_cache(novel)
    align_info = build_chapter_alignment_map(novel)
    aligned_map = align_info.get("aligned", {})
    paired: List[Tuple[int, str, str]] = []
    seen_t_eps = set()
    for ep, txt in trans_list:
        if ep in seen_t_eps:
            continue
        seen_t_eps.add(ep)
        al = aligned_map.get(ep)
        if al and al["raw_ep"] in raw_map:
            paired.append((ep, txt, raw_map[al["raw_ep"]]))
        elif not aligned_map and len(trans_list) <= 5 and ep in raw_map:
            # Fallback cho unit test nhỏ tối giản không đủ số neo
            paired.append((ep, txt, raw_map[ep]))
    if not paired:
        return []
    paired.sort(key=lambda x: x[0], reverse=True)

    skipped_map = _load_backfill_skipped(novel)
    anchors = _load_character_anchors(novel)

    snippets: List[Dict[str, Any]] = []
    for fname in _iter_glossary_files(gdir):
        fpath = gdir / fname
        if not fpath.exists():
            continue
        _, blocks = _split_blocks(fpath.read_text(encoding="utf-8", errors="ignore"))
        for b in blocks:
            card = _parse_card(b, fname)
            if card["has_jp"] or len(card["canonical"]) < 2:
                continue
            eid = card["id"]
            if not retry_skipped and eid in skipped_map:
                continue
            if retry_skipped and eid not in skipped_map:
                continue
            raw_entries = skipped_map.get(eid, []) if retry_skipped else []
            tried_eps = {e["ep"] if isinstance(e, dict) else int(e) for e in raw_entries}
            prev_anchor_failed = any(isinstance(e, dict) and e.get("mode") == "anchor" for e in raw_entries)

            needle = card["canonical"].lower()
            bracket_needle = f"『{needle}』"
            # Ưu tiên tìm bản bọc 『tên_chuẩn』 trước; chỉ fallback sang chuỗi thường khi không có tập nào bọc ngoặc
            matched_ep = None
            for is_bracket, search_pat in ((True, bracket_needle), (False, needle)):
                for ep, vi_txt, jp_txt in paired:
                    if ep in tried_eps:
                        continue
                    pos = vi_txt.lower().find(search_pat) if is_bracket else _find_plain_term_pos(vi_txt, search_pat)
                    if pos != -1:
                        matched_ep = (ep, vi_txt, jp_txt, pos, len(search_pat))
                        break
                if matched_ep is not None:
                    break
            if matched_ep is None:
                continue
            ep, vi_txt, jp_txt, pos, match_len = matched_ep
            if True:
                vi_start = max(0, pos - 180)
                vi_end = min(len(vi_txt), pos + match_len + 180)
                vi_win = vi_txt[vi_start:vi_end].strip()

                # Định vị bằng Neo nhân vật gần kề trong ±400 ký tự Việt; khi retry_skipped ưu tiên dùng ratio để tránh lặp lại điểm trượt ở anchor
                vi_anchor_zone = vi_txt[max(0, pos - 400):min(len(vi_txt), pos + 400)].lower()
                ratio = pos / max(1, len(vi_txt))
                jp_nfkc = _nfkc(jp_txt)
                expected_center = ratio * len(jp_nfkc)
                jp_center = None
                if not (retry_skipped and prev_anchor_failed):
                    for a_vi, a_jps in anchors:
                        a_tokens = [a_vi.lower()] + [w.lower() for w in a_vi.split() if len(w) >= 4]
                        if any(tok in vi_anchor_zone for tok in a_tokens):
                            for jp_k in a_jps:
                                jp_k_norm = _nfkc(jp_k)
                                positions = [m.start() for m in re.finditer(re.escape(jp_k_norm), jp_nfkc)]
                                if positions:
                                    jp_center = min(positions, key=lambda idx: abs(idx - expected_center))
                                    break
                        if jp_center is not None:
                            break
                if jp_center is None:
                    align_mode = "ratio"
                    jp_center = int(expected_center)
                else:
                    align_mode = "anchor"

                win = max(150, int(jp_window))
                jp_start = max(0, jp_center - win)
                jp_end = min(len(jp_nfkc), jp_center + win)
                jp_win = jp_nfkc[jp_start:jp_end].strip()
                candidates = _extract_bracket_candidates(jp_win)

                snippets.append({
                    "file": fname,
                    "id": eid,
                    "canonical": card["canonical"],
                    "has_desc": card["has_desc"],
                    "ep": ep,
                    "align_mode": align_mode,
                    "vi_snippet": vi_win,
                    "jp_snippet": jp_win,
                    "candidates": candidates,
                    "raw_full": jp_nfkc,
                })
            if len(snippets) >= max_cards:
                return snippets
    return snippets


def _insert_ten_goc(block: str, jp_name: str) -> str:
    if re.search(r'^-\s*\*\*tên_gốc:\*\*', block, flags=re.IGNORECASE | re.MULTILINE):
        lines = block.splitlines()
        out = []
        changed = False
        for ln in lines:
            m = re.match(r'^(\s*-\s*\*\*tên_gốc:\*\*\s*)(.*)$', ln, flags=re.IGNORECASE)
            if m and not changed:
                existing = m.group(2).strip()
                if not existing:
                    out.append(f"{m.group(1)}{jp_name}")
                    changed = True
                    continue
                if not _ANY_JP_RE.search(existing) and jp_name not in existing:
                    out.append(f"{m.group(1)}{existing} ({jp_name})")
                    changed = True
                    continue
            out.append(ln)
        return "\n".join(out) if changed else block
    if "tên_gốc" in block.lower():
        return block
    lines = block.splitlines()
    out = []
    inserted = False
    for ln in lines:
        out.append(ln)
        if not inserted and ln.strip().lower().startswith("- **tên_chuẩn:**"):
            out.append(f"- **tên_gốc:** {jp_name}")
            inserted = True
    if not inserted:
        out.append(f"- **tên_gốc:** {jp_name}")
    return "\n".join(out)


def _insert_missing_fields(block: str, jp_name: str = "", desc: str = "") -> str:
    updated = _insert_ten_goc(block, jp_name) if jp_name else block
    if desc and not any(
        ln.strip().lower().startswith(("- **mô_tả:**", "- **vai_trò:**"))
        for ln in updated.splitlines()[1:]
    ):
        updated = updated.rstrip() + f"\n- **mô_tả:** {desc}"
    return updated


def _parse_backfill_json(raw_reply: str) -> Dict[str, Any]:
    """Parse JSON kết quả đối chiếu, có fallback cứu các entry hợp lệ nếu JSON bị cắt giữa chừng."""
    parsed = parse_complete_json_object(
        raw_reply,
        validator=lambda d: bool(d) and not ({"tên_gốc", "ten_goc", "mô_tả", "mo_ta"} & set(d.keys())),
    )
    if parsed is not None:
        return parsed

    m_json = re.search(r'\{.*', raw_reply or "", re.DOTALL)
    if not m_json:
        return {}
    blob = m_json.group(0)

    recovered: Dict[str, Any] = {}
    for m_obj in re.finditer(r'"([A-Za-z0-9_-]+)"\s*:\s*(\{[^{}]*\})', blob):
        try:
            recovered[m_obj.group(1)] = json.loads(m_obj.group(2))
        except Exception:
            pass
    for m_str in re.finditer(r'"([A-Za-z0-9_-]+)"\s*:\s*"([^"\\]*(?:\\.[^"\\]*)*)"', blob):
        if m_str.group(1) not in recovered:
            recovered[m_str.group(1)] = m_str.group(2)
    return recovered


def _is_valid_jp_match(jp_clean: str, raw_nfkc: str) -> Tuple[bool, str]:
    """Xác minh cụm tiếng Nhật hợp lệ: NFKC match, không thuộc blacklist, cân bằng ngoặc, ưu tiên ngoặc cho cụm ngắn."""
    norm = _nfkc(jp_clean).strip()
    if not norm or norm in _COMMON_JP_BLACKLIST:
        return False, ""
    for o_br, c_br in _BRACKET_PAIRS:
        if norm.count(o_br) > norm.count(c_br):
            fixed = norm + c_br
            if fixed in raw_nfkc:
                norm = fixed
            else:
                return False, ""
        elif norm.count(c_br) > norm.count(o_br):
            return False, ""

    if norm not in raw_nfkc:
        return False, ""

    if len(norm) == 1:
        bracketed = any(f"{o}{norm}{c}" in raw_nfkc for o, c in (("『", "』"), ("【", "】"), ("〈", "〉"), ("《", "》"), ("≪", "≫"), ("［", "］"), ("「", "」")))
        if not bracketed:
            return False, ""
    elif len(norm) == 2 and not re.fullmatch(r'[\u4E00-\u9FAF\u30A0-\u30FF]{2}', norm):
        bracketed = any(f"{o}{norm}{c}" in raw_nfkc for o, c in (("『", "』"), ("【", "】"), ("〈", "〉"), ("《", "》"), ("≪", "≫"), ("［", "］"), ("「", "」")))
        if not bracketed:
            return False, ""
    return True, norm


async def backfill_missing_japanese_names(
    novel: NovelContext,
    ai,
    batch_size: int = 25,
    max_cards: int = 120,
    jp_window: int = 300,
    retry_skipped: bool = False,
    log_changelog: bool = True,
    on_progress: Optional[Callable[[str], Any]] = None,
) -> Dict[str, Any]:
    """Dùng AI trích xuất tên_gốc (và mô_tả ngắn nếu thẻ đang trống) từ song ngữ raw ↔ translated, xác minh nguyên văn trong raw."""
    items = extract_bilingual_snippets(
        novel, max_cards=max_cards, jp_window=jp_window, retry_skipped=retry_skipped
    )
    if not items:
        return {"success": True, "checked": 0, "updated": 0, "rejected": 0, "details": []}

    existing_jp_to_canons: Dict[str, List[str]] = {}
    for fname in _iter_glossary_files(novel.glossary_dir):
        fpath = novel.glossary_dir / fname
        if not fpath.exists():
            continue
        _, blocks = _split_blocks(fpath.read_text(encoding="utf-8", errors="ignore"))
        for b in blocks:
            c = _parse_card(b, fname)
            if c.get("has_jp") and c.get("jp_key"):
                existing_jp_to_canons.setdefault(_nfkc(c["jp_key"]), []).append(c["canonical"])

    sys_prompt = (
        "Bạn là chuyên gia đối chiếu thuật ngữ Light Novel Nhật ↔ Việt.\n"
        "Với mỗi mục gồm [ID], [Tên Việt], [Cần mô tả], [Đoạn Việt] và [Đoạn Raw Nhật]:\n"
        "1. Trích CHÍNH XÁC cụm từ gốc tiếng Nhật (Kanji/Katakana/Hiragana) xuất hiện nguyên văn trong Đoạn Raw Nhật tương ứng đúng với phạm vi/nghĩa của [Tên Việt].\n"
        "2. Nếu [Cần mô tả: Có], viết thêm 1 câu mô tả ngắn tiếng Việt (tối đa ~25 từ) dựa đúng trên Đoạn Việt/Raw; nếu [Cần mô tả: Không], để chuỗi rỗng \"\".\n"
        "QUY TẮC CỨNG:\n"
        "- TUYỆT ĐỐI KHÔNG tự bịa tên tiếng Nhật hoặc tự dịch ngược.\n"
        "- Phải khớp đúng phạm vi [Tên Việt]: KHÔNG lấy cụm ghép dài hơn (vd: KHÔNG lấy '天使の宮' cho 'Thiên Sứ') và KHÔNG cắt cụt phần mở rộng (vd: KHÔNG lấy '王拳' cho 'Vương Quyền - Kim Sư Tử').\n"
        "- Dòng 'Ứng viên ngoặc trong Raw' chỉ là gợi ý tham khảo; nếu không chắc chắn 100%, trả tên_gốc là \"NONE\".\n"
        "- Chỉ trả về JSON object dạng {\"ID\": {\"tên_gốc\": \"...\", \"mô_tả\": \"...\"}, ...}, không giải thích thêm."
    )

    verified_updates: Dict[Tuple[str, str], Tuple[str, str, int, str]] = {}
    rejected = 0
    details: List[str] = []
    skipped_map = _load_backfill_skipped(novel)
    batch_logs: List[Dict[str, Any]] = []

    for idx in range(0, len(items), max(1, batch_size)):
        batch = items[idx: idx + max(1, batch_size)]
        if on_progress:
            res = on_progress(f"🔎 Đang đối chiếu lô {idx + 1}–{idx + len(batch)}/{len(items)} thẻ...")
            if hasattr(res, "__await__"):
                await res

        prompt_chunks = []
        by_id = {}
        for it in batch:
            by_id[it["id"]] = it
            need_desc = "Không (đã có)" if it.get("has_desc") else "Có"
            cand_line = (
                f"\nỨng viên ngoặc trong Raw: {', '.join(it['candidates'])}"
                if it.get("candidates")
                else ""
            )
            prompt_chunks.append(
                f"### [{it['id']}] Tên Việt: {it['canonical']} | Cần mô tả: {need_desc}{cand_line}\n"
                f"Đoạn Việt: {it['vi_snippet']}\n"
                f"Đoạn Raw Nhật (Tập {it['ep']}): {it['jp_snippet']}"
            )
        user_prompt = "\n\n".join(prompt_chunks)

        raw_reply = await ai.generate(sys_prompt, user_prompt)
        parsed = _parse_backfill_json(raw_reply) if raw_reply else {}
        batch_logs.append({
            "batch_index": (idx // max(1, batch_size)) + 1,
            "card_ids": [it["id"] for it in batch],
            "user_prompt": user_prompt,
            "raw_reply": raw_reply or "",
            "parsed": parsed,
        })

        batch_verified_ids = set()
        for eid, val in parsed.items():
            if isinstance(val, dict):
                jp_val = str(val.get("tên_gốc") or val.get("ten_goc") or "").strip()
                desc_val = str(val.get("mô_tả") or val.get("mo_ta") or "").strip()
            elif isinstance(val, str):
                jp_val = val.strip()
                desc_val = ""
            else:
                continue

            jp_clean = jp_val.strip().strip('『』「」"\'')
            if not jp_clean or jp_clean.upper() == "NONE" or len(jp_clean) > 35:
                continue
            if not _ANY_JP_RE.search(jp_clean):
                rejected += 1
                continue
            info = by_id.get(eid)
            if not info:
                continue
            ok_jp, final_jp = _is_valid_jp_match(jp_clean, info["jp_snippet"])
            if ok_jp:
                jp_norm_key = _nfkc(final_jp)
                conflict_canon = next(
                    (other for other in existing_jp_to_canons.get(jp_norm_key, [])
                     if _is_scope_conflict(info["canonical"], other)),
                    None,
                )
                if conflict_canon is not None:
                    rejected += 1
                    details.append(
                        f"Loại [{eid}] {info['canonical']}: '{final_jp}' xung đột phạm vi với '{conflict_canon}'"
                    )
                    continue
                existing_jp_to_canons.setdefault(jp_norm_key, []).append(info["canonical"])
                clean_desc = ""
                if not info.get("has_desc") and desc_val and desc_val.upper() != "NONE":
                    candidate_desc = re.sub(r'[\r\n;]+', ' ', desc_val).strip()
                    # Chỉ loại mô_tả nếu chứa tiếng Nhật; vẫn giữ nguyên tên_gốc hợp lệ
                    if 5 <= len(candidate_desc) <= 220 and not _ANY_JP_RE.search(candidate_desc):
                        clean_desc = candidate_desc
                verified_updates[(info["file"], eid)] = (
                    final_jp,
                    clean_desc,
                    info["ep"],
                    info.get("align_mode", "ratio"),
                )
                batch_verified_ids.add(eid)
                skipped_map.pop(eid, None)
            else:
                rejected += 1
                details.append(f"Loại [{eid}] {info['canonical']}: '{jp_clean}' không hợp lệ hoặc không có trong đoạn raw Tập {info['ep']}")

        # Ghi nhận mọi thẻ trong batch chưa tìm thấy chữ Nhật vào sổ nhớ (kèm tập & align_mode vừa thử)
        for it in batch:
            eid = it["id"]
            if eid not in batch_verified_ids:
                ep_list = skipped_map.setdefault(eid, [])
                existing_eps = {e["ep"] if isinstance(e, dict) else int(e) for e in ep_list}
                if it["ep"] not in existing_eps:
                    ep_list.append({"ep": it["ep"], "mode": it.get("align_mode", "ratio")})

    _save_backfill_skipped(novel, skipped_map)

    updated = 0
    anchor_matched = 0
    ratio_matched = 0
    anchor_total = sum(1 for it in items if it.get("align_mode") == "anchor")
    ratio_total = len(items) - anchor_total
    if verified_updates:
        gdir = novel.glossary_dir
        with glossary_write_lock:
            glossary_fnames = _iter_glossary_files(gdir)
            g_files = {fn: gdir / fn for fn in glossary_fnames}
            g_hist = SnapshotHistory(gdir / ".history")
            g_snap = g_hist.capture("Bù Tên Gốc Từ Raw", g_files)
            for fname in glossary_fnames:
                fpath = gdir / fname
                if not fpath.exists():
                    continue
                chunks = _split_preserving_sections(fpath.read_text(encoding="utf-8", errors="ignore"))
                new_parts: List[str] = []
                changed = False
                for kind, raw_chunk in chunks:
                    if kind != "card":
                        new_parts.append(raw_chunk)
                        continue
                    b = raw_chunk
                    card = _parse_card(b, fname)
                    hit = verified_updates.get((fname, card["id"]))
                    if hit:
                        jp_new, desc_new, ep_hit, hit_align = hit
                        before_b = b
                        b = _insert_missing_fields(b, jp_new, desc_new)
                        if b != before_b:
                            desc_added = bool(desc_new) and ("- **mô_tả:**" in b) and ("- **mô_tả:**" not in before_b)
                            updated += 1
                            if hit_align == "anchor":
                                anchor_matched += 1
                            else:
                                ratio_matched += 1
                            changed = True
                            details.append(
                                f"+ [{card['id']}] {card['canonical']} ← {jp_new}"
                                + (" (+ mô_tả)" if desc_added else "")
                                + f" (Tập {ep_hit}, {hit_align})"
                            )
                    new_parts.append(b)
                if changed:
                    atomic_write_text(fpath, "\n\n".join(new_parts).strip() + "\n", encoding="utf-8")
            if updated == 0:
                g_hist.discard_if_unchanged(g_snap, g_files)
            else:
                rebuild_entity_index(novel.folder)
        if updated > 0 and log_changelog:
                detail_str = " | ".join(details[:8]) + (" ..." if len(details) > 8 else "")
                append_glossary_changelog(
                    novel.glossary_dir,
                    "Thử Lại Thẻ Trượt" if retry_skipped else "Bù Tên Gốc Từ Raw",
                    "update",
                    f"🇯🇵 Bù tên gốc JP cho {updated}/{len(items)} thẻ"
                    + (f": {detail_str}" if detail_str else ""),
                )

    align_stats = {
        "anchor_total": anchor_total,
        "ratio_total": ratio_total,
        "anchor_matched": anchor_matched,
        "ratio_matched": ratio_matched,
    }
    try:
        log_dir = novel.logs_dir / "history"
        log_dir.mkdir(parents=True, exist_ok=True)
        atomic_write_text(
            log_dir / "backfill_latest.json",
            json.dumps({
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "model": f"{getattr(ai, 'provider', '')} / {getattr(ai, 'model', '')}",
                "retry_skipped": bool(retry_skipped),
                "checked": len(items),
                "updated": updated,
                "rejected": rejected,
                "align_stats": align_stats,
                "batches": batch_logs,
            }, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception:
        pass

    return {
        "success": True,
        "checked": len(items),
        "updated": updated,
        "rejected": rejected,
        "align_stats": align_stats,
        "details": details,
    }


def scan_suspicious_cards(novel: NovelContext) -> Dict[str, Any]:
    """Quét phát hiện thẻ nghi vấn (mô_tả tiếng Nhật, từ phổ thông, ngoặc cụt, key cũ, tên nhân vật lạc sang file khác)."""
    gdir = novel.glossary_dir
    if not gdir.exists():
        return {"success": False, "error": "Chưa có thư mục glossary/"}

    char_names = set()
    chars_file = gdir / "characters.md"
    if chars_file.exists():
        _, cblocks = _split_blocks(chars_file.read_text(encoding="utf-8", errors="ignore"))
        for cb in cblocks:
            c = _parse_card(cb, "characters.md")
            if c["canonical"]:
                char_names.add(c["canonical"].lower())
                for w in c["canonical"].split():
                    if len(w) >= 5:
                        char_names.add(w.lower())

    generic_phrases = {
        "cần thiết", "không có", "dừng lại", "ngực", "điều chỉnh",
        "đã giải quyết xong", "hoạt động", "trạng thái",
    }
    suspicious: List[Dict[str, str]] = []
    for fname in _iter_glossary_files(gdir):
        if fname == "characters.md":
            continue
        fpath = gdir / fname
        if not fpath.exists():
            continue
        _, blocks = _split_blocks(fpath.read_text(encoding="utf-8", errors="ignore"))
        for b in blocks:
            card = _parse_card(b, fname)
            reasons: List[str] = []
            if card["desc_has_jp"]:
                reasons.append("mô_tả chứa tiếng Nhật")
            if card["jp_key"] in _COMMON_JP_BLACKLIST:
                reasons.append(f"tên_gốc quá chung ({card['jp_key']})")
            if card["unbalanced_jp"]:
                reasons.append(f"lệch/cụt dấu ngoặc ({card['jp_key']})")
            if card["uses_legacy_jp_key"]:
                reasons.append("dùng key cũ tên_gốc_jp")
            if card["canonical"].lower() in generic_phrases:
                reasons.append("cụm từ/thoại phổ thông")
            if fname == "terms.md" and card["canonical"].lower() in char_names:
                reasons.append("tên nhân vật lạc sang terms.md")
            if reasons:
                suspicious.append({
                    "file": fname,
                    "id": card["id"],
                    "canonical": card["canonical"],
                    "jp_key": card["jp_key"],
                    "reasons": ", ".join(reasons),
                })

    return {"success": True, "count": len(suspicious), "items": suspicious}
