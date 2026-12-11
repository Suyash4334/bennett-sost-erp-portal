"""Persistent PDF file validation and storage service for the College ERP Portal.

Security guarantees:
1. Accepts only genuine PDF documents:
   - Validates `.pdf` extension and rejects executable/script double-extensions.
   - Validates MIME type (`application/pdf` or `application/x-pdf`).
   - Validates actual PDF magic bytes (`%PDF-1.x` / `%PDF-2.x`), object structure (`obj`/`endobj`),
     and trailer (`%%EOF`).
   - Enforces configurable maximum file size (default 10 MB via `ERP_MAX_UPLOAD_MB`).
2. Never trusts client filenames for storage paths:
   - Generates random UUID-based storage keys under `ERP_UPLOAD_DIR`.
   - Enforces `realpath` containment checks before reading or writing any file.
"""
from __future__ import annotations

import hashlib
import os
import re
import uuid
from dataclasses import dataclass
from typing import Iterable, Optional

from fastapi import HTTPException, UploadFile, status

from .config import max_upload_bytes, max_upload_mb, upload_dir


@dataclass
class StoredPDFMetadata:
    storage_key: str
    original_filename: str
    file_size: int
    mime_type: str
    sha256: str

ALLOWED_PDF_MIME_TYPES = {
    "application/pdf",
    "application/x-pdf",
}

FORBIDDEN_DOUBLE_EXTENSIONS = {
    ".exe", ".bat", ".cmd", ".sh", ".bash", ".ps1", ".vbs", ".js", ".mjs",
    ".py", ".php", ".pl", ".rb", ".jar", ".msi", ".com", ".scr", ".dll",
    ".so", ".dylib", ".bin", ".elf", ".apk", ".html", ".htm", ".svg",
    ".zip", ".tar", ".gz", ".7z", ".rar",
}

FORBIDDEN_EXECUTABLE_EXTENSIONS = {
    ".exe", ".bat", ".cmd", ".sh", ".bash", ".ps1", ".vbs", ".msi", ".com",
    ".scr", ".dll", ".so", ".dylib", ".bin", ".elf", ".apk", ".jar",
}

FORMAT_CATEGORY_EXTENSIONS = {
    "PDF": {".pdf"},
    "DOC": {".doc", ".docx", ".odt", ".rtf"},
    "DOCX": {".doc", ".docx", ".odt", ".rtf"},
    "PPT": {".ppt", ".pptx", ".odp"},
    "PPTX": {".ppt", ".pptx", ".odp"},
    "ZIP": {".zip", ".rar", ".7z", ".tar", ".gz"},
    "IMAGES": {".png", ".jpg", ".jpeg", ".webp", ".gif"},
    "IMAGE": {".png", ".jpg", ".jpeg", ".webp", ".gif"},
    "PNG": {".png"},
    "JPG": {".jpg", ".jpeg"},
    "XLS": {".xls", ".xlsx", ".csv"},
    "XLSX": {".xls", ".xlsx", ".csv"},
    "CSV": {".csv"},
    "CODE": {".py", ".cpp", ".c", ".java", ".ts", ".js", ".ipynb", ".sql", ".txt", ".md", ".json", ".yaml", ".yml", ".v", ".sv"},
    "TXT": {".txt", ".md"},
}

EXTENSION_MIME_MAP = {
    ".pdf": "application/pdf",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".ppt": "application/vnd.ms-powerpoint",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".xls": "application/vnd.ms-excel",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".csv": "text/csv",
    ".zip": "application/zip",
    ".rar": "application/vnd.rar",
    ".7z": "application/x-7z-compressed",
    ".tar": "application/x-tar",
    ".gz": "application/gzip",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".py": "text/x-python",
    ".cpp": "text/x-c++src",
    ".c": "text/x-csrc",
    ".java": "text/x-java-source",
    ".js": "text/javascript",
    ".ts": "text/typescript",
    ".ipynb": "application/x-ipynb+json",
    ".json": "application/json",
    ".sql": "application/sql",
}

