# -*- coding: utf-8 -*-
"""
Bộ lọc Glossary Thông Minh (Smart Glossary Filter V2):
- Trích xuất nhân vật (kể cả tên gốc Kanji/Katakana trong ngoặc đơn), thuật ngữ và phe phái khớp với chương
- Lọc chéo qua tóm tắt 2 tập liền kề từ events.md để không bỏ sót nhân vật
- Đính kèm ngữ cảnh 2 tập gần nhất và danh sách 『...』 đang hoạt động (30 tập gần nhất)
"""
import re
import unicodedata
from typing import Tuple, List, Optional


def _extract_keywords_from_block(block: str) -> List[str]:
    """Trích xuất các từ khóa (tên tiếng Việt, tiếng Nhật Kanji/Katakana, Romaji, biệt danh) từ 1 block markdown."""
    keywords = []
    lines = block.strip().splitlines()
    if not lines:
        return keywords

    first_line = lines[0]
    bracket_content = re.findall(r'[『「\("“](.*?)[』」\)"”]', first_line)
    keywords.extend(bracket_content)

    clean_header = re.sub(r'#+|\[.*?\]|\(.*?\)', '', first_line).strip().strip('『』')
    if clean_header:
        keywords.append(clean_header)

    for line in lines[1:]:
        if ":" in line or "：" in line:
            parts = re.split(r'[:：]', line, maxsplit=1)
            if len(parts) == 2:
                key_name = parts[0].lower()
                # Chỉ trích xuất từ khóa từ các trường tên/bí danh/thiên chức để tránh nhiễu mô tả dài
                if not any(k in key_name for k in ("tên", "bí_danh", "alias", "thiên_chức", "biệt_danh")):
                    continue
                val = parts[1].strip()
                # Giữ cả phần trong ngoặc đơn (chứa Kanji/Katakana gốc) trước khi tách dấu phân cách
                paren_items = re.findall(r'\(([^)]+)\)', val)
                for pi in paren_items:
                    for sub in re.split(r'[,/|;、]', pi):
                        s = sub.strip().strip('『』*')
                        if len(s) >= 2:
                            keywords.append(s)
                val_no_paren = re.sub(r'\(.*?\)', '', val)
                for sv in re.split(r'[,/|;、]', val_no_paren):
                    sv_clean = re.sub(r'\*+|\[.*?\]', '', sv).strip().strip('『』')
                    if len(sv_clean) >= 2:
                        keywords.append(sv_clean)

    final_kw = []
    for kw in keywords:
        kw_clean = kw.strip()
        if len(kw_clean) >= 2 and not kw_clean.startswith("http"):
            final_kw.append(kw_clean.lower())
    return list(set(final_kw))


_PROMPT_SKIP_PREFIXES = (
    "- **id:**",
    "- **loại:**",
    "- **tên_romaji:**",
    "- **canon:**",
    "- **độ_tin_cậy:**",
    "- **khóa_bảo_vệ:**",
    "- **nguồn:**",
    "- **trạng_thái:** đã xác nhận",
)


_ANY_JP_RE = re.compile(r'[\u3040-\u309F\u30A0-\u30FF\u4E00-\u9FAF]')
_DEFAULT_SPEECH_HINTS = ("độc thoại", "mặc định", "bạn thân", "kẻ thù", "hiện tại", "bình thường", "chung")


def _extract_name_tokens_from_card(block: str) -> List[str]:
    tokens: List[str] = []
    for ln in block.splitlines():
        low = ln.strip().lower()
        if ln.strip().startswith("## ") or low.startswith(("- **tên_chuẩn:**", "- **bí_danh:**")):
            body = re.sub(r'^##\s*\[[^\]]+\]', '', ln) if ln.strip().startswith("## ") else ln.split(":", 1)[1]
            body = re.sub(r'\(.*?\)', '', body)
            for w in re.findall(r'[\wÀ-ỹ-]+', body.lower()):
                w = w.strip('-')
                if len(w) >= 3 and w not in ("tên", "chuẩn", "danh", "thế", "giới", "nhóm"):
                    tokens.append(w)
    return list(dict.fromkeys(tokens))


def _filter_speech_branches(val: str, other_tokens: List[str]) -> str:
    branches = [b.strip() for b in val.split("|") if b.strip()]
    if len(branches) <= 1 or not other_tokens:
        return val
    kept = []
    for br in branches:
        head = br.split(":", 1)[0].lower() if ":" in br else br.lower()
        if any(h in head for h in _DEFAULT_SPEECH_HINTS) or any(
            re.search(rf'(?<!\w){re.escape(tok)}(?!\w)', head) for tok in other_tokens
        ):
            kept.append(br)
    return " | ".join(kept) if kept else branches[0]


