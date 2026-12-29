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
  8. Wave 2 invariants: pairing status enum / trust anchor, heartbeat fields and
     units, manifest features/limits and mount/target/resource documentation,
     std.node.info/ping schema fields, and the Wave 2 error descriptions agree
     across protocol.json, operations.json, errors.json and the specs.
  9. Wave 3 invariants: Server-perspective content direction, exclusive lock key
     and lease, ack/timeout bounds and 409 codes, wait long-poll, event type
     rules, result ordering/truncation/terminal-state errors, approval options,
     Node-Range single grammar, std.fs.* range/pagination/error semantics and
     std.shell.exec details agree across the JSON bundle and both specs.
 10. Wave 4 invariants: coordinate spaces, capture backends/fallback vocabulary,
     screenshot option semantics, capture_id validation, elements model, window
     semantics/identity, input action/key/scroll/system_action rules, live stream
     lifecycle and 429 handling, clipboard sensitivity agree across the JSON
     bundle and both specs.
 11. Wave 5 invariants: std.model.generate streaming semantics (finish_reason,
     model_delta, result.output.text / finish_reason, empty text, cancellation)
     and std.kvm.power (summary includes cycle, boot_device applicability,
     graceful wait, result state) agree across the JSON bundle and both specs,
     including the SPEC.ja.md parity clauses (#52).
 12. Version consistency: protocol.json, operations.json and errors.json carry
     the same protocol version (major.minor) and release (vX.Y.Z), and the
     README/SPEC headers reflect that release.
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


def validate_wave2_invariants(protocol, operations, errors, failures: list[str]) -> None:
    if protocol is not None:
        wire = protocol.get("wire_schemas") or {}
        defs = wire.get("$defs") or {}
        endpoints = wire.get("endpoints") or {}

        # #17 pairing status enum contradicts 410 AUT206
        ps = endpoints.get("pair_status_response") or {}
        status_enum = ((ps.get("properties") or {}).get("status") or {}).get("enum")
        if status_enum != ["pending", "approved", "denied"]:
            failures.append(
                "protocol.json: pair_status_response.status enum must be [pending, approved, denied] "
                f"(no expired/discarded 200 status; got {status_enum!r})"
            )
        ps_desc = (ps.get("description") or "") + " " + ((ps.get("properties") or {}).get("status") or {}).get("description", "")
        for token in ("AUT206", "expired", "discarded"):
            if token not in ps_desc:
                failures.append(f"protocol.json: pair_status_response must document {token!r} (410 AUT206)")

        # #18 initial trust anchor
        pr_desc = (endpoints.get("pair_response") or {}).get("description") or ""
        for token in ("server_key", "signed", "keyid"):
            if token not in pr_desc:
                failures.append(f"protocol.json: pair_response description must document {token!r} signing")

        # #13 heartbeat fields & units, manifest_required, manifest features/limits
        hr = endpoints.get("heartbeat_request") or {}
        hr_props = hr.get("properties") or {}
        for key in ("software", "platform", "elevated", "features", "limits", "targets"):
            if key not in hr_props:
                failures.append(f"protocol.json: heartbeat_request is missing {key!r}")
        metrics = (hr_props.get("metrics") or {}).get("properties") or {}
        if (metrics.get("cpu_percent") or {}).get("maximum") != 100:
            failures.append("protocol.json: heartbeat_request.metrics.cpu_percent must have maximum 100")
        for mem_key in ("mem_used", "mem_total"):
            desc = (metrics.get(mem_key) or {}).get("description", "")
            if "byte" not in desc.lower():
                failures.append(f"protocol.json: heartbeat_request.metrics.{mem_key} must document bytes as its unit")
        for def_name in ("feature_flags", "node_limits"):
            if def_name not in defs:
                failures.append(f"protocol.json: wire_schemas.$defs is missing {def_name!r}")
        ff = defs.get("feature_flags") or {}
        if (ff.get("propertyNames") or {}).get("$ref") != "#/$defs/prefixed_name" or ff.get("additionalProperties") != {"type": "boolean"}:
            failures.append("protocol.json: feature_flags must be a boolean map keyed by prefixed_name")
        mr = endpoints.get("heartbeat_response", {}).get("properties", {}).get("manifest_required", {})
        mr_desc = mr.get("description", "")
        if "PUT /node/v0/manifest" not in mr_desc or "GET /node/v0/manifest" not in mr_desc:
            failures.append("protocol.json: heartbeat_response.manifest_required must document PUT/GET /node/v0/manifest")
        mp_props = (endpoints.get("manifest_put_request") or {}).get("properties") or {}
        for key in ("features", "limits"):
            if key not in mp_props:
                failures.append(f"protocol.json: manifest_put_request is missing {key!r}")

        # #38 / #39 mount, target, resources documentation
        mm = defs.get("manifest_mount") or {}
        mm_props = mm.get("properties") or {}
        if (mm_props.get("access") or {}).get("enum") != ["ro", "rw"]:
            failures.append("protocol.json: manifest_mount.access enum must be [ro, rw]")
        for key in ("access", "allowed_mime", "backend", "max_file_bytes", "supports_if_match", "supports_symlinks"):
            desc = (mm_props.get(key) or {}).get("description", "")
            if not isinstance(desc, str) or not desc.strip():
                failures.append(f"protocol.json: manifest_mount.{key} has no description")
        mt_props = (defs.get("manifest_target") or {}).get("properties") or {}
        for key in ("operations", "mounts"):
            desc = (mt_props.get(key) or {}).get("description", "")
            if not isinstance(desc, str) or not desc.strip():
                failures.append(f"protocol.json: manifest_target.{key} has no description")
        mo_res = (defs.get("manifest_operation") or {}).get("properties", {}).get("resources", {})
        rtype = (mo_res.get("items") or {}).get("properties", {}).get("type", {})
        rtype_desc = rtype.get("description", "")
        for token in ("path", "process", "screen", "clipboard", "device", "model"):
            if token not in rtype_desc:
                failures.append(f"protocol.json: manifest_operation.resources[].type description must list {token!r}")

        # operations.json copies of manifest_mount / manifest_target stay identical
        if operations is not None:
            o_defs = operations.get("$defs") or {}
            for def_name in ("manifest_mount", "manifest_target"):
                if o_defs.get(def_name) != defs.get(def_name):
                    failures.append(
                        f"operations.json: $defs/{def_name} differs from protocol.json wire_schemas.$defs/{def_name}"
                    )
            for def_name in ("feature_flags", "node_limits"):
                if def_name not in o_defs:
                    failures.append(f"operations.json: $defs is missing {def_name!r}")

    if operations is not None:
        ops = operations.get("operations") or []
        by_name = {op.get("name"): op for op in ops if isinstance(op, dict)}
        info = by_name.get("std.node.info") or {}
        info_props = (info.get("output_schema") or {}).get("properties") or {}
        for key in ("elevated", "session_id", "dpi_awareness", "capture_backends", "features", "limits"):
            if key not in info_props:
                failures.append(f"operations.json: std.node.info output_schema is missing {key!r}")
        ping = by_name.get("std.node.ping") or {}
        time_prop = (ping.get("output_schema") or {}).get("properties", {}).get("time", {})
        pattern = time_prop.get("pattern")
        if not isinstance(pattern, str) or not re.match(pattern, "2026-12-29T03:00:00Z") or re.match(pattern, "2026-12-29 03:00:00"):
            failures.append("operations.json: std.node.ping output time must use the rfc3339_utc pattern")

    if errors is not None:
        by_code = {e.get("code"): e for e in (errors.get("errors") or []) if isinstance(e, dict)}
        s801 = by_code.get("SYS801") or {}
        s801_blob = f"{s801.get('description_en', '')} {s801.get('description_ja', '')}"
        if s801.get("http_status") != 429 or s801.get("retryable") is not True:
            failures.append("errors.json: SYS801 must be 429 and retryable")
        for token in ("pending_pairing_max", "Retry-After"):
            if token not in s801_blob:
                failures.append(f"errors.json: SYS801 description must mention {token!r}")
        checks = {
            "AUT201": ("re-pair", "再ペアリング"),
            "AUT206": ("discarded", "破棄"),
            "CRP304": ("300", "300"),
            "OPS719": ("max_file_bytes", "max_file_bytes"),
            "OPS718": ("supports_if_match", "supports_if_match"),
            "OPS715": ("\"ro\"", "\"ro\""),
        }
        for code, (token_en, token_ja) in checks.items():
            entry = by_code.get(code) or {}
            if token_en not in (entry.get("description_en") or ""):
                failures.append(f"errors.json: {code} description_en must mention {token_en!r}")
            if token_ja not in (entry.get("description_ja") or ""):
                failures.append(f"errors.json: {code} description_ja must mention {token_ja!r}")

    doc_requirements = {
        "SPEC.md": [
            "Initial trust anchor", "longest segment-wise prefix", "GET /node/v0/manifest",
            "std.input.overlay", "allowed_mime", "supports_if_match", "supports_symlinks",
            "max_file_bytes", "pending_pairing_max", "next_server_key", "(pairing_id, code)",
            "Crockford", "300 seconds", "manifest_required",
        ],
        "SPEC.ja.md": [
            "初期の信頼の錨", "最長プレフィックス", "GET /node/v0/manifest",
            "std.input.overlay", "allowed_mime", "supports_if_match", "supports_symlinks",
            "max_file_bytes", "pending_pairing_max", "next_server_key", "(pairing_id, code)",
            "Crockford", "300 秒", "manifest_required",
        ],
    }
    for doc_name, tokens in doc_requirements.items():
        doc = ROOT / doc_name
        if not doc.is_file():
            continue
        text = doc.read_text(encoding="utf-8")
        for token in tokens:
            if token not in text:
                failures.append(f"{doc_name}: Wave 2 term {token!r} is missing")


def validate_wave3_invariants(protocol, operations, errors, failures: list[str]) -> None:
    """Wave 3: jobs/content/fs/shell clarifications stay consistent."""
    if protocol is not None and operations is not None:
        wire = protocol.get("wire_schemas") or {}
        defs = wire.get("$defs") or {}
        endpoints = wire.get("endpoints") or {}
        o_defs = operations.get("$defs") or {}
        ops = {op.get("name"): op for op in (operations.get("operations") or []) if isinstance(op, dict)}

        # #26 job_event per-type rules and exact mirror in operations.json
        je = defs.get("job_event") or {}
        je_rules = je.get("allOf") or []
        if len(je_rules) != 3:
            failures.append("protocol.json: job_event must carry 3 per-type allOf rules (output, log, model_delta)")
        if o_defs.get("job_event") != je:
            failures.append("operations.json: $defs/job_event differs from protocol.json wire_schemas.$defs/job_event")
        je_props = je.get("properties") or {}
        if "finish_reason" not in (je_props.get("finish_reason") or {}).get("description", ""):
            failures.append("protocol.json: job_event.finish_reason must be documented")
        if "final model_delta" not in (je_props.get("finish_reason") or {}).get("description", ""):
            failures.append("protocol.json: job_event.finish_reason must document the final model_delta event")

        # #23 / #24 / #44 job_result_request
        jr = endpoints.get("job_result_request") or {}
        jr_props = jr.get("properties") or {}
        jr_desc = (jr.get("description") or "") + " " + ((jr_props.get("truncated") or {}).get("description") or "")
        for token in ("server_truncated", "JOB501"):
            if token not in jr_desc:
                failures.append(f"protocol.json: job_result_request must document {token!r}")
        blob = json.dumps(jr.get("allOf") or [], ensure_ascii=False)
        if "JOB505" not in blob:
            failures.append("protocol.json: job_result_request must require error.code JOB505 for state=cancelled")
        if "unknown" not in blob:
            failures.append("protocol.json: job_result_request must forbid error for state=unknown")
        jr_state = (jr_props.get("state") or {}).get("description", "")
        if "JOB505" not in jr_state:
            failures.append("protocol.json: job_result_request.state must describe the terminal-state error convention")

        # #25 ack deadline, timeout bounds, 409 codes
        poll = endpoints.get("jobs_poll_response") or {}
        poll_props = (((poll.get("properties") or {}).get("jobs") or {}).get("items") or {}).get("properties", {})
        if (poll_props.get("timeout_sec") or {}).get("maximum") != 86400:
            failures.append("protocol.json: jobs_poll_response timeout_sec must have maximum 86400")
        if (poll_props.get("ack_within_sec") or {}).get("maximum") != 300:
            failures.append("protocol.json: jobs_poll_response ack_within_sec must have maximum 300")
        ack_desc = (endpoints.get("job_ack_request") or {}).get("description", "")
        for token in ("JOB505", "JOB506", "JOB_EXPIRED"):
            if token not in ack_desc:
                failures.append(f"protocol.json: job_ack_request description must mention {token!r}")

        # #28 wait long-poll on three polling endpoints
        for name in ("pair_status_response", "jobs_poll_response", "approval_status_response"):
            desc = (endpoints.get(name) or {}).get("description", "")
            for token in ("wait", "poll_wait_sec"):
                if token not in desc:
                    failures.append(f"protocol.json: {name} description must document the long-poll {token!r}")

        # #27 approval options
        ac = endpoints.get("approval_create_request") or {}
        ac_blob = json.dumps(ac, ensure_ascii=False)
        for token in ("allow_once", "reject_once", "minItems"):
            if token not in ac_blob:
                failures.append(f"protocol.json: approval_create_request must carry the approval options rule ({token!r})")
        ac_rules = json.dumps(ac.get("allOf") or [], ensure_ascii=False)
        if "contains" not in ac_rules or "false" not in ac_rules:
            failures.append(
                "protocol.json: approval_create_request must require an allow and a reject option for type=approval "
                "and forbid identity fields (options on input, input_schema on approval)"
            )
        asr_props = (endpoints.get("approval_status_response") or {}).get("properties") or {}
        if "denied" not in (asr_props.get("option_id") or {}).get("description", ""):
            failures.append("protocol.json: approval_status_response.option_id must document the deny-by-default rule")
        if "input" not in (asr_props.get("value") or {}).get("description", ""):
            failures.append("protocol.json: approval_status_response.value must document the input answer path")

        # #3 Server-perspective direction
        direction_desc = ((o_defs.get("content_ref") or {}).get("properties") or {}).get("direction", {}).get("description", "")
        if "Server-perspective" not in direction_desc:
            failures.append("operations.json: $defs/content_ref.direction must document the Server-perspective convention")
        rd = ops.get("std.fs.read") or {}
        wr = ops.get("std.fs.write") or {}
        rd_const = wr_const = None
        for part in ((rd.get("input_schema") or {}).get("allOf") or [{}, {}])[1].get("properties", {}).get("content", {}).get("allOf", []):
            c = (part.get("properties") or {}).get("direction", {}).get("const")
            if c:
                rd_const = c
        wr_all = ((wr.get("input_schema") or {}).get("allOf") or [{}, {}])[1]
        for part in ((wr_all.get("properties") or {}).get("content", {}).get("allOf") or []):
            c = (part.get("properties") or {}).get("direction", {}).get("const")
            if c:
                wr_const = c
        if rd_const != "download" or wr_const != "upload":
            failures.append("operations.json: std.fs.read direction must be const download and std.fs.write const upload (Server perspective)")

        # #31 std.fs.read range metadata
        rd_out = rd.get("output_schema") or {}
        for key in ("slice_offset", "slice_size", "eof"):
            if key not in (rd_out.get("properties") or {}) or key not in (rd_out.get("required") or []):
                failures.append(f"operations.json: std.fs.read output must require {key!r}")
        if "whole file" not in ((rd_out.get("properties") or {}).get("sha256") or {}).get("description", ""):
            failures.append("operations.json: std.fs.read output sha256 must document whole-file scope")

        # #46 std.fs.write content required
        if "content" not in (wr_all.get("required") or []):
            failures.append("operations.json: std.fs.write input must keep content in required")

        # #32 if_match implies if_match mode
        if "non-existent" not in json.dumps((wr_all.get("properties") or {}).get("if_match"), ensure_ascii=False):
            failures.append("operations.json: std.fs.write if_match must document the non-existent target case")

        # #35 std.fs.list pagination
        ls = ops.get("std.fs.list") or {}
        ls_out = ls.get("output_schema") or {}
        if "next_cursor" not in json.dumps(ls_out.get("then", {}), ensure_ascii=False):
            failures.append("operations.json: std.fs.list must require next_cursor when truncated is true")
        mod = (((ls_out.get("properties") or {}).get("entries") or {}).get("items") or {}).get("properties", {}).get("modified_at", {})
        if not str(mod.get("pattern", "")).endswith("Z$"):
            failures.append("operations.json: std.fs.list modified_at must use the rfc3339_utc pattern")
        cursor_desc = (((ls.get("input_schema") or {}).get("allOf") or [{}, {}])[1].get("properties") or {}).get("cursor", {}).get("description", "")
        if "OPS718" not in cursor_desc:
            failures.append("operations.json: std.fs.list cursor must document the OPS718 error for an invalid cursor")

        # #34 move/delete/mkdir/stat errors
        mv = ops.get("std.fs.move") or {}
        if "OPS718" not in (mv.get("summary") or "") or "OPS716" not in (mv.get("summary") or ""):
            failures.append("operations.json: std.fs.move summary must document OPS716/OPS718")
        dl_deleted = ((ops.get("std.fs.delete") or {}).get("output_schema") or {}).get("properties", {}).get("deleted", {}).get("description", "")
        if "OPS716" not in dl_deleted:
            failures.append("operations.json: std.fs.delete deleted must point to OPS716 for a missing target")
        if "created=false" not in ((ops.get("std.fs.mkdir") or {}).get("summary") or ""):
            failures.append("operations.json: std.fs.mkdir summary must document created=false for parents=true on an existing directory")

        # #30 std.shell.exec details
        sh = ops.get("std.shell.exec") or {}
        sh_in = sh.get("input_schema") or {}
        sh_out_props = (sh.get("output_schema") or {}).get("properties") or {}
        if "shell_used" not in sh_out_props:
            failures.append("operations.json: std.shell.exec output must include shell_used")
        env_ap = ((sh_in.get("properties") or {}).get("env") or {}).get("additionalProperties")
        if not (isinstance(env_ap, dict) and "null" in (env_ap.get("type") or [])):
            failures.append("operations.json: std.shell.exec env values must allow null to unset a variable")
        if "auto" not in ((sh_in.get("properties") or {}).get("shell") or {}).get("description", ""):
            failures.append("operations.json: std.shell.exec shell must document the auto default")
        if not (sh_in.get("if") and sh_in.get("then")):
            failures.append("operations.json: std.shell.exec must constrain args to shell=direct")
        if "Windows" not in (sh_out_props.get("signal") or {}).get("description", ""):
            failures.append("operations.json: std.shell.exec signal must document Windows")

    if errors is not None:
        by_code = {e.get("code"): e for e in (errors.get("errors") or []) if isinstance(e, dict)}
        j506 = by_code.get("JOB506") or {}
        if j506.get("name") != "JOB_EXPIRED" or j506.get("http_status") != 409:
            failures.append("errors.json: JOB506 must be JOB_EXPIRED with http_status 409")
        if (by_code.get("JOB505") or {}).get("scope") != "both":
            failures.append("errors.json: JOB505 must have scope both (result.error and ack 409)")
        j501 = (by_code.get("JOB501") or {}).get("description_en", "")
        if "/result" not in j501:
            failures.append("errors.json: JOB501 description must document its result-ordering use")
        if "timed_out" not in (by_code.get("JOB504") or {}).get("description_en", ""):
            failures.append("errors.json: JOB504 description must document output.timed_out")
        if "ack" not in (by_code.get("JOB503") or {}).get("description_en", ""):
            failures.append("errors.json: JOB503 description must document the ack rejection")
        if "receiving side" not in (by_code.get("DAT602") or {}).get("description_en", ""):
            failures.append("errors.json: DAT602 description must define Node-Offset from the receiving side")

    doc_requirements = {
        "SPEC.md": [
            "Long-poll `wait` query parameter",
            "(exclusive group, target_id ?? null)",
            "never extend the idle timer",
            "JOB506",
            "Server-perspective",
            "server_truncated",
            "ONE grammar",
            "does not apply to input answers",
            "implies `if_mode: \"if_match\"`",
            "`content` (**required**)",
            "Filesystem operations (`std.fs.*`) — ranges, pagination, errors, atomicity",
            "Shell execution details (`std.shell.exec`)",
        ],
        "SPEC.ja.md": [
            "ロングポーリングの `wait` クエリパラメータ",
            "(排他グループ, target_id ?? null)",
            "heartbeat はアイドルタイマーを延長しません",
            "JOB506",
            "Server 視点",
            "server_truncated",
            "単一の文法",
            "input の回答には適用されません",
            "`content`（**必須**）",
            "ファイルシステム操作（`std.fs.*`）— 範囲・ページング・エラー・原子性",
            "シェル実行の詳細（`std.shell.exec`）",
        ],
    }
    for doc_name, tokens in doc_requirements.items():
        doc = ROOT / doc_name
        if not doc.is_file():
            continue
        text = doc.read_text(encoding="utf-8")
        for token in tokens:
            if token not in text:
                failures.append(f"{doc_name}: Wave 3 term {token!r} is missing")
        if "bytes=<start>-<end>" in text:
            failures.append(f"{doc_name}: the old GET Node-Range syntax bytes=<start>-<end> must be gone")


def validate_wave4_invariants(protocol, operations, errors, failures: list[str]) -> None:
    """Wave 4: desktop/live/input/clipboard clarifications stay consistent."""
    if protocol is not None and operations is not None:
        wire = protocol.get("wire_schemas") or {}
        defs = wire.get("$defs") or {}
        ep = wire.get("endpoints") or {}
        o_defs = operations.get("$defs") or {}
        ops = {op.get("name"): op for op in (operations.get("operations") or []) if isinstance(op, dict)}

        # #6 actor.overlay default false + capability flag std.input.overlay
        if o_defs.get("actor") != defs.get("actor"):
            failures.append("operations.json: $defs/actor differs from protocol.json wire_schemas.$defs/actor")
        overlay = (((defs.get("actor") or {}).get("properties") or {}).get("overlay") or {})
        if overlay.get("default") is not False or "std.input.overlay" not in (overlay.get("description") or ""):
            failures.append("protocol.json: actor.overlay must default to false and document std.input.overlay")
        if o_defs.get("feature_flags") != defs.get("feature_flags"):
            failures.append("operations.json: $defs/feature_flags differs from protocol.json wire_schemas.$defs/feature_flags")
        ff_desc = (defs.get("feature_flags") or {}).get("description", "")
        for token in ("std.input.overlay", "std.input.send_screen", "manifest"):
            if token not in ff_desc:
                failures.append(f"protocol.json: feature_flags description must mention {token!r}")

        # #12 / #5 live_frame_meta capture fields
        lfm = ep.get("live_frame_meta") or {}
        lprops = lfm.get("properties") or {}
        for key in ("actual_capture_mode", "capture_fallback_reason", "coord_space"):
            if key not in lprops:
                failures.append(f"protocol.json: live_frame_meta is missing {key!r}")
        if "actual_capture_mode" not in (lfm.get("required") or []):
            failures.append("protocol.json: live_frame_meta must require actual_capture_mode")
        if (lprops.get("actual_capture_mode") or {}).get("pattern") != "^[a-z0-9_.-]+$":
            failures.append("protocol.json: live_frame_meta.actual_capture_mode must use the ^[a-z0-9_.-]+$ pattern, not a closed enum")
        if "enum" in (lprops.get("actual_capture_mode") or {}):
            failures.append("protocol.json: live_frame_meta.actual_capture_mode must not be a closed enum")
        if (lprops.get("coord_space") or {}).get("enum") != ["physical_virtual_desktop", "logical_points", "dp", "framebuffer"]:
            failures.append("protocol.json: live_frame_meta.coord_space enum is missing or changed")
        if "actual_capture_mode" not in (lprops.get("capture_id") or {}).get("description", "") + (lfm.get("description") or ""):
            failures.append("protocol.json: live_frame_meta must document actual_capture_mode")

        # #12 / #11 screenshot enums and option semantics
        shot = ops.get("std.desktop.screenshot") or {}
        sin = (((shot.get("input_schema") or {}).get("properties")) or {})
        cm = sin.get("capture_mode") or {}
        if "enum" in cm or cm.get("pattern") != "^[a-z0-9_.-]+$":
            failures.append("operations.json: std.desktop.screenshot.capture_mode must be relaxed to known + ^[a-z0-9_.-]+$ (no closed enum)")
        if "OPS718" not in (cm.get("description") or "") or "auto" not in (cm.get("description") or ""):
            failures.append("operations.json: capture_mode must document auto selection and OPS718")
        fmt = sin.get("format") or {}
        if fmt.get("enum") != ["auto", "png", "jpeg", "webp"] or fmt.get("default") != "png":
            failures.append("operations.json: std.desktop.screenshot.format must be [auto, png, jpeg, webp] with default png")
        for token in ("OPS718", "OPS719", "silently"):
            if token not in (fmt.get("description") or ""):
                failures.append(f"operations.json: screenshot format description must mention {token!r}")
        if "jpeg" not in (sin.get("quality") or {}).get("description", "") or "webp" not in (sin.get("quality") or {}).get("description", ""):
            failures.append("operations.json: screenshot quality must document jpeg/webp and png")
        if "Aspect ratio" not in (sin.get("max_width") or {}).get("description", ""):
            failures.append("operations.json: screenshot max_width must document aspect-preserving downscale")
        if "OPS719" not in (sin.get("max_bytes") or {}).get("description", ""):
            failures.append("operations.json: screenshot max_bytes must document OPS719")
        lo = sin.get("live_options") or {}
        if "5" not in (lo.get("properties", {}).get("fps") or {}).get("description", ""):
            failures.append("operations.json: live_options.fps must document default 5")
        if "unlimited" not in (lo.get("properties", {}).get("max_frames") or {}).get("description", ""):
            failures.append("operations.json: live_options.max_frames must document unlimited when omitted")
        one_of = (shot.get("output_schema") or {}).get("oneOf") or []
        if len(one_of) != 2:
            failures.append("operations.json: std.desktop.screenshot output_schema must keep the single/live oneOf")
        else:
            single = one_of[0] or {}
            sp = single.get("properties") or {}
            if "actual_capture_mode" not in (single.get("required") or []):
                failures.append("operations.json: single-capture result must require actual_capture_mode")
            am = sp.get("actual_capture_mode") or {}
            if am.get("pattern") != "^[a-z0-9_.-]+$" or "enum" in am:
                failures.append("operations.json: actual_capture_mode must be relaxed (pattern, no closed enum)")
            cfr = sp.get("capture_fallback_reason") or {}
            if cfr.get("pattern") != "^[a-z0-9_.-]+$" or "enum" in cfr:
                failures.append("operations.json: capture_fallback_reason must be a pattern string with a recommended vocabulary")
            for token in ("wgc_unsupported", "wgc_denied", "wgc_timeout"):
                if token not in (cfr.get("description") or ""):
                    failures.append(f"operations.json: capture_fallback_reason vocabulary missing {token!r}")
            cdesc = (sp.get("coord_space") or {}).get("description", "")
            for token in ("physical_virtual_desktop", "logical_points", "dp", "framebuffer"):
                if token not in cdesc:
                    failures.append(f"operations.json: coord_space description must define {token!r}")
            lprops2 = (one_of[1] or {}).get("properties") or {}
            if "JOB505" not in (lprops2.get("stopped_reason") or {}).get("description", ""):
                failures.append("operations.json: live stopped_reason must document cancelled -> JOB505")

        # #10 elements model
        el = ops.get("std.desktop.elements") or {}
        eprops = (el.get("output_schema") or {}).get("properties") or {}
        items = (((eprops.get("elements") or {}).get("items") or {}).get("properties")) or {}
        for key in ("parent_id", "depth"):
            if key not in items:
                failures.append(f"operations.json: std.desktop.elements element is missing {key!r}")
        if (items.get("bounds_norm") or {}).get("$ref") != "#/$defs/norm_rect":
            failures.append("operations.json: element.bounds_norm must $ref #/$defs/norm_rect (0..1000)")
        nr = o_defs.get("norm_rect") or {}
        if (((nr.get("properties") or {}).get("x") or {}).get("maximum")) != 1000:
            failures.append("operations.json: $defs/norm_rect must cap members at 1000")
        for key in ("capture_id", "coord_space"):
            if key not in eprops:
                failures.append(f"operations.json: std.desktop.elements output is missing {key!r}")
        el_in = (el.get("input_schema") or {}).get("properties") or {}
        for key in ("role", "name", "max_depth"):
            if not (el_in.get(key) or {}).get("description"):
                failures.append(f"operations.json: std.desktop.elements input {key!r} needs a description")
        el_desc = (el.get("output_schema") or {}).get("description", "") + " " + (el.get("summary") or "")
        for token in ("Zero matches", "unique", "depth-first"):
            if token not in el_desc:
                failures.append(f"operations.json: std.desktop.elements must document {token!r}")
        edesc = (items.get("role") or {}).get("description", "")
        if "button" not in edesc or "textbox" not in edesc:
            failures.append("operations.json: element role vocabulary is missing")

        # #36 window semantics / #50 window identity
        wdw = ops.get("std.desktop.window") or {}
        wprops = (wdw.get("input_schema") or {}).get("properties") or {}
        if "virtual-desktop" not in (wprops.get("x") or {}).get("description", ""):
            failures.append("operations.json: std.desktop.window move x must document virtual-desktop physical pixels")
        if "outer" not in (wprops.get("width") or {}).get("description", ""):
            failures.append("operations.json: std.desktop.window resize width must document the outer frame")
        wall = json.dumps((wdw.get("input_schema") or {}).get("allOf") or [], ensure_ascii=False)
        if '"const": false' not in wall or 'force' not in wall or '"close"' not in wall:
            failures.append("operations.json: std.desktop.window must restrict force:true to close")
        if "OPS716" not in (wprops.get("window_id") or {}).get("description", ""):
            failures.append("operations.json: std.desktop.window window_id must name OPS716 for unknown windows")
        if "after" not in ((wdw.get("output_schema") or {}).get("properties", {}).get("state") or {}).get("description", ""):
            failures.append("operations.json: std.desktop.window state must describe post-action state")
        wlist_props = (((ops.get("std.desktop.windows") or {}).get("output_schema") or {}).get("properties", {}).get("windows") or {}).get("items", {}).get("properties", {})
        for key in ("pid", "created_at"):
            if key not in wlist_props:
                failures.append(f"operations.json: std.desktop.windows item is missing {key!r}")

        # #4 / #37 / #14 / #20 / #51 input actions and key names
        ia = (o_defs.get("input_action") or {}).get("oneOf") or []
        for b in ia:
            if not isinstance(b, dict):
                continue
            bp = b.get("properties") or {}
            for axis in ("x", "y", "x1", "y1", "x2", "y2"):
                if axis in bp and bp[axis].get("type") != "number":
                    failures.append(f"operations.json: input_action coordinate {axis!r} must accept number (normalized)")
        for b in ia:
            if not isinstance(b, dict):
                continue
            bp = b.get("properties") or {}
            kind = (bp.get("kind") or {})
            const = kind.get("const")
            if const in ("move", "double_click", "right_click"):
                if b.get("required") != ["kind"]:
                    failures.append(f"operations.json: input_action {const} must let element_id fill coordinates")
            if kind.get("enum") == ["drag", "swipe"] and b.get("required") != ["kind"]:
                failures.append("operations.json: input_action drag/swipe must let element_id fill endpoints")
            if const == "scroll":
                dy = (bp.get("delta_y") or {}).get("description", "")
                dx = (bp.get("delta_x") or {}).get("description", "")
                if "down" not in dy or "notch" not in dy or "right" not in dx:
                    failures.append("operations.json: scroll delta_x/delta_y must document sign and notch units")
            if const == "key" and (bp.get("key") or {}).get("$ref") != "#/$defs/key_name":
                failures.append("operations.json: key action must $ref #/$defs/key_name")
            if const == "key_up" and "reverse order" in (b.get("description") or ""):
                failures.append("operations.json: key_up must not require reverse order of key_down")
            if const == "system_action" and "OPS709" not in (b.get("description") or ""):
                failures.append("operations.json: system_action must document OPS709 for unsupported platforms")
        ck = o_defs.get("canonical_key_names") or {}
        ck_enum = ck.get("enum") or []
        for alias in ("control", "super", "win", "cmd", "command", "return", "esc", "del"):
            if alias in ck_enum:
                failures.append(f"operations.json: canonical_key_names must not contain alias {alias!r}")
        for key in ("numpad0", "numpad9", "numpad_add", "numpad_enter", "numlock", "capslock", "scrolllock", "printscreen", "pause", "menu"):
            if key not in ck_enum:
                failures.append(f"operations.json: canonical_key_names is missing {key!r}")
        kn = o_defs.get("key_name") or {}
        if "anyOf" not in kn or "control" not in json.dumps(kn):
            failures.append("operations.json: $defs/key_name must carry canonical names plus documented aliases")
        if "TRN101" not in (o_defs.get("action_list") or {}).get("description", ""):
            failures.append("operations.json: action_list must name TRN101 for exceeding the 60 s budget")
        send_all = json.dumps((ops.get("std.input.send") or {}).get("input_schema", {}).get("allOf") or [], ensure_ascii=False)
        for token in ("element_id", "integer", "1000", "drag", "move"):
            if token not in send_all:
                failures.append(f"operations.json: std.input.send allOf must carry {token!r}")
        scr_all = json.dumps((ops.get("std.input.send_screen") or {}).get("input_schema", {}).get("allOf") or [], ensure_ascii=False)
        if "integer" not in scr_all or "1000" not in scr_all:
            failures.append("operations.json: std.input.send_screen allOf must carry pixel integer and normalized 0..1000 branches")
        scr_props = (ops.get("std.input.send_screen") or {}).get("input_schema", {}).get("properties", {})
        if "monitors" not in (scr_props.get("screen") or {}).get("description", ""):
            failures.append("operations.json: std.input.send_screen screen must tie monitor:<n> to std.desktop.monitors[].index")

        # #16 clipboard
        cg = ops.get("std.clipboard.get") or {}
        cgp = (cg.get("output_schema") or {}).get("properties") or {}
        if "sensitive" not in cgp or (cgp.get("sensitive") or {}).get("type") != "boolean":
            failures.append("operations.json: std.clipboard.get must expose boolean sensitive")
        if "concealed" not in (cgp.get("sensitive") or {}).get("description", ""):
            failures.append("operations.json: std.clipboard.get sensitive must document concealed content")
        if "MUST be true" not in (cgp.get("truncated") or {}).get("description", ""):
            failures.append("operations.json: std.clipboard.get truncated must be MUST when cut")
        cs = ops.get("std.clipboard.set") or {}
        cs_in = cs.get("input_schema") or {}
        if "charset" not in json.dumps(cs_in.get("then") or {}, ensure_ascii=False):
            failures.append("operations.json: std.clipboard.set must forbid charset with text")
        if "bytes_written" not in ((cs.get("output_schema") or {}).get("required") or []):
            failures.append("operations.json: std.clipboard.set output must require bytes_written")

    if errors is not None:
        by_code = {e.get("code"): e for e in (errors.get("errors") or []) if isinstance(e, dict)}
        checks = {
            "TRN101": ("60 seconds", "60 秒"),
            "OPS705": ("coord_space", "coord_space"),
            "OPS709": ("std.input.overlay", "std.input.overlay"),
            "OPS712": ("window_id", "window_id"),
            "SYS801": ("/live", "/live"),
        }
        for code, (token_en, token_ja) in checks.items():
            entry = by_code.get(code) or {}
            if token_en not in (entry.get("description_en") or ""):
                failures.append(f"errors.json: {code} description_en must mention {token_en!r}")
            if token_ja not in (entry.get("description_ja") or ""):
                failures.append(f"errors.json: {code} description_ja must mention {token_ja!r}")

    doc_requirements = {
        "SPEC.md": [
            "Coordinate spaces and input geometry", "Capture backends, screenshot options, and capture_id validation",
            "Desktop elements and window identity", "Window control semantics",
            "Input action semantics, key names, scroll, and system actions",
            "Live stream lifecycle and frame metadata", "Clipboard content, sensitivity, and restore",
            "actual_capture_mode", "capture_fallback_reason", "wgc_unsupported", "numpad_add", "ctrl_alt_del",
            "sensitive", "created_at", "TRN101", "16 KiB", "parent_id", "bounds_norm", "platform support matrix",
        ],
        "SPEC.ja.md": [
            "座標空間と入力ジオメトリ", "キャプチャバックエンド・スクリーンショットオプション・capture_id 検証",
            "デスクトップ要素モデルとウィンドウ同一性", "ウィンドウ制御の意味論",
            "入力アクション・キー名・スクロール・システムアクションの意味論",
            "ライブストリームのライフサイクルとフレームメタデータ", "クリップボードの内容・機密性・復元",
            "actual_capture_mode", "capture_fallback_reason", "wgc_unsupported", "numpad_add", "ctrl_alt_del",
            "sensitive", "created_at", "TRN101", "16 KiB", "parent_id", "bounds_norm",
        ],
    }
    for doc_name, tokens in doc_requirements.items():
        doc = ROOT / doc_name
        if not doc.is_file():
            continue
        text = doc.read_text(encoding="utf-8")
        for token in tokens:
            if token not in text:
                failures.append(f"{doc_name}: Wave 4 term {token!r} is missing")
        for forbidden in ("Exceeding the 60s combined input wait budget returns `OPS701`",
                          "合計待機時間 60 秒超過は `OPS701`"):
            if forbidden in text:
                failures.append(f"{doc_name}: the old 60 s budget -> OPS701 sentence must be gone")



def _schema_is_valid(schema, defs, instance) -> bool | None:
    """Check one instance against a Draft 2020-12 schema (None when jsonschema is absent)."""
    try:
        from jsonschema import Draft202012Validator
    except ImportError:
        return None
    merged = dict(schema)
    local_defs = schema.get("$defs") if isinstance(schema.get("$defs"), dict) else {}
    if defs or local_defs:
        merged["$defs"] = {**defs, **local_defs}
    return Draft202012Validator(merged).is_valid(instance)


def validate_version_consistency(protocol, operations, errors, failures: list[str]) -> None:
    """protocol.json / operations.json / errors.json versions and doc headers stay in sync."""
    if protocol is None:
        return
    major = protocol.get("protocol_major")
    minor = protocol.get("protocol_minor")
    patch = protocol.get("spec_patch")
    for label, value in (("protocol_major", major), ("protocol_minor", minor), ("spec_patch", patch)):
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            failures.append(f"protocol.json: {label} must be a non-negative integer (got {value!r})")
            return
    wire = f"{major}.{minor}"
    release = f"v{major}.{minor}.{patch}"
    if protocol.get("spec_release") != release:
        failures.append(
            f"protocol.json: spec_release must be {release!r} for protocol {wire} "
            f"(got {protocol.get('spec_release')!r})"
        )
    if protocol.get("base_path_template") != "/node/v{major}":
        failures.append(
            "protocol.json: base_path_template must stay '/node/v{major}' "
            f"(got {protocol.get('base_path_template')!r})"
        )
    for name, doc in (("operations.json", operations), ("errors.json", errors)):
        if doc is None:
            continue
        if doc.get("protocol_version") != wire:
            failures.append(
                f"{name}: protocol_version must be {wire!r} to match protocol.json "
                f"(got {doc.get('protocol_version')!r})"
            )
        if doc.get("schema_version") != protocol.get("schema_version"):
            failures.append(
                f"{name}: schema_version must match protocol.json {protocol.get('schema_version')!r} "
                f"(got {doc.get('schema_version')!r})"
            )
    doc_requirements = {
        "README.md": [f"Release **`{release}`**", f"`Node-Protocol: {wire}`", f"release `{release}`"],
        "README.ja.md": [f"リリース **`{release}`**", f"`Node-Protocol: {wire}`", f"リリース `{release}`"],
        "SPEC.md": [
            f"Release **{release}**",
            f"(wire protocol `{wire}`",
            f"for this release `Node-Protocol: {wire}`",
            f"(currently `{major}`, `{minor}`, `{patch}` → wire `{wire}`, Release `{release}`)",
        ],
        "SPEC.ja.md": [
            f"リリース **{release}**",
            f"（ワイヤー版 `{wire}`",
            f"本リリースは `Node-Protocol: {wire}`",
            f"（現在 `{major}`, `{minor}`, `{patch}` → ワイヤー `{wire}`, Release `{release}`）",
        ],
    }
    for doc_name, tokens in doc_requirements.items():
        doc = ROOT / doc_name
        if not doc.is_file():
            continue
        text = doc.read_text(encoding="utf-8")
        for token in tokens:
            if token not in text:
                failures.append(
                    f"{doc_name}: version token {token!r} is missing (must reflect {wire} / {release})"
                )


def validate_wave5_invariants(protocol, operations, errors, failures: list[str]) -> None:
    """Wave 5: model generation streaming (#43), KVM power (#47), and JA parity (#52)."""
    if protocol is not None and operations is not None:
        wire = protocol.get("wire_schemas") or {}
        defs = wire.get("$defs") or {}
        o_defs = operations.get("$defs") or {}
        ops = {op.get("name"): op for op in (operations.get("operations") or []) if isinstance(op, dict)}

        # #43 protocol.json job_event (mirrored in operations.json)
        je = defs.get("job_event") or {}
        if o_defs.get("job_event") != je:
            failures.append("operations.json: $defs/job_event differs from protocol.json wire_schemas.$defs/job_event")
        jprops = je.get("properties") or {}
        fr_desc = (jprops.get("finish_reason") or {}).get("description", "")
        for token in ("final model_delta", "result.output.finish_reason", "cancelled"):
            if token not in fr_desc:
                failures.append(f"protocol.json: job_event.finish_reason must document {token!r}")
        delta_desc = (jprops.get("delta") or {}).get("description", "")
        for token in ("result.output.text", "empty string"):
            if token not in delta_desc:
                failures.append(f"protocol.json: job_event.delta must document {token!r}")

        # #43 std.model.generate
        mg = ops.get("std.model.generate") or {}
        mg_in = mg.get("input_schema") or {}
        stream = (mg_in.get("properties") or {}).get("stream") or {}
        if stream.get("default") is not False:
            failures.append("operations.json: std.model.generate.stream must default to false")
        stream_desc = stream.get("description", "")
        for token in ("model_delta", "concatenation", "finish_reason", "result.output.text"):
            if token not in stream_desc:
                failures.append(f"operations.json: std.model.generate.stream description must mention {token!r}")
        mg_out = mg.get("output_schema") or {}
        out_desc = mg_out.get("description", "")
        for token in ("stream: true", "concatenation", "finish_reason", "cancelled", "error", "empty string"):
            if token not in out_desc:
                failures.append(
                    f"operations.json: std.model.generate output_schema description must mention {token!r}"
                )
        out_props = mg_out.get("properties") or {}
        text_desc = (out_props.get("text") or {}).get("description", "")
        for token in ("empty string", "concatenation", "model_delta"):
            if token not in text_desc:
                failures.append(f"operations.json: std.model.generate output text description must mention {token!r}")
        fr_out = (out_props.get("finish_reason") or {}).get("description", "")
        for token in ("cancelled", "error", "model_delta"):
            if token not in fr_out:
                failures.append(
                    f"operations.json: std.model.generate output finish_reason description must mention {token!r}"
                )
        if "minLength" in (out_props.get("text") or {}):
            failures.append("operations.json: std.model.generate output text must allow the empty string (no minLength)")
        if mg_out.get("anyOf") != [{"required": ["text"]}, {"required": ["finish_reason"]}]:
            failures.append(
                "operations.json: std.model.generate output_schema anyOf must accept text (no minLength) or finish_reason"
            )
        for instance, expect in (
            ({"text": ""}, True),
            ({"finish_reason": "stop"}, True),
            ({"text": "", "finish_reason": "cancelled"}, True),
            ({}, False),
        ):
            valid = _schema_is_valid(mg_out, o_defs, instance)
            if valid is not None and valid != expect:
                failures.append(
                    "operations.json: std.model.generate output_schema must "
                    f"{'accept' if expect else 'reject'} {instance!r}"
                )

        # #47 std.kvm.power
        kvm = ops.get("std.kvm.power") or {}
        kvm_summary = kvm.get("summary") or ""
        kvm_summary_ja = kvm.get("summary_ja") or ""
        for token in ("cycle", "on | off | reset | cycle | status"):
            if token not in kvm_summary:
                failures.append(f"operations.json: std.kvm.power summary must include {token!r}")
        if "cycle" not in kvm_summary_ja:
            failures.append("operations.json: std.kvm.power summary_ja must include 'cycle'")
        kvm_in = kvm.get("input_schema") or {}
        kvm_props = kvm_in.get("properties") or {}
        if (kvm_props.get("action") or {}).get("enum") != ["on", "off", "reset", "cycle", "status"]:
            failures.append("operations.json: std.kvm.power action enum must be [on, off, reset, cycle, status]")
        bd_desc = (kvm_props.get("boot_device") or {}).get("description", "")
        for token in ("on", "reset", "cycle", "off", "status", "TRN101"):
            if token not in bd_desc:
                failures.append(f"operations.json: std.kvm.power boot_device description must mention {token!r}")
        force_desc = (kvm_props.get("force") or {}).get("description", "")
        for token in ("graceful", "10", "30", "TRN101"):
            if token not in force_desc:
                failures.append(f"operations.json: std.kvm.power force description must mention {token!r}")
        kvm_allof = json.dumps(kvm_in.get("allOf") or [], ensure_ascii=False)
        if "boot_device" not in kvm_allof or '"on"' not in kvm_allof:
            failures.append("operations.json: std.kvm.power allOf must restrict boot_device to on/reset/cycle")
        for instance, expect in (
            ({"action": "on", "boot_device": "pxe"}, True),
            ({"action": "reset", "boot_device": "disk"}, True),
            ({"action": "cycle", "boot_device": "bios"}, True),
            ({"action": "off", "boot_device": "pxe"}, False),
            ({"action": "status", "boot_device": "cd"}, False),
            ({"action": "on", "force": True}, False),
            ({"action": "status"}, True),
        ):
            valid = _schema_is_valid(kvm_in, o_defs, instance)
            if valid is not None and valid != expect:
                failures.append(
                    f"operations.json: std.kvm.power input_schema must {'accept' if expect else 'reject'} {instance!r}"
                )
        kvm_out = kvm.get("output_schema") or {}
        state_desc = ((kvm_out.get("properties") or {}).get("state") or {}).get("description", "")
        for token in ("transitioning", "status", "after"):
            if token not in state_desc:
                failures.append(f"operations.json: std.kvm.power output state description must mention {token!r}")

    # #52 and Wave 5 spec terms in both specs
    doc_requirements = {
        "SPEC.md": [
            "### Model generation streaming semantics (normative)",
            "### KVM power semantics (normative)",
            "result.output.finish_reason",
            "minLength",
            "TRN101 INVALID_REQUEST",
            "default 10 seconds, MUST NOT exceed 30 seconds",
            "Model generation streaming & KVM power (Wave 5)",
            "production use fails with `CRP301`/`CRP302` as applicable",
        ],
        "SPEC.ja.md": [
            "### モデル生成ストリーミングの意味論（規範）",
            "### KVM 電源の意味論（規範）",
            "result.output.finish_reason",
            "minLength",
            "TRN101 INVALID_REQUEST",
            "既定 10 秒、最大 30 秒",
            "モデル生成ストリーミング・KVM 電源（Wave 5）",
            "本番使用は該当する `CRP301`/`CRP302` で失敗",
        ],
    }
    for doc_name, tokens in doc_requirements.items():
        doc = ROOT / doc_name
        if not doc.is_file():
            continue
        text = doc.read_text(encoding="utf-8")
        for token in tokens:
            if token not in text:
                failures.append(f"{doc_name}: Wave 5 term {token!r} is missing")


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
    validate_wave2_invariants(protocol, operations, errors, failures)
    validate_wave3_invariants(protocol, operations, errors, failures)
    validate_wave4_invariants(protocol, operations, errors, failures)
    validate_wave5_invariants(protocol, operations, errors, failures)
    validate_version_consistency(protocol, operations, errors, failures)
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
