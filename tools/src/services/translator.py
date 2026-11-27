# -*- coding: utf-8 -*-
"""
Dịch vụ Dịch Thuật AI & Sinh Ảnh Minh Họa:
- Dịch Raw (tiếng Nhật / convert) sang tiếng Việt văn phong Light Novel
- Đồng bộ Glossary tự động trong quá trình dịch
- Sinh ảnh minh họa Anime FLUX/Imagen cho từng chương
"""
import re
import asyncio
import threading
import httpx
import urllib.parse
from pathlib import Path
from typing import Tuple, Optional, Dict, Any, List
from rich.console import Console

from tools.src.core.paths import MASTER_STYLE_GUIDE_FILE, TRANSLATOR_PROMPT_FILE
from tools.src.core.novel_context import NovelContext
from tools.src.core.ai_client import AIClient
from tools.src.services.smart_filter import extract_relevant_glossary

console = Console()
_glossary_write_lock = threading.Lock()

def auto_update_character_status(novel: NovelContext, chapter_num: int, text: str):
    """Quét nội dung tóm tắt/bản dịch để phát hiện sự kiện hy sinh/tử trận và tự động cập nhật characters.md."""
    chars_file = novel.glossary_dir / "characters.md"
    if not chars_file.exists():
        return

    death_keywords = ["tử trận", "hy sinh", "hi sinh", "bị tiêu diệt", "tử vong", "qua đời", "đã chết", "bị giết"]
    negation_keywords = ["suýt", "không chết", "chưa chết", "thoát chết", "chẳng chết"]

    text_lower = text.lower()
    if not any(k in text_lower for k in death_keywords):
        return

    with _glossary_write_lock:
        content = chars_file.read_text(encoding="utf-8")
        char_blocks = re.findall(r'##\s*\[(CHAR-\d+)\]\s*([^\n]+)', content)
        updated = False

        for cid, name_header in char_blocks:
            name_clean = re.sub(r'\(.*?\)', '', name_header).strip()
            if len(name_clean) < 2:
                continue

            name_lower = name_clean.lower()
            if name_lower in text_lower:
                for l in text_lower.splitlines():
                    if name_lower in l and any(k in l for k in death_keywords) and not any(neg in l for neg in negation_keywords):
                        pattern = rf'(##\s*\[{cid}\].*?-\s*\*\*trạng_thái_nhân_vật:\*\*\s*)([^\n]+)'
                        m_status = re.search(pattern, content, re.DOTALL)
                        if m_status and "ĐÃ CHẾT" not in m_status.group(2).upper():
                            new_status = f"✝️ ĐÃ CHẾT (Hy sinh ở Tập {chapter_num})"
                            content = re.sub(
                                rf'(##\s*\[{cid}\][^\n]*\n.*?-\s*\*\*trạng_thái_nhân_vật:\*\*\s*)[^\n]+',
                                rf'\g<1>{new_status}',
                                content,
                                flags=re.DOTALL
                            )
                            updated = True

        if updated:
            chars_file.write_text(content, encoding="utf-8")
            from tools.src.services.reorganize_glossary import rebuild_entity_index
            rebuild_entity_index(novel.folder)

