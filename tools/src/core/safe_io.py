# -*- coding: utf-8 -*-
"""
Tầng hạ tầng an toàn (Safe I/O & Fault-Tolerant JSON Parser):
- glossary_write_lock: RLock duy nhất toàn cục chống race condition đa luồng khi ghi Glossary.
- atomic_write_text: Ghi file nguyên tử qua tệp tạm + flush + fsync + os.replace, retry khi WinError 5/32.
- parse_complete_json_object: Bóc object JSON hoàn chỉnh đầu tiên từ phản hồi AI (có fallback strict=False).
"""
import json
import os
import re
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Callable, Iterable, Optional

glossary_write_lock = threading.RLock()


def atomic_write_text(
    path: Path | str,
    content: str,
    encoding: str = "utf-8",
    retries: int = 5,
) -> None:
    """Ghi file nguyên tử: ghi ra file tạm riêng biệt, fsync, đóng handle rồi os.replace (retry khi Windows khóa file)."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target.with_name(f".{target.name}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp")
    max_attempts = max(1, int(retries) + 1)
    try:
        with open(tmp_path, "w", encoding=encoding) as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        for attempt in range(max_attempts):
            try:
                os.replace(tmp_path, target)
                return
            except PermissionError:
                if attempt + 1 >= max_attempts:
                    raise
                time.sleep(0.05)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except Exception:
            pass
        raise


def parse_complete_json_object(
    text: str,
    strict: bool = True,
    required_keys: Optional[Iterable[str]] = None,
    validator: Optional[Callable[[dict], bool]] = None,
) -> Optional[dict]:
    """Bóc tách object JSON hoàn chỉnh đầu tiên từ chuỗi phản hồi AI, bỏ qua lời dẫn/hậu chú thừa."""
    raw = str(text or "").strip()
    if not raw:
        return None
    clean = re.sub(r'\s*###END###\s*$', '', raw, flags=re.IGNORECASE).strip()
    clean = re.sub(r'^```(?:json)?\s*', '', clean, flags=re.IGNORECASE)
    clean = re.sub(r'\s*```\s*$', '', clean).strip()
    req_tuple = tuple(required_keys) if required_keys else ()

    def _scan(strict_mode: bool) -> Optional[dict]:
        decoder = json.JSONDecoder(strict=strict_mode)
        for m in re.finditer(r'\{', clean):
            try:
                parsed, _ = decoder.raw_decode(clean[m.start():])
            except json.JSONDecodeError:
                continue
            if not isinstance(parsed, dict):
                continue
            if req_tuple and not all(k in parsed for k in req_tuple):
                continue
            if validator is not None:
                try:
                    if not validator(parsed):
                        continue
                except Exception:
                    continue
            return parsed
        return None

    res = _scan(strict)
    if res is None and strict:
        res = _scan(False)
    return res
