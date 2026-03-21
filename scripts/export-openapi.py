#!/usr/bin/env python3
"""Export OpenAPI schema from FastAPI app without running the server."""
import json
import os
import sys

os.environ.setdefault("APP_ENV", "test")

from backend.main import app

schema = app.openapi()
output = sys.argv[1] if len(sys.argv) > 1 else "/dev/stdout"
with open(output, "w") as f:
    json.dump(schema, f, indent=2)
    f.write("\n")
