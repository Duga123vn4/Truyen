# -*- coding: utf-8 -*-
"""
Dịch vụ Quy Hoạch & Tối Ưu Hóa Glossary (Glossary Reorganizer V3.5)
- Lọc từ rác, trùng lặp trong terms.md
- Định dạng lại thẻ gọn nhẹ Compact Card (2-3 dòng thay vì 15 dòng)
- Phân luồng các phe phái sang factions_orgs.md
- Tự động tái tạo ENTITY_INDEX.md chính xác 100%
"""
import re
from pathlib import Path
from typing import Dict, List, Set, Tuple
from tools.src.core.safe_io import atomic_write_text

NOISE_WORDS = {
    "đối thoại", "xóa", "sửa", "hệ thống", "thông báo", "xe", "người", "tập", "chương",
    "bản dịch", "raw", "chuẩn hóa", "ghi chú", "tác giả", "dịch giả", "mô tả",
    "ống phun", "bình thường", "không", "có", "được", "bị", "phải", "này", "kìa",
    "xin chào", "cảm ơn", "tài khoản", "giao diện", "nhật ký",
    # Từ phổ thông / khái niệm chung hay bị bọc 『...』 trong raw/dịch
    "sức mạnh", "ma lực", "ma pháp", "ma thuật", "phép thuật", "kỵ sĩ", "kị sĩ",
    "vương", "chú ấn", "hội tụ", "bảo vệ", "tấn công", "phòng thủ", "chiến đấu",
    "hành động", "trạng thái", "cấp độ", "kỹ năng", "vật phẩm", "quái vật",
    "hồi phục", "tăng cường", "bùng nổ", "chú thuật", "thiên chức", "linh hồn",
    "năng lượng", "tốc độ", "sức bền", "thể lực", "trí lực", "may mắn",
    "sinh mệnh", "tử vong", "hắc ám", "ánh sáng", "bóng tối", "chiến binh",
    "kiếm sĩ", "pháp sư", "xạ thủ", "đạo tặc", "linh thú", "thức tỉnh",
    "hiền giả", "thánh nữ", "thợ săn", "người hầu", "sứ giả",
    "nguy hiểm", "an toàn", "thất bại", "thành công", "chiến thắng", "kết thúc",
    "bắt đầu", "chuẩn bị", "mục tiêu", "kẻ thù", "đồng minh", "đồng đội",
    "chỉ huy", "hiệu ứng", "kích hoạt", "tiêu hao", "giới hạn", "tối đa",
}

def is_noise_term(term: str) -> bool:
    t_raw = term.strip()
    t_clean = t_raw.lower()
    if len(t_clean) < 2 or len(t_clean) > 40:
        return True
    if any(ch in t_raw for ch in ("...", "…", "!", "?", "~", "—", "―", "♪", "\"", "“", "”")):
        return True
    if t_clean in NOISE_WORDS:
        return True
    if t_clean.isdigit():
        return True
    # Bỏ các mảnh câu kiểu "...này" hoặc bắt đầu bằng dấu chấm/gạch
    if t_clean.startswith((".", "-", "_", ",")):
        return True
    return False

