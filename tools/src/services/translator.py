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
from pathlib import Path
from typing import Tuple, Optional, Dict, Any, List
from rich.console import Console

from tools.src.core.paths import MASTER_STYLE_GUIDE_FILE, TRANSLATOR_PROMPT_FILE
from tools.src.core.novel_context import NovelContext
from tools.src.core.ai_client import AIClient
from tools.src.services.smart_filter import build_smart_canon_context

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
    has_explicit_tag = "[tử trận]" in text_lower
    if not has_explicit_tag and not any(k in text_lower for k in death_keywords):
        return

    with _glossary_write_lock:
        content = chars_file.read_text(encoding="utf-8")
        char_blocks = re.findall(r'##\s*\[(CHAR-\d+)\]\s*([^\n]+)', content)
        updated = False

        for cid, name_header in char_blocks:
            name_clean = re.sub(r'\(.*?\)', '', name_header).strip().strip('『』')
            if len(name_clean) < 2:
                continue

            name_lower = name_clean.lower()
            if name_lower in text_lower:
                for l in text_lower.splitlines():
                    is_explicit_death = "[tử trận]" in l and name_lower in l
                    is_keyword_death = (
                        not has_explicit_tag
                        and name_lower in l
                        and any(k in l for k in death_keywords)
                        and not any(neg in l for neg in negation_keywords)
                    )
                    if is_explicit_death or is_keyword_death:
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

def register_new_entities_from_summary(novel: NovelContext, summary_text: str) -> int:
    """Trích xuất cặp `Tên Việt = Tên Nhật gốc` từ dòng [NEW_ENTITIES] và cập nhật tên_gốc vào Glossary."""
    if not summary_text or "[new_entities]" not in summary_text.lower():
        return 0

    pairs = []
    for line in summary_text.splitlines():
        if "[new_entities]" in line.lower():
            raw_part = re.sub(r'^.*?\[NEW_ENTITIES\]\s*:?\s*', '', line, flags=re.IGNORECASE).strip()
            for item in re.split(r'[;|\n]', raw_part):
                if "=" in item:
                    vi, jp = item.split("=", 1)
                    vi_clean = vi.strip().strip('『』*')
                    jp_clean = jp.strip().strip('『』*')
                    if len(vi_clean) >= 2 and len(jp_clean) >= 1:
                        pairs.append((vi_clean, jp_clean))
    if not pairs:
        return 0

    added = 0
    with _glossary_write_lock:
        for target_name in ("characters.md", "terms.md"):
            fpath = novel.glossary_dir / target_name
            if not fpath.exists():
                continue
            content = fpath.read_text(encoding="utf-8")
            changed = False
            for vi_name, jp_name in pairs:
                if jp_name in content:
                    continue
                blk_pat = rf'(##\s*\[[^\]]+\][^\n]*{re.escape(vi_name)}[^\n]*\n(?:(?!\n##\s*\[).)*)'
                m = re.search(blk_pat, content, re.DOTALL | re.IGNORECASE)
                if m and "**tên_gốc:**" not in m.group(1):
                    old_blk = m.group(1).rstrip()
                    new_blk = old_blk + f"\n- **tên_gốc:** {jp_name}\n"
                    content = content.replace(old_blk, new_blk, 1)
                    changed = True
                    added += 1
                elif m and "**tên_gốc:**" in m.group(1) and jp_name not in m.group(1):
                    old_blk = m.group(1)
                    new_blk = re.sub(r'(-\s*\*\*tên_gốc:\*\*\s*[^\n]+)', rf'\g<1> ({jp_name})', old_blk, count=1)
                    if new_blk != old_blk:
                        content = content.replace(old_blk, new_blk, 1)
                        changed = True
                        added += 1
            if changed:
                fpath.write_text(content, encoding="utf-8")

        chars_txt = (novel.glossary_dir / "characters.md").read_text(encoding="utf-8") if (novel.glossary_dir / "characters.md").exists() else ""
        terms_file = novel.glossary_dir / "terms.md"
        terms_txt = terms_file.read_text(encoding="utf-8") if terms_file.exists() else ""
        combined_low = (chars_txt + "\n" + terms_txt).lower()
        new_cards = []
        existing_nums = [int(n) for n in re.findall(r'\[TERM-(\d+)\]', terms_txt)]
        next_id = (max(existing_nums) + 1) if existing_nums else 1
        for vi_name, jp_name in pairs:
            if vi_name.lower() not in combined_low and jp_name.lower() not in combined_low:
                new_cards.append(f"## [TERM-{next_id:03d}] 『{vi_name}』 ({jp_name})\n- **tên_chuẩn:** 『{vi_name}』\n- **tên_gốc:** {jp_name}\n")
                next_id += 1
                added += 1
                combined_low += " " + vi_name.lower()
        if new_cards and terms_file.exists():
            terms_file.write_text(terms_txt.rstrip() + "\n\n" + "\n".join(new_cards), encoding="utf-8")

        if added > 0:
            from tools.src.services.reorganize_glossary import rebuild_entity_index
            rebuild_entity_index(novel.folder)
    return added

