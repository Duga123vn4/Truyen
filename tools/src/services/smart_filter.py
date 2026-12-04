# -*- coding: utf-8 -*-
"""
Bộ lọc Glossary Thông Minh (Smart Glossary Filter V2):
- Trích xuất nhân vật (kể cả tên gốc Kanji/Katakana trong ngoặc đơn), thuật ngữ và phe phái khớp với chương
- Lọc chéo qua tóm tắt 2 tập liền kề từ events.md để không bỏ sót nhân vật
- Đính kèm ngữ cảnh 2 tập gần nhất và danh sách 『...』 đang hoạt động (30 tập gần nhất)
"""
import re
from typing import Tuple, List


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


def _filter_section(text_lower: str, section_ctx: str, always_keep_markers: Tuple[str, ...]) -> str:
    """Lọc các block markdown thực sự có từ khóa xuất hiện trong text_lower."""
    if not section_ctx.strip():
        return ""
    blocks = re.split(r'\n(?=## |\n---|\n### )', section_ctx)
    relevant = []
    for blk in blocks:
        s = blk.strip()
        if not s:
            continue
        s_lower = s.lower()
        if any(marker in s_lower for marker in always_keep_markers):
            relevant.append(s)
            continue
        kws = _extract_keywords_from_block(blk)
        if any(kw in text_lower for kw in kws):
            relevant.append(s)
    return "\n\n---\n\n".join(relevant)


def extract_relevant_glossary(chapter_text: str, characters_ctx: str, terms_ctx: str) -> Tuple[str, str]:
    """Lọc các mục trong characters.md và terms.md thực sự xuất hiện trong nội dung chương."""
    text_lower = chapter_text.lower()
    relevant_chars = _filter_section(text_lower, characters_ctx, ("nhân vật chính", "nam chính", "ma trận xưng hô"))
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


def _extract_recent_active_terms(novel, max_recent_chapters: int = 30) -> List[str]:
    """Thu thập các thuật ngữ 『...』 đang hoạt động trong N tập dịch gần nhất (tránh nhồi >1000 từ cũ)."""
    if not hasattr(novel, "list_translated_chapters"):
        return []
    trans = novel.list_translated_chapters()
    if not trans:
        return []

    recent_files = trans[-max_recent_chapters:]
    seen = set()
    active_terms = []
    for _, fpath in reversed(recent_files):
        try:
            content = fpath.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        for m in re.findall(r'『([^』]{2,40})』', content):
            clean = m.strip()
            low = clean.lower()
            if clean and low not in seen:
                seen.add(low)
                active_terms.append(f"『{clean}』")
                if len(active_terms) >= 120:
                    return active_terms
    return active_terms


def extract_previous_chapter_tail(novel, chapter_num: int = 0, max_lines: int = 5) -> str:
    """Lấy vài dòng cuối bản dịch của tập liền trước để nối mạch thoại và xưng hô."""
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
        lines = [ln.strip() for ln in prev_path.read_text(encoding="utf-8", errors="ignore").splitlines() if ln.strip() and not ln.strip().startswith("#")]
    except Exception:
        return ""
    if not lines:
        return ""
    tail = "\n".join(lines[-max_lines:])
    return f"[Cuối Tập {prev_ep}]\n{tail}"


def build_smart_canon_context(novel, chapter_text: str, chapter_num: int = 0) -> str:
    """Xây dựng ngữ cảnh Canon thông minh gọn nhẹ: Nhân vật, Thuật ngữ, Phe phái, 2 tập liền kề, đoạn cuối tập trước và thuật ngữ đang hoạt động."""
    recent_events = extract_recent_events(novel, chapter_num=chapter_num, limit=2)
    prev_tail = extract_previous_chapter_tail(novel, chapter_num=chapter_num, max_lines=5)
    # Lọc chéo trên cả raw tiếng Nhật VÀ tóm tắt 2 tập liền kề (tiếng Việt)
    combined_match_lower = (chapter_text + "\n" + recent_events).lower()

    chars_ctx = novel.get_characters_text()
    terms_ctx = novel.get_terms_text()
    factions_file = novel.glossary_dir / "factions_orgs.md"
    factions_ctx = factions_file.read_text(encoding="utf-8") if factions_file.exists() else ""

    filtered_chars = _filter_section(
        combined_match_lower,
        chars_ctx,
        ("nhân vật chính", "nam chính", "ma trận xưng hô", "[char-001]", "[char-002]")
    )
    filtered_terms = _filter_section(combined_match_lower, terms_ctx, ("quy tắc", "hướng dẫn"))
    filtered_factions = _filter_section(combined_match_lower, factions_ctx, ("quy tắc", "hướng dẫn"))

    parts = []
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

    # Chỉ bổ sung danh sách 『...』 xuất hiện trong 30 tập gần nhất (tối đa ~120 thuật ngữ, ~2-3 KB thay vì 27 KB)
    already_included = (filtered_chars + "\n" + filtered_terms + "\n" + filtered_factions).lower()
    active_terms = [t for t in _extract_recent_active_terms(novel, max_recent_chapters=30) if t.lower() not in already_included]
    if active_terms:
        parts.append("--- THUẬT NGỮ CHUẨN ĐANG HOẠT ĐỘNG (GIỮ ĐÚNG TÊN KHI GẶP) ---\n" + ", ".join(active_terms))

    return "\n\n".join(parts)
