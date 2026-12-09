# -*- coding: utf-8 -*-
"""
Dịch vụ Trích Xuất & Đồng Bộ Glossary (Glossary Miner & Auto-Sync):
- Trích xuất nhân vật, quái vật, kỹ năng từ Raw
- Tự động phát hiện thực thể mới từ bản dịch tiếng Việt và bổ sung vào terms.md
"""
import re
import json
from pathlib import Path
from typing import List, Dict, Any, Tuple
from rich.console import Console

from tools.src.core.novel_context import NovelContext
from tools.src.core.ai_client import AIClient
from tools.src.core.safe_io import atomic_write_text
from tools.src.services.reorganize_glossary import is_noise_term, rebuild_entity_index

console = Console()

def _extract_existing_entity_names(text: str) -> set:
    """Trích xuất tập hợp tên thực thể chuẩn đã tồn tại từ header và trường tên_chuẩn."""
    names = set()
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("## ["):
            for m in re.findall(r'『([^』]+)』', s):
                names.add(m.strip().lower())
            cleaned = re.sub(r'^##\s*\[[^\]]+\]\s*', '', s)
            cleaned = re.sub(r'\(.*?\)', '', cleaned).strip().strip('『』').strip()
            if cleaned:
                names.add(cleaned.lower())
        elif "**tên_chuẩn:**" in s.lower():
            val = s.split(":", 1)[1].strip().strip('`').strip('『』').strip()
            if val:
                names.add(val.lower())
    return names

def _next_entity_id(prefix: str, text: str) -> str:
    """Tính ID kế tiếp dựa trên số lớn nhất hiện có để tránh trùng lặp khi có thẻ bị xóa."""
    nums = [int(n) for n in re.findall(rf'\[{re.escape(prefix)}-(\d+)\]', text)]
    next_num = (max(nums) + 1) if nums else 1
    return f"{prefix}-{next_num:03d}"