def build_translation_system_prompt(novel: NovelContext, raw_text: str, glossary_mode: str = "full_cache") -> str:
    """Xây dựng System Prompt dịch thuật chuẩn chỉ nạp Canon Database."""
    master_rules = MASTER_STYLE_GUIDE_FILE.read_text(encoding="utf-8") if MASTER_STYLE_GUIDE_FILE.exists() else (
        "QUY TẮC DỊCH THUẬT BẮT BUỘC: Dịch tự nhiên sang tiếng Việt, bảo toàn 100% tình tiết, tuân thủ Glossary."
    )
    style_ctx = novel.get_style_guide_text()

    if glossary_mode == "full_cache":
        canon_text = novel.get_full_canon_text()
    else:
        filtered_chars, filtered_terms = extract_relevant_glossary(raw_text, novel.get_characters_text(), novel.get_terms_text())
        canon_text = f"--- TỪ ĐIỂN NHÂN VẬT & XƯNG HÔ ---\n{filtered_chars}\n\n--- TỪ ĐIỂN THUẬT NGỮ & KỸ NĂNG ---\n{filtered_terms}"

    if TRANSLATOR_PROMPT_FILE.exists():
        template = TRANSLATOR_PROMPT_FILE.read_text(encoding="utf-8")
        prompt = template.replace("{{MASTER_RULES}}", master_rules)
        prompt = prompt.replace("{{CANON_DATABASE}}", canon_text)
        prompt = prompt.replace("{{STYLE_GUIDE}}", style_ctx)
        return prompt

    return (
        "Bạn là Chuyên gia Dịch thuật Cao cấp chuyên chuyển ngữ Light Novel tiếng Nhật sang tiếng Việt.\n\n"
        f"{master_rules}\n\n"
        "================================================================================\n"
        "DƯỚI ĐÂY LÀ TOÀN BỘ CANON DATABASE V3.0 CỦA TÁC PHẨM NÀY:\n"
        "================================================================================\n\n"
        f"{canon_text}\n\n"
        f"--- ĐỊNH HƯỚNG PHONG CÁCH RIÊNG CỦA BỘ TRUYỆN ---\n{style_ctx}\n"
    )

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
    sem: asyncio.Semaphore
) -> Tuple[bool, int, Path, str]:
    """Dịch 1 chương raw sang tiếng Việt."""
    async with sem:
        try:
            raw_text = raw_path.read_text(encoding="utf-8").strip()
            if not raw_text:
                return (False, chapter_num, raw_path, "File raw rỗng")

            glossary_mode = ai.config.get("glossary_mode", "full_cache")
            sys_prompt = build_translation_system_prompt(novel, raw_text, glossary_mode)
            user_prompt = f"Dưới đây là nội dung chương {chapter_num} (raw) cần dịch sang tiếng Việt:\n\n{raw_text}"

            # 1. Thử dịch toàn bộ chương (chuẩn)
            translated = await ai.generate(
                sys_prompt,
                user_prompt,
                temperature=0.3,
                chapter_title=f"Tập {chapter_num}",
                chapter_ep=chapter_num
            )

            # 2. Nếu AI chặn Safety Filter (như các cảnh tiệc tùng/nhạy cảm ở tập 447), kích hoạt Smart Chunking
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
                            part_prompt = f"Dịch trích đoạn {i+1}/{num_splits} của chương {chapter_num} sang tiếng Việt:\n\n{chunk_text}"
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
                return (False, chapter_num, raw_path, "Không nhận được bản dịch hợp lệ từ AI (Bị chặn bộ lọc an toàn)")

            translated = translated.strip()
            translated = re.sub(r'^(?:dưới đây là|đây là bản|bản dịch)[^\n]*\n+', '', translated, flags=re.IGNORECASE).strip()

            # Bóc tách khối Tóm tắt [CHAPTER_SUMMARY] để tự động nối vào events.md
            summary_match = re.search(r'\[CHAPTER_SUMMARY\](.*?)\[/CHAPTER_SUMMARY\]', translated, re.DOTALL)
            summary_text = ""
            if summary_match:
                summary_text = summary_match.group(1).strip()
                translated = re.sub(r'---?\s*\[CHAPTER_SUMMARY\].*?\[/CHAPTER_SUMMARY\]', '', translated, flags=re.DOTALL).strip()
                translated = re.sub(r'\[CHAPTER_SUMMARY\].*?\[/CHAPTER_SUMMARY\]', '', translated, flags=re.DOTALL).strip()

                if summary_text:
                    events_file = novel.glossary_dir / "events.md"
                    entry = f"\n\n### Tập {chapter_num}:\n{summary_text}\n"
                    try:
                        with _glossary_write_lock:
                            with open(events_file, "a", encoding="utf-8") as f:
                                f.write(entry)
                    except Exception:
                        pass

            # Tự động cập nhật trạng thái nhân vật (Sống / Tử trận) vào characters.md
            try:
                auto_update_character_status(novel, chapter_num, summary_text or translated)
            except Exception:
                pass

            # Lưu file dịch chuẩn markdown với slug tiếng Việt
            out_name = make_translated_filename(chapter_num, raw_path, translated)
            out_path = novel.translated_dir / out_name
            out_path.write_text(translated, encoding="utf-8")

            # Dọn dẹp file .txt cũ nếu có
            old_raw_txt = novel.translated_dir / f"chuong_{chapter_num}_raw.txt"
            if old_raw_txt.exists():
                try: old_raw_txt.unlink()
                except Exception: pass

            return (True, chapter_num, out_path, f"Dịch thành công ({len(translated)} ký tự)")
        except Exception as e:
            return (False, chapter_num, raw_path, str(e))

async def generate_anime_illustration(prompt: str, out_path: Path, width: int = 768, height: int = 1024) -> bool:
    """Sinh ảnh minh họa anime phong cách Light Novel bằng Pollinations FLUX Engine (Miễn phí 100%)."""
    clean_p = urllib.parse.quote(f"masterpiece, anime artwork, high quality, light novel illustration, {prompt}")
    url = f"https://image.pollinations.ai/prompt/{clean_p}?width={width}&height={height}&model=flux&nologo=true&seed=42"
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            res = await client.get(url)
            if res.status_code == 200:
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_bytes(res.content)
                return True
    except Exception:
        pass
    return False
