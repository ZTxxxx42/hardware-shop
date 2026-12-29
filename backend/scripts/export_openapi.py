"""导出 FastAPI OpenAPI 3.1 Schema，供三端前端生成共享 TypeScript 类型。

用法（在 backend/ 目录）：
    python -m scripts.export_openapi ../docs/api/openapi.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from app.main import app


def main() -> None:
    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("../docs/api/openapi.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    schema = app.openapi()
    out_path.write_text(json.dumps(schema, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[export_openapi] 已导出 OpenAPI Schema -> {out_path.resolve()}")


if __name__ == "__main__":
    main()
