#!/usr/bin/env python3
"""Validate the Suzume Node Protocol schema bundle and documentation links.

Checks performed:
  1. protocol.json, operations.json and errors.json are valid UTF-8 JSON.
  2. operations.json input_schema / output_schema compile as JSON Schema Draft 2020-12
     (and protocol.json wire_schemas endpoints compile when present).
  3. errors.json has unique ABC123 codes, the required fields, and no
     message / message_ja keys anywhere recursively.
  4. Operation names and exclusive groups follow the three-prefix naming rules
     (x. names need at least x_min_segments dot-separated segments, minimum 4).
  5. Relative Markdown links in the checked docs resolve to files in the repo.
  6. The error catalog tables in SPEC.md / SPEC.ja.md match errors.json exactly.
  7. Wave 1 invariants: discovery exposes every default_limits key plus
     security_advisories and signed_bundle, the prefixed_name schema agrees with
     x_min_segments, and the Wave 1 error codes/scopes are present.
"""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

OPERATIONS_FILE = ROOT / "operations.json"
PROTOCOL_FILE = ROOT / "protocol.json"
ERRORS_FILE = ROOT / "errors.json"

DOC_FILES = [
    ROOT / "README.md",
    ROOT / "README.ja.md",
    ROOT / "SPEC.md",
    ROOT / "SPEC.ja.md",
    ROOT / "CONTRIBUTING.md",
]

