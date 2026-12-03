import re
import time
import hashlib
import secrets
from collections import defaultdict, deque
from pathlib import Path
from typing import Tuple, Set
from fastapi import HTTPException, Request, UploadFile
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from backend.utils.config import settings
from backend.utils.logging_config import logger

ALLOWED_IMAGE_EXTENSIONS: Set[str] = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
ALLOWED_IMAGE_MIMES: Set[str] = {
    "image/png", "image/jpeg", "image/jpg", "image/webp", "image/bmp", "image/tiff"
}
ALLOWED_DATA_EXTENSIONS: Set[str] = {".csv", ".txt", ".xy", ".dat", ".tsv", ".cif"}


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Sliding-window per-IP rate limiter for API endpoints."""

    def __init__(self, app, requests_per_minute: int = 90):
        super().__init__(app)
        self.requests_per_minute = max(10, requests_per_minute)
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        # Do not rate limit static assets or health probe
        if not path.startswith("/api") or path in ("/api/health", "/api"):
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        now = time.time()
        window_start = now - 60.0
        q = self._hits[client_ip]
        while q and q[0] < window_start:
            q.popleft()

        if len(q) >= self.requests_per_minute:
            return JSONResponse(
                status_code=429,
                content={
                    "detail": "Rate limit exceeded. Please wait briefly before sending more requests.",
                    "retry_after_seconds": 10,
                },
            )

        q.append(now)
        return await call_next(request)


def sanitize_filename(filename: str) -> str:
    base = Path(filename or "upload").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return cleaned[:100] or "upload"


async def validate_and_save_upload(
    file: UploadFile,
    kind: str = "image",
    max_mb: int | None = None,
) -> Tuple[Path, bytes, str]:
    """
    Validates uploaded file extension, MIME type, and size, then persists safely to UPLOADS_DIR.
    Returns (saved_path, raw_bytes, content_type).
    """
    max_bytes = (max_mb or settings.MAX_UPLOAD_MB) * 1024 * 1024
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(raw) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum allowed size of {max_mb or settings.MAX_UPLOAD_MB} MB.",
        )

    ext = Path(file.filename or "").suffix.lower()
    ctype = (file.content_type or "").lower()

    if kind == "image":
        if ext and ext not in ALLOWED_IMAGE_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported image extension '{ext}'. Allowed: {sorted(ALLOWED_IMAGE_EXTENSIONS)}",
            )
        if ctype and not (ctype in ALLOWED_IMAGE_MIMES or ctype.startswith("image/")):
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported MIME type '{ctype}'. Expected an image.",
            )
        # Magic bytes sanity check
        is_png = raw.startswith(b"\x89PNG")
        is_jpg = raw.startswith(b"\xff\xd8\xff")
        is_webp = raw[:4] == b"RIFF" and raw[8:12] == b"WEBP"
        is_bmp = raw.startswith(b"BM")
        is_tiff = raw.startswith(b"II*\x00") or raw.startswith(b"MM\x00*")
        if not (is_png or is_jpg or is_webp or is_bmp or is_tiff):
            raise HTTPException(status_code=400, detail="Invalid or corrupted image file signature.")
    elif kind == "data":
        if ext and ext not in ALLOWED_DATA_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file extension '{ext}'. Allowed: {sorted(ALLOWED_DATA_EXTENSIONS)}",
            )

    digest = hashlib.sha256(raw).hexdigest()[:12]
    safe_name = sanitize_filename(file.filename or f"asset_{secrets.token_hex(4)}{ext}")
    target = settings.UPLOADS_DIR / f"{digest}_{safe_name}"
    if not target.exists():
        target.write_bytes(raw)
    logger.info(f"Validated and stored upload ({kind}): {target.name} ({len(raw)} bytes)")
    return target, raw, ctype or "application/octet-stream"