_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._\- ()]+")


def parse_allowed_extensions(allowed_formats: Optional[str]) -> Optional[ set[str] ]:
    """Convert an assignment's `allowed_formats` string (e.g. 'PDF,DOCX,ZIP,IMAGES' or 'ANY')
    into a set of lowercase file extensions (with leading dot). Returns None if 'ANY' or 'ALL'."""
    raw = (allowed_formats or "PDF").strip().upper()
    if not raw or raw in {"ANY", "ALL", "*"}:
        return None
    tokens = [t.strip().lstrip(".") for t in re.split(r"[,;/| ]+", raw) if t.strip()]
    if "ANY" in tokens or "ALL" in tokens or "*" in tokens:
        return None
    exts: set[str] = set()
    for tok in tokens:
        if tok in FORMAT_CATEGORY_EXTENSIONS:
            exts.update(FORMAT_CATEGORY_EXTENSIONS[tok])
        elif tok.lower() in {e.lstrip(".") for e in EXTENSION_MIME_MAP}:
            exts.add(f".{tok.lower()}")
        else:
            exts.add(f".{tok.lower()}")
    return exts or {".pdf"}


def sanitize_generic_filename(filename: Optional[str], fallback: str = "submission.pdf") -> str:
    if not filename:
        return fallback
    base = os.path.basename(filename.replace("\\", "/")).strip()
    cleaned = _SAFE_FILENAME_RE.sub("_", base).strip("._ ")
    return (cleaned or fallback)[:200]


def validate_and_store_flexible_bytes(
    content: bytes,
    filename: Optional[str],
    content_type: Optional[str],
    subdir: str,
    allowed_formats: Optional[str] = "PDF",
    max_mb: Optional[int] = None,
) -> StoredPDFMetadata:
    """Validate and store a file according to the teacher's configured `allowed_formats` and `max_mb`."""
    allowed_exts = parse_allowed_extensions(allowed_formats)

    # If strictly PDF-only, use the full deep PDF binary validator so existing A3 security tests pass 100%
    if allowed_exts == {".pdf"}:
        return store_pdf_bytes(
            content=content,
            filename=filename,
            content_type=content_type,
            subdir=subdir,
            max_mb=max_mb,
        )

    if not filename or "\x00" in filename:
        raise HTTPException(status_code=400, detail="A valid filename is required.")

    base_name = os.path.basename(filename.replace("\\", "/")).strip()
    lower_name = base_name.lower()
    _, ext = os.path.splitext(lower_name)

    if not ext:
        raise HTTPException(status_code=400, detail="Uploaded file must have a valid file extension.")

    if ext in FORBIDDEN_EXECUTABLE_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Executable or system binary files ('{ext}') are forbidden for security.",
        )

    stem = lower_name[: -len(ext)]
    for bad_ext in FORBIDDEN_EXECUTABLE_EXTENSIONS:
        if stem.endswith(bad_ext):
            raise HTTPException(
                status_code=400,
                detail=f"Rejected unsafe double-extension filename '{base_name}'.",
            )

    if allowed_exts is not None and ext not in allowed_exts:
        pretty_allowed = ", ".join(sorted(allowed_exts))
        raise HTTPException(
            status_code=400,
            detail=f"File format '{ext}' is not allowed for this assignment. Allowed formats: {pretty_allowed}",
        )

    size = len(content)
    if size == 0:
        raise HTTPException(status_code=400, detail="The uploaded file is empty (0 bytes).")

    effective_max_mb = max_mb if (max_mb and max_mb > 0) else max_upload_mb()
    limit_bytes = max_upload_bytes(effective_max_mb)
    if size > limit_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File size ({size / (1024 * 1024):.2f} MB) exceeds the maximum allowed limit of {effective_max_mb} MB.",
        )

    # If the file is a .pdf, still verify its %PDF- signature so corrupt/fake PDFs are caught
    if ext == ".pdf":
        if size < 32 or not content.startswith(b"%PDF-"):
            raise HTTPException(
                status_code=400,
                detail="Invalid or corrupt PDF file: missing '%PDF-' signature header.",
            )

    clean_name = sanitize_generic_filename(base_name, fallback=f"submission{ext}")
    sha256_hex = hashlib.sha256(content).hexdigest()
    safe_subdir = "/".join(
        re.sub(r"[^A-Za-z0-9_\-]", "", part)
        for part in subdir.split("/")
        if part and part not in (".", "..")
    )
    unique_name = f"{uuid.uuid4().hex}{ext}"
    storage_key = f"{safe_subdir}/{unique_name}" if safe_subdir else unique_name

    full_path = resolve_storage_path(storage_key)
    os.makedirs(os.path.dirname(full_path), exist_ok=True)
    with open(full_path, "wb") as f:
        f.write(content)

    detected_mime = EXTENSION_MIME_MAP.get(ext) or (content_type or "application/octet-stream").split(";")[0].strip()
    return StoredPDFMetadata(
        storage_key=storage_key,
        original_filename=clean_name,
        file_size=size,
        mime_type=detected_mime,
        sha256=sha256_hex,
    )


