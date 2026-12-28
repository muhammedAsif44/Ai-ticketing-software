"""Write the API's OpenAPI file without starting the server.

Run: uv run python -m app.openapi_export ../web/openapi.json
The web app builds its TypeScript client from that file (pnpm client).
"""

import json
import sys
from pathlib import Path

from app.main import app


def write_openapi(target: Path) -> None:
    text = json.dumps(app.openapi(), indent=2, ensure_ascii=False)
    # Bytes, not write_text: on Windows write_text turns \n into \r\n.
    target.write_bytes((text + "\n").encode("utf-8"))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python -m app.openapi_export <output file>")
    write_openapi(Path(sys.argv[1]))