def build_translation_system_prompt(novel: NovelContext, raw_text: str, glossary_mode: str = "full_cache", chapter_num: int = 0) -> str:
    """Xây dựng System Prompt dịch thuật chuẩn chỉ nạp Canon Database."""
    master_rules = MASTER_STYLE_GUIDE_FILE.read_text(encoding="utf-8") if MASTER_STYLE_GUIDE_FILE.exists() else (
        "QUY TẮC DỊCH THUẬT BẮT BUỘC: Dịch tự nhiên sang tiếng Việt, bảo toàn 100% tình tiết, tuân thủ Glossary."
    )
    style_ctx = novel.get_style_guide_text(include_master=False)

    if glossary_mode == "full_cache":
        canon_text = novel.get_full_canon_text()
    else:
        canon_text = build_smart_canon_context(novel, raw_text, chapter_num=chapter_num)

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
        try:
            raw_text = raw_path.read_text(encoding="utf-8").strip()
            if not raw_text:
                return (False, chapter_num, raw_path, "File raw rỗng")

            already_exists = any(ep == chapter_num for ep, _ in novel.list_translated_chapters())
            is_sandbox = sandbox_retranslate or (sandbox_if_exists and already_exists)

            glossary_mode = ai.config.get("glossary_mode", "full_cache")
            sys_prompt = build_translation_system_prompt(novel, raw_text, glossary_mode, chapter_num=chapter_num)
            user_prompt = f"Dưới đây là nội dung chương {chapter_num} (raw) cần dịch sang tiếng Việt:\n\n{raw_text}"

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
                                chunk_note = "Đây là phần ĐẦU của chương. Hãy dịch kèm tiêu đề `# ...` nhưng TUYỆT ĐỐI KHÔNG xuất khối [CHAPTER_SUMMARY]."
                            elif i < num_splits - 1:
                                chunk_note = "Đây là phần GIỮA nối tiếp. CHỈ dịch nội dung tiếp nối, KHÔNG viết lại tiêu đề `# ...` và KHÔNG xuất [CHAPTER_SUMMARY]."
                            else:
                                chunk_note = "Đây là phần CUỐI của chương. KHÔNG viết lại tiêu đề `# ...`, chỉ dịch phần tiếp nối rồi xuất 1 khối [CHAPTER_SUMMARY]...[/CHAPTER_SUMMARY] ở cuối."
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
                return (False, chapter_num, raw_path, "Không nhận được bản dịch hợp lệ từ AI (Bị chặn bộ lọc an toàn)")

            translated = translated.strip()
            translated = re.sub(r'^(?:dưới đây là|đây là bản|bản dịch)[^\n]*\n+', '', translated, flags=re.IGNORECASE).strip()

            # Bóc tách toàn bộ khối [CHAPTER_SUMMARY] (kể cả khi Smart Chunking lỡ sinh nhiều khối)
            summary_matches = re.findall(r'\[CHAPTER_SUMMARY\](.*?)\[/CHAPTER_SUMMARY\]', translated, re.DOTALL)
            summary_text = "\n".join(s.strip() for s in summary_matches if s.strip()).strip()
            if summary_matches:
                translated = re.sub(r'---?\s*\[CHAPTER_SUMMARY\].*?\[/CHAPTER_SUMMARY\]', '', translated, flags=re.DOTALL).strip()
                translated = re.sub(r'\[CHAPTER_SUMMARY\].*?\[/CHAPTER_SUMMARY\]', '', translated, flags=re.DOTALL).strip()

            out_name = make_translated_filename(chapter_num, raw_path, translated)

            # Chế độ Dịch Lại An Toàn (Sandbox): xuất ra thư mục retranslated/, tuyệt đối không chạm Glossary/events/translated
            if is_sandbox:
                retrans_dir = novel.folder / "retranslated"
                retrans_dir.mkdir(parents=True, exist_ok=True)
                out_path = retrans_dir / out_name
                if out_path.exists():
                    from datetime import datetime
                    ts = datetime.now().strftime("%H%M%S")
                    out_path = retrans_dir / f"{out_path.stem}_{ts}.md"
                out_path.write_text(translated, encoding="utf-8")
                return (True, chapter_num, out_path, f"🧪 Dịch lại an toàn -> retranslated/{out_path.name} ({len(translated)} ký tự, không đụng Glossary)")

            clean_summary_lines = [ln for ln in summary_text.splitlines() if "[new_entities]" not in ln.lower()]
            clean_summary = "\n".join(clean_summary_lines).strip()

            if clean_summary:
                events_file = novel.glossary_dir / "events.md"
                entry = f"\n\n### Tập {chapter_num}:\n{clean_summary}\n"
                try:
                    with _glossary_write_lock:
                        with open(events_file, "a", encoding="utf-8") as f:
                            f.write(entry)
                except Exception:
                    pass

            # Tự động lưu tên gốc Nhật (Kanji/Katakana) từ [NEW_ENTITIES] & cập nhật trạng thái nhân vật
            try:
                register_new_entities_from_summary(novel, summary_text)
                auto_update_character_status(novel, chapter_num, summary_text or translated)
            except Exception:
                pass

            # Lưu file dịch chuẩn markdown với slug tiếng Việt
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