def _compact_card_for_prompt(block: str, active_char_tokens: Optional[List[str]] = None) -> str:
    """Loại bỏ trường quản trị thừa, khử lặp tiêu đề JP khi đã có tên_gốc và lọc nhánh xưng hô theo nhân vật có mặt."""
    lines = block.splitlines()
    has_ten_goc_jp = any(
        ln.strip().lower().startswith(("- **tên_gốc:**", "- **tên_gốc_jp:**")) and _ANY_JP_RE.search(ln)
        for ln in lines[1:]
    )
    other_tokens: List[str] = []
    if active_char_tokens is not None:
        self_tokens = set(_extract_name_tokens_from_card(block))
        other_tokens = [t for t in active_char_tokens if t not in self_tokens]

    kept = []
    for idx, line in enumerate(lines):
        low = line.strip().lower()
        if any(low.startswith(p) for p in _PROMPT_SKIP_PREFIXES):
            continue
        if idx == 0 and has_ten_goc_jp:
            line = re.sub(r'\s*\([^)]*[\u3040-\u309F\u30A0-\u30FF\u4E00-\u9FAF][^)]*\)', '', line).rstrip()
        elif low.startswith("- **xưng_hô_chi_tiết:**") and other_tokens and ":**" in line:
            prefix, val = line.split(":**", 1)
            filtered_val = _filter_speech_branches(val.strip(), other_tokens)
            line = f"{prefix}:** {filtered_val}"
        kept.append(line)
    return "\n".join(kept).strip()


def _kw_in_text(kw: str, text_lower_nfkc: str) -> bool:
    kw_norm = unicodedata.normalize("NFKC", kw).lower()
    if _ANY_JP_RE.search(kw_norm):
        return kw_norm in text_lower_nfkc
    return bool(re.search(rf'(?<!\w){re.escape(kw_norm)}(?!\w)', text_lower_nfkc))


def _select_matching_blocks(
    text_lower: str,
    section_ctx: str,
    always_keep_markers: Tuple[str, ...],
    is_characters: bool = False,
) -> List[str]:
    if not section_ctx.strip():
        return []
    text_norm = unicodedata.normalize("NFKC", text_lower)
    blocks = re.split(r'\n(?=## |\n---|\n### )', section_ctx)

    # Lượt 1 (riêng characters.md): đếm số thẻ sở hữu mỗi mảnh JP tách bởi ・ để lọc mảnh họ trùng (ambiguous_segments)
    ambiguous_segments: set = set()
    block_extra_jp: dict = {}
    if is_characters:
        from tools.src.services.pronoun_memory import _extract_jp_variants, split_jp_name_segments
        seg_owners: dict = {}
        for idx, blk in enumerate(blocks):
            if not blk.strip().startswith("## "):
                continue
            segs_for_blk: List[str] = []
            for ln in blk.splitlines():
                if ln.strip().startswith("## "):
                    m_h = re.search(r'[（(]([^()（）]+)[)）]\s*$', ln)
                    if m_h:
                        for jv in _extract_jp_variants(m_h.group(1)):
                            segs_for_blk.extend(split_jp_name_segments(jv))
                elif ln.strip().lower().startswith(("- **tên_gốc:**", "- **tên_gốc_jp:**")):
                    val = ln.split(":**", 1)[1] if ":**" in ln else ln.split(":", 1)[1]
                    for jv in _extract_jp_variants(val):
                        segs_for_blk.extend(split_jp_name_segments(jv))
            uniq_segs = list(dict.fromkeys(s.lower() for s in segs_for_blk if len(s) >= 2))
            block_extra_jp[idx] = uniq_segs
            for sg in uniq_segs:
                seg_owners[sg] = seg_owners.get(sg, 0) + 1
        ambiguous_segments = {sg for sg, cnt in seg_owners.items() if cnt >= 2}

    matched: List[str] = []
    for idx, blk in enumerate(blocks):
        s = blk.strip()
        if not s:
            continue
        s_lower = s.lower()
        if any(marker in s_lower for marker in always_keep_markers):
            matched.append(s)
            continue
        kws = _extract_keywords_from_block(blk)
        if is_characters and idx in block_extra_jp:
            for sg in block_extra_jp[idx]:
                if sg not in ambiguous_segments and sg not in kws:
                    kws.append(sg)
        if any(_kw_in_text(kw, text_norm) for kw in kws):
            matched.append(s)
    return matched


def _filter_section(text_lower: str, section_ctx: str, always_keep_markers: Tuple[str, ...], is_characters: bool = False) -> str:
    """Lọc các block markdown thực sự có từ khóa xuất hiện trong text_lower và rút gọn metadata thừa."""
    matched = _select_matching_blocks(text_lower, section_ctx, always_keep_markers, is_characters=is_characters)
    return "\n\n---\n\n".join(r for r in (_compact_card_for_prompt(s) for s in matched) if r)