async def validate_and_store_flexible_upload(
    upload: UploadFile,
    subdir: str,
    allowed_formats: Optional[str] = "PDF",
    max_mb: Optional[int] = None,
) -> StoredPDFMetadata:
    if upload is None:
        raise HTTPException(status_code=400, detail="No file was provided in the request.")
    content = await upload.read()
    return validate_and_store_flexible_bytes(
        content=content,
        filename=upload.filename,
        content_type=upload.content_type,
        subdir=subdir,
        allowed_formats=allowed_formats,
        max_mb=max_mb,
    )


def sanitize_display_filename(filename: Optional[str], fallback: str = "submission.pdf") -> str:
    """Return a clean display filename without directory components or control chars."""
    if not filename:
        return fallback
    base = os.path.basename(filename.replace("\\", "/")).strip()
    cleaned = _SAFE_FILENAME_RE.sub("_", base).strip("._ ")
    if not cleaned:
        return fallback
    if not cleaned.lower().endswith(".pdf"):
        cleaned = f"{cleaned}.pdf"
    return cleaned[:200]


def validate_pdf_bytes(
    content: bytes,
    filename: Optional[str],
    content_type: Optional[str],
    max_mb: Optional[int] = None,
) -> str:
    """Validate that `content` is a genuine, non-empty, non-corrupt PDF within size limits.

    Returns the sanitized original filename or raises `HTTPException`.
    """
    if not filename or "\x00" in filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A valid PDF filename is required.",
        )

    base_name = os.path.basename(filename.replace("\\", "/")).strip()
    lower_name = base_name.lower()

    if not lower_name.endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files (.pdf) are accepted for assignment uploads.",
        )

    # Reject suspicious double extensions such as "malware.exe.pdf" or "script.sh.pdf"
    stem = lower_name[:-4]
    for bad_ext in FORBIDDEN_DOUBLE_EXTENSIONS:
        if stem.endswith(bad_ext):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Rejected unsafe filename '{base_name}': executable or archive extensions are forbidden.",
            )

    # Validate MIME type
    normalized_mime = (content_type or "").split(";")[0].strip().lower()
    if normalized_mime not in ALLOWED_PDF_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid MIME type '{normalized_mime or 'unknown'}'. Only 'application/pdf' is allowed.",
        )

    # Check empty file
    size = len(content)
    if size == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded PDF file is empty (0 bytes).",
        )

    # Check size limit
    effective_max_mb = max_mb if (max_mb and max_mb > 0) else max_upload_mb()
    limit_bytes = max_upload_bytes(effective_max_mb)
    if size > limit_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File size ({size / (1024 * 1024):.2f} MB) exceeds the maximum allowed limit of {effective_max_mb} MB.",
        )

    # Verify PDF magic bytes & structure (prevent renamed .exe / .txt / corrupt files)
    if size < 32 or not content.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or corrupt PDF file: missing '%PDF-' file signature header.",
        )

    header_version = content[5:8]
    if not (header_version.startswith(b"1.") or header_version.startswith(b"2.")):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported or corrupt PDF version header.",
        )

    tail = content[-1024:] if size > 1024 else content
    if b"%%EOF" not in tail:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Corrupt or truncated PDF file: missing '%%EOF' end-of-file marker.",
        )

    if b"obj" not in content or b"endobj" not in content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Corrupt or invalid PDF structure: missing PDF object definitions.",
        )

    return sanitize_display_filename(base_name)


