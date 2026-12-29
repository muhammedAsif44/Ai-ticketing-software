"""Turn an email body into safe plain text, and cut the quoted part of a reply.

No HTML is ever kept: tags are dropped, scripts and styles with their
content, and HTML entities become plain characters. The app shows message
text as text, so nothing from an email can run in the browser.
"""

import re
from html.parser import HTMLParser

from app.services.email_out import REPLY_MARKER

# Content inside these tags is dropped. blockquote: the quoted email in
# HTML replies (Gmail, Apple Mail).
_SKIP = {"script", "style", "head", "title", "noscript", "template", "blockquote"}
_BLOCK = {
    "address", "article", "br", "dd", "div", "dl", "dt", "footer", "h1", "h2",
    "h3", "h4", "h5", "h6", "header", "hr", "li", "ol", "p", "pre", "section",
    "table", "tr", "ul",
}  # fmt: skip
# List items and table rows: one per line, with no empty line between them.
_ROW = {"li", "tr", "dt", "dd"}


class _TextOnly(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skipping = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _SKIP:
            self.skipping += 1
        elif tag in _BLOCK:
            self.parts.append("\n")
            if tag == "li":
                self.parts.append("- ")

    def handle_endtag(self, tag: str) -> None:
        if tag in _SKIP:
            self.skipping = max(0, self.skipping - 1)
        elif tag in _BLOCK and tag not in _ROW:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self.skipping:
            self.parts.append(re.sub(r"\s+", " ", data))


def tidy(text: str) -> str:
    """Trim every line and keep at most one empty line in a row."""
    lines = [line.strip() for line in text.replace("\r\n", "\n").split("\n")]
    out: list[str] = []
    for line in lines:
        if line or (out and out[-1]):
            out.append(line)
    return "\n".join(out).strip()


def html_to_text(html: str) -> str:
    parser = _TextOnly()
    parser.feed(html)
    parser.close()
    return tidy("".join(parser.parts))


# A line that starts the quoted email in a reply.
_QUOTE_START = [
    re.compile(r"^-{2,}\s*Original Message\s*-{2,}", re.IGNORECASE),  # Outlook
    re.compile(r"^_{10,}$"),  # Outlook on the web
    re.compile(r"^On .{4,300}wrote:$", re.DOTALL),  # Gmail, Apple Mail
]
_WROTE = re.compile(r"^On .{4,300}wrote:$", re.DOTALL)


def _unquoted(line: str) -> str:
    return line.lstrip("> \t").strip()


def reply_part(text: str) -> str:
    """Only what the person wrote, without the email they replied to."""
    out: list[str] = []
    for line in text.replace("\r\n", "\n").split("\n"):
        plain = _unquoted(line)
        if plain == REPLY_MARKER or any(p.match(line.strip()) for p in _QUOTE_START):
            break
        if line.rstrip() == "--":  # "-- " starts an email signature
            break
        out.append(line)
    while out and (not out[-1].strip() or out[-1].lstrip().startswith(">")):
        out.pop()
    # "On Mon, ... <x@y> wrote:" is often wrapped over two or three lines.
    for size in (3, 2, 1):
        tail = " ".join(line.strip() for line in out[-size:])
        if len(out) >= size and _WROTE.match(tail):
            del out[-size:]
            break
    return tidy("\n".join(out))
