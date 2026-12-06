# -*- coding: utf-8 -*-
"""
Quản lý lịch sử Snapshot Undo / Redo dùng chung cho Glossary và Biên Tập Chương.
Lưu các bản sao cục bộ theo từng bộ truyện trong .history/ hoặc .editor_history/.
"""
import json
import shutil
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


_HISTORY_LOCK = threading.Lock()


class SnapshotHistory:
    """Quản lý ngăn xếp Undo / Redo bằng snapshot file trên ổ đĩa."""

    def __init__(self, history_root: Path, max_steps: int = 15):
        self.history_root = history_root
        self.max_steps = max_steps
        self.meta_file = history_root / "meta.json"

    def _load_meta(self) -> Dict[str, List[Dict[str, Any]]]:
        if self.meta_file.exists():
            try:
                data = json.loads(self.meta_file.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return {
                        "undo": list(data.get("undo") or []),
                        "redo": list(data.get("redo") or []),
                    }
            except Exception:
                pass
        return {"undo": [], "redo": []}

    def _save_meta(self, meta: Dict[str, List[Dict[str, Any]]]) -> None:
        self.history_root.mkdir(parents=True, exist_ok=True)
        self.meta_file.write_text(
            json.dumps(meta, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _remove_snap_dir(self, snap_id: str) -> None:
        snap_dir = self.history_root / snap_id
        if snap_dir.exists():
            shutil.rmtree(snap_dir, ignore_errors=True)

    def _write_snapshot_files(self, snap_id: str, files: Dict[str, Path]) -> Dict[str, bool]:
        snap_dir = self.history_root / snap_id
        snap_dir.mkdir(parents=True, exist_ok=True)
        file_states: Dict[str, bool] = {}
        for rel_key, src_path in files.items():
            exists = src_path.exists() and src_path.is_file()
            file_states[rel_key] = exists
            if exists:
                dest = snap_dir / rel_key
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src_path, dest)
        return file_states

    def _safe_target(self, base_dir: Path, rel_key: str) -> Optional[Path]:
        try:
            base_res = base_dir.resolve()
            cand = (base_res / rel_key).resolve()
            if cand == base_res or base_res in cand.parents:
                return cand
        except Exception:
            pass
        return None

    def capture(self, label: str, files: Dict[str, Path]) -> str:
        """Chụp snapshot trước khi thay đổi file; xóa nhánh Redo và giới hạn max_steps."""
        with _HISTORY_LOCK:
            meta = self._load_meta()
            now = datetime.now()
            snap_id = now.strftime("%Y%m%d_%H%M%S_%f")
            file_states = self._write_snapshot_files(snap_id, files)

            meta["undo"].append({
                "id": snap_id,
                "label": label,
                "ts": now.strftime("%H:%M:%S"),
                "files": file_states,
            })

            for old in meta["redo"]:
                self._remove_snap_dir(old["id"])
            meta["redo"] = []

            while len(meta["undo"]) > self.max_steps:
                evicted = meta["undo"].pop(0)
                self._remove_snap_dir(evicted["id"])

            self._save_meta(meta)
            return snap_id

    def discard_if_unchanged(self, snap_id: str, files: Dict[str, Path]) -> bool:
        """Xóa snapshot nếu toàn bộ file sau thao tác không khác gì bản đã chụp."""
        with _HISTORY_LOCK:
            meta = self._load_meta()
            if not meta["undo"] or meta["undo"][-1]["id"] != snap_id:
                return False
            entry = meta["undo"][-1]
            snap_dir = self.history_root / snap_id
            for rel_key, cur_path in files.items():
                was_present = bool(entry["files"].get(rel_key, False))
                now_present = cur_path.exists() and cur_path.is_file()
                if was_present != now_present:
                    return False
                if was_present and now_present:
                    snap_file = snap_dir / rel_key
                    if not snap_file.exists() or snap_file.read_bytes() != cur_path.read_bytes():
                        return False

            meta["undo"].pop()
            self._remove_snap_dir(snap_id)
            self._save_meta(meta)
            return True

    def _step(self, direction: str, base_dir: Path) -> Dict[str, Any]:
        src_stack = "undo" if direction == "undo" else "redo"
        dst_stack = "redo" if direction == "undo" else "undo"
        with _HISTORY_LOCK:
            meta = self._load_meta()
            if not meta[src_stack]:
                return {
                    "success": False,
                    "error": "Không có bước nào để hoàn tác" if direction == "undo" else "Không có bước nào để làm lại",
                    **self._format_status(meta),
                }

            entry = meta[src_stack].pop()
            snap_id = entry["id"]
            snap_dir = self.history_root / snap_id

            target_files: Dict[str, Path] = {}
            for rel_key in entry["files"]:
                target = self._safe_target(base_dir, rel_key)
                if target is not None:
                    target_files[rel_key] = target

            counter_id = datetime.now().strftime("%Y%m%d_%H%M%S_%f") + f"_{dst_stack}"
            counter_states = self._write_snapshot_files(counter_id, target_files)
            meta[dst_stack].append({
                "id": counter_id,
                "label": entry["label"],
                "ts": entry["ts"],
                "files": counter_states,
            })

            for rel_key, target_path in target_files.items():
                should_exist = bool(entry["files"].get(rel_key, False))
                snap_file = snap_dir / rel_key
                if should_exist and snap_file.exists():
                    target_path.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(snap_file, target_path)
                elif not should_exist and target_path.exists():
                    target_path.unlink()

            self._remove_snap_dir(snap_id)
            while len(meta[dst_stack]) > self.max_steps:
                evicted = meta[dst_stack].pop(0)
                self._remove_snap_dir(evicted["id"])

            self._save_meta(meta)
            return {
                "success": True,
                "label": entry["label"],
                "ts": entry["ts"],
                "restored_files": list(target_files.keys()),
                **self._format_status(meta),
            }

    def undo(self, base_dir: Path) -> Dict[str, Any]:
        """Khôi phục trạng thái trước thao tác gần nhất."""
        return self._step("undo", base_dir)

    def redo(self, base_dir: Path) -> Dict[str, Any]:
        """Áp dụng lại thao tác vừa hoàn tác."""
        return self._step("redo", base_dir)

    def _format_status(self, meta: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Any]:
        u = meta["undo"]
        r = meta["redo"]
        return {
            "undo_count": len(u),
            "redo_count": len(r),
            "next_undo": {"label": u[-1]["label"], "ts": u[-1]["ts"]} if u else None,
            "next_redo": {"label": r[-1]["label"], "ts": r[-1]["ts"]} if r else None,
        }

    def status(self) -> Dict[str, Any]:
        """Trả về thông tin số bước Undo / Redo hiện có."""
        with _HISTORY_LOCK:
            return self._format_status(self._load_meta())


def append_glossary_changelog(
    glossary_dir: Path,
    source: str,
    action: str,
    summary: str,
    max_entries: int = 200,
) -> None:
    """Ghi 1 dòng lịch sử thay đổi Glossary (chỉ đọc) vào glossary/changelog.json."""
    if not summary:
        return
    changelog_file = glossary_dir / "changelog.json"
    entry = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "source": source,
        "action": action,
        "summary": summary,
    }
    with _HISTORY_LOCK:
        items: List[Dict[str, Any]] = []
        if changelog_file.exists():
            try:
                loaded = json.loads(changelog_file.read_text(encoding="utf-8"))
                if isinstance(loaded, list):
                    items = loaded
            except Exception:
                items = []
        items.insert(0, entry)
        if len(items) > max_entries:
            items = items[:max_entries]
        glossary_dir.mkdir(parents=True, exist_ok=True)
        changelog_file.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")


def read_glossary_changelog(glossary_dir: Path, limit: int = 200) -> List[Dict[str, Any]]:
    """Đọc danh sách lịch sử thay đổi Glossary gần nhất."""
    changelog_file = glossary_dir / "changelog.json"
    if not changelog_file.exists():
        return []
    with _HISTORY_LOCK:
        try:
            loaded = json.loads(changelog_file.read_text(encoding="utf-8"))
            if isinstance(loaded, list):
                return loaded[:limit]
        except Exception:
            pass
    return []
