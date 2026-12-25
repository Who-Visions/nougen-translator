"""Schema mode and NouGenSeasons theme-pack generator (stdlib only).

Deterministic core first: plain English in -> validated JSON Schema, REST API
schema (entities, fields, types, required, CRUD routes), or NouGenSeasons
theme-pack spec out.

Optional LLM adapter second: discovers available models via list_models(),
selects from config or discovery (no hardcoded model names, no keys in code),
probes the selected model before generating, validates the response, and falls
back cleanly to the deterministic output on any error.
"""

from __future__ import annotations

import json
import math
import os
import re
import urllib.error
import urllib.request
from collections.abc import Iterable, Mapping
from typing import Any, Callable
from urllib.parse import parse_qsl

VALID_TYPES = frozenset({"string", "number", "integer", "boolean", "array", "object"})
FLAT_VALID_TYPES = frozenset({"string", "number", "boolean", "array", "object"})
VALID_METHODS = frozenset({"GET", "POST", "PUT", "PATCH", "DELETE"})
JSON_SCHEMA_DRAFT = "https://json-schema.org/draft/2020-12/schema"
NOUGEN_SEASONS_REPO = "https://github.com/Who-Visions/NouGenSeasons"

QUERY_FILTER_OPERATORS: dict[str, str] = {
    "_gt": "gt",
    "_lt": "lt",
    "_gte": "gte",
    "_lte": "lte",
    "_contains": "contains",
    "_startsWith": "startsWith",
    "_endsWith": "endsWith",
}
_ORDERED_FILTER_OPERATORS: tuple[tuple[str, str], ...] = tuple(
    sorted(QUERY_FILTER_OPERATORS.items(), key=lambda item: -len(item[0]))
)
OPERATORS_BY_TYPE: dict[str, tuple[str, ...]] = {
    "number": ("_gt", "_lt", "_gte", "_lte"),
    "integer": ("_gt", "_lt", "_gte", "_lte"),
    "string": ("_contains", "_startsWith", "_endsWith"),
    "boolean": (),
}
_SKIP_FILTER_PARAMS = frozenset({"page", "limit", "id", "sort", "order"})
_IDENTITY_EXACT = frozenset({"name", "title", "id", "uuid", "guid", "slug", "sku"})
_IDENTITY_SUFFIXES = ("-name", "-title", "-id")

_AUTH_RE = re.compile(
    r"\b(api\s*key|x-api-key|requires?\s+auth(?:entication)?|authenticated|protected)\b",
    re.IGNORECASE,
)
_LEADING_VERBS_RE = re.compile(
    r"^(?:create|build|make|store|manage|track|design|define|generate|add|set\s+up)\s+"
    r"(?:an?\s+|the\s+)?",
    re.IGNORECASE,
)
_API_SUFFIX_RE = re.compile(r"\b(?:rest\s+)?(?:api|schema|endpoint|service|table|model)\b", re.IGNORECASE)