def extract_relevant_glossary(chapter_text: str, characters_ctx: str, terms_ctx: str) -> Tuple[str, str]:
    """Lọc các mục trong characters.md và terms.md thực sự xuất hiện trong nội dung chương."""
    text_lower = chapter_text.lower()
    relevant_chars = _filter_section(text_lower, characters_ctx, ("nhân vật chính", "nam chính", "ma trận xưng hô"), is_characters=True)
    relevant_terms = _filter_section(text_lower, terms_ctx, ("quy tắc", "hướng dẫn"))
    return (relevant_chars, relevant_terms)


def extract_recent_events(novel, chapter_num: int = 0, limit: int = 2) -> str:
    """Lấy tóm tắt 2 tập liền kề gần nhất (< chapter_num) từ glossary/events.md."""
    events_file = novel.glossary_dir / "events.md"
    if not events_file.exists():
        return ""

    text = events_file.read_text(encoding="utf-8", errors="ignore")
    blocks = re.split(r'\n(?=###\s*Tập\s+\d+)', text)
    parsed = []
    for blk in blocks:
        m = re.match(r'^\s*###\s*Tập\s+(\d+)\s*:?', blk)
        if m:
            ep = int(m.group(1))
            if chapter_num <= 0 or ep < chapter_num:
                parsed.append((ep, blk.strip()))

    if not parsed:
        return ""

    parsed.sort(key=lambda x: x[0])
    recent = [b for _, b in parsed[-limit:]]
    return "\n\n".join(recent)


def _extract_recent_active_terms(novel, max_recent_chapters: int = 5, chapter_num: int = 0, limit: int = 30) -> List[str]:
    """Thu thập tối đa ~30 thuật ngữ 『...』 sạch trong 5 tập liền trước (< chapter_num) để giữ tên gọi đồng bộ."""
    if not hasattr(novel, "list_translated_chapters"):
        return []
    trans = novel.list_translated_chapters()
    if not trans:
        return []

    eligible = [(ep, p) for ep, p in trans if chapter_num <= 0 or ep < chapter_num]
    if not eligible:
        return []

    from tools.src.services.reorganize_glossary import is_noise_term
    recent_files = eligible[-max_recent_chapters:]
    seen = set()
    active_terms = []
    for _, fpath in reversed(recent_files):
        try:
            content = fpath.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        for m in re.findall(r'『([^』]{2,40})』', content):
            clean = m.strip()
            words = clean.split()
            if is_noise_term(clean) or len(words) > 5:
                continue
            if len(words) == 1 and clean.islower():
                continue
            low = clean.lower()
            if clean and low not in seen:
                seen.add(low)
                active_terms.append(f"『{clean}』")
                if len(active_terms) >= limit:
                    return active_terms
    return active_terms


_SCENE_DIVIDER_RE = re.compile(r'^[\*\-=_~◇◆・\s]{2,}$')


def _is_scene_divider(line: str) -> bool:
    return bool(_SCENE_DIVIDER_RE.match(line.strip()))


def extract_previous_chapter_tail(
    novel,
    chapter_num: int = 0,
    max_lines: int = 10,
    max_chars: int = 800,
    hard_max_chars: int = 1000,
) -> str:
    """Lấy đoạn cuối tập liền trước theo ranh giới cảnh, ngưỡng ký tự và trọn lượt thoại."""
    if not hasattr(novel, "list_translated_chapters"):
        return ""
    trans = novel.list_translated_chapters()
    if not trans:
        return ""

    prev_candidates = [(ep, p) for ep, p in trans if chapter_num <= 0 or ep < chapter_num]
    if not prev_candidates:
        return ""
    prev_ep, prev_path = max(prev_candidates, key=lambda x: x[0])
    try:
        lines = [
            ln.strip()
            for ln in prev_path.read_text(encoding="utf-8", errors="ignore").splitlines()
            if ln.strip() and not ln.strip().startswith("#")
        ]
    except Exception:
        return ""

    while lines and _is_scene_divider(lines[-1]):
        lines.pop()
    if not lines:
        return ""

    selected = []
    total_chars = 0
    idx = len(lines) - 1
    while idx >= 0 and len(selected) < max_lines:
        ln = lines[idx]
        if _is_scene_divider(ln):
            # Nếu phần sau dấu chuyển cảnh đã đủ ngữ cảnh (>=2 dòng hoặc >=180 ký tự), dừng gọn tại đây
            if len(selected) >= 2 or total_chars >= 180:
                break
            idx -= 1
            continue
        ln_len = len(ln)
        if selected and (total_chars + ln_len > max_chars):
            break
        selected.append(ln)
        total_chars += ln_len + 1
        idx -= 1

    # Không cắt ngang đầu lượt thoại: nếu dòng đầu là lời thoại, lùi thêm tối đa 2 dòng lấy câu dẫn
    extra_pulls = 0
    while (
        idx >= 0
        and extra_pulls < 2
        and selected
        and selected[-1].lstrip().startswith(("“", "「", "\""))
        and not _is_scene_divider(lines[idx])
        and total_chars + len(lines[idx]) <= hard_max_chars
    ):
        selected.append(lines[idx])
        total_chars += len(lines[idx]) + 1
        idx -= 1
        extra_pulls += 1

    selected.reverse()
    tail = "\n".join(selected)
    return f"[Cuối Tập {prev_ep}]\n{tail}"


