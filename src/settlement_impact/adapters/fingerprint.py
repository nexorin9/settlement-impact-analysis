"""文件指纹幂等：按（大小, mtime, sha256）登记批次，重复投递短路。

医保办把同一份清算反馈再放一次、或目录监听重复触发时，必须产出 0 条重复差异。
指纹登记表可落盘（SQLite 之外的轻量 JSON），跨进程重启仍认得已处理批次。
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class FileFingerprint:
    size: int
    mtime_ns: int
    sha256: str

    def key(self) -> str:
        return f"{self.size}:{self.mtime_ns}:{self.sha256}"


def fingerprint(path: str | Path) -> FileFingerprint:
    p = Path(path)
    st = p.stat()
    digest = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return FileFingerprint(size=st.st_size, mtime_ns=st.st_mtime_ns, sha256=digest.hexdigest())


class FingerprintRegistry:
    """已处理批次指纹登记。命中即短路，不重复产出差异。"""

    def __init__(self, store_path: str | Path | None = None):
        self.store_path = Path(store_path) if store_path else None
        self._seen: set[str] = set()
        if self.store_path and self.store_path.exists():
            try:
                data = json.loads(self.store_path.read_text(encoding="utf-8"))
                self._seen = set(data.get("fingerprints", []))
            except (ValueError, OSError):
                self._seen = set()

    def is_duplicate(self, fp: FileFingerprint) -> bool:
        return fp.key() in self._seen

    def register(self, fp: FileFingerprint) -> bool:
        """登记指纹；返回 True 表示新登记，False 表示重复。"""
        key = fp.key()
        if key in self._seen:
            return False
        self._seen.add(key)
        self._save()
        return True

    def _save(self) -> None:
        if self.store_path is None:
            return
        self.store_path.parent.mkdir(parents=True, exist_ok=True)
        self.store_path.write_text(
            json.dumps({"fingerprints": sorted(self._seen)}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def __len__(self) -> int:
        return len(self._seen)
