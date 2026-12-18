#!/usr/bin/env python3
"""Keep the Postman collection's JSON schemas in step with the API's OpenAPI document.

Every response type the collection checks has one collection variable, ``schema_<Name>``, holding a JSON schema made
from the OpenAPI component of that name (references resolved, descriptive keywords dropped). Requests validate against
it with ``pm.response.to.have.jsonSchema(JSON.parse(pm.collectionVariables.get("schema_UserRead")))``.

    python scripts/postman_schemas.py           # rewrite the schema variables in the collection
    python scripts/postman_schemas.py --check   # exit 1 when they differ from the API (nothing is written)

Run it from the repo root after a change to a response model.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, TypeAlias

ROOT = Path(__file__).resolve().parents[1]
COLLECTION = ROOT / "tests" / "postman" / "AdBanao.postman_collection.json"
PREFIX = "schema_"
# The response types the collection checks; "X[]" is a list of X.
NAMES = [
    "UserRead",
    "BrandRead",
    "ProductRead",
    "ProductImageResult",
    "Readiness",
    "AdRead",
    "AdRead[]",
    "VerificationRead",
    "Overview",
    "ErrorBody",
]
# /health answers a plain dict in OpenAPI, so its shape is written here.
# A JSON value as OpenAPI and the Postman schemas hold it.
JsonValue: TypeAlias = "dict[str, JsonValue] | list[JsonValue] | str | int | float | bool | None"
EXTRA: dict[str, dict[str, Any]] = {
    "Health": {"type": "object", "required": ["status"], "properties": {"status": {"const": "ok"}}},
}
# Descriptive keywords do not constrain a response, and `format` would need Ajv format plugins in Postman.
DROPPED = {"title", "description", "examples", "example", "default", "format", "contentMediaType", "discriminator"}
# A user as the API returns it must never carry a password field, whatever OpenAPI says.
NO_SECRETS: dict[str, JsonValue] = {"not": {"anyOf": [{"required": ["password"]}, {"required": ["password_hash"]}]}}


def openapi() -> dict[str, Any]:
    """The API's OpenAPI document, built in-process (no server needed)."""
    sys.path.insert(0, str(ROOT / "backend"))
    os.environ.setdefault("APP_ENV", "development")
    from app.main import app  # noqa: PLC0415  (needs backend/ on the path first)

    return app.openapi()


def resolve(node: JsonValue, components: dict[str, Any]) -> JsonValue:
    """The schema with every $ref replaced by its component and descriptive keywords removed."""
    if isinstance(node, list):
        return [resolve(item, components) for item in node]
    if not isinstance(node, dict):
        return node
    reference = node.get("$ref")
    if isinstance(reference, str):
        return resolve(components[reference.rsplit("/", 1)[-1]], components)
    result: dict[str, JsonValue] = {}
    for key, value in node.items():
        if key in DROPPED:
            continue
        # `properties` maps field names to schemas: a field may be called "title" or "description".
        if key == "properties" and isinstance(value, dict):
            result[key] = {name: resolve(schema, components) for name, schema in value.items()}
        else:
            result[key] = resolve(value, components)
    return result


def schemas(document: dict[str, Any]) -> dict[str, str]:
    """Variable name -> compact JSON schema text, for every name in NAMES and EXTRA."""
    components = document["components"]["schemas"]
    built: dict[str, Any] = dict(EXTRA)
    for name in NAMES:
        item = resolve(components[name.removesuffix("[]")], components)
        if name.removesuffix("[]") == "UserRead" and isinstance(item, dict):
            item |= NO_SECRETS
        built[name.replace("[]", "List")] = {"type": "array", "items": item} if name.endswith("[]") else item
    return {PREFIX + name: json.dumps(schema, separators=(",", ":"), sort_keys=True) for name, schema in built.items()}


def main() -> int:
    """Rewrite or check the schema variables."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="only report differences; exit 1 if any")
    arguments = parser.parse_args()
    collection = json.loads(COLLECTION.read_text(encoding="utf-8"))
    wanted = schemas(openapi())
    variables = [v for v in collection.get("variable", []) if not v["key"].startswith(PREFIX)]
    current = {v["key"]: v["value"] for v in collection.get("variable", []) if v["key"].startswith(PREFIX)}
    if arguments.check:
        stale = sorted(set(wanted) ^ set(current) | {k for k in wanted if current.get(k) != wanted[k]})
        for key in stale:
            print(f"{key}: differs from the API's OpenAPI; run python scripts/postman_schemas.py")
        return 1 if stale else 0
    collection["variable"] = variables + [{"key": key, "value": value} for key, value in sorted(wanted.items())]
    COLLECTION.write_text(json.dumps(collection, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(wanted)} schemas written to {COLLECTION.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