def reorganize_novel_glossary(novel_folder: Path) -> Dict[str, int]:
    glossary_dir = novel_folder / "glossary"
    if not glossary_dir.exists():
        return {"error": 1}

    terms_file = glossary_dir / "terms.md"
    factions_file = glossary_dir / "factions_orgs.md"
    chars_file = glossary_dir / "characters.md"

    # Read existing content
    terms_text = terms_file.read_text(encoding="utf-8") if terms_file.exists() else ""
    factions_text = factions_file.read_text(encoding="utf-8") if factions_file.exists() else ""
    chars_text = chars_file.read_text(encoding="utf-8") if chars_file.exists() else ""

    seen_names = set()

    # Pre-populate seen_names from characters.md and factions_orgs.md to avoid duplication
    for m in re.finditer(r'『([^』]+)』', chars_text + factions_text):
        seen_names.add(m.group(1).strip().lower())

    cards = [c for c in re.split(r'(?=^## \[)', terms_text, flags=re.M) if c.strip().startswith("## [")]
    
    skill_list = []
    item_list = []
    faction_list = []
    place_list = []
    term_list = []
    monster_list = []

    for card in cards:
        m = re.search(r'##\s*\[([^\]]+)\]\s*『([^』]+)』\s*(?:\(([^)]+)\))?', card)
        if not m:
            continue
        tag = m.group(1).strip()
        name = m.group(2).strip()
        raw = (m.group(3) or "").strip()

        if is_noise_term(name):
            continue

        name_lower = name.lower()
        if name_lower == "alfa":
            name = "Alpha"
            name_lower = "alpha"
        if name_lower in seen_names:
            continue
        seen_names.add(name_lower)

        # Extract optional fields if available
        desc = ""
        m_desc = re.search(r'-\s*\*\*mô_tả:\*\*\s*(.*)', card)
        if m_desc:
            desc = m_desc.group(1).strip()
            if "phát hiện tự động" in desc:
                desc = ""

        jp_raw = ""
        m_jp = re.search(r'-\s*\*\*tên_gốc(?:_jp)?:\*\*\s*(.*)', card)
        if m_jp:
            jp_raw = m_jp.group(1).strip()

        forbidden = ""
        m_forb = re.search(r'-\s*\*\*tránh_dịch_thành:\*\*\s*(.*)', card)
        if m_forb:
            forbidden = m_forb.group(1).strip()

        # Route by tag or keyword
        tag_upper = tag.upper()
        entry = (tag, name, raw, desc, jp_raw, forbidden)
        if "FACTION" in tag_upper or any(k in name_lower for k in ["giáo hội", "đoàn", "hiệp hội", "liên minh", "đế quốc", "vương quốc", "bang"]):
            faction_list.append(entry)
        elif "SKILL" in tag_upper:
            skill_list.append(entry)
        elif "ITEM" in tag_upper:
            item_list.append(entry)
        elif "MONSTER" in tag_upper:
            monster_list.append(entry)
        elif "PLACE" in tag_upper:
            place_list.append(entry)
        else:
            term_list.append(entry)

    # Re-build clean compact terms.md
    new_terms_lines = [
        "# ⚔️ THUẬT NGỮ, KỸ NĂNG, VẬT PHẨM & QUÁI VẬT (CANON V3.5)",
        f"> **Bộ truyện:** {novel_folder.name}",
        "> **Quy chuẩn:** Compact Entity Cards (Tối ưu dung lượng, phân loại rành mạch)",
        "",
        "---",
        "",
        "### 1. ⚔️ KỸ NĂNG & MA PHÁP (SKILLS)",
        ""
    ]

    def _format_card(prefix: str, idx: int, entry) -> str:
        _, name, raw, desc, jp_raw, forbidden = entry
        eid = f"{prefix}-{idx:03d}"
        raw_str = f" ({raw})" if raw else ""
        lines = [f"## [{eid}] 『{name}』{raw_str}", f"- **tên_chuẩn:** 『{name}』"]
        if jp_raw:
            lines.append(f"- **tên_gốc_jp:** {jp_raw}")
        if forbidden:
            lines.append(f"- **tránh_dịch_thành:** {forbidden}")
        if desc:
            lines.append(f"- **mô_tả:** {desc}")
        return "\n".join(lines) + "\n"

    for idx, entry in enumerate(skill_list, 1):
        new_terms_lines.append(_format_card("SKILL", idx, entry))

    new_terms_lines.extend(["---", "", "### 2. 🛡️ VẬT PHẨM & TRANG BỊ (ITEMS)", ""])
    for idx, entry in enumerate(item_list, 1):
        new_terms_lines.append(_format_card("ITEM", idx, entry))

    new_terms_lines.extend(["---", "", "### 3. 👹 MA THÚ & SINH VẬT (MONSTERS)", ""])
    for idx, entry in enumerate(monster_list, 1):
        new_terms_lines.append(_format_card("MONSTER", idx, entry))

    new_terms_lines.extend(["---", "", "### 4. 🗺️ ĐỊA DANH (PLACES)", ""])
    for idx, entry in enumerate(place_list, 1):
        new_terms_lines.append(_format_card("PLACE", idx, entry))

    new_terms_lines.extend(["---", "", "### 5. 🌐 THUẬT NGỮ THẾ GIỚI (TERMS)", ""])
    for idx, entry in enumerate(term_list, 1):
        new_terms_lines.append(_format_card("TERM", idx, entry))

    atomic_write_text(terms_file, "\n".join(new_terms_lines), encoding="utf-8")

    # Update factions_orgs.md if new factions exist
    if faction_list:
        faction_append = ["\n\n---", "", "### 🏰 THỰC THỂ TỔ CHỨC & PHE PHÁI MỚI", ""]
        for idx, entry in enumerate(faction_list, 1):
            faction_append.append(_format_card("FACTION", idx, entry))
        
        atomic_write_text(factions_file, factions_text.rstrip() + "\n".join(faction_append), encoding="utf-8")

    # Re-build ENTITY_INDEX.md
    rebuild_entity_index(novel_folder)

    return {
        "skills": len(skill_list),
        "items": len(item_list),
        "monsters": len(monster_list),
        "factions": len(faction_list),
        "terms": len(term_list)
    }

