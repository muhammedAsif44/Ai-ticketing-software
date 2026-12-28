"""Find a file's real type from its first bytes, not from its name.

Only types support teams need are allowed. Anything else, such as programs,
web pages or SVG images (which can carry scripts), is refused.
"""

from pathlib import PurePath

_SIGNATURES: tuple[tuple[bytes, str], ...] = (
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"GIF87a", "image/gif"),
    (b"GIF89a", "image/gif"),
    (b"%PDF-", "application/pdf"),
)

# Office files are ZIP files inside, so the name tells which one it is.
_ZIP_TYPES = {
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".pptx": (
        "application/vnd.openxmlformats-officedocument.presentationml.presentation"
    ),
    ".zip": "application/zip",
}

# Plain text has no signature: allowed for these names when it is valid UTF-8.
_TEXT_TYPES = {
    ".txt": "text/plain",
    ".log": "text/plain",
    ".csv": "text/csv",
    ".json": "application/json",
    ".md": "text/markdown",
}

ALLOWED_HINT = "Use images (PNG, JPEG, GIF, WebP), PDF, Office files, ZIP or text."


def _is_text(data: bytes) -> bool:
    if b"\x00" in data:
        return False
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True


def sniff(file_name: str, data: bytes) -> str | None:
    """The file's content type, or None when the type is not allowed."""
    ext = PurePath(file_name).suffix.lower()
    for magic, kind in _SIGNATURES:
        if data.startswith(magic):
            return kind
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data.startswith(b"PK\x03\x04"):
        return _ZIP_TYPES.get(ext)
    if ext in _TEXT_TYPES and _is_text(data):
        return _TEXT_TYPES[ext]
    return None
