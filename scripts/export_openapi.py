"""Export versioned FastAPI OpenAPI schema to contracts/openapi/openapi.json."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API_DIR = ROOT / "apps" / "api"
ANALYTICS_DIR = ROOT / "analytics"
sys.path.insert(0, str(API_DIR))
sys.path.insert(0, str(ANALYTICS_DIR))

os.environ.setdefault("APP_ENV", "development")
os.environ.setdefault("AUTH_MODE", "dev_token")
os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.main import app  # noqa: E402


def main() -> None:
    out_path = ROOT / "contracts" / "openapi" / "openapi.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    schema = app.openapi()
    out_path.write_text(json.dumps(schema, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Exported OpenAPI schema ({len(schema.get('paths', {}))} paths) -> {out_path}")


if __name__ == "__main__":
    main()
