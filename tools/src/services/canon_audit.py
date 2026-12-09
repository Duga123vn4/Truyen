# -*- coding: utf-8 -*-
"""
Dịch vụ Kiểm Tra Định Dạng & Lỗi Canon Toàn Bộ Chương (Canon & Format Auditor):
- Phát hiện sót ký tự Nhật (Hiragana/Katakana)
- Phát hiện ngoặc 『...』 bị lệch / chưa đóng
- Phát hiện lỗi Convert/xưng hô máy móc (GoGame, cậu Yamada, [CHAPTER_SUMMARY] sót)
"""
import re
import unicodedata
from typing import Dict, Any, List, Tuple
from tools.src.core.novel_context import NovelContext

_RAW_JP_RE = re.compile(r'[\u3040-\u309F\u30A0-\u30FF]{2,}')
_ANY_JP_RE = re.compile(r'[\u3040-\u309F\u30A0-\u30FF\u4E00-\u9FAF]')
_CONVERT_ARTIFACT_RE = re.compile(
    r'\b(?:GoGame(?:\s+Mastera)?|Game\s+Mastera|Tokkan\s+Kouji|cậu\s+Yamada|bạn\s+Kenzaki|cậu\s+Momokawa)\b',
    re.IGNORECASE
)


def _split_glossary_values(val: str) -> List[str]:
    items = []
    for part in re.split(r'[,/|;、]', val):
        cleaned = re.sub(r'\*+|\[.*?\]', '', part).strip().strip('『』')
        if len(cleaned) >= 2:
            items.append(cleaned)
    return items


def load_glossary_lint_rules(novel: NovelContext) -> List[Dict[str, Any]]:
    """Đọc các cặp (tên_gốc JP ↔ tên_chuẩn VN, bí_danh, tránh_dịch_thành) từ Glossary."""
    glossary_dir = getattr(novel, "glossary_dir", None)
    if not glossary_dir:
        return []

    rules: List[Dict[str, Any]] = []
    for fname in ("characters.md", "factions_orgs.md", "terms.md"):
        fpath = glossary_dir / fname
        if not fpath.exists():
            continue
        txt = fpath.read_text(encoding="utf-8", errors="ignore")
        for block in re.split(r'\n(?=## )', txt):
            if not block.strip().startswith("## "):
                continue
            canonical = ""
            jp_keys: List[str] = []
            aliases: List[str] = []
            forbidden: List[str] = []

            first_line = block.splitlines()[0]
            for paren in re.findall(r'\(([^)]+)\)', first_line):
                for item in _split_glossary_values(paren):
                    if _ANY_JP_RE.search(item) and item not in jp_keys:
                        jp_keys.append(item)

            for line in block.splitlines()[1:]:
                low = line.strip().lower()
                if low.startswith("- **tên_chuẩn:**"):
                    canonical = line.split(":", 1)[1].strip(' \t*『』')
                elif low.startswith(("- **tên_gốc:**", "- **tên_gốc_jp:**")):
                    raw_val = unicodedata.normalize("NFKC", line.split(":", 1)[1].strip(' \t*'))
                    for item in _split_glossary_values(raw_val):
                        if _ANY_JP_RE.search(item) and item not in jp_keys:
                            jp_keys.append(item)
                elif low.startswith("- **bí_danh:**"):
                    raw_val = line.split(":", 1)[1].strip(' \t*')
                    for item in _split_glossary_values(raw_val):
                        if item not in aliases:
                            aliases.append(item)
                elif low.startswith("- **tránh_dịch_thành:**"):
                    raw_val = line.split(":", 1)[1].strip(' \t*')
                    for item in _split_glossary_values(raw_val):
                        if item not in forbidden:
                            forbidden.append(item)

            if canonical and (jp_keys or forbidden):
                rules.append({
                    "canonical": canonical,
                    "jp_keys": jp_keys,
                    "aliases": aliases,
                    "forbidden": forbidden,
                })
    return rules


