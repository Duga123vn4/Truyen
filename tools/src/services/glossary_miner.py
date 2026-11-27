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

    existing_names = (
        _extract_existing_entity_names(existing_terms_text)
        | _extract_existing_entity_names(existing_factions_text)
        | _extract_existing_entity_names(existing_chars_text)
    )

    found_bracketed = set()
    for ch_num, fpath in novel.list_translated_chapters():
        text = fpath.read_text(encoding="utf-8")
        matches = re.findall(r'『([^』]+)』', text)
        for m in matches:
            m_clean = m.strip()
            if not is_noise_term(m_clean):
                found_bracketed.add(m_clean)

    added_count = 0
    new_terms_cards = []
    new_chars_cards = []
    new_factions_cards = []

    for term in sorted(found_bracketed):
        if term.lower() not in existing_names:
            t_lower = term.lower()
            if any(k in t_lower for k in ["dũng giả", "ma vương", "thánh nữ", "công chúa", "hiền giả", "hoàng tử", "quân vương", "kiếm hào", "hầu gái", "nữ vương", "thần", "nữ thần"]):
                eid = _next_entity_id("CHAR", existing_chars_text + "\n" + "\n".join(new_chars_cards))
                card = f"## [{eid}] 『{term}』\n- **tên_chuẩn:** 『{term}』\n- **loại:** NHÂN VẬT\n"
                new_chars_cards.append(card)
            elif any(k in t_lower for k in ["giáo hội", "đoàn", "hiệp hội", "liên minh", "đế quốc", "vương quốc", "bang"]):
                eid = _next_entity_id("FACTION", existing_factions_text + "\n" + "\n".join(new_factions_cards))
                card = f"## [{eid}] 『{term}』\n- **tên_chuẩn:** 『{term}』\n- **loại:** PHE PHÁI / TỔ CHỨC\n"
                new_factions_cards.append(card)
            else:
                if any(k in t_lower for k in ["chú", "thuật", "pháp", "kỹ", "trảm", "kiếm", "bước", "hóa"]):
                    cat_id = "SKILL"
                elif any(k in t_lower for k in ["kiếm", "đao", "thương", "cọc", "bom", "thuốc", "bình", "giáp", "xe"]):
                    cat_id = "ITEM"
                else:
                    cat_id = "TERM"

                eid = _next_entity_id(cat_id, existing_terms_text + "\n" + "\n".join(new_terms_cards))
                card = f"## [{eid}] 『{term}』\n- **tên_chuẩn:** 『{term}』\n"
                new_terms_cards.append(card)

            added_count += 1
            existing_names.add(term.lower())

    if new_terms_cards:
        updated_terms = existing_terms_text.rstrip() + "\n\n" + "\n".join(new_terms_cards)
        terms_file.write_text(updated_terms, encoding="utf-8")

    if new_chars_cards:
        updated_chars = existing_chars_text.rstrip() + "\n\n" + "\n".join(new_chars_cards)
        chars_file.write_text(updated_chars, encoding="utf-8")

    if new_factions_cards:
        updated_factions = existing_factions_text.rstrip() + "\n\n" + "\n".join(new_factions_cards)
        factions_file.write_text(updated_factions, encoding="utf-8")

    if added_count > 0:
        rebuild_entity_index(novel.folder)
        try:
            console.print(f"[bold green]✨ Đã tự động phát hiện và bổ sung {added_count} thực thể mới vào Glossary![/bold green]")
        except Exception:
            pass

    return added_count