def auto_sync_glossary_from_translated(novel: NovelContext) -> int:
    """Tự động quét các thuật ngữ trong ngoặc 『...』 trong translated/ để phát hiện từ còn thiếu trong terms.md."""
    terms_file = novel.glossary_dir / "terms.md"
    factions_file = novel.glossary_dir / "factions_orgs.md"
    chars_file = novel.glossary_dir / "characters.md"

    if not terms_file.exists():
        return 0

    existing_terms_text = terms_file.read_text(encoding="utf-8")
    existing_factions_text = factions_file.read_text(encoding="utf-8") if factions_file.exists() else ""
    existing_chars_text = chars_file.read_text(encoding="utf-8") if chars_file.exists() else ""

    staging_file = novel.glossary_dir / ".history" / "miner_staging.json"
    existing_staging_items: List[Dict[str, Any]] = []
    if staging_file.exists():
        try:
            loaded = json.loads(staging_file.read_text(encoding="utf-8"))
            if isinstance(loaded, list):
                existing_staging_items = loaded
        except Exception:
            existing_staging_items = []
    staging_names = {
        str(it.get("canonical", "")).strip().lower()
        for it in existing_staging_items
        if isinstance(it, dict) and it.get("canonical")
    }

    existing_names = (
        _extract_existing_entity_names(existing_terms_text)
        | _extract_existing_entity_names(existing_factions_text)
        | _extract_existing_entity_names(existing_chars_text)
        | staging_names
    )
    has_raw_files = hasattr(novel, "list_raw_chapters") and len(novel.list_raw_chapters()) > 0

    chapters = novel.list_translated_chapters()
    min_chapters = 2 if len(chapters) >= 3 else 1
    term_chapters: Dict[str, set] = {}
    canonical_display: Dict[str, str] = {}

    _BRACKET_SCAN_PATS = (
        r'『([^』]+)』',
        r'【([^】]+)】',
        r'〈([^〉]+)〉',
        r'《([^》]+)》',
        r'≪([^≫]+)≫',
        r'［([^］]+)］',
    )
    for ch_num, fpath in chapters:
        text = fpath.read_text(encoding="utf-8", errors="ignore")
        raw_matches = []
        for pat in _BRACKET_SCAN_PATS:
            raw_matches.extend(re.findall(pat, text))
        for m in raw_matches:
            m_clean = m.strip()
            if not m_clean or len(m_clean) > 25 or re.search(r'[。！？.!?]', m_clean):
                continue
            if is_noise_term(m_clean):
                continue
            words = m_clean.split()
            # Chỉ giữ từ 2-5 từ hoặc danh từ riêng viết hoa >= 4 ký tự (tránh từ đơn chung chung như "Mắt", "Võ")
            if len(words) == 1 and (len(m_clean) < 4 or m_clean.islower()):
                continue
            if len(words) > 5:
                continue
            low = m_clean.lower()
            term_chapters.setdefault(low, set()).add(ch_num)
            # Ưu tiên dạng Title Case hơn dạng VIẾT HOA TOÀN BỘ
            prev = canonical_display.get(low)
            if prev is None or (prev.isupper() and not m_clean.isupper()):
                canonical_display[low] = m_clean

    added_count = 0
    new_terms_cards = []
    new_factions_cards = []

    for low in sorted(term_chapters):
        if len(term_chapters[low]) < min_chapters:
            continue
        term = canonical_display[low]
        if low not in existing_names:
            t_lower = low
            if any(k in t_lower for k in ["giáo hội", "đoàn", "hiệp hội", "liên minh", "đế quốc", "vương quốc", "bang"]):
                eid = _next_entity_id("FACTION", existing_factions_text + "\n" + "\n".join(new_factions_cards))
                card = f"## [{eid}] 『{term}』\n- **tên_chuẩn:** 『{term}』\n- **loại:** PHE PHÁI / TỔ CHỨC\n"
                new_factions_cards.append(card)
            else:
                class_suffixes = (
                    "thuật sư", "ma đạo sĩ", "kiếm sĩ", "chiến binh", "kỵ sĩ",
                    "dũng giả", "hiền giả", "thánh nữ", "sứ giả", "thủ công", "thợ săn",
                )
                if any(s in t_lower for s in class_suffixes):
                    cat_id = "TERM"
                elif any(k in t_lower for k in ["chú", "thuật", "pháp", "kỹ", "trảm", "kiếm", "bước", "hóa"]):
                    cat_id = "SKILL"
                elif any(k in t_lower for k in ["kiếm", "đao", "thương", "cọc", "bom", "thuốc", "bình", "giáp", "xe"]):
                    cat_id = "ITEM"
                else:
                    cat_id = "TERM"

                eid = _next_entity_id(cat_id, existing_terms_text + "\n" + "\n".join(new_terms_cards))
                card = f"## [{eid}] 『{term}』\n- **tên_chuẩn:** 『{term}』\n"
                new_terms_cards.append(card)

            added_count += 1
            existing_names.add(low)

    if has_raw_files and (new_terms_cards or new_factions_cards):
        new_staging: List[Dict[str, Any]] = []
        for card_txt in (new_factions_cards + new_terms_cards):
            m_h = re.match(r'^##\s*\[([^\]]+)\]\s*『([^』]+)』', card_txt.strip())
            if m_h:
                c_name = m_h.group(2).strip()
                new_staging.append({
                    "id": m_h.group(1).strip(),
                    "canonical": c_name,
                    "chapters": sorted(term_chapters.get(c_name.lower(), set())),
                })
        staging_file.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(
            staging_file,
            json.dumps(existing_staging_items + new_staging, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    else:
        if new_terms_cards:
            updated_terms = existing_terms_text.rstrip() + "\n\n" + "\n".join(new_terms_cards)
            atomic_write_text(terms_file, updated_terms, encoding="utf-8")

        if new_factions_cards:
            updated_factions = existing_factions_text.rstrip() + "\n\n" + "\n".join(new_factions_cards)
            atomic_write_text(factions_file, updated_factions, encoding="utf-8")

    if added_count > 0 and not has_raw_files:
        rebuild_entity_index(novel.folder)
        try:
            console.print(f"[bold green]✨ Đã tự động phát hiện và bổ sung {added_count} thực thể mới vào Glossary![/bold green]")
        except Exception:
            pass
    elif added_count > 0 and has_raw_files:
        try:
            console.print(f"[bold yellow]📥 Đã chuyển {added_count} cụm 『...』 chưa có tên_gốc vào .history/miner_staging.json (không làm bẩn terms.md).[/bold yellow]")
        except Exception:
            pass

    return added_count
