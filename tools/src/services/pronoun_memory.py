# -*- coding: utf-8 -*-
"""
Bộ nhớ Ma trận Xưng hô Có hướng (Directional Pronoun Memory):
- Lưu trữ 100% bằng Bảng Markdown 8 cột tại glossary/pronouns.md (không tạo file .json mới).
- Đọc thực thể nhân vật trực tiếp từ glossary/characters.md qua NameResolver.
- Nén Keyframe theo trục thời gian tăng dần (an toàn đa luồng ngược thứ tự).
- Kiểm tra vi phạm khóa (🔒 ĐÃ KHÓA) & đổi xưng hô đột ngột (0 token AI).
- Lọc ngữ cảnh liên quan theo từng chương (match_count 0/1/2, tối đa 12 cặp).
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

from tools.src.core.novel_context import NovelContext
from tools.src.core.safe_io import atomic_write_text, glossary_write_lock, parse_complete_json_object

PRONOUNS_HEADER = "# 💬 MA TRẬN XƯNG HÔ (PRONOUNS)"
PRONOUNS_TABLE_HEADER = "| Từ tập | Nguồn | Người nói | Người nghe | Tự xưng | Gọi | Tạm gọi | Giọng điệu |"
PRONOUNS_TABLE_SEP = "| --- | --- | --- | --- | --- | --- | --- | --- |"

_ANY_JP_RE = re.compile(r"[\u3040-\u309F\u30A0-\u30FF\u4E00-\u9FAF]")

_GROUP_WORDS: Set[str] = {
    "mọi người", "đám đông", "cả nhóm", "tất cả", "nhóm", "các bạn",
    "bọn họ", "chúng ta", "chúng tôi", "kẻ địch", "quần chúng", "đối phương",
    "mọi người xung quanh", "cả bọn", "tất cả mọi người", "everyone", "crowd", "group",
}

_PLACEHOLDERS: Set[str] = {
    "", "không rõ", "không xác định", "chưa rõ", "?", "??", "none", "null",
    "n/a", "na", "tỉnh lược", "trống", "-", "--", "—", "...", "không có", "chưa có",
}

_NARRATOR_ALIASES: Set[str] = {
    "tôi", "nhân vật chính", "nvc", "mc", "narrator", "người kể chuyện",
}

_COMMON_TITLE_TOKENS: Set[str] = {
    "tiểu", "thư", "đại", "nhân", "sư", "phụ", "tiền", "bối", "ngài",
    "cậu", "cô", "anh", "chị", "em", "ông", "bà", "chú", "bác",
    "vua", "hoàng", "tử", "công", "chúa", "tướng", "quân", "lão", "gia",
    "thiếu", "hầu", "bá", "tước", "nam", "vương", "thánh", "nữ",
}

_OUTER_BRACKETS = "『』【】〈〉《》≪≫［］「」()（）\"'“”‘’"


def _nfkc(text: str) -> str:
    return unicodedata.normalize("NFKC", text or "")


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text or "")


def _norm_key(text: str) -> str:
    s = _nfkc(text).strip().strip(_OUTER_BRACKETS).strip()
    return re.sub(r"\s+", " ", s).casefold()


def _sanitize_cell(val: Any) -> str:
    s = str(val or "").replace("\r\n", " ").replace("\n", " ").replace("\r", " ").replace("\t", " ")
    s = s.replace("|", "/")
    return re.sub(r"\s+", " ", s).strip()


def _split_outside_parens(text: str) -> List[str]:
    """Tách chuỗi theo /, ; 、 nhưng bỏ qua dấu phân cách nằm trong ngoặc () / （）."""
    parts: List[str] = []
    buf: List[str] = []
    depth = 0
    for ch in text or "":
        if ch in ("(", "（"):
            depth += 1
            buf.append(ch)
        elif ch in (")", "）"):
            if depth > 0:
                depth -= 1
            buf.append(ch)
        elif depth == 0 and ch in ("/", ",", ";", "、"):
            item = "".join(buf).strip()
            if item:
                parts.append(item)
            buf = []
        else:
            buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts


def _extract_jp_variants(raw_jp: str) -> List[str]:
    """Tách các biến thể tên tiếng Nhật, bao gồm cả các biến thể phân tách bằng /, ; 、 bên trong ngoặc."""
    variants: List[str] = []
    seen: Set[str] = set()
    non_paren_brackets = "『』【】〈〉《》≪≫［］「」\"'“”‘’"

    def _add(v: str) -> None:
        sv = v.strip().strip(_OUTER_BRACKETS).strip()
        if sv and _ANY_JP_RE.search(sv) and sv not in seen:
            seen.add(sv)
            variants.append(sv)

    for seg in _split_outside_parens(raw_jp):
        s = seg.strip().strip(non_paren_brackets).strip()
        if not s:
            continue
        m_par = re.match(r"^(.*?)\s*[（(]([^()（）]+)[)）]\s*$", s)
        if m_par:
            outer = m_par.group(1).strip()
            inner = m_par.group(2).strip()
            if outer and _ANY_JP_RE.search(outer):
                _add(outer)
            for sub in re.split(r"[/,;、]", inner):
                _add(sub)
            continue
        _add(s)
    return variants


def _extract_latin_outer_names(raw_jp: str) -> List[str]:
    """Trích tên Latin/Romaji đứng ngoài ngoặc trong trường tên_gốc (vd 'Yamakawa Jun'ichirou (ヤマジュン)')."""
    outers: List[str] = []
    non_paren_brackets = "『』【】〈〉《》≪≫［］「」\"'“”‘’"
    for seg in _split_outside_parens(raw_jp):
        s = seg.strip().strip(non_paren_brackets).strip()
        m_par = re.match(r"^(.*?)\s*[（(]([^()（）]+)[)）]\s*$", s)
        if m_par:
            outer = m_par.group(1).strip().strip(_OUTER_BRACKETS).strip()
            inner = m_par.group(2).strip()
            if outer and not _ANY_JP_RE.search(outer) and _ANY_JP_RE.search(inner):
                if outer not in outers:
                    outers.append(outer)
    return outers


_JP_HONORIFICS: Tuple[str, ...] = (
    "伯爵", "侯爵", "公爵", "子爵", "男爵",
    "先生", "先輩", "ちゃん", "きゅん",
    "様", "さん", "くん", "殿", "嬢", "卿",
)

_VI_TITLE_PREFIX_RE = re.compile(
    r"^(?:tiểu thư|ngài|bá tước|hầu tước|công tước|nam tước|tử tước|đại nhân|thánh nữ|nữ dũng giả|dũng giả|lão|cô|cậu|anh|chị|ông|bà)\s+(.+)$",
    re.IGNORECASE,
)

_ROMAJI_HONORIFIC_RE = re.compile(
    r"(?:-(?:san|kun|chan|sama|dono|sensei|senpai|kyun))+$",
    re.IGNORECASE,
)


def strip_jp_honorifics(jp: str) -> str:
    """Gọt hậu tố kính ngữ/tước vị JP ở cuối nếu phần còn lại vẫn hợp lệ."""
    s = _nfkc(jp).strip().strip(_OUTER_BRACKETS).strip()
    if not s:
        return ""
    for suf in _JP_HONORIFICS:
        if s.endswith(suf) and len(s) > len(suf):
            rem = s[:-len(suf)].strip()
            if _ANY_JP_RE.search(rem) and (len(rem) >= 2 or (len(rem) == 1 and "\u4e00" <= rem <= "\u9faf")):
                return rem
    return s


def strip_vi_titles(name: str) -> str:
    """Gọt hậu tố Romaji (-san/-sama...) và tiền tố danh xưng VI (bắt buộc có khoảng trắng sau danh xưng)."""
    s = _nfc(name).strip().strip(_OUTER_BRACKETS).strip()
    if not s:
        return ""
    rom = _ROMAJI_HONORIFIC_RE.sub("", s).strip()
    if len(rom) >= 2:
        s = rom
    for _ in range(3):
        m = _VI_TITLE_PREFIX_RE.match(s)
        if not m:
            break
        rem = m.group(1).strip()
        if len(rem) >= 2:
            s = rem
        else:
            break
    return s


def split_jp_name_segments(jp: str) -> List[str]:
    """Chỉ tách mảnh tên JP khi có dấu phân cách tường minh [・･＝=\\s\\u3000], không chặt mù Kanji liền."""
    s = _nfkc(jp).strip().strip(_OUTER_BRACKETS).strip()
    if not s:
        return []
    parts = re.split(r"[・･＝=\s\u3000]+", s)
    out: List[str] = []
    for p in parts:
        p = p.strip()
        if len(p) >= 2 and _ANY_JP_RE.search(p) and p not in out:
            out.append(p)
    return out


def extract_vi_name_tokens(name: str) -> List[str]:
    """Trích các token tên Latin/VI đã chuẩn hóa (giữ ' và - nội bộ, bỏ token < 3 ký tự & danh xưng)."""
    s = _nfc(name or "")
    s = re.sub(r"[（(][^()（）]*[)）]", " ", s)
    s = strip_vi_titles(s)
    s = re.sub(r"\bkị\b", "kỵ", s, flags=re.IGNORECASE)
    s = s.replace("Kị", "Kỵ").replace("kị", "kỵ")
    tokens: List[str] = []
    for raw_tok in re.findall(r"[A-Za-zÀ-ỹ0-9'-]+", s):
        tok = raw_tok.strip("'-")
        if len(tok) < 3:
            continue
        if tok.casefold() in _COMMON_TITLE_TOKENS:
            continue
        if tok.casefold() not in {t.casefold() for t in tokens}:
            tokens.append(tok)
    return tokens


def _parse_int_chapter(val: str) -> Optional[int]:
    m = re.search(r"(\d+)", str(val or ""))
    return int(m.group(1)) if m else None


@dataclass
class CharEntry:
    cid: str
    canonical: str
    jp_names: List[str] = field(default_factory=list)
    aliases: List[str] = field(default_factory=list)
    is_narrator: bool = False


class NameResolver:
    """Đọc danh sách nhân vật trực tiếp từ glossary/characters.md và chuẩn hóa tên gọi."""

    def __init__(self, source: Optional[Path | str] = None):
        self.entries: List[CharEntry] = []
        self._by_canonical_key: Dict[str, CharEntry] = {}
        self._lookup: Dict[str, str] = {}
        self._ambiguous_keys: Set[str] = set()

        text = ""
        if isinstance(source, Path):
            if source.exists():
                text = source.read_text(encoding="utf-8", errors="ignore")
        elif isinstance(source, str):
            p = Path(source)
            if "\n" not in source and len(source) < 260 and p.exists() and p.is_file():
                text = p.read_text(encoding="utf-8", errors="ignore")
            else:
                text = source

        if text.strip():
            self._parse_characters_md(text)

    def _parse_characters_md(self, text: str) -> None:
        blocks = re.split(r"(?=^##\s*\[)", text, flags=re.M)
        key_owners: Dict[str, Set[str]] = {}

        for blk in blocks:
            s = blk.strip()
            if not s.startswith("## ["):
                continue
            lines = s.splitlines()
            hdr = lines[0].strip()
            m_hdr = re.match(r"^##\s*\[([A-Za-z0-9_-]+)\]\s*(.+)$", hdr)
            if not m_hdr:
                continue
            cid = m_hdr.group(1).strip()
            hdr_rest = m_hdr.group(2).strip()

            hdr_jp = ""
            m_hdr_jp = re.match(r"^(.*?)\s*[（(]([^()（）]+)[)）]\s*$", hdr_rest)
            if m_hdr_jp and _ANY_JP_RE.search(m_hdr_jp.group(2)):
                hdr_name = m_hdr_jp.group(1).strip().strip("『』").strip()
                hdr_jp = m_hdr_jp.group(2).strip()
            else:
                hdr_name = hdr_rest.strip("『』").strip()

            fields: Dict[str, str] = {}
            for ln in lines[1:]:
                mf = re.match(r"^\s*-\s*\*\*([^*:]+?):\*\*\s*(.*)$", ln)
                if mf:
                    fields[mf.group(1).strip().casefold()] = mf.group(2).strip()

            canonical = (fields.get("tên_chuẩn") or hdr_name).strip().strip("『』").strip()
            if not canonical:
                continue

            jp_raw = fields.get("tên_gốc") or fields.get("tên_gốc_jp") or hdr_jp
            jp_names = _extract_jp_variants(jp_raw)
            if hdr_jp:
                for hv in _extract_jp_variants(hdr_jp):
                    if hv not in jp_names:
                        jp_names.append(hv)

            extra_aliases: List[str] = []
            can_main = canonical
            m_can_par = re.match(r"^(.*?)\s*[（(]([^()（）]+)[)）]\s*$", canonical)
            if m_can_par:
                can_outer = m_can_par.group(1).strip()
                can_inner = m_can_par.group(2).strip()
                if can_outer:
                    can_main = can_outer
                    extra_aliases.append(can_outer)
                for sub in re.split(r"[/,;]", can_inner):
                    sub = sub.strip()
                    if not sub:
                        continue
                    if _ANY_JP_RE.search(sub):
                        if sub not in jp_names:
                            jp_names.append(sub)
                    else:
                        extra_aliases.append(sub)

            for lo in _extract_latin_outer_names(jp_raw):
                if _norm_key(lo) != _norm_key(canonical):
                    extra_aliases.append(lo)

            alias_raw = " , ".join(
                v for v in (
                    fields.get("bí_danh", ""),
                    fields.get("tên_khác", ""),
                    fields.get("biệt_danh", ""),
                    hdr_name if hdr_name != canonical else "",
                )
                if v
            )
            aliases = [
                a.strip().strip(_OUTER_BRACKETS).strip()
                for a in _split_outside_parens(alias_raw)
                if a.strip()
            ]
            for ea in extra_aliases:
                if ea and ea not in aliases:
                    aliases.append(ea)

            role_blob = " ".join(
                fields.get(k, "") for k in ("vai_trò", "xưng_hô_chi_tiết", "biệt_danh", "bí_danh")
            ).casefold()
            is_narrator = any(_norm_key(a) in _NARRATOR_ALIASES for a in aliases)
            if not is_narrator and cid.upper() == "CHAR-001":
                if any(tok in role_blob for tok in ("nhân vật chính", "ngôi thứ nhất", "xưng hô: tôi", "tự xưng: tôi")):
                    is_narrator = True

            entry = CharEntry(
                cid=cid,
                canonical=canonical,
                jp_names=jp_names,
                aliases=aliases,
                is_narrator=is_narrator,
            )
            self.entries.append(entry)
            self._by_canonical_key[_norm_key(canonical)] = entry

            # Tier-1 explicit keys
            for k in [canonical] + jp_names:
                nk = _norm_key(k)
                if nk:
                    self._lookup[nk] = canonical
                    key_owners.setdefault(nk, set()).add(canonical)
            for a in aliases:
                na = _norm_key(a)
                if na:
                    key_owners.setdefault(na, set()).add(canonical)

            # Tier-2 derived single keys (main name tokens + JP explicit segments)
            tier2_keys: List[str] = extract_vi_name_tokens(can_main)
            for jp in jp_names:
                tier2_keys.extend(split_jp_name_segments(jp))
            for t2 in tier2_keys:
                nt2 = _norm_key(t2)
                if nt2:
                    key_owners.setdefault(nt2, set()).add(canonical)

        for nk, owners in key_owners.items():
            if len(owners) > 1 and nk not in self._by_canonical_key:
                self._ambiguous_keys.add(nk)

        for entry in self.entries:
            for a in entry.aliases:
                na = _norm_key(a)
                if na and na not in self._ambiguous_keys and na not in self._lookup:
                    self._lookup[na] = entry.canonical
            can_main = re.sub(r"\s*[（(][^()（）]+[)）]\s*$", "", entry.canonical).strip()
            tier2_keys = extract_vi_name_tokens(can_main)
            for jp in entry.jp_names:
                tier2_keys.extend(split_jp_name_segments(jp))
            for t2 in tier2_keys:
                nt2 = _norm_key(t2)
                if nt2 and nt2 not in self._ambiguous_keys and nt2 not in self._lookup:
                    self._lookup[nt2] = entry.canonical

    def resolve(self, name: str) -> str:
        raw = str(name or "").strip()
        if not raw:
            return ""
        cleaned = re.sub(r"^\s*\[[A-Za-z0-9_-]+\]\s*", "", raw).strip()
        cleaned = cleaned.strip("『』").strip()
        nk = _norm_key(cleaned)
        if nk in self._lookup:
            return self._lookup[nk]
        for cand in (strip_vi_titles(cleaned), strip_jp_honorifics(cleaned)):
            nc = _norm_key(cand)
            if nc and nc in self._lookup:
                return self._lookup[nc]
        return cleaned

    def get_entry(self, canonical_or_name: str) -> Optional[CharEntry]:
        resolved = self.resolve(canonical_or_name)
        return self._by_canonical_key.get(_norm_key(resolved))

    def is_group_or_placeholder(self, name: str) -> bool:
        nk = _norm_key(name)
        return nk in _GROUP_WORDS or nk in _PLACEHOLDERS

    def clean_pronoun_value(self, val: str, speaker: str, listener: str) -> str:
        s = _sanitize_cell(val).strip(_OUTER_BRACKETS).strip()
        nk = _norm_key(s)
        if nk in _PLACEHOLDERS:
            return ""
        if self.is_self_or_other_name(s, speaker, listener):
            return ""
        return s

    def is_self_or_other_name(self, candidate: str, speaker: str, listener: str) -> bool:
        nk = _norm_key(candidate)
        if not nk or nk in _NARRATOR_ALIASES:
            return False
        blocked: Set[str] = set()
        for person in (speaker, listener):
            if not person:
                continue
            resolved = self.resolve(person)
            for base in (person, resolved):
                nb = _norm_key(base)
                if nb:
                    blocked.add(nb)
                parts = [p for p in re.split(r"\s+", nb) if p]
                if len(parts) == 1 and len(parts[0]) >= 2:
                    blocked.add(parts[0])
                elif len(parts) > 1:
                    for tok in parts:
                        if len(tok) >= 3 and tok not in _COMMON_TITLE_TOKENS:
                            blocked.add(tok)
            entry = self.get_entry(resolved)
            if entry:
                for extra in [entry.canonical] + entry.jp_names + entry.aliases:
                    ne = _norm_key(extra)
                    if ne and ne not in _COMMON_TITLE_TOKENS:
                        blocked.add(ne)
        return nk in blocked


@dataclass
class PronounRecord:
    chapter: int
    source: str  # "ai" | "manual"
    speaker: str
    listener: str
    speaker_self: str = ""
    speaker_to_listener: str = ""
    temporary_address: str = ""
    emotional_tone: str = ""


@dataclass
class PairBlock:
    char_a: str
    char_b: str
    locked: bool = False
    status: str = "chờ_duyệt"
    updated_at: str = ""
    relationship: str = ""
    notes: str = ""
    records: List[PronounRecord] = field(default_factory=list)


def pair_key(a: str, b: str) -> Tuple[str, str]:
    na, nb = _norm_key(a), _norm_key(b)
    return (na, nb) if na <= nb else (nb, na)


def _direction_key(r: PronounRecord) -> Tuple[str, str]:
    return (_norm_key(r.speaker), _norm_key(r.listener))


def _sort_key_chrono(r: PronounRecord) -> Tuple[int, int]:
    return (r.chapter, 1 if r.source == "manual" else 0)


def resolve_direction(records: Iterable[PronounRecord]) -> Tuple[str, str, str, str]:
    """Kế thừa đại từ gần nhất cho một chiều (speaker -> listener)."""
    eff_self = ""
    eff_to = ""
    latest_temp = ""
    latest_tone = ""
    for r in sorted(records, key=_sort_key_chrono):
        if r.speaker_self:
            eff_self = r.speaker_self
        if r.speaker_to_listener:
            eff_to = r.speaker_to_listener
        if r.temporary_address:
            latest_temp = r.temporary_address
        if r.emotional_tone:
            latest_tone = r.emotional_tone
    return eff_self, eff_to, latest_temp, latest_tone


def compress_direction_keyframes(records: List[PronounRecord]) -> List[PronounRecord]:
    """Nén Keyframe theo trục thời gian tăng dần: giữ bản đầu, mọi dòng manual, và mốc AI đổi đại từ."""
    ordered = sorted(records, key=_sort_key_chrono)
    if not ordered:
        return []
    kept: List[PronounRecord] = []
    prev_eff: Tuple[str, str] = ("", "")
    for idx, r in enumerate(ordered):
        eff_self = r.speaker_self or prev_eff[0]
        eff_to = r.speaker_to_listener or prev_eff[1]
        cur_eff = (eff_self, eff_to)
        if idx == 0 or r.source == "manual":
            kept.append(r)
            prev_eff = cur_eff
        elif cur_eff != prev_eff:
            kept.append(r)
            prev_eff = cur_eff
        else:
            # Cập nhật tạm gọi / giọng điệu mới nhất lên dòng giữ gần nhất nếu cùng đại từ nền
            if r.temporary_address:
                kept[-1].temporary_address = r.temporary_address
            if r.emotional_tone:
                kept[-1].emotional_tone = r.emotional_tone
    return kept


def trim_timeline(records: List[PronounRecord], per_direction: int = 15) -> List[PronounRecord]:
    """Giới hạn số dòng mỗi chiều nhưng luôn bảo toàn mốc đầu, các dòng manual và các mốc gần nhất."""
    if len(records) <= per_direction:
        return records
    ordered = sorted(records, key=_sort_key_chrono)
    manuals = [i for i, r in enumerate(ordered) if r.source == "manual"]
    keep_idx: Set[int] = set(manuals)
    keep_idx.add(0)
    for i in range(len(ordered) - 1, -1, -1):
        if len(keep_idx) >= per_direction:
            break
        keep_idx.add(i)
    return [ordered[i] for i in sorted(keep_idx)]


def parse_pronouns_md(text: str) -> List[PairBlock]:
    """Đọc bảng Markdown 8 cột từ glossary/pronouns.md."""
    if not text or not text.strip():
        return []
    pairs: List[PairBlock] = []
    sections = re.split(r"(?=^##\s+)", text, flags=re.M)
    for sec in sections:
        s = sec.strip()
        if not s.startswith("## "):
            continue
        lines = s.splitlines()
        hdr = lines[0][3:].strip()
        hdr_locked = "🔒" in hdr
        hdr_clean = hdr.replace("🔒", "").strip()
        m_pair = re.match(r"^(.*?)\s*(?:↔|<->|->|—)\s*(.+)$", hdr_clean)
        if not m_pair:
            continue
        char_a = _sanitize_cell(m_pair.group(1))
        char_b = _sanitize_cell(m_pair.group(2))
        if not char_a or not char_b:
            continue

        pair = PairBlock(char_a=char_a, char_b=char_b, locked=hdr_locked)
        for ln in lines[1:]:
            st = ln.strip()
            if st.startswith("- **"):
                mf = re.match(r"^-\s*\*\*([^*:]+?):\*\*\s*(.*)$", st)
                if mf:
                    k = mf.group(1).strip().casefold()
                    v = mf.group(2).strip()
                    if k == "khóa":
                        vl = v.casefold()
                        pair.locked = pair.locked or vl in ("có", "true", "yes", "1") or ("🔒" in v)
                    elif k == "trạng_thái":
                        pair.status = v or "chờ_duyệt"
                    elif k == "cập_nhật":
                        pair.updated_at = v
                    elif k == "quan_hệ":
                        pair.relationship = v
                    elif k == "ghi_chú":
                        pair.notes = v
            elif st.startswith("|"):
                if re.match(r"^\|\s*[-: ]+\|", st) or "Từ tập" in st and "Người nói" in st:
                    continue
                raw_cells = st.split("|")
                if raw_cells and raw_cells[0].strip() == "":
                    raw_cells = raw_cells[1:]
                if raw_cells and raw_cells[-1].strip() == "":
                    raw_cells = raw_cells[:-1]
                cells = [c.strip() for c in raw_cells]
                while len(cells) < 8:
                    cells.append("")
                ep = _parse_int_chapter(cells[0])
                if ep is None:
                    continue
                src_raw = cells[1].strip().casefold()
                src = "ai" if src_raw == "ai" else "manual"
                spk = _sanitize_cell(cells[2])
                lst = _sanitize_cell(cells[3])
                if not spk or not lst:
                    continue
                pair.records.append(
                    PronounRecord(
                        chapter=ep,
                        source=src,
                        speaker=spk,
                        listener=lst,
                        speaker_self=_sanitize_cell(cells[4]),
                        speaker_to_listener=_sanitize_cell(cells[5]),
                        temporary_address=_sanitize_cell(cells[6]),
                        emotional_tone=_sanitize_cell(cells[7]),
                    )
                )
        pairs.append(pair)
    return pairs


def render_pronouns_md(pairs: List[PairBlock]) -> str:
    """Xuất danh sách PairBlock ra Markdown 8 cột chuẩn, an toàn round-trip."""
    out: List[str] = [PRONOUNS_HEADER, ""]
    for pair in pairs:
        out.append(f"## {_sanitize_cell(pair.char_a)} ↔ {_sanitize_cell(pair.char_b)}")
        out.append(f"- **khóa:** {'có' if pair.locked else 'không'}")
        out.append(f"- **trạng_thái:** {_sanitize_cell(pair.status) or 'chờ_duyệt'}")
        out.append(f"- **cập_nhật:** {_sanitize_cell(pair.updated_at)}")
        out.append(f"- **quan_hệ:** {_sanitize_cell(pair.relationship)}")
        out.append(f"- **ghi_chú:** {_sanitize_cell(pair.notes)}")
        out.append("")
        out.append(PRONOUNS_TABLE_HEADER)
        out.append(PRONOUNS_TABLE_SEP)
        sorted_recs = sorted(
            pair.records,
            key=lambda r: (_norm_key(r.speaker), _norm_key(r.listener), r.chapter, 1 if r.source == "manual" else 0),
        )
        for r in sorted_recs:
            cells = [
                str(r.chapter),
                "ai" if r.source == "ai" else "manual",
                _sanitize_cell(r.speaker),
                _sanitize_cell(r.listener),
                _sanitize_cell(r.speaker_self),
                _sanitize_cell(r.speaker_to_listener),
                _sanitize_cell(r.temporary_address),
                _sanitize_cell(r.emotional_tone),
            ]
            out.append("| " + " | ".join(cells) + " |")
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def collect_directions(
    pairs: List[PairBlock],
    resolver: Optional[NameResolver],
    before_chapter: int,
) -> List[Dict[str, Any]]:
    """Thu thập trạng thái xưng hô hiệu lực cho từng chiều trước/tại tập `before_chapter` (chống rò rỉ tương lai)."""
    results: List[Dict[str, Any]] = []
    for pair in pairs:
        by_dir: Dict[Tuple[str, str], List[PronounRecord]] = {}
        for r in pair.records:
            if before_chapter > 0:
                if r.chapter > before_chapter:
                    continue
                if r.chapter == before_chapter and r.source != "manual":
                    continue
            spk = resolver.resolve(r.speaker) if resolver else r.speaker
            lst = resolver.resolve(r.listener) if resolver else r.listener
            dk = (_norm_key(spk), _norm_key(lst))
            by_dir.setdefault(dk, []).append(
                PronounRecord(
                    chapter=r.chapter,
                    source=r.source,
                    speaker=spk,
                    listener=lst,
                    speaker_self=r.speaker_self,
                    speaker_to_listener=r.speaker_to_listener,
                    temporary_address=r.temporary_address,
                    emotional_tone=r.emotional_tone,
                )
            )
        for _, recs in by_dir.items():
            eff_self, eff_to, temp_addr, tone = resolve_direction(recs)
            if not eff_self and not eff_to and not temp_addr:
                continue
            latest_ch = max(r.chapter for r in recs)
            results.append({
                "pair_key": pair_key(pair.char_a, pair.char_b),
                "char_a": resolver.resolve(pair.char_a) if resolver else pair.char_a,
                "char_b": resolver.resolve(pair.char_b) if resolver else pair.char_b,
                "speaker": recs[-1].speaker,
                "listener": recs[-1].listener,
                "speaker_self": eff_self,
                "speaker_to_listener": eff_to,
                "temporary_address": temp_addr,
                "emotional_tone": tone,
                "locked": pair.locked,
                "status": pair.status,
                "relationship": pair.relationship,
                "notes": pair.notes,
                "latest_chapter": latest_ch,
            })
    return results


def _recompute_pair_records(pair: PairBlock, dk: Tuple[str, str], new_dir_recs: List[PronounRecord]) -> None:
    others = [r for r in pair.records if _direction_key(r) != dk]
    compressed = trim_timeline(compress_direction_keyframes(new_dir_recs), per_direction=15)
    pair.records = others + compressed


def update_pronouns_from_chapter(
    novel: NovelContext,
    chapter_num: int,
    updates: Dict[str, Any],
    resolver: Optional[NameResolver] = None,
    is_seed: bool = False,
) -> Dict[str, Any]:
    """Cập nhật Ma trận Xưng hô từ payload JSON [PRONOUN_UPDATES] của AI."""
    raw_pairs = updates.get("character_pairs") if isinstance(updates, dict) else None
    if not isinstance(raw_pairs, list) or not raw_pairs:
        return {"updated": 0, "lock_violations": [], "sudden_changes": []}

    pronouns_file = novel.glossary_dir / "pronouns.md"
    lock_violations: List[str] = []
    sudden_changes: List[str] = []
    updated = 0

    with glossary_write_lock:
        if resolver is None:
            resolver = NameResolver(novel.glossary_dir / "characters.md")

        existing_text = pronouns_file.read_text(encoding="utf-8", errors="ignore") if pronouns_file.exists() else ""
        pairs = parse_pronouns_md(existing_text)
        by_pkey: Dict[Tuple[str, str], PairBlock] = {
            pair_key(p.char_a, p.char_b): p for p in pairs
        }
        changed = False

        for item in raw_pairs:
            if not isinstance(item, dict):
                continue
            spk_raw = str(item.get("speaker") or "").strip()
            lst_raw = str(item.get("listener") or "").strip()
            if not spk_raw or not lst_raw:
                continue
            if resolver.is_group_or_placeholder(spk_raw) or resolver.is_group_or_placeholder(lst_raw):
                continue
            spk = resolver.resolve(spk_raw)
            lst = resolver.resolve(lst_raw)
            if not spk or not lst or _norm_key(spk) == _norm_key(lst):
                continue

            s_self = resolver.clean_pronoun_value(item.get("speaker_self", ""), spk, lst)
            s_to = resolver.clean_pronoun_value(item.get("speaker_to_listener", ""), spk, lst)
            temp_addr = _sanitize_cell(item.get("temporary_address", ""))
            if _norm_key(temp_addr) in _PLACEHOLDERS:
                temp_addr = ""
            rel_status = _sanitize_cell(item.get("relationship_status", ""))
            if _norm_key(rel_status) in _PLACEHOLDERS:
                rel_status = ""
            tone = _sanitize_cell(item.get("emotional_tone", ""))
            if _norm_key(tone) in _PLACEHOLDERS:
                tone = ""

            if not s_self and not s_to and not temp_addr:
                continue

            pk = pair_key(spk, lst)
            pair = by_pkey.get(pk)
            if pair is None:
                a_name, b_name = (spk, lst) if _norm_key(spk) <= _norm_key(lst) else (lst, spk)
                pair = PairBlock(
                    char_a=a_name,
                    char_b=b_name,
                    locked=False,
                    status="chờ_duyệt",
                    updated_at=f"Tập {chapter_num}",
                    relationship=rel_status,
                )
                by_pkey[pk] = pair
                pairs.append(pair)

            dk = (_norm_key(spk), _norm_key(lst))
            dir_recs = [r for r in pair.records if _direction_key(r) == dk]

            if pair.locked:
                if is_seed:
                    continue
                locked_self, locked_to, _, _ = resolve_direction(dir_recs)
                mismatch = []
                if s_self and locked_self and s_self.casefold() != locked_self.casefold():
                    mismatch.append(f"tự xưng '{s_self}' != khóa '{locked_self}'")
                if s_to and locked_to and s_to.casefold() != locked_to.casefold():
                    mismatch.append(f"gọi '{s_to}' != khóa '{locked_to}'")
                if mismatch:
                    lock_violations.append(f"🔒 {spk} → {lst}: " + ", ".join(mismatch))
                continue

            prior_recs = [r for r in dir_recs if r.chapter < chapter_num]
            prior_self, prior_to, _, _ = resolve_direction(prior_recs) if prior_recs else ("", "", "", "")
            eff_self = s_self or prior_self
            eff_to = s_to or prior_to
            if not is_seed and (prior_self or prior_to) and (eff_self, eff_to) != (prior_self, prior_to):
                pair.status = "chờ_duyệt"
                sudden_changes.append(
                    f"⚠️ {spk} → {lst} (Tập {chapter_num}): ({prior_self or '?'}/{prior_to or '?'}) → ({eff_self or '?'}/{eff_to or '?'})"
                )

            cleaned_dir_recs = [
                r for r in dir_recs if not (r.chapter == chapter_num and r.source == "ai")
            ]
            cleaned_dir_recs.append(
                PronounRecord(
                    chapter=chapter_num,
                    source="ai",
                    speaker=spk,
                    listener=lst,
                    speaker_self=s_self,
                    speaker_to_listener=s_to,
                    temporary_address=temp_addr,
                    emotional_tone=tone,
                )
            )
            _recompute_pair_records(pair, dk, cleaned_dir_recs)

            prev_ep = _parse_int_chapter(pair.updated_at) or 0
            if chapter_num >= prev_ep:
                pair.updated_at = f"Tập {chapter_num}"
            if rel_status and (not is_seed or chapter_num >= prev_ep or not pair.relationship):
                pair.relationship = rel_status

            changed = True
            updated += 1

        if changed:
            pronouns_file.parent.mkdir(parents=True, exist_ok=True)
            atomic_write_text(pronouns_file, render_pronouns_md(pairs), encoding="utf-8")

    return {
        "updated": updated,
        "lock_violations": lock_violations,
        "sudden_changes": sudden_changes,
    }


def canonicalize_pronouns_file(novel: NovelContext) -> int:
    """Chuẩn hóa & gộp các cặp bị tách tên trong glossary/pronouns.md theo NameResolver mới nhất."""
    pronouns_file = novel.glossary_dir / "pronouns.md"
    if not pronouns_file.exists():
        return 0

    merged_count = 0
    with glossary_write_lock:
        old_text = pronouns_file.read_text(encoding="utf-8", errors="ignore")
        pairs = parse_pronouns_md(old_text)
        if not pairs:
            return 0
        resolver = NameResolver(novel.glossary_dir / "characters.md")

        merged_map: Dict[Tuple[str, str], PairBlock] = {}
        ordered_keys: List[Tuple[str, str]] = []

        for pair in pairs:
            ca = resolver.resolve(pair.char_a)
            cb = resolver.resolve(pair.char_b)
            pk = pair_key(ca, cb)
            a_canon, b_canon = (ca, cb) if _norm_key(ca) <= _norm_key(cb) else (cb, ca)

            resolved_recs: List[PronounRecord] = []
            for r in pair.records:
                resolved_recs.append(
                    PronounRecord(
                        chapter=r.chapter,
                        source=r.source,
                        speaker=resolver.resolve(r.speaker),
                        listener=resolver.resolve(r.listener),
                        speaker_self=r.speaker_self,
                        speaker_to_listener=r.speaker_to_listener,
                        temporary_address=r.temporary_address,
                        emotional_tone=r.emotional_tone,
                    )
                )

            if pk not in merged_map:
                merged_map[pk] = PairBlock(
                    char_a=a_canon,
                    char_b=b_canon,
                    locked=pair.locked,
                    status=pair.status,
                    updated_at=pair.updated_at,
                    relationship=pair.relationship,
                    notes=pair.notes,
                    records=resolved_recs,
                )
                ordered_keys.append(pk)
            else:
                merged_count += 1
                target = merged_map[pk]
                target.locked = target.locked or pair.locked
                if pair.notes and pair.notes not in target.notes:
                    target.notes = (target.notes + " | " + pair.notes).strip(" |")
                if pair.relationship and not target.relationship:
                    target.relationship = pair.relationship
                prev_ep = _parse_int_chapter(target.updated_at) or 0
                cur_ep = _parse_int_chapter(pair.updated_at) or 0
                if cur_ep > prev_ep:
                    target.updated_at = pair.updated_at
                target.records.extend(resolved_recs)

        final_pairs: List[PairBlock] = []
        for pk in ordered_keys:
            p = merged_map[pk]
            by_dir: Dict[Tuple[str, str], List[PronounRecord]] = {}
            for r in p.records:
                by_dir.setdefault(_direction_key(r), []).append(r)
            new_recs: List[PronounRecord] = []
            for dk, recs in by_dir.items():
                new_recs.extend(trim_timeline(compress_direction_keyframes(recs), per_direction=15))
            p.records = new_recs
            final_pairs.append(p)

        new_text = render_pronouns_md(final_pairs)
        if new_text != old_text:
            atomic_write_text(pronouns_file, new_text, encoding="utf-8")

    return merged_count


def _name_in_context(name: str, ctx_lower: str) -> bool:
    nk = _norm_key(name)
    if len(nk) < 2 or not ctx_lower:
        return False
    if " " in nk:
        return nk in ctx_lower
    return bool(re.search(rf"(?<!\w){re.escape(nk)}(?!\w)", ctx_lower))


def format_pronoun_context(
    novel: NovelContext,
    raw_text: str,
    chapter_num: int = 0,
    recent_events: str = "",
    prev_tail: str = "",
    max_pairs: int = 12,
) -> str:
    """Lọc & định dạng khối ngữ cảnh xưng hô liên quan nhất cho chương đang dịch."""
    pronouns_file = novel.glossary_dir / "pronouns.md"
    if not pronouns_file.exists():
        return ""
    text = pronouns_file.read_text(encoding="utf-8", errors="ignore")
    pairs = parse_pronouns_md(text)
    if not pairs:
        return ""

    resolver = NameResolver(novel.glossary_dir / "characters.md")
    before_ep = chapter_num if chapter_num > 0 else 10**9
    directions = collect_directions(pairs, resolver, before_chapter=before_ep)
    if not directions:
        return ""

    if not recent_events and chapter_num > 0:
        try:
            from tools.src.services.smart_filter import extract_recent_events
            recent_events = extract_recent_events(novel, chapter_num=chapter_num, limit=2)
        except Exception:
            recent_events = ""

    raw_nfkc = _nfkc(raw_text)
    ctx_lower = _nfkc((recent_events or "") + "\n" + (prev_tail or "")).casefold()

    def _char_hits(char_name: str) -> Tuple[bool, bool]:
        entry = resolver.get_entry(char_name)
        is_narr = bool(entry and entry.is_narrator)
        if entry:
            for jp in entry.jp_names:
                jp_n = _nfkc(jp).strip()
                if len(jp_n) >= 2 and jp_n in raw_nfkc:
                    return True, is_narr
                for seg in split_jp_name_segments(jp_n):
                    if _norm_key(seg) not in resolver._ambiguous_keys and seg in raw_nfkc:
                        return True, is_narr
            for cand in [entry.canonical] + entry.aliases:
                if _name_in_context(cand, ctx_lower):
                    return True, is_narr
        elif _name_in_context(char_name, ctx_lower):
            return True, is_narr
        return False, is_narr

    grouped: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for d in directions:
        pk = d["pair_key"]
        g = grouped.get(pk)
        if g is None:
            ca, cb = d["char_a"], d["char_b"]
            a_hit, a_narr = _char_hits(ca)
            b_hit, b_narr = _char_hits(cb)
            match_count = (1 if a_hit else 0) + (1 if b_hit else 0)
            if (a_narr and b_hit) or (b_narr and a_hit):
                match_count = 2
            g = {
                "char_a": ca,
                "char_b": cb,
                "locked": d["locked"],
                "relationship": d["relationship"],
                "notes": d["notes"],
                "match_count": match_count,
                "is_narrator": a_narr or b_narr,
                "latest_chapter": d["latest_chapter"],
                "dirs": [],
            }
            grouped[pk] = g
        else:
            g["latest_chapter"] = max(g["latest_chapter"], d["latest_chapter"])
        g["dirs"].append(d)

    relevant = [g for g in grouped.values() if g["match_count"] > 0]
    if not relevant:
        return ""

    relevant.sort(
        key=lambda g: (
            g["match_count"],
            1 if g["locked"] else 0,
            1 if g["is_narrator"] else 0,
            g["latest_chapter"],
        ),
        reverse=True,
    )
    selected = relevant[:max_pairs]

    lines: List[str] = [
        "### 💬 MA TRẬN XƯNG HÔ HIỆN HÀNH (ƯU TIÊN TUÂN THỦ)",
        "- Mục có `🔒 ĐÃ KHÓA` bắt buộc ưu tiên cao nhất (kể cả nếu khác `xưng_hô_chi_tiết` cũ trong thẻ nhân vật).",
        "- Giữ xưng hô nền ổn định; tôn trọng `Ghi chú hoàn cảnh` (nếu có); `Tạm gọi` chỉ dùng cho cảm xúc nhất thời.",
        "",
    ]
    for g in selected:
        lock_tag = " [🔒 ĐÃ KHÓA]" if g["locked"] else ""
        rel_tag = f" *(Quan hệ: {g['relationship']})*" if g["relationship"] else ""
        lines.append(f"- **{g['char_a']} ↔ {g['char_b']}**{lock_tag}{rel_tag}")
        for d in g["dirs"]:
            parts = []
            if d["speaker_self"]:
                parts.append(f"tự xưng \"{d['speaker_self']}\"")
            if d["speaker_to_listener"]:
                parts.append(f"gọi \"{d['speaker_to_listener']}\"")
            if d["temporary_address"]:
                parts.append(f"tạm gọi \"{d['temporary_address']}\"")
            if d["emotional_tone"]:
                parts.append(f"giọng: {d['emotional_tone']}")
            lines.append(f"  - {d['speaker']} → {d['listener']}: " + " | ".join(parts))
        if g["notes"]:
            lines.append(f"  - Ghi chú hoàn cảnh: {g['notes']}")

    return "\n".join(lines).strip()


def _find_pair_index(
    pairs: List[PairBlock],
    char_a: str,
    char_b: str,
    resolver: Optional[NameResolver] = None,
) -> int:
    """Tìm chỉ số cặp trong danh sách theo tên gốc hoặc tên chuẩn đã resolve."""
    candidates = {pair_key(char_a, char_b)}
    if resolver:
        candidates.add(pair_key(resolver.resolve(char_a), resolver.resolve(char_b)))
    for i, p in enumerate(pairs):
        if pair_key(p.char_a, p.char_b) in candidates:
            return i
        if resolver and pair_key(resolver.resolve(p.char_a), resolver.resolve(p.char_b)) in candidates:
            return i
    return -1


def save_pronoun_pair(novel: NovelContext, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Tạo mới hoặc cập nhật cặp xưng hô từ UI (hỗ trợ đổi tên qua orig_char_a/orig_char_b, ép source='manual' cho dòng sửa/thêm)."""
    raw_a = _sanitize_cell(payload.get("char_a", ""))
    raw_b = _sanitize_cell(payload.get("char_b", ""))
    if not raw_a or not raw_b:
        return {"success": False, "error": "Thiếu tên hai nhân vật", "changed": False}

    pronouns_file = novel.glossary_dir / "pronouns.md"
    with glossary_write_lock:
        resolver = NameResolver(novel.glossary_dir / "characters.md")
        ca = resolver.resolve(raw_a) or raw_a
        cb = resolver.resolve(raw_b) or raw_b
        if _norm_key(ca) == _norm_key(cb):
            return {"success": False, "error": "Hai nhân vật trong cặp không được trùng nhau", "changed": False}

        old_text = pronouns_file.read_text(encoding="utf-8", errors="ignore") if pronouns_file.exists() else ""
        pairs = parse_pronouns_md(old_text)

        orig_a = _sanitize_cell(payload.get("orig_char_a", ""))
        orig_b = _sanitize_cell(payload.get("orig_char_b", ""))
        new_pk = pair_key(ca, cb)
        idx_new = _find_pair_index(pairs, ca, cb, resolver)
        idx_orig = _find_pair_index(pairs, orig_a, orig_b, resolver) if (orig_a and orig_b) else -1

        existing_pair: Optional[PairBlock] = None
        if idx_orig >= 0 and idx_orig != idx_new:
            existing_pair = pairs.pop(idx_orig)
            idx_new = _find_pair_index(pairs, ca, cb, resolver)
        if idx_new >= 0:
            existing_pair = pairs[idx_new]

        a_canon, b_canon = (ca, cb) if _norm_key(ca) <= _norm_key(cb) else (cb, ca)
        locked = bool(payload.get("locked", existing_pair.locked if existing_pair else False))
        status_in = _sanitize_cell(payload.get("status", ""))
        if not status_in:
            status_in = "đã_duyệt" if locked else (existing_pair.status if existing_pair else "đã_duyệt")
        relationship = _sanitize_cell(payload.get("relationship", existing_pair.relationship if existing_pair else ""))
        notes = _sanitize_cell(payload.get("notes", existing_pair.notes if existing_pair else ""))

        raw_records = payload.get("records")
        parsed_records: List[PronounRecord] = []
        if isinstance(raw_records, list):
            for row in raw_records:
                if not isinstance(row, dict):
                    continue
                ep = _parse_int_chapter(str(row.get("chapter", "")))
                if ep is None or ep <= 0:
                    continue
                spk_r = resolver.resolve(_sanitize_cell(row.get("speaker", "")))
                lst_r = resolver.resolve(_sanitize_cell(row.get("listener", "")))
                if not spk_r or not lst_r or _norm_key(spk_r) == _norm_key(lst_r):
                    continue
                raw_src = str(row.get("source") or "").strip().casefold()
                is_preserved_ai = raw_src == "ai" and not row.get("edited") and not row.get("is_new")
                src = "ai" if is_preserved_ai else "manual"
                parsed_records.append(
                    PronounRecord(
                        chapter=ep,
                        source=src,
                        speaker=spk_r,
                        listener=lst_r,
                        speaker_self=_sanitize_cell(row.get("speaker_self", "")),
                        speaker_to_listener=_sanitize_cell(row.get("speaker_to_listener", "")),
                        temporary_address=_sanitize_cell(row.get("temporary_address", "")),
                        emotional_tone=_sanitize_cell(row.get("emotional_tone", "")),
                    )
                )
        elif existing_pair:
            parsed_records = list(existing_pair.records)

        by_dir: Dict[Tuple[str, str], List[PronounRecord]] = {}
        for r in parsed_records:
            by_dir.setdefault(_direction_key(r), []).append(r)
        compressed_recs: List[PronounRecord] = []
        for _, recs in by_dir.items():
            compressed_recs.extend(trim_timeline(compress_direction_keyframes(recs), per_direction=15))

        max_ep = max((r.chapter for r in compressed_recs), default=0)
        updated_at = f"Tập {max_ep}" if max_ep > 0 else (existing_pair.updated_at if existing_pair else "")

        new_pair = PairBlock(
            char_a=a_canon,
            char_b=b_canon,
            locked=locked,
            status=status_in,
            updated_at=updated_at,
            relationship=relationship,
            notes=notes,
            records=compressed_recs,
        )
        if idx_new >= 0:
            pairs[idx_new] = new_pair
        else:
            pairs.append(new_pair)

        new_text = render_pronouns_md(pairs)
        changed = new_text != old_text
        if changed:
            pronouns_file.parent.mkdir(parents=True, exist_ok=True)
            atomic_write_text(pronouns_file, new_text, encoding="utf-8")

    return {"success": True, "changed": changed, "char_a": a_canon, "char_b": b_canon}


def toggle_pronoun_lock(
    novel: NovelContext,
    char_a: str,
    char_b: str,
    locked: Optional[bool] = None,
) -> Dict[str, Any]:
    """Bật/tắt khóa cặp xưng hô trong glossary/pronouns.md."""
    pronouns_file = novel.glossary_dir / "pronouns.md"
    if not pronouns_file.exists():
        return {"success": False, "error": "Chưa có file pronouns.md", "changed": False}

    with glossary_write_lock:
        old_text = pronouns_file.read_text(encoding="utf-8", errors="ignore")
        pairs = parse_pronouns_md(old_text)
        resolver = NameResolver(novel.glossary_dir / "characters.md")
        idx = _find_pair_index(pairs, char_a, char_b, resolver)
        if idx < 0:
            return {"success": False, "error": f"Không tìm thấy cặp {char_a} ↔ {char_b}", "changed": False}

        pair = pairs[idx]
        pair.locked = (not pair.locked) if locked is None else bool(locked)
        if pair.locked and pair.status == "chờ_duyệt":
            pair.status = "đã_duyệt"

        new_text = render_pronouns_md(pairs)
        changed = new_text != old_text
        if changed:
            atomic_write_text(pronouns_file, new_text, encoding="utf-8")

    return {"success": True, "locked": pair.locked, "status": pair.status, "changed": changed}


def approve_pronoun_pairs(
    novel: NovelContext,
    pairs_filter: Optional[List[Dict[str, str]]] = None,
    approve_all: bool = False,
) -> Dict[str, Any]:
    """Đánh dấu đã_duyệt cho cặp chỉ định hoặc toàn bộ cặp chờ_duyệt."""
    pronouns_file = novel.glossary_dir / "pronouns.md"
    if not pronouns_file.exists():
        return {"success": True, "approved": 0, "changed": False}

    with glossary_write_lock:
        old_text = pronouns_file.read_text(encoding="utf-8", errors="ignore")
        pairs = parse_pronouns_md(old_text)
        resolver = NameResolver(novel.glossary_dir / "characters.md")
        target_keys: Set[Tuple[str, str]] = set()
        if not approve_all and pairs_filter:
            for item in pairs_filter:
                ca = str(item.get("char_a") or "").strip()
                cb = str(item.get("char_b") or "").strip()
                if ca and cb:
                    target_keys.add(pair_key(ca, cb))
                    target_keys.add(pair_key(resolver.resolve(ca), resolver.resolve(cb)))

        approved = 0
        for p in pairs:
            pk_raw = pair_key(p.char_a, p.char_b)
            pk_res = pair_key(resolver.resolve(p.char_a), resolver.resolve(p.char_b))
            if approve_all or (pk_raw in target_keys) or (pk_res in target_keys):
                if p.status != "đã_duyệt":
                    p.status = "đã_duyệt"
                    approved += 1

        new_text = render_pronouns_md(pairs)
        changed = new_text != old_text
        if changed:
            atomic_write_text(pronouns_file, new_text, encoding="utf-8")

    return {"success": True, "approved": approved, "changed": changed}


def delete_pronoun_pair(novel: NovelContext, char_a: str, char_b: str) -> Dict[str, Any]:
    """Xóa một cặp xưng hô khỏi glossary/pronouns.md."""
    pronouns_file = novel.glossary_dir / "pronouns.md"
    if not pronouns_file.exists():
        return {"success": False, "error": "Chưa có file pronouns.md", "changed": False}

    with glossary_write_lock:
        old_text = pronouns_file.read_text(encoding="utf-8", errors="ignore")
        pairs = parse_pronouns_md(old_text)
        resolver = NameResolver(novel.glossary_dir / "characters.md")
        idx = _find_pair_index(pairs, char_a, char_b, resolver)
        if idx < 0:
            return {"success": False, "error": f"Không tìm thấy cặp {char_a} ↔ {char_b}", "changed": False}
        pairs.pop(idx)
        new_text = render_pronouns_md(pairs)
        changed = new_text != old_text
        if changed:
            atomic_write_text(pronouns_file, new_text, encoding="utf-8")

    return {"success": True, "deleted": True, "changed": changed}


def build_pronoun_seed_prompts(
    novel: NovelContext,
    chapter_num: int,
    raw_text: str,
    translated_text: str,
) -> Tuple[str, str]:
    """Dựng cặp System/User Prompt trích xuất xưng hô song ngữ raw ↔ translated cho 1 tập đã dịch."""
    resolver = NameResolver(novel.glossary_dir / "characters.md")
    char_lines = []
    for e in resolver.entries[:80]:
        jp_hint = f" ({', '.join(e.jp_names[:2])})" if e.jp_names else ""
        alias_hint = f" | bí_danh: {', '.join(e.aliases[:4])}" if e.aliases else ""
        char_lines.append(f"- {e.canonical}{jp_hint}{alias_hint}")
    char_block = "\n".join(char_lines) if char_lines else "(Chưa có nhân vật trong characters.md)"

    sys_prompt = (
        "Bạn là chuyên gia phân tích ngữ nghĩa và đại từ xưng hô tiếng Việt trong bản dịch Light Novel.\n"
        "Nhiệm vụ: Đọc bản gốc tiếng Nhật (RAW) và bản dịch tiếng Việt tương ứng để trích xuất chính xác các cặp xưng hô trực tiếp giữa hai nhân vật cụ thể.\n"
        "CHỈ trả về duy nhất 1 khối JSON hợp lệ dạng:\n"
        '{"character_pairs": [{"speaker": "Tên chuẩn người nói", "listener": "Tên chuẩn người nghe", "speaker_self": "tự xưng", "speaker_to_listener": "gọi đối phương", "temporary_address": "", "relationship_status": "quan hệ ngắn", "emotional_tone": "giọng điệu"}]}\n'
        "Quy tắc bắt buộc:\n"
        "1. Ưu tiên dùng đúng Tên chuẩn trong danh sách nhân vật cung cấp.\n"
        "2. Tách riêng 2 chiều A → B và B → A.\n"
        "3. TUYỆT ĐỐI KHÔNG điền tên riêng/bí danh nhân vật vào `speaker_self` hay `speaker_to_listener` (để \"\" nếu không có đại từ hợp lệ; chấp nhận danh xưng độc lập như tiểu thư, sư phụ, đại nhân).\n"
        "4. Bỏ qua đoạn kể chuyện thuần túy hoặc đám đông; trả {\"character_pairs\": []} nếu không có hội thoại."
    )
    user_prompt = (
        f"## DANH SÁCH NHÂN VẬT CHUẨN\n{char_block}\n\n"
        f"## BẢN GỐC TIẾNG NHẬT (TẬP {chapter_num})\n{raw_text[:12000]}\n\n"
        f"## BẢN DỊCH TIẾNG VIỆT (TẬP {chapter_num})\n{translated_text[:12000]}"
    )
    return sys_prompt, user_prompt


def apply_pronoun_seed_reply(
    novel: NovelContext,
    chapter_num: int,
    ai_reply: str,
) -> Dict[str, Any]:
    """Parse JSON kết quả seed chương cũ và cập nhật vào pronouns.md (chế độ is_seed=True)."""
    parsed = parse_complete_json_object(ai_reply or "", required_keys=("character_pairs",))
    if parsed is None:
        return {"parsed": False, "updated": 0, "lock_violations": [], "sudden_changes": []}
    res = update_pronouns_from_chapter(novel, chapter_num, parsed, is_seed=True)
    return {"parsed": True, **res}