def build_smart_canon_context(novel, chapter_text: str, chapter_num: int = 0) -> str:
    """Xây dựng ngữ cảnh Canon thông minh gọn nhẹ: Nhân vật, Thuật ngữ, Phe phái, 2 tập liền kề, đoạn cuối tập trước và thuật ngữ đang hoạt động."""
    recent_events = extract_recent_events(novel, chapter_num=chapter_num, limit=2)
    prev_tail = extract_previous_chapter_tail(novel, chapter_num=chapter_num, max_lines=10)
    # Lọc chéo nhân vật trên raw tiếng Nhật + tóm tắt 2 tập liền kề + đoạn cuối tập trước
    combined_match_lower = (chapter_text + "\n" + recent_events + "\n" + prev_tail).lower()
    raw_lower = chapter_text.lower()

    chars_ctx = novel.get_characters_text()
    terms_ctx = novel.get_terms_text()
    factions_file = novel.glossary_dir / "factions_orgs.md"
    factions_ctx = factions_file.read_text(encoding="utf-8") if factions_file.exists() else ""

    char_blocks = _select_matching_blocks(
        combined_match_lower,
        chars_ctx,
        ("nhân vật chính", "nam chính", "ma trận xưng hô", "[char-001]", "[char-002]"),
        is_characters=True,
    )
    active_char_tokens: List[str] = []
    for cb in char_blocks:
        active_char_tokens.extend(_extract_name_tokens_from_card(cb))
    active_char_tokens = list(dict.fromkeys(active_char_tokens))
    filtered_chars = "\n\n---\n\n".join(
        r for r in (_compact_card_for_prompt(cb, active_char_tokens) for cb in char_blocks) if r
    )
    filtered_terms = _filter_section(raw_lower, terms_ctx, ())
    if len(factions_ctx) <= 6000:
        filtered_factions = _filter_section(combined_match_lower, factions_ctx, ("[faction-", "[org-"))
    else:
        filtered_factions = _filter_section(combined_match_lower, factions_ctx, ())

    parts = []
    arc_file = novel.glossary_dir / "arc_summary.md"
    if arc_file.exists():
        arc_txt = arc_file.read_text(encoding="utf-8", errors="ignore").strip()
        if arc_txt:
            parts.append(f"--- BỐI CẢNH ARC HIỆN TẠI (MẠCH DÀI HẠN) ---\n{arc_txt}")
    if recent_events:
        parts.append(f"--- DIỄN BIẾN 2 TẬP GẦN NHẤT (NGỮ CẢNH LIỀN KỀ) ---\n{recent_events}")
    if prev_tail:
        parts.append(f"--- ĐOẠN CUỐI TẬP TRƯỚC (NỐI MẠCH THOẠI & XƯNG HÔ) ---\n{prev_tail}")
    if filtered_chars:
        parts.append(f"--- TỪ ĐIỂN NHÂN VẬT & XƯNG HÔ ---\n{filtered_chars}")
    if filtered_terms:
        parts.append(f"--- TỪ ĐIỂN THUẬT NGỮ & KỸ NĂNG ---\n{filtered_terms}")
    if filtered_factions:
        parts.append(f"--- PHE PHÁI & TỔ CHỨC ---\n{filtered_factions}")

    # Chỉ bổ sung tối đa ~30 thuật ngữ 『...』 sạch trong 5 tập liền trước (< chapter_num)
    already_included = (filtered_chars + "\n" + filtered_terms + "\n" + filtered_factions).lower()
    active_terms = [
        t for t in _extract_recent_active_terms(novel, max_recent_chapters=5, chapter_num=chapter_num, limit=30)
        if t.lower() not in already_included
    ]
    if active_terms:
        parts.append(
            "--- THUẬT NGỮ CHUẨN ĐANG HOẠT ĐỘNG (CHỈ DÙNG KHI KHỚP ĐÚNG NGHĨA GỐC, KHÔNG TỰ GÁN CHO TỪ NGẮN HƠN) ---\n"
            + ", ".join(active_terms)
        )

    return "\n\n".join(parts)