def lint_and_autofix_translation(
    novel: NovelContext,
    raw_text: str,
    translated_text: str,
    apply_autofix: bool = True,
) -> Tuple[str, List[str], List[str]]:
    """Đối chiếu 2 chiều Raw ↔ Bản dịch theo Glossary; tự vá lỗi tránh_dịch_thành khi khớp tên_gốc."""
    if not raw_text or not translated_text:
        return translated_text, [], []

    rules = load_glossary_lint_rules(novel)
    if not rules:
        return translated_text, [], []

    fixed_text = translated_text
    autofixed: List[str] = []
    warnings: List[str] = []

    raw_norm = unicodedata.normalize("NFKC", raw_text)
    for rule in rules:
        jp_keys = rule["jp_keys"]
        matched_jp = next((jp for jp in jp_keys if len(jp) >= 2 and jp in raw_norm), None)
        if not matched_jp:
            continue

        canonical = rule["canonical"]
        # 1. Auto-Fix các cụm tránh_dịch_thành rõ ràng khi raw thực sự có tên_gốc tương ứng
        for bad in rule["forbidden"]:
            if bad.lower() == canonical.lower():
                continue
            pat = re.compile(r'(?<!\w)' + re.escape(bad) + r'(?!\w)', re.IGNORECASE)
            if pat.search(fixed_text):
                if apply_autofix:
                    fixed_text, count = pat.subn(canonical, fixed_text)
                    if count > 0:
                        autofixed.append(f"{bad} → {canonical} (x{count})")
                else:
                    warnings.append(f"Dùng cụm cần tránh '{bad}' thay vì '{canonical}'")

        # 2. Kiểm tra thiếu tên_chuẩn (hoặc bí_danh) trong bản dịch
        fixed_lower = fixed_text.lower()
        candidates = [canonical] + rule["aliases"]
        # Hỗ trợ tên nhiều từ (vd: 'Freeji Arclight' khi raw chỉ gọi 'フリージ')
        if len(matched_jp) <= 5 and " " in canonical:
            candidates.extend(w for w in canonical.split() if len(w) >= 4)

        if not any(c.lower() in fixed_lower for c in candidates if c):
            warnings.append(f"Thiếu chuẩn Glossary: '{matched_jp}' → '{canonical}'")

    return fixed_text, autofixed, warnings


def _load_forbidden_terms(novel: NovelContext) -> List[str]:
    """Đọc động các cụm `tránh_dịch_thành` từ glossary của chính bộ truyện hiện tại."""
    glossary_dir = getattr(novel, "glossary_dir", None)
    if not glossary_dir:
        return []
    forbidden = []
    for fname in ("characters.md", "terms.md", "factions_orgs.md"):
        fpath = glossary_dir / fname
        if not fpath.exists():
            continue
        txt = fpath.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r'-\s*\*\*tránh_dịch_thành:\*\*\s*(.+)', txt):
            for bad in re.split(r'[,/|;]', m.group(1)):
                b = bad.strip().strip('『』*')
                if len(b) >= 2:
                    forbidden.append(b)
    return list(dict.fromkeys(forbidden))


def audit_novel_chapters(novel: NovelContext) -> Dict[str, Any]:
    """Quét toàn bộ bản dịch trong translated/ để phát hiện lỗi sót raw, ngoặc, từ cấm, Convert và lệch Glossary."""
    trans = novel.list_translated_chapters()
    raw_map = dict(novel.list_raw_chapters()) if hasattr(novel, "list_raw_chapters") else {}
    issues: List[Dict[str, Any]] = []
    forbidden_terms = _load_forbidden_terms(novel)
    forbidden_re = (
        re.compile(r'(?<!\w)(?:' + "|".join(re.escape(t) for t in forbidden_terms) + r')(?!\w)')
        if forbidden_terms
        else None
    )

    for ep, fpath in trans:
        text = fpath.read_text(encoding="utf-8", errors="ignore")
        chap_problems: List[str] = []

        # 1. Kiểm tra ngoặc 『...』 không cân bằng
        open_cnt = text.count("『")
        close_cnt = text.count("』")
        if open_cnt != close_cnt:
            chap_problems.append(f"Lệch ngoặc thuật ngữ 『 ({open_cnt}) vs 』 ({close_cnt})")

        # 2. Kiểm tra sót khối [CHAPTER_SUMMARY] / [PRONOUN_UPDATES] trong bản dịch
        if "[CHAPTER_SUMMARY]" in text or "[/CHAPTER_SUMMARY]" in text:
            chap_problems.append("Sót thẻ [CHAPTER_SUMMARY] chưa tách")
        if "[PRONOUN_UPDATES]" in text or "[/PRONOUN_UPDATES]" in text:
            chap_problems.append("Sót thẻ [PRONOUN_UPDATES] chưa tách")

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

        # 5. Kiểm tra từ cấm động từ Glossary (tránh_dịch_thành)
        if forbidden_re is not None:
            forb_matches = forbidden_re.findall(body_text)
            if forb_matches:
                sample = ", ".join(list(dict.fromkeys(forb_matches))[:3])
                chap_problems.append(f"Dính từ cấm Glossary ({len(forb_matches)} chỗ): {sample}")

        # 6. Đối chiếu 2 chiều Raw ↔ Bản dịch theo Glossary (nếu có raw tương ứng)
        raw_path = raw_map.get(ep)
        if raw_path and raw_path.exists():
            raw_txt = raw_path.read_text(encoding="utf-8", errors="ignore")
            _, _, lint_warnings = lint_and_autofix_translation(novel, raw_txt, body_text, apply_autofix=False)
            if lint_warnings:
                chap_problems.append(f"Lệch Glossary ({len(lint_warnings)} mục): " + "; ".join(lint_warnings[:3]))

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