ERROR_CODE_RE = re.compile(r"^[A-Z]{3}[0-9]{3}$")
NAME_CHARS_RE = re.compile(r"^[a-z0-9._-]+$")
FENCED_CODE_RE = re.compile(r"^\s*(```+|~~~+)")
INLINE_CODE_RE = re.compile(r"`[^`\n]*`")
INLINE_LINK_RE = re.compile(r"!?\[[^\]\n]*\]\(([^)\n]+)\)")
CATALOG_ROW_RE = re.compile(
    r"^\|\s*`([A-Z]{3}[0-9]{3})`\s*\|\s*`([A-Z0-9_]+)`\s*\|\s*(\d+)\s*\|\s*`(http|result|both)`\s*\|\s*`(true|false)`\s*\|\s*(.*?)\s*\|\s*$"
)
REF_DEF_RE = re.compile(r"^\s*\[[^\]\n]+\]:\s*(\S+)")
HTML_ATTR_RE = re.compile(r"""\b(?:href|src)\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")

REQUIRED_ERROR_FIELDS = ("code", "name", "http_status", "scope", "retryable", "deprecated")


def quote_path(path: Path) -> str:
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def load_json(path: Path, failures: list[str]):
    if not path.is_file():
        failures.append(f"{quote_path(path)} is missing")
        return None
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        failures.append(f"{quote_path(path)} is not valid UTF-8: {exc}")
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        failures.append(
            f"{quote_path(path)} is not valid JSON (line {exc.lineno}, column {exc.colno}): {exc.msg}"
        )
        return None


def find_key_recursively(obj, forbidden: set[str], path: str = "$") -> list[str]:
    hits: list[str] = []
    if isinstance(obj, dict):
        for key, value in obj.items():
            child = f"{path}.{key}"
            if key in forbidden:
                hits.append(child)
            hits.extend(find_key_recursively(value, forbidden, child))
    elif isinstance(obj, list):
        for index, value in enumerate(obj):
            hits.extend(find_key_recursively(value, forbidden, f"{path}[{index}]"))
    return hits


def resolve_local_ref(root, ref: str, label: str, failures: list[str]) -> None:
    """Verify that a local JSON Pointer $ref resolves within root."""
    if not isinstance(ref, str) or not ref.startswith("#"):
        return
    pointer = ref[1:]
    target = root
    if pointer:
        if not pointer.startswith("/"):
            failures.append(f"{label}: unsupported $ref {ref!r}")
            return
        for raw_part in pointer.lstrip("/").split("/"):
            part = raw_part.replace("~1", "/").replace("~0", "~")
            try:
                if isinstance(target, list):
                    target = target[int(part)]
                elif isinstance(target, dict):
                    target = target[part]
                else:
                    raise KeyError(part)
            except (KeyError, IndexError, ValueError):
                failures.append(f"{label}: unresolved $ref {ref!r}")
                return


def check_refs(schema, root, label: str, failures: list[str]) -> None:
    if isinstance(schema, dict):
        if "$ref" in schema:
            resolve_local_ref(root, schema["$ref"], label, failures)
        for key, value in schema.items():
            if key == "$ref":
                continue
            check_refs(value, root, label, failures)
    elif isinstance(schema, list):
        for item in schema:
            check_refs(item, root, label, failures)


def compile_draft_2020_12(schema: dict, defs: dict, label: str, failures: list[str]) -> None:
    from jsonschema import Draft202012Validator
    from jsonschema.exceptions import SchemaError

    merged = dict(schema)
    local_defs = schema.get("$defs") if isinstance(schema.get("$defs"), dict) else {}
    if defs or local_defs:
        merged["$defs"] = {**defs, **local_defs}
    check_refs(merged, merged, label, failures)
    try:
        Draft202012Validator.check_schema(merged)
    except SchemaError as exc:
        location = " / ".join(str(p) for p in exc.absolute_path) or "<root>"
        failures.append(f"{label}: Draft 2020-12 schema error at {location}: {exc.message}")


def validate_schemas(protocol, operations, failures: list[str]) -> None:
    try:
        from jsonschema import Draft202012Validator  # noqa: F401
    except ImportError:
        failures.append(
            "jsonschema is not installed; run `python3 -m pip install 'jsonschema>=4,<5'`"
        )
        return

    if operations is not None:
        defs = operations.get("$defs", {})
        if not isinstance(defs, dict):
            failures.append("operations.json: $defs must be an object")
            defs = {}
        elif defs:
            compile_draft_2020_12({"$defs": defs}, {}, "operations.json $defs", failures)

        ops = operations.get("operations")
        if not isinstance(ops, list):
            failures.append("operations.json: operations must be an array")
        else:
            for index, op in enumerate(ops):
                op_name = op.get("name") if isinstance(op, dict) else None
                label_base = f"operations.json operations[{index}]"
                if not isinstance(op, dict):
                    failures.append(f"{label_base}: entry must be an object")
                    continue
                shown = f"{label_base} ({op_name})" if op_name else label_base
                for field in ("input_schema", "output_schema"):
                    schema = op.get(field)
                    if not isinstance(schema, dict):
                        failures.append(f"{shown}: {field} must be a JSON Schema object")
                        continue
                    compile_draft_2020_12(schema, defs, f"{shown} {field}", failures)

    if protocol is not None:
        wire = protocol.get("wire_schemas")
        if wire is not None:
            if not isinstance(wire, dict):
                failures.append("protocol.json: wire_schemas must be an object")
            else:
                wire_defs = wire.get("$defs", {})
                if not isinstance(wire_defs, dict):
                    failures.append("protocol.json: wire_schemas.$defs must be an object")
                    wire_defs = {}
                compile_draft_2020_12(wire, {}, "protocol.json wire_schemas", failures)
                endpoints = wire.get("endpoints", {})
                if isinstance(endpoints, dict):
                    for name, schema in endpoints.items():
                        if isinstance(schema, dict):
                            compile_draft_2020_12(
                                schema, wire_defs, f"protocol.json wire_schemas.endpoints.{name}", failures
                            )
                        else:
                            failures.append(
                                f"protocol.json wire_schemas.endpoints.{name}: must be a schema object"
                            )
                else:
                    failures.append("protocol.json: wire_schemas.endpoints must be an object")


def validate_errors(errors, failures: list[str]) -> None:
    if errors is None:
        return

    hits = find_key_recursively(errors, {"message", "message_ja"})
    for hit in hits:
        failures.append(f"errors.json: forbidden wire message key found at {hit}")

    entries = errors.get("errors") if isinstance(errors, dict) else None
    if not isinstance(entries, list) or not entries:
        failures.append("errors.json: errors must be a non-empty array")
        return

    seen: dict[str, int] = {}
    for index, entry in enumerate(entries):
        label = f"errors.json errors[{index}]"
        if not isinstance(entry, dict):
            failures.append(f"{label}: entry must be an object")
            continue
        code = entry.get("code")
        if isinstance(code, str):
            label = f"{label} ({code})"
        for field in REQUIRED_ERROR_FIELDS:
            if field not in entry:
                failures.append(f"{label}: missing required field {field!r}")
        if not isinstance(code, str) or not ERROR_CODE_RE.fullmatch(code):
            failures.append(f"{label}: code must match ^[A-Z]{{3}}[0-9]{{3}}$ (got {code!r})")
        else:
            if code in seen:
                failures.append(f"{label}: duplicate code {code} (already used at errors[{seen[code]}])")
            else:
                seen[code] = index
        if "name" in entry and (not isinstance(entry["name"], str) or not entry["name"].strip()):
            failures.append(f"{label}: name must be a non-empty string")
        if "http_status" in entry:
            status = entry["http_status"]
            if isinstance(status, bool) or not isinstance(status, int) or not 100 <= status <= 599:
                failures.append(f"{label}: http_status must be an integer 100..599 (got {status!r})")
        if "scope" in entry and entry["scope"] not in ("http", "result", "both"):
            failures.append(f"{label}: scope must be http, result, or both (got {entry['scope']!r})")
        for bool_field in ("retryable", "deprecated"):
            if bool_field in entry and not isinstance(entry[bool_field], bool):
                failures.append(f"{label}: {bool_field} must be a boolean")


def validate_name(value: str, label: str, failures: list[str], x_min_segments: int = 4) -> None:
    if not isinstance(value, str) or not value:
        failures.append(f"{label}: must be a non-empty string")
        return
    if len(value) > 128:
        failures.append(f"{label}: {value!r} exceeds 128 characters ({len(value)})")
    if not value.startswith(("std.", "dev.", "x.")):
        failures.append(f"{label}: {value!r} must start with std., dev., or x.")
    if ".." in value:
        failures.append(f"{label}: {value!r} contains empty segment '..'")
    if not NAME_CHARS_RE.fullmatch(value):
        failures.append(f"{label}: {value!r} contains characters outside lowercase [a-z0-9._-]")
    parts = value.split(".")
    if any(part == "" for part in parts):
        failures.append(f"{label}: {value!r} contains an empty dot-separated segment")
    if value.startswith("x.") and len(parts) < x_min_segments:
        failures.append(
            f"{label}: {value!r} must have at least {x_min_segments} dot-separated segments"
        )
    if value.startswith(("std.", "dev.")) and len(parts) < 3:
        failures.append(f"{label}: {value!r} must have at least 3 dot-separated segments")


def validate_names(operations, failures: list[str]) -> None:
    if operations is None:
        return
    ops = operations.get("operations")
    if not isinstance(ops, list):
        return
    rules = operations.get("namespace_rules")
    x_min_segments = rules.get("x_min_segments", 4) if isinstance(rules, dict) else 4
    if isinstance(x_min_segments, bool) or not isinstance(x_min_segments, int) or x_min_segments < 2:
        failures.append("operations.json: namespace_rules.x_min_segments must be an integer >= 2")
        x_min_segments = 4
    seen: dict[str, int] = {}
    for index, op in enumerate(ops):
        if not isinstance(op, dict):
            continue
        name = op.get("name")
        if not isinstance(name, str):
            failures.append(f"operations.json operations[{index}]: name must be a string")
            continue
        validate_name(name, f"operations.json operations[{index}].name", failures, x_min_segments)
        if name in seen:
            failures.append(
                f"operations.json operations[{index}]: duplicate operation name {name!r} "
                f"(already used at operations[{seen[name]}])"
            )
        else:
            seen[name] = index
        exclusive = op.get("exclusive")
        if exclusive is not None:
            validate_name(exclusive, f"operations.json {name}.exclusive", failures, x_min_segments)


def strip_fenced_code(text: str) -> str:
    output: list[str] = []
    fence_marker: str | None = None
    for line in text.splitlines():
        match = FENCED_CODE_RE.match(line)
        if match:
            marker = match.group(1)
            if fence_marker is None:
                fence_marker = marker[0]
            elif marker[0] == fence_marker:
                fence_marker = None
            continue
        if fence_marker is None:
            output.append(line)
    return "\n".join(output)


def extract_links(text: str) -> list[str]:
    text = strip_fenced_code(text)
    text = INLINE_CODE_RE.sub("", text)
    links: list[str] = []
    for match in INLINE_LINK_RE.finditer(text):
        dest = match.group(1).strip()
        if dest.startswith("<") and ">" in dest:
            dest = dest[1 : dest.index(">")]
        else:
            dest = dest.split()[0] if dest.split() else ""
        links.append(dest.strip("'\""))
    for line in text.splitlines():
        match = REF_DEF_RE.match(line)
        if match:
            links.append(match.group(1).strip("<>"))
    for match in HTML_ATTR_RE.finditer(text):
        links.append(match.group(1).strip())
    return links


def validate_spec_catalog(errors, failures: list[str]) -> None:
    """Keep the §11.1 catalog tables in SPEC.md / SPEC.ja.md equal to errors.json."""
    if errors is None:
        return
    entries = errors.get("errors")
    if not isinstance(entries, list):
        return
    by_code = {e.get("code"): e for e in entries if isinstance(e, dict)}
    for doc_name, desc_key in (("SPEC.md", "description_en"), ("SPEC.ja.md", "description_ja")):
        doc = ROOT / doc_name
        if not doc.is_file():
            continue
        text = doc.read_text(encoding="utf-8")
        rows: dict[str, tuple] = {}
        for line in text.splitlines():
            match = CATALOG_ROW_RE.match(line)
            if match:
                rows[match.group(1)] = (
                    match.group(2),
                    int(match.group(3)),
                    match.group(4),
                    match.group(5) == "true",
                    match.group(6),
                )
        for code in by_code:
            if code not in rows:
                failures.append(f"{doc_name}: error catalog is missing {code}")
        for code, row in rows.items():
            entry = by_code.get(code)
            if entry is None:
                failures.append(f"{doc_name}: error catalog lists unknown code {code}")
                continue
            expected = (
                entry.get("name"),
                entry.get("http_status"),
                entry.get("scope"),
                bool(entry.get("retryable")),
            )
            if row[:4] != expected:
                failures.append(
                    f"{doc_name}: catalog row for {code} has {row[:4]!r}, errors.json has {expected!r}"
                )
            desc_doc = row[4].replace("`", "").strip()
            desc_json = (entry.get(desc_key) or "").replace("`", "").strip()
            if desc_doc != desc_json:
                failures.append(
                    f"{doc_name}: catalog description for {code} differs from errors.json {desc_key}"
                )
        count_match = re.search(r"### 11\.1 .*全(\d+)件", text)
        if count_match and int(count_match.group(1)) != len(entries):
            failures.append(
                f"{doc_name}: §11.1 heading says {count_match.group(1)} codes, errors.json has {len(entries)}"
            )


def validate_wave1_invariants(protocol, operations, errors, failures: list[str]) -> None:
    if operations is not None:
        rules = operations.get("namespace_rules")
        if not isinstance(rules, dict):
            failures.append("operations.json: namespace_rules must be an object")
        elif rules.get("x_min_segments") != 4:
            failures.append(
                "operations.json: namespace_rules.x_min_segments must be 4 "
                f"(got {rules.get('x_min_segments')!r})"
            )

    if protocol is not None:
        wire = protocol.get("wire_schemas") or {}
        defs = wire.get("$defs") or {}
        endpoints = wire.get("endpoints") or {}

        default_limits = protocol.get("default_limits") or {}
        limit_props = (defs.get("limits") or {}).get("properties") or {}
        for key in default_limits:
            if key not in limit_props:
                failures.append(
                    f"protocol.json: $defs/limits does not expose default_limits key {key!r}"
                )

        dprops = (endpoints.get("discovery_response") or {}).get("properties") or {}
        for key in ("security_advisories", "signed_bundle"):
            if key not in dprops:
                failures.append(f"protocol.json: discovery_response is missing {key!r}")
        for def_name in ("security_advisory", "signed_bundle"):
            if def_name not in defs:
                failures.append(f"protocol.json: wire_schemas.$defs is missing {def_name!r}")
        sb_props = (defs.get("signed_bundle") or {}).get("properties") or {}
        for key in ("url", "sha256", "sig_url", "key_id"):
            if key not in sb_props:
                failures.append(f"protocol.json: signed_bundle is missing {key!r}")

        pattern = (defs.get("prefixed_name") or {}).get("pattern")
        if isinstance(pattern, str):
            try:
                rx = re.compile(pattern)
            except re.error as exc:
                failures.append(f"protocol.json: prefixed_name pattern does not compile: {exc}")
            else:
                if not rx.match("x.dev.google.action"):
                    failures.append(
                        "protocol.json: prefixed_name must accept a 4-segment x. name (x.dev.google.action)"
                    )
                if rx.match("x.foo.bar"):
                    failures.append(
                        "protocol.json: prefixed_name must reject a 3-segment x. name (x.foo.bar)"
                    )

    if errors is not None:
        entries = errors.get("errors") or []
        by_code = {e.get("code"): e for e in entries if isinstance(e, dict)}
        required = {
            "AUT207": ("NODE_STOPPED", "both"),
            "JOB502": ("OPERATION_HASH_MISMATCH", "both"),
            "OPS715": ("OS_ACCESS_DENIED", "result"),
            "OPS716": ("TARGET_NOT_FOUND", "result"),
            "OPS717": ("COMMAND_LAUNCH_FAILED", "result"),
            "OPS718": ("UNSUPPORTED_PARAMETER", "result"),
            "OPS719": ("ENCODE_TOO_LARGE", "result"),
            "DAT606": ("IO_ERROR", "result"),
        }
        for code, (name, scope) in required.items():
            entry = by_code.get(code)
            if entry is None:
                failures.append(f"errors.json: required Wave 1 code {code} is missing")
                continue
            if entry.get("name") != name:
                failures.append(
                    f"errors.json: {code} name must be {name!r} (got {entry.get('name')!r})"
                )
            if entry.get("scope") != scope:
                failures.append(
                    f"errors.json: {code} scope must be {scope!r} (got {entry.get('scope')!r})"
                )
        for code, entry in by_code.items():
            blob = f"{entry.get('description_en', '')} {entry.get('description_ja', '')}"
            if "existing-ok" in blob:
                failures.append(
                    f"errors.json: {code} description must not reference the non-existent existing-ok parameter"
                )
        if "DAT606" in by_code and by_code["DAT606"].get("retryable") is not True:
            failures.append("errors.json: DAT606 IO_ERROR must be retryable")
        d605 = by_code.get("DAT605") or {}
        if "CAS" in f"{d605.get('description_en', '')} {d605.get('description_ja', '')}":
            failures.append("errors.json: DAT605 must not refer to an undefined CAS/storage model")


def validate_markdown_links(failures: list[str]) -> int:
    checked = 0
    for doc in DOC_FILES:
        if not doc.is_file():
            failures.append(f"{quote_path(doc)} is missing")
            continue
        try:
            text = doc.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            failures.append(f"{quote_path(doc)} is not valid UTF-8: {exc}")
            continue
        for link in extract_links(text):
            if not link:
                continue
            if link.startswith("#"):
                continue
            if link.startswith("//") or SCHEME_RE.match(link):
                continue
            parts = urllib.parse.urlsplit(link)
            path_part = urllib.parse.unquote(parts.path)
            if not path_part:
                continue
            if path_part.startswith("/"):
                resolved = (ROOT / path_part.lstrip("/")).resolve()
            else:
                resolved = (doc.parent / path_part).resolve()
            checked += 1
            try:
                resolved.relative_to(ROOT.resolve())
            except ValueError:
                failures.append(f"{quote_path(doc)}: link {link!r} points outside the repository")
                continue
            if not resolved.exists():
                failures.append(f"{quote_path(doc)}: broken relative link {link!r}")
    return checked


def main() -> int:
    failures: list[str] = []

    protocol = load_json(PROTOCOL_FILE, failures)
    operations = load_json(OPERATIONS_FILE, failures)
    errors = load_json(ERRORS_FILE, failures)

    if protocol is not None and not isinstance(protocol, dict):
        failures.append("protocol.json: top-level value must be an object")
        protocol = None
    if operations is not None and not isinstance(operations, dict):
        failures.append("operations.json: top-level value must be an object")
        operations = None
    if errors is not None and not isinstance(errors, dict):
        failures.append("errors.json: top-level value must be an object")
        errors = None

    validate_schemas(protocol, operations, failures)
    validate_errors(errors, failures)
    validate_names(operations, failures)
    validate_spec_catalog(errors, failures)
    validate_wave1_invariants(protocol, operations, errors, failures)
    link_count = validate_markdown_links(failures)

    if failures:
        prefix = "::error::" if os.environ.get("GITHUB_ACTIONS") == "true" else "ERROR: "
        for failure in failures:
            print(f"{prefix}{failure}")
        print(f"\nValidation failed with {len(failures)} error(s).")
        return 1

    op_count = len(operations["operations"]) if isinstance(operations, dict) else 0
    err_count = len(errors["errors"]) if isinstance(errors, dict) else 0
    print(
        f"Validated {op_count} operations, {err_count} error codes, "
        f"{len(DOC_FILES)} docs, and {link_count} relative links."
    )
    print("ALL VALIDATIONS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