_HOLIDAYS: dict[str, dict[str, Any]] = {
    "christmas": {
        "id": "christmas",
        "label": "Christmas",
        "triggers": (r"\bchristmas\b", r"\bxmas\b", r"\byule\b"),
        "rule": {"kind": "fixed", "month": 12, "day": 25},
        "tokens": {
            "--season-bg": "#0f1f18",
            "--season-fg": "#f7f3e8",
            "--season-accent": "#f0645a",
            "--season-surface": "#172d23",
            "--season-border": "#d4af37",
            "--season-radius": "12px",
            "--season-shadow": "0 8px 24px rgba(15, 31, 24, 0.35)",
        },
        "effect": "snow",
        "banner_text": "Happy Holidays",
    },
    "halloween": {
        "id": "halloween",
        "label": "Halloween",
        "triggers": (r"\bhalloween\b", r"\bspooky\b", r"\ball\s+hallows\b"),
        "rule": {"kind": "fixed", "month": 10, "day": 31},
        "tokens": {
            "--season-bg": "#14101c",
            "--season-fg": "#f5efe6",
            "--season-accent": "#ff7518",
            "--season-surface": "#211a2e",
            "--season-border": "#6b3fa0",
            "--season-radius": "10px",
            "--season-shadow": "0 8px 24px rgba(20, 16, 28, 0.45)",
        },
        "effect": "embers",
        "banner_text": "Happy Halloween",
    },
    "st-patricks": {
        "id": "st-patricks",
        "label": "St. Patrick's Day",
        "triggers": (r"st\.?\s*patrick'?s?", r"\bshamrock\b", r"\bclover\b"),
        "rule": {"kind": "fixed", "month": 3, "day": 17},
        "tokens": {
            "--season-bg": "#0d2417",
            "--season-fg": "#f4faf5",
            "--season-accent": "#28b665",
            "--season-surface": "#153624",
            "--season-border": "#d4af37",
            "--season-radius": "12px",
            "--season-shadow": "0 8px 24px rgba(13, 36, 23, 0.35)",
        },
        "effect": "clovers",
        "banner_text": "Happy St. Patrick's Day",
    },
    "valentines": {
        "id": "valentines",
        "label": "Valentine's Day",
        "triggers": (r"\bvalentine'?s?\b", r"\bhearts?\s+day\b"),
        "rule": {"kind": "fixed", "month": 2, "day": 14},
        "tokens": {
            "--season-bg": "#211018",
            "--season-fg": "#fff5f7",
            "--season-accent": "#f45d82",
            "--season-surface": "#311824",
            "--season-border": "#f29cb0",
            "--season-radius": "14px",
            "--season-shadow": "0 8px 24px rgba(33, 16, 24, 0.35)",
        },
        "effect": "hearts",
        "banner_text": "Happy Valentine's Day",
    },
    "new-year": {
        "id": "new-year",
        "label": "New Year's Day",
        "triggers": (r"\bnew\s*year'?s?\b", r"\bnye\b"),
        "rule": {"kind": "fixed", "month": 1, "day": 1},
        "tokens": {
            "--season-bg": "#111322",
            "--season-fg": "#f8f7f2",
            "--season-accent": "#e5c158",
            "--season-surface": "#1c2038",
            "--season-border": "#e5c158",
            "--season-radius": "12px",
            "--season-shadow": "0 8px 24px rgba(17, 19, 34, 0.4)",
        },
        "effect": "confetti",
        "banner_text": "Happy New Year",
    },
    "independence-day": {
        "id": "independence-day",
        "label": "Independence Day",
        "triggers": (r"\bindependence\s+day\b", r"\bfourth\s+of\s+july\b", r"\bjuly\s+4(?:th)?\b"),
        "rule": {"kind": "fixed", "month": 7, "day": 4},
        "tokens": {
            "--season-bg": "#101b33",
            "--season-fg": "#f7f9fc",
            "--season-accent": "#f66875",
            "--season-surface": "#1a2a4d",
            "--season-border": "#e5e9f0",
            "--season-radius": "10px",
            "--season-shadow": "0 8px 24px rgba(16, 27, 51, 0.4)",
        },
        "effect": "confetti",
        "banner_text": "Happy Fourth of July",
    },
    "thanksgiving": {
        "id": "thanksgiving",
        "label": "Thanksgiving",
        "triggers": (r"\bthanksgiving\b", r"\bautumn\s+harvest\b"),
        "rule": {"kind": "nth-weekday", "month": 11, "weekday": "Thu", "nth": 4},
        "tokens": {
            "--season-bg": "#21160e",
            "--season-fg": "#fbf5eb",
            "--season-accent": "#d97724",
            "--season-surface": "#332215",
            "--season-border": "#c49a6c",
            "--season-radius": "12px",
            "--season-shadow": "0 8px 24px rgba(33, 22, 14, 0.35)",
        },
        "effect": "leaves",
        "banner_text": "Happy Thanksgiving",
    },
    "easter": {
        "id": "easter",
        "label": "Easter",
        "triggers": (r"\beaster\b",),
        "rule": {"kind": "computed", "algorithm": "anonymous-gregorian"},
        "tokens": {
            "--season-bg": "#f7f4fb",
            "--season-fg": "#241d2e",
            "--season-accent": "#7c5cbf",
            "--season-surface": "#ffffff",
            "--season-border": "#d6c8eb",
            "--season-radius": "14px",
            "--season-shadow": "0 8px 24px rgba(36, 29, 46, 0.12)",
        },
        "effect": "petals",
        "banner_text": "Happy Easter",
    },
}


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "resource"


def infer_field_type(field_name: str) -> tuple[str, str | None]:
    """Deterministic type and format inference from a field name."""
    name = slugify(field_name)
    tokens = set(name.split("-"))

    if "email" in tokens:
        return "string", "email"
    if tokens & {"url", "uri", "link", "website", "avatar", "homepage"}:
        return "string", "uri"
    if tokens & {"date", "dates", "timestamp", "birthday", "deadline"} or name.endswith(
        ("-at", "-date", "-time")
    ):
        return "string", "date-time"
    if (
        name.startswith(("is-", "has-", "can-"))
        or name in {"active", "enabled", "completed", "verified", "published", "archived", "done", "in-stock"}
        or ("status" in tokens and bool(tokens & {"stock", "completion", "active", "verified"}))
    ):
        return "boolean", None
    if tokens & {
        "price", "cost", "amount", "total", "balance", "rate", "rating",
        "score", "weight", "height", "width", "latitude", "longitude", "tax",
    }:
        return "number", None
    if tokens & {
        "age", "count", "quantity", "qty", "limit", "page", "priority",
        "rank", "year", "days", "hours", "minutes", "seconds", "stock",
        "inventory", "quota", "capacity",
    }:
        return "integer", None
    if tokens & {
        "tags", "items", "tasks", "roles", "categories", "images", "comments",
        "members", "permissions", "options", "steps", "ids", "labels", "skills",
    }:
        return "array", None
    if tokens & {
        "preferences", "settings", "metadata", "meta", "config",
        "address", "profile", "details", "attributes", "tokens", "payload",
    }:
        return "object", None
    return "string", None


