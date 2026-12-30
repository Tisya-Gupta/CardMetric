"""Print the OpenAPI document: python -m app.cli.openapi > ../frontend/openapi.json"""

import json

from app.main import app

if __name__ == "__main__":
    print(json.dumps(app.openapi(), indent=2, sort_keys=True, ensure_ascii=False))
