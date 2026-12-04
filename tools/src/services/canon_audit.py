# -*- coding: utf-8 -*-
"""
Dịch vụ Kiểm Tra Định Dạng & Lỗi Canon Toàn Bộ Chương (Canon & Format Auditor):
- Phát hiện sót ký tự Nhật (Hiragana/Katakana)
- Phát hiện ngoặc 『...』 bị lệch / chưa đóng
- Phát hiện lỗi Convert/xưng hô máy móc (GoGame, cậu Yamada, [CHAPTER_SUMMARY] sót)
"""
import re
from typing import Dict, Any, List
from tools.src.core.novel_context import NovelContext

_RAW_JP_RE = re.compile(r'[\u3040-\u309F\u30A0-\u30FF]{2,}')
_CONVERT_ARTIFACT_RE = re.compile(
    r'\b(?:GoGame(?:\s+Mastera)?|Game\s+Mastera|Tokkan\s+Kouji|cậu\s+Yamada|bạn\s+Kenzaki|cậu\s+Momokawa)\b',
    re.IGNORECASE
)


def audit_novel_chapters(novel: NovelContext) -> Dict[str, Any]:
    """Quét toàn bộ bản dịch trong translated/ để phát hiện lỗi sót raw, ngoặc và Convert."""
    trans = novel.list_translated_chapters()
    issues: List[Dict[str, Any]] = []

    for ep, fpath in trans:
        text = fpath.read_text(encoding="utf-8", errors="ignore")
        chap_problems: List[str] = []

        # 1. Kiểm tra ngoặc 『...』 không cân bằng
        open_cnt = text.count("『")
        close_cnt = text.count("』")
        if open_cnt != close_cnt:
            chap_problems.append(f"Lệch ngoặc thuật ngữ 『 ({open_cnt}) vs 』 ({close_cnt})")

        # 2. Kiểm tra sót khối [CHAPTER_SUMMARY] trong bản dịch
        if "[CHAPTER_SUMMARY]" in text or "[/CHAPTER_SUMMARY]" in text:
            chap_problems.append("Sót thẻ [CHAPTER_SUMMARY] chưa tách")

        # 3. Kiểm tra sót Hiragana/Katakana (bỏ qua dòng tiêu đề Tên gốc ở đầu chương)
        body_lines = [
            ln for ln in text.splitlines()
            if not ln.strip().startswith("**Tên gốc") and not ln.strip().startswith("**Thuộc:")
        ]
        body_text = "\n".join(body_lines)
        jp_matches = _RAW_JP_RE.findall(body_text)
        if jp_matches:
            sample = ", ".join(jp_matches[:3])
            chap_problems.append(f"Sót tiếng Nhật ({len(jp_matches)} chỗ): {sample}")

        # 4. Kiểm tra lỗi Convert / danh xưng thô
        conv_matches = _CONVERT_ARTIFACT_RE.findall(body_text)
        if conv_matches:
            sample = ", ".join(list(dict.fromkeys(conv_matches))[:3])
            chap_problems.append(f"Lỗi Convert/kính ngữ thô ({len(conv_matches)} chỗ): {sample}")

        if chap_problems:
            issues.append({
                "ep": ep,
                "filename": fpath.name,
                "path": str(fpath),
                "problems": chap_problems
            })

    return {
        "success": True,
        "total_chapters": len(trans),
        "issue_chapters": len(issues),
        "issues": issues
    }
