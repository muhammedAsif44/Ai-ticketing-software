import pytest

from app.services.file_types import sniff

ZIP = b"PK\x03\x04" + b"\x00" * 20


@pytest.mark.parametrize(
    ("name", "data", "expected"),
    [
        ("a.png", b"\x89PNG\r\n\x1a\nrest", "image/png"),
        ("a.jpg", b"\xff\xd8\xff\xe0rest", "image/jpeg"),
        ("a.gif", b"GIF89a....", "image/gif"),
        ("a.webp", b"RIFF\x00\x00\x00\x00WEBPVP8 ", "image/webp"),
        ("a.pdf", b"%PDF-1.4", "application/pdf"),
        (
            "a.docx",
            ZIP,
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ),
        ("a.zip", ZIP, "application/zip"),
        ("notes.txt", "Café notes".encode(), "text/plain"),
        ("data.csv", b"a,b\n1,2", "text/csv"),
        # Named like a picture, but it is a program.
        ("photo.png", b"MZ\x90\x00", None),
        ("page.html", b"<html><script>", None),
        ("icon.svg", b"<svg onload=alert(1)>", None),
        ("a.jar", ZIP, None),
        ("bin.txt", b"\x00\x01\x02", None),
    ],
)
def test_real_type_from_first_bytes(
    name: str, data: bytes, expected: str | None
) -> None:
    assert sniff(name, data) == expected
