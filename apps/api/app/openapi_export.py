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
    target.write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python -m app.openapi_export <output file>")
    write_openapi(Path(sys.argv[1]))
