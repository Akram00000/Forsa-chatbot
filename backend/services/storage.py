"""
Storage abstraction for local filesystem or Minio.
"""
import os
from pathlib import Path
from typing import BinaryIO
import logging


logger = logging.getLogger(__name__)


class StorageService:
    def __init__(self):
        self.backend = os.getenv("STORAGE_BACKEND", "local")
        self.base_dir = Path(os.getenv("STORAGE_LOCAL_DIR", Path(__file__).resolve().parent.parent / "data" / "raw"))
        self.base_dir.mkdir(parents=True, exist_ok=True)
        # Minio config placeholders; integration can be added when credentials provided

    def save(self, filename: str, content: bytes, subdir: str | None = None) -> str:
        if self.backend == "local":
            # Handle nested folder paths (e.g., "folder1/folder2/folder3")
            if subdir:
                # Normalize path separators and remove leading/trailing slashes
                subdir = subdir.strip().replace("\\", "/").strip("/")
                # Split into path components and join with Path for proper handling
                target_dir = self.base_dir
                for part in subdir.split("/"):
                    if part:  # Skip empty parts
                        target_dir = target_dir / part
            else:
                target_dir = self.base_dir
            target_dir.mkdir(parents=True, exist_ok=True)
            target = target_dir / filename
            target.write_bytes(content)
            logger.info(f"[STORAGE] Saved file to: {target} (subdir: {subdir})")
            return str(target)
        raise NotImplementedError("Minio backend not yet configured")

    def url_for(self, path: str) -> str:
        # For local, return path; for Minio, return presigned URL (not implemented)
        return path