def is_identity_field(field_name: str) -> bool:
    """Return True for identity-like fields (name, title, id-like)."""
    name = slugify(field_name)
    return name in _IDENTITY_EXACT or name.endswith(_IDENTITY_SUFFIXES)


def _split_field_list(raw_fields: str) -> list[dict[str, Any]]:
    cleaned = _AUTH_RE.sub("", raw_fields)
    cleaned = re.sub(r"\.\s+|\bwhere\s+", ",", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\b(?:and|or)\b", ",", cleaned, flags=re.IGNORECASE)
    parts = [p.strip(" .;:!?") for p in cleaned.split(",")]
    fields: list[dict[str, Any]] = []
    by_name: dict[str, dict[str, Any]] = {}
    for part in parts:
        if not part:
            continue
        explicit_optional = False
        explicit_required = False

        if re.match(r"^(?:a|an|the|their|its)\s+", part, re.IGNORECASE):
            part = re.sub(r"^(?:a|an|the|their|its)\s+", "", part, flags=re.IGNORECASE).strip()

        if re.match(r"^optional\s+", part, re.IGNORECASE):
            explicit_optional = True
            part = re.sub(r"^optional\s+", "", part, flags=re.IGNORECASE).strip()
        elif re.search(r"(?:\(\s*optional\s*\)|\bis\s+optional|\boptional)$", part, re.IGNORECASE):
            explicit_optional = True
            part = re.sub(
                r"\s*(?:\(\s*optional\s*\)|\bis\s+optional|\boptional)$",
                "",
                part,
                flags=re.IGNORECASE,
            ).strip()

        if re.match(r"^(?:required|must\s+(?:have|include|contain))\s+", part, re.IGNORECASE):
            explicit_required = True
            part = re.sub(
                r"^(?:required|must\s+(?:have|include|contain))\s+",
                "",
                part,
                flags=re.IGNORECASE,
            ).strip()
        elif re.search(r"(?:\(\s*required\s*\)|\bis\s+required|\brequired|\bmust\b.*)$", part, re.IGNORECASE):
            explicit_required = True
            part = re.sub(
                r"\s*(?:\(\s*required\s*\)|\bis\s+required|\brequired|\bmust\b.*)$",
                "",
                part,
                flags=re.IGNORECASE,
            ).strip()

        part = re.sub(r"^(?:a|an|the|their|its)\s+", "", part, flags=re.IGNORECASE).strip()
        if not part:
            continue
        fname = slugify(part)
        if not fname or fname in {"auth", "authentication", "key", "keys"}:
            continue
        if fname in by_name:
            if explicit_required and not explicit_optional:
                by_name[fname]["required"] = True
            elif explicit_optional:
                by_name[fname]["required"] = False
            continue
        ftype, ffmt = infer_field_type(fname)
        required = False if explicit_optional else (explicit_required or is_identity_field(fname))
        entry: dict[str, Any] = {
            "name": fname,
            "type": ftype,
            "required": required,
        }
        if ffmt:
            entry["format"] = ffmt
        by_name[fname] = entry
        fields.append(entry)
    return fields


def _parse_entity_clause(clause: str) -> dict[str, Any]:
    text = clause.strip(" .;")
    match = re.search(r"\b(?:with|having|containing|fields?\s*:)\s+(.+)$", text, re.IGNORECASE)
    if match:
        entity_raw = text[: match.start()].strip()
        fields_raw = match.group(1).strip()
    else:
        entity_raw = text
        fields_raw = ""

    entity_raw = _LEADING_VERBS_RE.sub("", entity_raw)
    entity_raw = _AUTH_RE.sub("", entity_raw)
    entity_raw = _API_SUFFIX_RE.sub("", entity_raw)
    entity_raw = re.sub(r"\b(?:for|to|of|that|which|protected|by)\b", " ", entity_raw, flags=re.IGNORECASE)
    entity_raw = " ".join(entity_raw.split()).strip(" -:")
    slug = slugify(entity_raw) if entity_raw else "items"
    name = " ".join(word.capitalize() for word in slug.split("-"))

    fields = _split_field_list(fields_raw) if fields_raw else [
        {"name": "name", "type": "string", "required": True},
        {"name": "description", "type": "string", "required": False},
        {"name": "status", "type": "string", "required": False},
    ]
    required = [f["name"] for f in fields if f["required"]]
    return {
        "name": name,
        "slug": slug,
        "fields": fields,
        "required": required,
    }


def build_flat_schema(entity: dict[str, Any]) -> dict[str, str]:
    """Emit the Claudecode1 flat {field: type} shape with lowercase-hyphen keys."""
    flat: dict[str, str] = {}
    for field in entity["fields"]:
        key = slugify(field["name"])
        ftype = field["type"]
        flat[key] = "number" if ftype == "integer" else ftype
    return flat


def validate_flat_schema(schema: dict[str, Any]) -> tuple[bool, list[str]]:
    """Validate a flat {field: type} schema (or {entity: {field: type}} map)."""
    errors: list[str] = []
    if not isinstance(schema, dict) or not schema:
        return False, ["flat schema must be a non-empty JSON object"]
    key_re = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
    for key, val in schema.items():
        if not isinstance(key, str) or not key_re.fullmatch(key):
            errors.append(f"invalid flat schema key '{key}' (must be lowercase-hyphen)")
        if isinstance(val, dict):
            ok, sub_errors = validate_flat_schema(val)
            if not ok:
                errors.extend(f"{key}: {err}" for err in sub_errors)
        elif not isinstance(val, str) or val not in FLAT_VALID_TYPES:
            errors.append(f"invalid flat schema type for '{key}': '{val}'")
    return len(errors) == 0, errors


def build_query_params(fields: list[dict[str, Any]] | None = None) -> list[str]:
    """Build list-route query params including typed filter operators per schema field."""
    params: list[str] = ["page", "limit"]
    seen: set[str] = set(params)
    for field in fields or []:
        fname = field.get("name", "")
        ftype = field.get("type", "")
        if not fname or ftype not in OPERATORS_BY_TYPE:
            continue
        candidates = [fname] + [f"{fname}{suffix}" for suffix in OPERATORS_BY_TYPE[ftype]]
        for param in candidates:
            if param not in seen:
                seen.add(param)
                params.append(param)
    return params


def _extract_field_types(schema: Mapping[str, Any]) -> dict[str, str]:
    """Extract a {field_name: field_type} map from API, entity, JSON Schema, or flat schema."""
    if not isinstance(schema, Mapping):
        return {}
    if schema.get("format") == "flat" and isinstance(schema.get("schema"), Mapping):
        return _extract_field_types(schema["schema"])
    if isinstance(schema.get("fields"), list):
        return {
            str(f["name"]): str(f["type"])
            for f in schema["fields"]
            if isinstance(f, Mapping) and f.get("name") and f.get("type") in VALID_TYPES
        }
    if isinstance(schema.get("entities"), list) and schema["entities"]:
        return _extract_field_types(schema["entities"][0])
    if isinstance(schema.get("properties"), Mapping):
        return {
            str(k): str(v["type"])
            for k, v in schema["properties"].items()
            if isinstance(v, Mapping) and v.get("type") in VALID_TYPES
        }
    return {
        str(k): str(v)
        for k, v in schema.items()
        if isinstance(k, str) and isinstance(v, str) and v in VALID_TYPES
    }


def _parse_filter_value(raw_value: Any, field_type: str) -> tuple[bool, Any]:
    if field_type == "integer":
        if isinstance(raw_value, bool):
            return False, None
        if isinstance(raw_value, int):
            return True, raw_value
        try:
            return True, int(str(raw_value).strip())
        except ValueError:
            return False, None
    if field_type == "number":
        if isinstance(raw_value, bool):
            return False, None
        if isinstance(raw_value, (int, float)):
            return (math.isfinite(raw_value), raw_value)
        text = str(raw_value).strip()
        try:
            num: int | float = int(text) if re.fullmatch(r"[+-]?\d+", text) else float(text)
        except ValueError:
            return False, None
        if not math.isfinite(num):
            return False, None
        return True, num
    if field_type == "boolean":
        if isinstance(raw_value, bool):
            return True, raw_value
        low = str(raw_value).strip().lower()
        if low == "true":
            return True, True
        if low == "false":
            return True, False
        return False, None
    if field_type == "string":
        return True, str(raw_value)
    return False, None


def build_filter_spec(
    query_params: str | Mapping[str, Any] | Iterable[tuple[str, Any]],
    schema: Mapping[str, Any],
) -> dict[str, Any]:
    """Turn query params into a typed filter spec validated against schema fields.

    Supports _gt, _lt, _gte, _lte (number/integer), _contains, _startsWith,
    _endsWith (string, case-insensitive), and exact equality on scalar fields.
    Unknown fields, invalid operators for a field's type, and unparseable values
    are ignored.
    """
    field_types = _extract_field_types(schema)
    if not field_types:
        return {}

    if isinstance(query_params, str):
        pairs: list[tuple[str, Any]] = parse_qsl(query_params.lstrip("?"), keep_blank_values=False)
    elif isinstance(query_params, Mapping):
        pairs = list(query_params.items())
    else:
        pairs = list(query_params)

    where: dict[str, Any] = {}
    for key, raw_value in pairs:
        if not isinstance(key, str) or key in _SKIP_FILTER_PARAMS:
            continue

        field = key
        op = "equals"
        matched_suffix: str | None = None
        for suffix, filter_op in _ORDERED_FILTER_OPERATORS:
            if key.endswith(suffix):
                field = key[: -len(suffix)]
                op = filter_op
                matched_suffix = suffix
                break

        field_type = field_types.get(field)
        if not field_type or field_type not in OPERATORS_BY_TYPE:
            continue
        if matched_suffix is not None and matched_suffix not in OPERATORS_BY_TYPE[field_type]:
            continue

        ok, parsed_value = _parse_filter_value(raw_value, field_type)
        if not ok:
            continue

        if op == "equals":
            where[field] = parsed_value
        else:
            existing = where.get(field)
            if not isinstance(existing, dict):
                existing = {}
                where[field] = existing
            existing[op] = parsed_value
            if field_type == "string" and op in ("contains", "startsWith", "endsWith"):
                existing["mode"] = "insensitive"

    return where


def build_json_schema(entity: dict[str, Any]) -> dict[str, Any]:
    properties: dict[str, dict[str, Any]] = {}
    for field in entity["fields"]:
        prop: dict[str, Any] = {"type": field["type"]}
        if field.get("format"):
            prop["format"] = field["format"]
        properties[field["name"]] = prop
    return {
        "$schema": JSON_SCHEMA_DRAFT,
        "title": entity["name"],
        "type": "object",
        "properties": properties,
        "required": list(entity["required"]),
        "additionalProperties": False,
    }


def build_crud_routes(
    slug: str,
    requires_auth: bool = False,
    fields: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    base = f"/api/{slug}"
    return [
        {
            "method": "GET",
            "path": base,
            "operation": "list",
            "query_params": build_query_params(fields),
            "auth_required": requires_auth,
        },
        {
            "method": "POST",
            "path": base,
            "operation": "create",
            "auth_required": requires_auth,
        },
        {
            "method": "GET",
            "path": f"{base}/{{id}}",
            "operation": "read",
            "auth_required": requires_auth,
        },
        {
            "method": "PUT",
            "path": f"{base}/{{id}}",
            "operation": "update",
            "auth_required": requires_auth,
        },
        {
            "method": "DELETE",
            "path": f"{base}/{{id}}",
            "operation": "delete",
            "auth_required": requires_auth,
        },
    ]


def validate_schema_spec(spec: dict[str, Any]) -> tuple[bool, list[str]]:
    """Validate an API schema spec or standalone JSON Schema object."""
    errors: list[str] = []
    if not isinstance(spec, dict):
        return False, ["spec must be a JSON object"]

    if spec.get("format") == "flat" and isinstance(spec.get("schema"), dict):
        return validate_flat_schema(spec["schema"])

    if "$schema" in spec and "properties" in spec:
        if spec.get("type") != "object":
            errors.append("JSON Schema root type must be 'object'")
        props = spec.get("properties")
        if not isinstance(props, dict) or not props:
            errors.append("JSON Schema must define non-empty 'properties'")
        else:
            for key, prop in props.items():
                if not isinstance(prop, dict) or prop.get("type") not in VALID_TYPES:
                    errors.append(f"invalid type for property '{key}'")
            for req in spec.get("required", []):
                if req not in props:
                    errors.append(f"required property '{req}' missing from properties")
        return len(errors) == 0, errors

    entities = spec.get("entities")
    if not isinstance(entities, list) or not entities:
        errors.append("API schema must include a non-empty 'entities' list")
        return False, errors

    for idx, entity in enumerate(entities):
        if not isinstance(entity, dict):
            errors.append(f"entity[{idx}] must be an object")
            continue
        slug = entity.get("slug", "")
        if not isinstance(slug, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
            errors.append(f"entity[{idx}] has invalid slug '{slug}'")
        fields = entity.get("fields")
        if not isinstance(fields, list) or not fields:
            errors.append(f"entity '{slug or idx}' must have at least one field")
            continue
        field_names = set()
        for field in fields:
            if not isinstance(field, dict):
                errors.append(f"entity '{slug}' contains non-object field")
                continue
            fname = field.get("name", "")
            ftype = field.get("type", "")
            if not fname or not isinstance(fname, str):
                errors.append(f"entity '{slug}' has a field with missing name")
            if ftype not in VALID_TYPES:
                errors.append(f"entity '{slug}' field '{fname}' has invalid type '{ftype}'")
            field_names.add(fname)
        for req in entity.get("required", []):
            if req not in field_names:
                errors.append(f"entity '{slug}' required field '{req}' not found in fields")
        routes = entity.get("crud_routes")
        if not isinstance(routes, list) or not routes:
            errors.append(f"entity '{slug}' must include non-empty 'crud_routes'")
        else:
            for route in routes:
                if not isinstance(route, dict):
                    errors.append(f"entity '{slug}' has non-object route")
                    continue
                if route.get("method") not in VALID_METHODS:
                    errors.append(f"entity '{slug}' has invalid HTTP method '{route.get('method')}'")
                path = route.get("path", "")
                if not isinstance(path, str) or not path.startswith("/"):
                    errors.append(f"entity '{slug}' has invalid route path '{path}'")
        if "json_schema" in entity:
            ok, sub_errors = validate_schema_spec(entity["json_schema"])
            if not ok:
                errors.extend(f"entity '{slug}' json_schema: {e}" for e in sub_errors)

    return len(errors) == 0, errors


def generate_schema_spec(
    raw: str,
    *,
    schema_format: str = "api",
    project: str | None = None,
) -> dict[str, Any]:
    """Deterministically translate plain English into a validated API or JSON Schema."""
    text = " ".join(raw.split())
    requires_auth = bool(_AUTH_RE.search(text))
    # Split before collapsing whitespace so line breaks remain entity delimiters.
    clauses = [" ".join(c.split()) for c in re.split(r"[;\r\n]+", raw) if c.strip()]
    entities: list[dict[str, Any]] = []
    for clause in clauses:
        ent = _parse_entity_clause(clause)
        ent["json_schema"] = build_json_schema(ent)
        ent["crud_routes"] = build_crud_routes(
            ent["slug"], requires_auth=requires_auth, fields=ent["fields"]
        )
        entities.append(ent)

    if schema_format == "flat":
        if len(entities) == 1:
            flat_out: dict[str, Any] = build_flat_schema(entities[0])
        else:
            flat_out = {ent["slug"]: build_flat_schema(ent) for ent in entities}
        valid, errors = validate_flat_schema(flat_out)
        return {
            "mode": "schema",
            "format": "flat",
            "source": "deterministic",
            "input": text,
            "schema": flat_out,
            "validation": {"valid": valid, "errors": errors},
        }

    if schema_format == "json-schema":
        if len(entities) == 1:
            schema_out = dict(entities[0]["json_schema"])
        else:
            schema_out = {
                "$schema": JSON_SCHEMA_DRAFT,
                "title": project or "Combined Schema",
                "type": "object",
                "properties": {
                    ent["slug"]: {"$ref": f"#/$defs/{ent['slug']}"}
                    for ent in entities
                },
                "required": [ent["slug"] for ent in entities],
                "$defs": {ent["slug"]: ent["json_schema"] for ent in entities},
            }
        valid, errors = validate_schema_spec(entities[0]["json_schema"] if len(entities) == 1 else {"entities": entities})
        return {
            "mode": "schema",
            "format": "json-schema",
            "source": "deterministic",
            "input": text,
            "schema": schema_out,
            "validation": {"valid": valid, "errors": errors},
        }

    spec: dict[str, Any] = {
        "mode": "schema",
        "format": "api",
        "source": "deterministic",
        "input": text,
        "project": project or entities[0]["slug"],
        "auth": {
            "required": requires_auth,
            "scheme": "apiKey",
            "header": "X-API-Key",
        },
        "entities": entities,
    }
    valid, errors = validate_schema_spec(spec)
    spec["validation"] = {"valid": valid, "errors": errors}
    return spec


# --- NouGenSeasons target ---------------------------------------------------

def validate_seasons_spec(spec: dict[str, Any]) -> tuple[bool, list[str]]:
    errors: list[str] = []
    if not isinstance(spec, dict):
        return False, ["seasons spec must be a JSON object"]
    holiday = spec.get("holiday")
    if not isinstance(holiday, dict):
        errors.append("missing 'holiday' object")
    else:
        hid = holiday.get("id", "")
        if not isinstance(hid, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", hid):
            errors.append(f"invalid holiday.id '{hid}'")
        rule = holiday.get("rule")
        if not isinstance(rule, dict) or rule.get("kind") not in {"fixed", "nth-weekday", "computed", "custom"}:
            errors.append("holiday.rule.kind must be fixed, nth-weekday, computed, or custom")
    window = spec.get("window")
    if not isinstance(window, dict):
        errors.append("missing 'window' object")
    else:
        if not isinstance(window.get("lead_days"), int) or window["lead_days"] < 0:
            errors.append("window.lead_days must be a non-negative integer")
        if not isinstance(window.get("tail_days"), int) or window["tail_days"] < 0:
            errors.append("window.tail_days must be a non-negative integer")
    tokens = spec.get("tokens")
    if not isinstance(tokens, dict) or not tokens:
        errors.append("tokens must be a non-empty object of CSS custom properties")
    else:
        for key, val in tokens.items():
            if not isinstance(key, str) or not key.startswith("--"):
                errors.append(f"token '{key}' must be a CSS custom property starting with '--'")
            if not isinstance(val, str) or not val.strip():
                errors.append(f"token '{key}' must have a non-empty string value")
    off_switch = spec.get("off_switch")
    if not isinstance(off_switch, dict) or not off_switch.get("query_param"):
        errors.append("missing off_switch.query_param")
    return len(errors) == 0, errors


def generate_seasons_spec(raw: str, *, project: str | None = None) -> dict[str, Any]:
    """Emit a validated NouGenSeasons theme-pack spec from plain English."""
    text = " ".join(raw.split())
    matched = None
    for entry in _HOLIDAYS.values():
        if any(re.search(pat, text, re.IGNORECASE) for pat in entry["triggers"]):
            matched = entry
            break

    lead_match = re.search(r"(\d+)\s+days?\s+before|\blead[_\s-]+days?\s*[:=]?\s*(\d+)", text, re.IGNORECASE)
    tail_match = re.search(r"(\d+)\s+days?\s+after|\btail[_\s-]+days?\s*[:=]?\s*(\d+)", text, re.IGNORECASE)
    year_match = re.search(r"\b(20\d{2})\b", text)

    lead_days = int(lead_match.group(1) or lead_match.group(2)) if lead_match else 7
    tail_days = int(tail_match.group(1) or tail_match.group(2)) if tail_match else 1
    year_part = year_match.group(1) if year_match else "<year>"

    if matched:
        holiday_id = matched["id"]
        label = matched["label"]
        rule = dict(matched["rule"])
        tokens = dict(matched["tokens"])
        effect = matched["effect"]
        banner_text = matched["banner_text"]
    else:
        base_name = _LEADING_VERBS_RE.sub("", text)
        base_name = re.sub(r"\b(theme|pack|season|seasonal|holiday|spec)\b", "", base_name, flags=re.IGNORECASE)
        holiday_id = slugify(" ".join(base_name.split()[:3]))
        label = " ".join(w.capitalize() for w in holiday_id.split("-"))
        rule = {"kind": "custom", "note": "define calendar rule before publishing"}
        tokens = {
            "--season-bg": "#141820",
            "--season-fg": "#f5f7fa",
            "--season-accent": "#4f8cff",
            "--season-surface": "#1d2430",
            "--season-border": "#39465c",
            "--season-radius": "12px",
            "--season-shadow": "0 8px 24px rgba(20, 24, 32, 0.35)",
        }
        effect = "none"
        banner_text = label

    spec: dict[str, Any] = {
        "target": "nougen-seasons",
        "repo": NOUGEN_SEASONS_REPO,
        "source": "deterministic",
        "input": text,
        "project": project or "NouGenSeasons",
        "holiday": {
            "id": holiday_id,
            "label": label,
            "rule": rule,
        },
        "window": {
            "lead_days": lead_days,
            "tail_days": tail_days,
        },
        "tokens": tokens,
        "assets": {
            "effect": effect,
            "banner_text": banner_text,
            "reduced_motion_safe": True,
        },
        "a11y": {
            "wcag_target": "AA",
            "contrast_checked": False,
        },
        "off_switch": {
            "query_param": "theme=none",
            "kill_flag": True,
        },
        "pack_path": f"themes/{holiday_id}/{year_part}/pack.json",
    }
    valid, errors = validate_seasons_spec(spec)
    spec["validation"] = {"valid": valid, "errors": errors}
    return spec


# --- Optional LLM Adapter ---------------------------------------------------

def _default_http_json(
    method: str,
    url: str,
    headers: dict[str, str],
    payload: dict[str, Any] | None = None,
    timeout: float = 15.0,
) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read().decode("utf-8")
    return json.loads(body) if body.strip() else {}


def _strip_json_fences(text: str) -> str:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```[a-zA-Z0-9_-]*\n?", "", cleaned)
        cleaned = re.sub(r"\n?```$", "", cleaned)
    return cleaned.strip()


class LLMAdapter:
    """Optional stdlib LLM adapter with mandatory model discovery and probing.

    No model names and no API keys are hardcoded. Configuration comes from
    explicit arguments or environment variables:
      - NOUGEN_LLM_BASE_URL  (required unless passed as base_url)
      - NOUGEN_LLM_API_KEY   (optional for local endpoints; never stored in code)
      - NOUGEN_LLM_MODEL     (optional; if unset, selected from list_models())
      - NOUGEN_LLM_PROVIDER  ('openai' default, or 'gemini')
    """

    def __init__(
        self,
        *,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        provider: str | None = None,
        timeout: float = 15.0,
        request_fn: Callable[..., dict[str, Any]] | None = None,
    ):
        self.base_url = (base_url or os.environ.get("NOUGEN_LLM_BASE_URL", "")).rstrip("/")
        self.api_key = api_key if api_key is not None else os.environ.get("NOUGEN_LLM_API_KEY", "")
        self.configured_model = (model if model is not None else os.environ.get("NOUGEN_LLM_MODEL", "")).strip() or None
        self.provider = (provider or os.environ.get("NOUGEN_LLM_PROVIDER", "openai")).strip().lower()
        self.timeout = timeout
        self._request = request_fn or _default_http_json

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            if self.provider == "gemini":
                headers["x-goog-api-key"] = self.api_key
            else:
                headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def list_models(self) -> list[str]:
        """List available models from the configured endpoint before selecting one."""
        if not self.base_url:
            raise RuntimeError("NOUGEN_LLM_BASE_URL is not configured")
        if self.provider == "gemini":
            url = f"{self.base_url}/models"
            data = self._request("GET", url, self._headers(), None, self.timeout)
            models = []
            for item in data.get("models", []):
                name = str(item.get("name", "")).removeprefix("models/")
                methods = item.get("supportedGenerationMethods") or []
                if name and (not methods or "generateContent" in methods):
                    models.append(name)
            return models

        url = f"{self.base_url}/models"
        data = self._request("GET", url, self._headers(), None, self.timeout)
        models = []
        for item in data.get("data", []):
            mid = item.get("id")
            if isinstance(mid, str) and mid.strip():
                models.append(mid.strip())
        return models

    def select_model(self, available_models: list[str]) -> str:
        """Select a model from config (if present in discovery) or discovery."""
        if not available_models:
            raise RuntimeError("no models returned by endpoint discovery")
        if self.configured_model:
            if self.configured_model in available_models:
                return self.configured_model
            raise RuntimeError(
                f"configured model '{self.configured_model}' not in discovered models"
            )
        return available_models[0]

    def _call_model(self, model: str, prompt: str, *, max_tokens: int = 1024) -> str:
        if self.provider == "gemini":
            url = f"{self.base_url}/models/{model}:generateContent"
            payload = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"maxOutputTokens": max_tokens},
            }
            data = self._request("POST", url, self._headers(), payload, self.timeout)
            candidates = data.get("candidates") or []
            if not candidates:
                raise RuntimeError("empty response from gemini endpoint")
            parts = candidates[0].get("content", {}).get("parts", [])
            return "".join(str(p.get("text", "")) for p in parts).strip()

        url = f"{self.base_url}/chat/completions"
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": 0,
        }
        data = self._request("POST", url, self._headers(), payload, self.timeout)
        choices = data.get("choices") or []
        if not choices:
            raise RuntimeError("empty response from llm endpoint")
        return str(choices[0].get("message", {}).get("content", "")).strip()

    def probe_model(self, model: str) -> tuple[bool, str]:
        """Probe the selected model with a minimal call before real generation."""
        try:
            reply = self._call_model(model, "Reply with OK.", max_tokens=16)
            if not reply:
                return False, "probe returned empty text"
            return True, reply
        except Exception as exc:
            return False, str(exc)

    def enhance_spec(
        self,
        raw_prompt: str,
        base_spec: dict[str, Any],
        *,
        target: str = "schema",
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """Discover -> select -> probe -> refine; fall back to base_spec on any failure."""
        meta: dict[str, Any] = {
            "used": False,
            "discovered_count": 0,
            "model": None,
            "probed": False,
            "fallback_reason": None,
        }
        try:
            models = self.list_models()
            meta["discovered_count"] = len(models)
            selected = self.select_model(models)
            meta["model"] = selected
            ok, probe_detail = self.probe_model(selected)
            meta["probed"] = ok
            if not ok:
                meta["fallback_reason"] = f"probe failed: {probe_detail}"
                return base_spec, meta

            instruction = (
                "Refine this JSON spec from the user's plain English request. "
                "Return ONLY valid JSON preserving the exact top-level structure.\n"
                f"User request: {raw_prompt}\n"
                f"Draft spec:\n{json.dumps(base_spec, indent=2)}"
            )
            raw_reply = self._call_model(selected, instruction, max_tokens=1500)
            candidate = json.loads(_strip_json_fences(raw_reply))

            if target == "seasons":
                valid, errors = validate_seasons_spec(candidate)
            elif base_spec.get("format") == "flat":
                to_check = candidate.get("schema", candidate)
                valid, errors = validate_flat_schema(to_check)
            else:
                to_check = candidate.get("schema", candidate) if base_spec.get("format") == "json-schema" else candidate
                valid, errors = validate_schema_spec(to_check)

            if not valid:
                meta["fallback_reason"] = "llm output failed validation: " + "; ".join(errors)
                return base_spec, meta

            candidate["source"] = f"llm:{selected}"
            candidate["validation"] = {"valid": True, "errors": []}
            meta["used"] = True
            return candidate, meta
        except (RuntimeError, ValueError, urllib.error.URLError, json.JSONDecodeError) as exc:
            meta["fallback_reason"] = str(exc)
            return base_spec, meta