def rebuild_entity_index(novel_folder: Path):
    glossary_dir = novel_folder / "glossary"
    index_file = glossary_dir / "ENTITY_INDEX.md"

    index_lines = [
        "# 🗂️ MỤC LỤC THỰC THỂ CANON DATABASE (V3.5)",
        f"> **Bộ truyện:** {novel_folder.name}",
        "> **Quy chuẩn:** Bảng tra cứu định danh nhanh (Quick Lookup Index - Auto Generated)",
        "",
        "---",
        ""
    ]

    skip_names = {"entity_index.md", "readme.md", "changelog.md", "glossary_audit_log.md", "relationship_timeline.md", "pronouns.md"}
    priority = ["characters.md", "factions_orgs.md", "terms.md"]
    md_files = []
    if glossary_dir.exists():
        all_md = {p.name: p for p in glossary_dir.iterdir() if p.is_file() and p.suffix.lower() == ".md" and not p.name.startswith(".") and p.name.lower() not in skip_names}
        for pn in priority:
            if pn in all_md:
                md_files.append(all_md.pop(pn))
        for pn in sorted(all_md.keys()):
            md_files.append(all_md[pn])

    for fpath in md_files:
        content = fpath.read_text(encoding="utf-8")
        matches = re.findall(r'##\s*\[([^\]]+)\]\s*(.*)', content)
        if not matches:
            continue

        category_title = fpath.stem.upper()
        index_lines.append(f"### 📌 {category_title}")
        for tag, title in matches:
            index_lines.append(f"* `[{tag}]` {title.strip()}")
        index_lines.append("")

    atomic_write_text(index_file, "\n".join(index_lines), encoding="utf-8")


def normalize_events_md(novel_folder: Path, log_changelog: bool = True) -> Dict[str, int]:
    """Chuẩn hóa events.md: giữ nguyên bảng đầu file, xóa tập trùng với bảng (vd Tập 200), gộp tập lặp (vd Tập 408) và sắp xếp tăng dần."""
    glossary_dir = novel_folder / "glossary"
    events_file = glossary_dir / "events.md"
    if not events_file.exists():
        return {"total_blocks": 0, "deduped": 0, "reordered": 0}

    text = events_file.read_text(encoding="utf-8", errors="ignore")
    m_first = re.search(r'(?m)^###\s*Tập\s+\d+', text)
    if not m_first:
        return {"total_blocks": 0, "deduped": 0, "reordered": 0}

    preamble = text[:m_first.start()].rstrip()
    table_eps = {int(ep) for ep in re.findall(r'\|\s*\*\*Tập\s+(\d+)\*\*\s*\|', preamble)}

    body = text[m_first.start():]
    raw_blocks = re.split(r'(?m)(?=^###\s*Tập\s+\d+)', body)
    parsed_order: List[int] = []
    ep_map: Dict[int, str] = {}
    deduped = 0

    for blk in raw_blocks:
        s = blk.strip()
        if not s:
            continue
        m_ep = re.match(r'^###\s*Tập\s+(\d+)\s*:?', s)
        if not m_ep:
            continue
        ep = int(m_ep.group(1))
        if ep in table_eps:
            deduped += 1
            continue
        if ep in ep_map:
            deduped += 1
            # Giữ bản chi tiết hơn (dài hơn) khi trùng số tập
            if len(s) > len(ep_map[ep]):
                ep_map[ep] = s
        else:
            parsed_order.append(ep)
            ep_map[ep] = s

    sorted_eps = sorted(ep_map.keys())
    reordered = 1 if parsed_order != sorted_eps else 0
    new_text = (preamble + "\n\n" + "\n\n\n".join(ep_map[ep] for ep in sorted_eps)).rstrip() + "\n"

    if new_text != text:
        atomic_write_text(events_file, new_text, encoding="utf-8")
        if log_changelog:
            from tools.src.services.snapshot_history import append_glossary_changelog
            append_glossary_changelog(
                glossary_dir,
                "Chuẩn Hóa Events",
                "cleanup",
                f"🗓️ Sắp xếp {len(sorted_eps)} tập trong events.md (gộp {deduped} tập trùng)",
            )

    return {"total_blocks": len(sorted_eps), "deduped": deduped, "reordered": reordered}