def resolve_storage_path(storage_key: str) -> str:
    """Resolve `storage_key` inside `upload_dir()`, preventing any path traversal."""
    if not storage_key or "\x00" in storage_key:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found.")

    base_dir = os.path.realpath(upload_dir())
    os.makedirs(base_dir, exist_ok=True)

    normalized_key = storage_key.lstrip("/\\")
    candidate = os.path.realpath(os.path.join(base_dir, normalized_key))
    if candidate != base_dir and not candidate.startswith(base_dir + os.sep):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid storage key path.",
        )
    return candidate


def store_pdf_bytes(
    content: bytes,
    filename: Optional[str],
    content_type: Optional[str],
    subdir: str,
    max_mb: Optional[int] = None,
) -> StoredPDFMetadata:
    """Validate PDF bytes and persist to disk under a safe UUID storage key."""
    clean_name = validate_pdf_bytes(content, filename, content_type, max_mb=max_mb)
    sha256_hex = hashlib.sha256(content).hexdigest()
    safe_subdir = "/".join(
        re.sub(r"[^A-Za-z0-9_\-]", "", part)
        for part in subdir.split("/")
        if part and part not in (".", "..")
    )
    unique_name = f"{uuid.uuid4().hex}.pdf"
    storage_key = f"{safe_subdir}/{unique_name}" if safe_subdir else unique_name

    full_path = resolve_storage_path(storage_key)
    os.makedirs(os.path.dirname(full_path), exist_ok=True)
    with open(full_path, "wb") as f:
        f.write(content)

    return StoredPDFMetadata(
        storage_key=storage_key,
        original_filename=clean_name,
        file_size=len(content),
        mime_type="application/pdf",
        sha256=sha256_hex,
    )


async def validate_and_store_upload(
    upload: UploadFile,
    subdir: str,
    max_mb: Optional[int] = None,
) -> StoredPDFMetadata:
    """Read an uploaded `UploadFile`, validate it as a genuine PDF, and store it on disk."""
    if upload is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No PDF file was provided in the request.",
        )
    content = await upload.read()
    return store_pdf_bytes(
        content=content,
        filename=upload.filename,
        content_type=upload.content_type,
        subdir=subdir,
        max_mb=max_mb,
    )


def build_valid_pdf_bytes(title: str, lines: Iterable[str]) -> bytes:
    """Build a valid, standards-compliant 1-page PDF 1.4 document for seeded records & tests."""
    def _esc(text: str) -> str:
        return (
            text.replace("\\", "\\\\")
            .replace("(", "\\(")
            .replace(")", "\\)")
            .encode("latin-1", errors="replace")
            .decode("latin-1")
        )

    stream_lines = [
        "BT",
        "/F1 14 Tf",
        "50 750 Td",
        f"({_esc(title)}) Tj",
        "/F1 10 Tf",
        "0 -24 Td",
    ]
    for line in lines:
        stream_lines.append(f"({_esc(line)}) Tj")
        stream_lines.append("0 -16 Td")
    stream_lines.append("ET")
    stream_data = "\n".join(stream_lines).encode("latin-1")

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n"
        ),
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        f"5 0 obj\n<< /Length {len(stream_data)} >>\nstream\n".encode("latin-1")
        + stream_data
        + b"\nendstream\nendobj\n",
    ]

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)

    xref_offset = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n".encode("latin-1"))
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))

    out.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode(
            "latin-1"
        )
    )
    return bytes(out)
