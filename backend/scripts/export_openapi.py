"""Write the OpenAPI schema to docs/openapi.json. Run after any contract change."""

import json
from pathlib import Path

from api.main import app

out = Path(__file__).resolve().parents[2] / "docs" / "openapi.json"
out.write_text(json.dumps(app.openapi(), indent=2) + "\n")
print(f"wrote {out}")
