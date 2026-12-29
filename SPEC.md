# Suzume Node Protocol v0.1

2026-12-29 · SuzumeMCP/suzume-node-protocol · Official Specification — Release **v0.1.0** (wire protocol `0.1`, base path `/node/v0`)

Japanese companion: [`SPEC.ja.md`](SPEC.ja.md) · Machine-readable bundle: [`protocol.json`](protocol.json) · [`operations.json`](operations.json) · [`errors.json`](errors.json)

> **Versioning in one line:** the wire protocol is `0.1` (major `0`, minor `1`) and lives at `/node/v0`. Same-major minor updates are backward-compatible; breaking changes require a new major (e.g. `/node/v1`). Software versions of `suzume-node` / `suzume-server` are independent of the protocol version. See §1.2.

## 1. Design Principles & Fundamental Rules

Suzume Node Protocol is the open, publicly implementable Node ⇔ Server protocol for SuzumeMCP. **All connections are outbound from Node to Server**; a Node never opens listening ports.

### 1.1 No Special-Cased Node Types

There is **no `node_type` enum** (such as `"pc"`, `"kvm"`, `"ai"`, or `"mcu"`). Every Node connects over the exact same transport and declares **composable capabilities (`operations[]`)** in its manifest.

- A physical workstation, a hardware KVM appliance, a headless Linux box, a mobile device, or a hybrid bridge may freely mix standard operations (`std.desktop.*`, `std.shell.*`, `std.fs.*`, `std.input.*`, `std.model.*`, etc.) with developer/experimental operations (`dev.*`) and vendor-specific extensions (`x.<reverse-domain>.<action>`).
- **Bridge / Target Pattern**: Transport identity is strictly **one connection principal (keypair) = one `node_id`** (use `--instance <name>` and optional `host`/`tags` metadata when running multiple Nodes on one PC). A single bridge Node (e.g., connecting multiple microcontrollers such as ESP32 over LAN/serial) MAY expose multiple logical sub-devices via optional `targets[]` in its manifest and `target_id` on jobs/events/requests.

### 1.2 Protocol Versioning & Software Separation

**Software versions are independent of the protocol version.** The versions of `suzume-node` and `suzume-server` software are never used for wire negotiation. A single software binary **MAY serve multiple protocol majors simultaneously** (for example `/node/v0` and `/node/v1` side by side).

**Official release rules** apply to every official release of this specification:

| Surface | Format | Rule |
| --- | --- | --- |
| URL base path | `/node/v<major>` (e.g. `/node/v0`, `/node/v1`) | Bump the major **ONLY on breaking changes** (fundamental transport/format change, removing `std.*` operations, etc.). |
| Wire header | `Node-Protocol: <major>.<minor>` (2 parts only, e.g. `0.1`, `0.2`) | Same major stays **backward-compatible**. A minor update adds features and marks deprecations (keeping deprecated features alive). |
| Spec repo tag / Release | `v<major>.<minor>.<patch>` (e.g. `v0.1.0`, `v0.1.1`) | Patch covers typos, clarifications, translations, or urgent security disables **without changing wire compatibility**. |

This release is **v0.1.0**: wire version `0.1`, base path `/node/v0`.

**Pre-release / Dev builds.** Builds and versions that are not official MUST be clearly distinguished (e.g. `0.1-alpha.1` / `0.1-draft`, `/node/unstable`, or features gated by `experimental_features`). They MAY change incompatibly at any time. The strict rules above apply from the moment a version is published as an official release.

**Negotiation.** `GET /.well-known/suzume-node` advertises `protocol_versions[]`, `transports[]`, `sig_algs[]`, `e2ee_suites[]`, `experimental_features{}` and `disabled[]` (§3). The Node selects the highest mutually supported protocol version; the selected major determines the URL base path `/node/v<major>`. If there is no mutually supported version (or a request uses an unsupported `Node-Protocol` value or path), the Server returns **`426 TRN105`** with `supported_versions[]` in the error object.

**Transport upgrades and crypto agility.** Semantics are separated from transport/crypto binding. Compatible transport upgrades (HTTP/1.1 → HTTP/2 → HTTP/3 → HTTP/4) do **NOT** bump the protocol version; they are advertised via `Alt-Svc` and `transports[]`. New bindings and cipher suites are added by minor negotiation (`transports[]`, `sig_algs[]`, `e2ee_suites[]`); old ones are removed only in the next major.

**Security > Compatibility.** Urgent vulnerabilities (in the core protocol or in an external RFC/crypto dependency) MAY disable the affected operations or suites immediately in a `patch` release through the `disabled[]` kill-switch plus a public security advisory (`SNP-SA-...`). Disabled operations are default-denied with `AUT205`; disabled E2EE suites are no longer negotiated and fail production use with the applicable `CRP3xx` error. History is never rewritten and identifiers are never reused.

**Advertising external changes (two places only).**
- **Pre-connection**: `GET /.well-known/suzume-node` aggregates `protocol_versions[]`, `transports[]`, `sig_algs[]`, `e2ee_suites[]`, `experimental_features{}` and `disabled[]`.
- **Post-connection**: `heartbeat` responses carry `security_reload: true` / `protocol_reload: true`, instructing the Node to re-fetch discovery and re-apply capabilities and kill-switches (§6).

### 1.3 Transport Baseline

- HTTPS **MUST** (HTTP permitted only on `localhost` / `127.0.0.1` / `[::1]` for local development). Never downgrade `https://` to `http://` from discovery metadata.
- HTTP/1.1 or newer. Base path template: `/node/v<major>` — for this release **`/node/v0`**.
- Unknown JSON fields **MUST** be ignored by both Node and Server (do **not** use strict `DisallowUnknownFields`).
- Protocol version header: `Node-Protocol: <major>.<minor>` (exactly two numeric parts) — for this release `Node-Protocol: 0.1`.
- Timestamps: RFC 3339 (UTC). Hashes: `sha256:<lowercase hex>`. Base64url: unpadded (RFC 4648 §5).
- **Signatures are mandatory** (Section 4). Bearer tokens are not used.
- Every implementation **MUST** support signed plaintext. Both Server and Node may independently refuse plaintext for production endpoints (Section 5).
- E2EE support is optional (**MAY**). Used when negotiated by both peers.

### 1.4 Two-Layer Character Encoding Architecture

To comply with RFCs while **preserving Shift-JIS / CP932 / EUC-JP / ISO-2022-JP / UTF-16LE / arbitrary non-UTF-8 encodings losslessly**:

- **Layer A — Framing & Control Metadata (ASCII / UTF-8 strictly)**: JSON keys, IDs, HTTP headers, RFC 8785 (JCS) canonicalization inputs, RFC 9421 signature base, and HPKE AAD. No BOM permitted in JSON framing.
- **Layer B — Internal Payloads & Text Content (Lossless / Encoding-Preserving)**:
  - **Strict preservation mode (default)**: Server **MUST NOT** silently transcode, strip/insert BOM, normalize line endings, or replace invalid bytes with `U+FFFD`. Raw bytes are preserved end-to-end.
  - **Distinguished IANA charset names**: Exact character sets are preserved separately — e.g., `shift_jis` (strict JIS X 0208) is **distinct** from `windows-31j` (Microsoft CP932 superset; NEC/IBM extensions and round-trip hazards like `～` U+301C/U+FF5E, `－` U+2212/U+FF0D, `―` U+2014/U+2015, `\`/`¥`). Also valid: `euc-jp`, `iso-2022-jp`, `iso-8859-1`, `utf-16le`, `utf-16be`, `utf-8`, `ascii`, `unknown`, `binary`. Canonical IANA names are case-insensitive; `cp932` / `ms932` alias to `windows-31j`.
  - **Opt-in UTF-8 auto-conversion**: Callers or Nodes that do not need strict charset separation MAY request `output_encoding: "utf-8"` (or transcode explicitly at the edge). UTF-8 conversion is a **view-layer choice**, never a forced wire mutation.
  - **Wire representation**: Binary endpoints (`/content`, E2EE bodies) carry raw octets with optional MIME `charset` parameter (e.g., `text/plain; charset=windows-31j`). Inside JSON envelopes (e.g., `events`), use `encoding: "utf8" | "base64"` plus optional `charset` and `charset_source` (`declared` | `os_default` | `detected` | `forced`).
  - **Multi-byte chunk rule**: Receivers **MUST** concatenate raw decoded bytes per `(job_id, stream)` ordered by `seq` **before** decoding multi-byte or stateful charsets (`windows-31j`, `shift_jis`, `euc-jp`, `iso-2022-jp`, `utf-8`, `utf-16le`).

### 1.5 Naming & Namespace Rules (`std.` / `dev.` / `x.`)

**Three prefixes only — no central registry assignment.**

| Prefix | Kind | Rules |
| --- | --- | --- |
| `std.<domain>.<action>` | Official stable standard | Strict compatibility rules. Deprecated in a minor, removed only in the next major (or disabled via the security kill-switch). |
| `dev.<domain>.<action>` | Official experimental / developer-only | **Default OFF; MUST NOT be enabled in production/stable builds.** May be freely added, removed, or changed across minors. |
| `x.<reverse-domain>.<action>` | Third-party custom extension | Self-declared reverse-domain (e.g. `x.io.github.<user>.<action>`, or `x.dev.google.<action>` for the `.dev` TLD — zero collision with `dev.*`). **No central name assignment is required**; optional catalog listing only (e.g. `SuzumeMCP/plugins`). |

- **`x.local.*` is reserved for local testing only** and MUST NOT be distributed publicly.
- Character rules: lowercase `[a-z0-9._-]` only; no empty segments (`..`); total length ≤ 128 characters; `x.` names require at least 3 dot-separated segments.
- The same 3-prefix rule (and character rules) applies to:
  - operation names in `manifest.operations[]` and job `operation` fields;
  - `exclusive` lock group names (standard groups in v0.1: `std.desktop.session`, `std.kvm.power`);
  - custom keys of the open `result.usage` object (reserved core keys are `unit`, `input`, `output`; any additional key MUST be `std.*`, `dev.*`, or `x.*`);
  - keys of `experimental_features` (normally `dev.<domain>.<action>`; third-party flags use `x.<reverse-domain>.<action>`), whose values are booleans.

### 1.6 Operation Lifecycle: `dev` → `std` → Deprecated → Removed

1. **Enter `dev.*`**: The Issue/PR specifies purpose, I/O schema, risk level, and error codes. `dev.*` is default OFF and MUST NOT be enabled in production/stable builds.
2. **Promote `dev.*` → `std.*`**: Requires (a) at least one real Server+Node end-to-end working pair (not mock-only), (b) schema/auth/errors/security reviewed and breaking churn stopped, and (c) shipment in a minor bump (may temporarily coexist with `dev.*`).
3. **Deprecate `std.*`**: Allowed in a minor release; the feature stays alive. Requires a reason and a migration path (or an explicit "none"), announced in the spec, responses, and docs. Machine-readable: `status: "deprecated"` + `deprecated_since`.
4. **Remove `std.*`**: ONLY in the next major (`/node/v1`, etc.) — **except** critical, unfixable security vulnerabilities: those are immediately default-denied with `AUT205` and a public security advisory (`SNP-SA-...`). History is never silently rewritten and identifiers are never reused.

## 2. Endpoints

`Setup` endpoints allow signed plaintext even when E2EE policy is `require`. `Production` endpoints encrypt request/response bodies when E2EE mode is `e2ee`.

All paths below are relative to the versioned base path **`/node/v<major>`** — for this release, **`/node/v0`**.

| Method & Path | Class | Purpose |
| --- | --- | --- |
| `GET /.well-known/suzume-node` | Setup (unsigned) | Discovery metadata, negotiation & limits |
| `POST /node/v0/pair` | Setup (request unsigned) | Start pairing (commitment) |
| `POST /node/v0/pair/{id}/reveal` | Setup | Reveal Node key |
| `GET /node/v0/pair/{id}` | Setup | Poll approval result (`node_key` signed) |
| `GET/PUT /node/v0/keys` | Setup | Check server key / rotate keys |
| `GET/PUT /node/v0/e2ee` | Setup | Negotiate E2EE support, policy & key |
| `POST /node/v0/ping` | Setup | Reachability & clock skew check |
| `POST /node/v0/heartbeat` | Production | Liveness, state & settings |
| `PUT /node/v0/manifest` | Production | Declare operations, mounts, targets & docs |
| `GET /node/v0/jobs` | Production | Receive jobs & cancellations |
| `POST /node/v0/jobs/{id}/ack` | Production | Accept or reject job |
| `POST /node/v0/jobs/{id}/events` | Production | Streaming output & progress |
| `POST /node/v0/jobs/{id}/result` | Production | Final job result |
| `HEAD/PUT/GET /node/v0/jobs/{id}/content` | Production | Chunked raw binary transfer |
| `POST /node/v0/jobs/{id}/live` | Production | Live screen frame push |
| `POST /node/v0/requests` | Production | Request human approval / input |
| `GET/DELETE /node/v0/requests/{id}` | Production | Poll response / withdraw request |
| `POST /node/v0/events` | Production | Non-job notifications |
| `/node/v0/streams` | Reserved | Audio/video streams (post-v0.1, e.g., WebRTC) |

WebSocket transport and a generic `io` channel are **reserved for post-v0.1**.

## 3. Discovery, Pairing & Key Management

Flow: `discovery → pair → reveal → human verifies code & approves → e2ee → heartbeat & manifest → jobs`.
Keys are ECDSA P-256 (public key as JWK; `keyid` is RFC 7638 thumbprint). Private keys never leave the owner.

Pairing state machine: `committed → revealed → approved | denied | expired | discarded`.

### GET /.well-known/suzume-node

```json
{
  "protocol_versions": ["0.1"],
  "base_url": "https://example.com/node/v0",
  "pairing": "approval",
  "transports": ["http/1.1", "h2", "h3"],
  "sig_algs": ["ecdsa-p256-sha256"],
  "e2ee_suites": ["hpke-base-p256-hkdf-sha256-aes-256-gcm"],
  "experimental_features": {},
  "disabled": [],
  "limits": {
    "json_max_bytes": 1048576,
    "content_max_bytes": 1073741824,
    "chunk_max_bytes": 8388608,
    "frame_max_bytes": 8388608
  }
}
```

- `protocol_versions[]`: wire versions (`<major>.<minor>`) this Server offers (e.g. `["0.1"]`, or `["0.1", "1.0"]` when serving multiple majors). The Node picks the highest mutually supported version; the selected major determines `/node/v<major>`. No overlap or an unsupported `Node-Protocol` value/path returns **`426 TRN105`** with `supported_versions[]`.
- `transports[]`: transport bindings supported. `http/1.1` is mandatory; `h2` / `h3` are compatible upgrades (also advertised via `Alt-Svc`) that do **not** bump the protocol version.
- `sig_algs[]`: HTTP message signature algorithms accepted (v0.1: `ecdsa-p256-sha256`).
- `e2ee_suites[]`: HPKE suite identifiers accepted (v0.1: `hpke-base-p256-hkdf-sha256-aes-256-gcm`).
- `experimental_features{}`: map of feature flag name (3-prefix rule; normally `dev.<domain>.<action>`) to boolean; default OFF.
- `disabled[]`: pinpoint kill-switch list; entries follow `disabled_entry_schema` in [`protocol.json`](protocol.json) (see §13). Disabled operations are default-denied with `AUT205`.
- `pairing` is `approval` or `closed`. When `closed`, `POST /pair` returns `403` (`AUT205`).

### POST /node/v0/pair

Node sends only a commitment (`node_commit` = unpadded base64url SHA-256 of RFC 8785 JCS `{"node_key":...,"node_nonce":...}`). `node_nonce` is 32 random bytes (unpadded base64url). Optional `host` and `tags` assist grouping in Admin UIs.

```json
{
  "name": "desk-pc",
  "platform": "windows/amd64",
  "software": "suzume-node/0.1.0",
  "protocol_versions": ["0.1"],
  "host": "workstation-1",
  "tags": ["office"],
  "node_commit": "..."
}
```

`201` (signed by Server; `server_nonce` is 32 random bytes, unpadded base64url):

```json
{
  "pairing_id": "p_...",
  "server_key": {"kty": "EC", "crv": "P-256", "x": "...", "y": "..."},
  "server_nonce": "...",
  "expires_in": 600
}
```

### POST /node/v0/pair/{id}/reveal

Node signs with its new `node_key`. Server verifies signature and `node_commit`, returning `204`. Mismatch discards the pairing (`AUT206` on subsequent access).

```json
{
  "node_key": {"kty": "EC", "crv": "P-256", "x": "...", "y": "..."},
  "node_nonce": "..."
}
```

### Confirmation Code

Compute SHA-256 of RFC 8785 JCS `{pairing_id, node_key, node_nonce, server_key, server_nonce}`. Encode the leading 40 bits in **Crockford Base32** (8 chars, formatted `XXXX-XXXX`; alphabet excludes `I`, `L`, `O`, `U`, accepts `0`/`1`, normalizes input `I`/`L→1` and `O→0`). Both Node and Server compute and display independently; **approval is permitted only when a human confirms exact match (MUST)**.

**Mismatch lockout (MUST)**: The Server counts confirmation-code mismatches per `pairing_id`. After **3 mismatched attempts** on a `pairing_id`, the pairing is immediately transitioned to `discarded`; any further access to that `pairing_id` returns **`410 AUT206`**.

### GET /node/v0/pair/{id}?wait=30

**MUST be signed with `node_key`** (valid only after `reveal`).

```json
{"status": "approved", "node_id": "n_..."}
```

`status`: `pending` | `approved` | `denied` | `expired`. On approval, Node pins `server_key`, and Server permanently binds `node_key`'s thumbprint to `node_id`.

### GET/PUT /node/v0/keys

- `GET`: `{"server_key": ..., "next_server_key": null}` (signed by active `server_key`). During server key rotation, `next_server_key` is distributed before cutover.
- `PUT`: `{"node_key": ...}`. **MUST** be dual-signed by old key (`sig1`) and new key (`sig2`). Reject identical key or key already bound to another `node_id` (`409 TRN107`). Success returns `204`. Administrators may revoke any Node at any time.

### Abuse Protection (MUST)

- Per-IP and global rate limits; pending pairing queue cap (server-configurable, default `128`); automatic expiry purge.
- Pre-signature request body cap: **4 KiB**.
- `name`: max **64 UTF-8 runes**, no control characters.

## 4. HTTP Message Signatures

Uses **RFC 9421** (HTTP Message Signatures) and **RFC 9530** (`Content-Digest`). Algorithm: `ecdsa-p256-sha256` with **raw 64-byte `r || s`** encoding (ASN.1 DER is rejected). Every request and response is signed **MUST**, except unsigned discovery and `POST /pair` request.

| Direction | Covered Components (when present) |
| --- | --- |
| Request | `@method` `@authority` `@path` `@query` `content-digest` `content-type` `content-range` `node-range` `range` `node-protocol` `node-e2ee` `node-frame-seq` `node-frame-meta` |
| Response | `@status` `content-digest` `content-type` `content-range` `retry-after` `location` `node-protocol` `node-e2ee` `node-range` `node-offset` `"signature";req;key="sig1"` |

```
Signature-Input: sig1=("@method" "@authority" "@path" "@query" "content-digest" "node-protocol");created=1798513200;nonce="...";keyid="...";alg="ecdsa-p256-sha256";tag="suzume-node"
Signature: sig1=:...:
```

- `created`: allowed skew `±60s`. Out of range returns `401 AUT204` (`CLOCK_SKEW`) with `server_time` in the error object. Node computes an **in-memory clock offset** (never modifies OS clock) and may retry once (ignoring `created` skew strictly on the `AUT204` response).
- `nonce`: minimum 16 random bytes (unpadded base64url, max 128 chars), unique per `keyid` within replay window (retained ≥ 180s with bounded eviction).
- `@authority`: **MUST** match configured `base_url` authority (configure reverse proxies / tunnels to preserve `Host`).
- `@query`: always included when query string is present (empty query omitted consistently per sender's `Signature-Input`).
- Empty bodies **MUST** still include `Content-Digest: sha-256=:47DEQpj8HBSa+/TImW+5JCeuQeRkm5NMpJWZG3hSuFU=:` — **except** on `204 No Content`.
- **`204 No Content` & `Content-Digest`**: `Content-Digest` is **OPTIONAL** on `204` responses because proxies may strip it. When it is absent, verifying `@status` together with the covered component `"signature";req;key="sig1"` (the original request signature) is sufficient. When present, `Content-Digest` MUST be verified.
- Never use `Content-Encoding`; always send `Cache-Control: no-transform`.
- Nodes MUST reject unsigned responses (proxy `502` etc. are treated as transient transport failures and retried with exponential backoff up to `60s` with jitter).

## 5. End-to-End Encryption (E2EE)

Encrypts payloads between Node and Server (Server can read payloads; AI/Admin hops are out of scope).

### Policies

| Value | Meaning |
| --- | --- |
| `off` | Disabled (only value valid for unsupported peers) |
| `prefer` | Use E2EE if peer also supports/enables it; otherwise signed plaintext |
| `require` | Refuse plaintext on production endpoints (`MUST NOT` downgrade) |

| Combination | Result |
| --- | --- |
| `require` × unsupported | Blocked (`CRP302`, HTTP `501` on production) |
| `require` × `off` | Blocked (`CRP301`, HTTP `403` on production) |
| `require` × `prefer` / `require` | `e2ee` |
| `prefer` × `prefer` | `e2ee` |
| Other | `plaintext` |

### GET/PUT /node/v0/e2ee

Every implementation (including unsupported ones) **MUST** expose this endpoint. Node calls `PUT` on startup and whenever `heartbeat` sets `e2ee_recheck: true`.

Request:

```json
{"supported": true, "policy": "require", "e2ee_key": {"kty": "EC", "crv": "P-256", "x": "...", "y": "..."}}
```

Response (**always HTTP `200`** when negotiation itself is valid; `mode: "blocked"` carries the `error` code and blocks production jobs; production endpoints enforce HTTP `403 CRP301` / `501 CRP302`):

```json
{
  "server": {"supported": true, "policy": "prefer", "e2ee_key": {"kty": "EC", "crv": "P-256", "x": "...", "y": "..."}},
  "mode": "e2ee",
  "error": null
}
```

Unsupported peer sends `{"supported": false, "policy": "off"}`. Node **MUST** verify `server.policy` and `mode` locally against its own policy before running jobs. `e2ee_key` is distinct from signing key and excluded from the pairing confirmation code. A suite disabled by `disabled[]` is not negotiated (production use fails with `CRP301`/`CRP302` as applicable).

### HPKE Construction

- **HPKE (RFC 9180) base mode**: suite identifier `hpke-base-p256-hkdf-sha256-aes-256-gcm` = `DHKEM(P-256, HKDF-SHA256)` (`0x0010`) / `HKDF-SHA256` (`0x0001`) / `AES-256-GCM` (`0x0002`).
- Fresh context per HTTP body. `info`: `suzume-node-e2ee-v1`.
- Wire body: `enc` (65 bytes, uncompressed P-256) concatenated with ciphertext. Bodies **< 81 bytes** (65 `enc` + 16 tag) are rejected immediately (`400 CRP303`).
- `Content-Type: application/suzume-node-e2ee`.
- `Node-E2EE: kid="<recipient keyid>", type="<inner MIME type; optional charset=...>"` (RFC 9651 string escaping).
  - **`kid` is the RFC 7638 thumbprint of the recipient's `e2ee_key` — NOT the signing key.**
- **AAD** (ASCII/UTF-8, LF `0x0A` delimited, no trailing LF; absent value = empty string):
  - **Request**: `method`, `@authority`, `path+query`, `sig keyid`, `nonce`, `node-e2ee`, `node-range` (empty if absent), `content-range` (empty if absent).
  - **Response**: `status`, `method`, `path+query`, `server keyid`, `original request nonce`, `node-e2ee`, `node-range` (the response `Node-Range` header value; empty if absent).
- **Encrypt then sign.** Empty bodies (`GET`, `204`) are not encrypted.
- Key rotation: peers SHOULD briefly retain the previous `e2ee_key` for decrypting in-flight requests; stale `kid` beyond grace period returns `409 CRP304` triggering `PUT /node/v0/e2ee`.
- Size limits (`chunk_max_bytes`, `frame_max_bytes`) apply to the **plaintext payload** before the +81 byte HPKE overhead.

## 6. Ping/Pong & Heartbeat

### POST /node/v0/ping

Request `{"nonce": "abc"}` → Response `{"nonce": "abc", "server_time": "2026-12-29T03:00:00Z"}`.

### POST /node/v0/heartbeat

Default interval `15s`; offline after `45s` (`offline_stop_sec = 3 × heartbeat_sec`).

```json
{
  "stopped": false,
  "manifest_hash": "sha256:...",
  "running_jobs": ["j_1"],
  "metrics": {"cpu_percent": 12.5, "mem_used": 4200000000, "mem_total": 17000000000}
}
```

```json
{
  "stopped": false,
  "manifest_required": false,
  "server_time": "2026-12-29T03:00:00Z",
  "e2ee_recheck": false,
  "security_reload": false,
  "protocol_reload": false,
  "settings": {"heartbeat_sec": 15, "poll_wait_sec": 30, "offline_stop_sec": 45}
}
```

- `stopped` is the logical OR of Node-side and Server-side stops. Server cannot clear a Node-local stop.
- While stopped, no new jobs may start (**MUST**).
- If unreachable beyond `offline_stop_sec`, desktop/hardware control operations MUST halt.
- Client HTTP poll timeout MUST exceed `poll_wait_sec` (e.g., `poll_wait_sec + 15s = 45s`).
- **`security_reload: true`**: `disabled[]` or security advisories changed; the Node MUST re-fetch `GET /.well-known/suzume-node` (and the signed bundle), re-apply the kill-switch (default-deny disabled operations with `AUT205`), and refresh trust material.
- **`protocol_reload: true`**: advertised protocol versions, transports, signature algorithms, E2EE suites, or experimental features changed; the Node MUST re-fetch discovery and re-negotiate if needed. Both flags default to `false`.

Active Server-to-Node liveness probe uses job operation `std.node.ping`.

## 7. Manifest (Capabilities, Mounts, Targets & Docs)

### PUT /node/v0/manifest

Replaces the full manifest atomically. `manifest_hash` is the SHA-256 of the RFC 8785 JCS canonicalized manifest.

```json
{
  "targets": [
    {"id": "esp32-lab-1", "title": "Lab Sensor", "tags": ["mcu", "ble"]}
  ],
  "mounts": [
    {
      "mount": "/c",
      "path_style": "windows",
      "case_sensitive": false,
      "access": "rw",
      "allowed_mime": ["*/*"],
      "backend": "local"
    }
  ],
  "operations": [
    {
      "name": "std.fs.read",
      "title": "Read file",
      "description": "Returns file content via /content.",
      "input_schema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]},
      "output_schema": {"type": "object"},
      "risk": "read",
      "resources": [{"arg": "path", "type": "path"}],
      "exclusive": null,
      "idempotent": true,
      "cancellable": true
    }
  ],
  "docs": [
    {"id": "overview", "title": "Node Usage", "format": "markdown", "content": "...", "hash": "sha256:..."}
  ]
}
```

Response:

```json
{
  "manifest_hash": "sha256:...",
  "operations": [{"name": "std.fs.read", "hash": "sha256:...", "status": "approved"}],
  "docs": [{"id": "overview", "hash": "sha256:...", "status": "approved"}]
}
```

- `status`: `approved` | `pending` | `rejected`. Unapproved operations never execute. Changing an operation's definition resets its status to `pending`.
- `risk`: `read` | `write` | `destructive` (advisory; Server owns authorization).
- **Naming**: 3 prefixes only — `std.<domain>.<action>` (official stable), `dev.<domain>.<action>` (official experimental, default OFF), `x.<reverse-domain>.<action>` (third-party). Characters: lowercase `[a-z0-9._-]`, no empty segments, ≤ 128 chars, `x.` needs ≥ 3 segments. See §1.5.
- **`mounts[]`**: Required for the unified POSIX mapping and the `std.fs.*` `path_mode` contract (§7). Authorization and path-case comparisons **MUST** run against native paths using `path_style` and `case_sensitive`.
- **`targets[]`** (optional): Declares bridged sub-devices (e.g., MCUs behind a gateway Node) without inventing a separate protocol layer.
- **`docs[]`** (optional): Server **MUST** quarantine Node-supplied documentation in an isolated `node_docs` store (never mixed into `guides` / `briefing`) until explicitly approved by a human.
  - Each doc entry carries a content hash (`hash`, `sha256` of the UTF-8 content bytes). The Server verifies/recomputes it and keys approval by `(doc id, hash)`.
  - **Any content change resets the doc's status to `pending`** (quarantined again until a human re-approves it).
- **`exclusive`**: Operations sharing the same `exclusive` lock group allow one active session at a time. Lock group names follow the 3-prefix rule; standard groups in v0.1 are `std.desktop.session` and `std.kvm.power` (target-scoped when `target_id` is present). Released immediately on job completion/cancel/offline, or after **30s** idle (extended by active `events` / `heartbeat`). Contention returns `409 JOB503`.

### Path contract for `std.fs.*` (`path_mode`)

`std.fs.*` arguments carry `{ path_mode, mount?, path }`:

- **`path_mode: "posix"` (default)**: The Server works on the unified POSIX virtual tree (`/nodes/<node_id>/...`). It strips `/nodes/<node_id>/`, matches the mount (`mount`, e.g. `/c`), and passes `{"path_mode": "posix", "mount": "/c", "path": "Users/me/report.txt"}` to the Node. **The Node resolves it to the real path** (Windows drive/UNC/`\\?\Volume{...}`, POSIX filesystem, Android/iOS internal virtual roots such as `/photos`, `/media`, `/files`, or a custom backend). Custom backends supporting `std.fs.*` implement this POSIX mapping inside the Node.
- **`path_mode: "native"`** (`node_id` explicit): The Server does **NOT** normalize (pure pass-through); the Node handles resolution, rejects ambiguous or relative paths with **`OPS701`**, and enforces symlink and protected-path rules. Android/iOS internal virtual roots stay active inside the Node. Unverifiable custom native paths are handled or rejected safely by the Node rather than silently bypassing guardrails.
- POSIX mapping is a view/input skin only. Authorization, protected-path checks, and path-case comparisons **MUST** run against the resolved native path using the mount's `path_style` and `case_sensitive`.

## 8. Jobs, Streaming Events & Results

### GET /node/v0/jobs?wait=30

Returns `204` if no jobs or cancellations.

```json
{
  "jobs": [
    {
      "id": "j_1",
      "target_id": null,
      "operation": "std.shell.exec",
      "operation_hash": "sha256:...",
      "args": {"command": "dir", "cwd": "C:/work", "output_encoding": "raw"},
      "timeout_sec": 60,
      "ack_within_sec": 30,
      "actor": {"label": "Assistant", "kind": "ai", "overlay": true}
    }
  ],
  "cancel": ["j_0"]
}
```

Node **MUST** reject any job whose `operation_hash` does not match its local manifest (`JOB502`).

### POST /node/v0/jobs/{id}/ack

Accept `{"accepted": true}` or reject `{"accepted": false, "error": {"code": "OPS709", "name": "UNSUPPORTED_OPERATION", "retryable": false}}`. Returns `204` on success, `409` if already cancelled/expired. **Never begin execution before receiving `204`.**

### POST /node/v0/jobs/{id}/events

Max batch: **256 events** per request (within `json_max_bytes`).

```json
{
  "events": [
    {"seq": 1, "type": "output", "stream": "stdout", "encoding": "base64", "charset": "windows-31j", "charset_source": "os_default", "data": "..."},
    {"seq": 2, "type": "progress", "current": 50, "total": 100, "message": "Copying"}
  ]
}
```

Response: `{"last_seq": 2, "cancel": false}`.

- `seq` starts at `1` per job. Duplicate `seq` values are ignored (idempotent).
- Gaps return **`409 JOB501`** (`SEQUENCE_GAP`) with `last_seq`; Node resends from `last_seq + 1`.
- `stream`: `stdout` | `stderr`.
- When streaming overflows server storage, **head-drop oldest `seq` entries** and set `truncated: true`. Non-command structured results **MUST NOT** be silently wiped; reject oversized results explicitly with `TRN103`.
- On cancellation, already-received events are retained and Node MAY flush its final buffered chunk before submitting `result`.

### POST /node/v0/jobs/{id}/result

```json
{
  "state": "succeeded",
  "last_seq": 2,
  "output": {"exit_code": 0},
  "usage": {"unit": "tokens", "input": 120, "output": 45},
  "truncated": false
}
```

- `usage` is an **optional open object** for Node-reported consumption (tokens, credits, API calls, duration, cost, currency, etc.). Reserved core keys are `unit`, `input`, `output`; **any custom key MUST follow the 3-prefix rule** (e.g. `"x.io.github.alice.cost_usd": 0.02`). Server imposes no AI-specific billing schema.
- Same payload replay returns `204`; conflicting payload returns `409 TRN107`.
- Job states: `awaiting_approval → queued → leased → running` (`running ⇄ input_required`). Terminal: `succeeded` | `failed` | `cancelled` | `unknown`.
- Expired before `ack`: eligible for redispatch. Lost contact after `ack`: `unknown` — **MUST NOT** auto-retry.

## 9. Binary Content & Live Frames

### /node/v0/jobs/{id}/content

Referenced via `args.content: {direction, size, sha256, mime_type}` (where `mime_type` MAY include `charset=...`). Never base64-encode bulk files.

- Plaintext: `application/octet-stream` (or declared MIME). E2EE: encrypt per chunk.
- Max plaintext payload per request: `chunk_max_bytes` (`8 MiB`, before +81B HPKE overhead).
- **`Node-Range` (plaintext byte range)**: `Node-Range` always expresses offsets in **plaintext bytes**, independent of E2EE, and is used on both `PUT` and `GET`:
  - `PUT /content` request: `Node-Range: bytes <start>-<end>/<total>` — plaintext range of this chunk. Partial returns `202`; final chunk returns `204`.
  - `GET /content` request: `Node-Range: bytes=<start>-<end>` (single range, RFC 9110 range syntax; either bound may be omitted, e.g. `bytes=0-`, `bytes=-1024`).
  - `GET /content` response: `Node-Range: bytes <start>-<end>/<total>` echoes the plaintext slice delivered.
- Resume: `HEAD` returns `Node-Offset` (plaintext byte offset received so far). Invalid offset returns `416 DAT602` with `Node-Offset`.
- **Download (`GET /content`)**:
  - **Plaintext mode**: `206 Partial Content` with `Content-Range: bytes <start>-<end>/<total>` and `Node-Range: bytes <start>-<end>/<total>` (or `200 OK` for a full-file read).
  - **E2EE mode**: the Server **MUST return `200 OK`** (never `206`) with `Content-Length` equal to the **ciphertext length** (plaintext slice length + 81 bytes HPKE overhead), body = HPKE ciphertext of the requested plaintext slice, and response headers `Node-Range: bytes <start>-<end>/<total>` + `Node-E2EE`. HTTP `Range` / `Content-Range` are not used in E2EE mode.
- **`Content-Digest`** always hashes the exact wire body (ciphertext when E2EE is active).
- **`PUT /content` resume & retry idempotency** is determined by the **plaintext `Node-Range` + final full-file `sha256`** (declared in `args.content.sha256` and verified before the file becomes usable) — **NOT** by ciphertext `Content-Digest` (fresh HPKE encryption yields different ciphertext and digest on each attempt). Re-sending the same plaintext range for the same job content target MUST be accepted idempotently (`202` partial / `204` final) without duplicating or corrupting bytes. Full-file `sha256` mismatch returns **`422 DAT601`**.
- `Node-Range` is covered by RFC 9421 signatures and HPKE AAD (§4, §5).

### POST /node/v0/jobs/{id}/live

One image per request (`image/jpeg` | `image/png` | `image/webp`). Default rate cap: `10 req/s` (server-configurable).

- `Node-Frame-Seq`: monotonic integer. Duplicate or out-of-order frames (`seq <= last_accepted_seq`) are silently dropped returning `204`.
- Plaintext metadata: `Node-Frame-Meta` header = unpadded base64url UTF-8 JSON `{capture_id, width, height, rect, window_title, app}`.
- E2EE mode: omit `Node-Frame-Meta` header. Set `Node-E2EE` `type="application/x-suzume-live-frame"`. Plaintext body = `4-byte big-endian meta length` (max **16 KiB**) + `meta JSON` + `image bytes`.
- Returns `204` on success, **`410 DAT604`** (`LIVE_GONE`) when no viewer remains (Node stops sending).

## 10. Human Approval / Input Requests & Events

### POST /node/v0/requests

```json
{
  "request_key": "acp-42",
  "type": "approval",
  "job_id": "j_1",
  "target_id": null,
  "session": {"id": "s1", "title": "Codex: fix tests"},
  "title": "Run command?",
  "detail": {"command": "rm -rf build"},
  "options": [
    {"id": "ok", "kind": "allow_once", "label": "Allow once"},
    {"id": "no", "kind": "reject_once", "label": "Reject"}
  ],
  "timeout_sec": 600
}
```

- `request_key` is idempotent per `node_id` (same payload returns same `request_id`; different payload returns `409 TRN107`).
- `type`: `approval` | `input` (`input` provides `input_schema`; resolved response carries `value`).
- `timeout_sec`: default `600` (range `60–86400`).
- **Approval scoping**: Server-side timed approvals **MUST** be scoped by `(requester_id, node_id, operation, resource)` — never across unrelated operations.
- Caller identity is assigned by Server configuration, never self-claimed in the request body.

### GET/DELETE /node/v0/requests/{id}?wait=30

Returns `{"state": "resolved", "option_id": "ok"}` (or `value` for `type: "input"`). `state`: `pending` | `resolved` | `expired` | `cancelled`. Any resolved value other than an explicit allow option **MUST** be treated as denied. `DELETE` withdraws (`204`).

### POST /node/v0/events

Non-job notifications (`state_changed` | `activity` | `log`). Max batch: **256 events**. All-or-nothing validation (`204` or `400 TRN101`). Deduplicated by `event_id` per `node_id`. Never include secrets.

## 11. Structured Error Codes (`ABC123`)

Format: **`<CAT><NNN>`** (3 uppercase category letters + 3 digits). The canonical machine-readable catalog lives in [`errors.json`](errors.json).

Each catalog entry has: `code` (never reused or repurposed), `name`, `http_status`, `scope` (`http` | `result` | `both`), `retryable`, `deprecated`, `description_en`, `description_ja`. **Catalog entries carry no `message` / `message_ja`** — localized display strings live in client dictionaries keyed by `code`.

Error envelope (wire):

```json
{
  "error": {
    "code": "AUT204",
    "name": "CLOCK_SKEW",
    "retryable": true,
    "server_time": "2026-12-29T07:00:00Z",
    "detail": "Signature created is 95s outside the ±60s window.",
    "location": {"field": "Signature-Input"}
  }
}
```

- **No mandatory wire `message` / `message_ja`.** Clients translate from their own dictionary by `code`.
- Optional `detail`: safe, human-readable debugging information (MUST NOT contain secrets, tokens, keys, or raw payloads). Never parse it programmatically.
- Optional `location`: `{ "file", "line", "column", "field" }` — all members optional; identifies where a validation error occurred.
- Code-specific extra members remain allowed (e.g. `server_time`, `last_seq`, `supported_versions[]`).

| Category | Prefix | Scope |
| --- | --- | --- |
| Transport & Framing | `TRN1xx` | Syntax, timeouts, limits, version, conflict |
| Auth, Pairing & Sig | `AUT2xx` | Auth, RFC 9421 sig, nonce replay, clock skew, stop |
| E2EE (HPKE) | `CRP3xx` | Policy, support, decrypt failure, key mismatch |
| Encoding / Charset | `ENC4xx` | Unsupported charset, strict decode failure |
| Jobs & Manifest | `JOB5xx` | Sequence gap, hash mismatch, exclusive busy |
| Content / Live / Storage | `DAT6xx` | Digest, range, if_match, live gone, CAS quota (`507`) |
| Operations | `OPS7xx` | Paths, symlinks, capture, bounds, elevation, exit code |
| System & Quota | `SYS8xx` | Rate limits (`429`), Node-local quota, 5xx |

## 12. Composable Standard Operations (`std.*`)

Nodes declare whichever subset of `std.*` they support — **no Node-type hardcoding**. Common types: `Rect {x,y,width,height}` (int physical pixels), `Point {x,y}`, `sha256: "sha256:<hex>"`, `path` (native or `/` separated; Windows `\\?\Volume{...}\` and UNC supported, ambiguous `\foo\bar` rejected).

Canonical machine-readable definitions (full JSON Schemas) are in [`operations.json`](operations.json). Each operation entry has `name`, `status` (`stable` | `dev` | `deprecated` | `blocked`), `since`, `deprecated_since`, `removed_in`, `risk`, `exclusive`, `idempotent`, `cancellable`, `summary`, `summary_ja`, `input_schema`, `output_schema`.

| Operation | Risk | Exclusive | Idempotent | Summary |
| --- | --- | --- | --- | --- |
| `std.node.ping` | read | — | true | Returns `{"time": "..."}` |
| `std.shell.exec` | destructive | — | false | Execute command (`command` ≤ 32 KiB, `cwd` ≤ 4 KiB, `elevated?`, `output_encoding?`: `"raw"` default or IANA charset / `"utf-8"`, `input_encoding?` reserved) |
| `std.fs.list` | read | — | true | Max 2000 entries + `truncated`; optional `raw_name_base64` / `name_charset` for non-UTF-8 names |
| `std.fs.read` | read | — | true | Stream via `/content`; `{size, sha256, charset?}` |
| `std.fs.write` | write | — | false | Stream via `/content`; `if_match?` (`412 DAT603` on mismatch), `charset_hint?` |
| `std.fs.delete` | destructive | — | false | Refuses drive roots and non-empty directories |
| `std.desktop.windows` | read | — | true | `{"windows": [...]}` |
| `std.desktop.screenshot` | read | `std.desktop.session` | false | Stream via `/content` (or `/live` when `live: true`); `capture_mode`: `auto` \| `wgc` \| `gdi` |
| `std.desktop.elements` | read | — | true | `{"elements": [...]}` (max 500 elements) |
| `std.desktop.window` | write | `std.desktop.session` | false | `focus` / `minimize` / `maximize` / `restore` / `close` / `move` / `resize` |
| `std.input.send` | destructive | `std.desktop.session` | false | Window-scoped input; `capture_id` or `element_id` **MUST**; `actions` 1–100, wait sum ≤ 60s, `long_press` 50–30000 ms, `type_text` ≤ 4096 UTF-8 bytes, `paste` ≤ 256 KiB |
| `std.input.send_screen` | destructive | `std.desktop.session` | false | **Separate permission/approval** for `screen` / `screen:all` / `monitor:n`; `capture_id` and monitor `Rect` bounds check **MUST**. Empty `window_id` defaulting to `"screen"` is **forbidden** |
| `std.clipboard.get` | read | `std.desktop.session` | true | Max 256 KiB; `{text}` plus optional `data_base64` / `charset` |
| `std.clipboard.set` | write | `std.desktop.session` | true | Max 256 KiB; `{text}` plus optional `data_base64` / `charset` |
| `std.kvm.power` | destructive | `std.kvm.power` | false | Optional hardware power control (`on` / `off` / `reset` / `status`) for KVM/BMC/MCU |
| `std.model.list` | read | — | true | Returns Node-local available models & capabilities (`{"models": [...]}`) |
| `std.model.generate` | write | — | false | Generic inference/completion (`model`, `messages` / `prompt`, `params?`, `stream?`). Streams via `events`; **all quota, billing & concurrency enforced by the Node** (`SYS802` on exhaustion; open `result.usage` object) |

### Path contract for `std.fs.*`

See §7 ("Path contract for `std.fs.*` (`path_mode`)"). `path_mode: "posix"` is the default (Server strips `/nodes/<node_id>/` and passes `{path_mode, mount, path}`; Node resolves to the real path); `path_mode: "native"` is explicit-node pass-through (Node rejects ambiguous/relative paths with `OPS701` and enforces symlink/protected-path rules).

### Key Clarifications for Operations

- **Desktop / KVM / Shell composition**: A hardware KVM node can implement `std.desktop.screenshot` + `std.input.send_screen` + `std.kvm.power` without `std.shell.exec`. A PC node can implement `std.shell.exec` + `std.fs.*` + `std.desktop.*` + `std.input.send`. A hybrid node implements all of them.
- **Model / AI Node independence**: Server imposes zero token-budget logic; each Node owns its API credentials, billing model, local concurrency, and model list, reporting arbitrary consumption metrics via `result.usage` (custom keys follow the 3-prefix rule).
- **Input safety**: On error or cancellation during `std.input.send` / `std.input.send_screen`, Node **MUST** release any held keys and mouse buttons.
- **`type_keys`**: ASCII printable + `\n`/`\t` only; `delay_ms` `0–200` (default `15`). Use `type_text` (Unicode) or `paste` (with optional `charset` + `data_base64`) for non-ASCII text.
- **`exclusive` lock groups**: standard groups are `std.desktop.session` and `std.kvm.power`; developer/third-party groups MUST use `dev.*` / `x.*` names (§1.5).

## 13. Machine-Readable Schema Bundle (`protocol.json`, `operations.json`, `errors.json`)

Every release tag `v<major>.<minor>.<patch>` of this repository ships the specification plus three JSON files that implementations may auto-embed and validate against.

### protocol.json

| Field | Meaning |
| --- | --- |
| `protocol_major`, `protocol_minor`, `spec_patch` | Protocol version components (currently `0`, `1`, `0` → wire `0.1`, Release `v0.1.0`) |
| `schema_version` | Version of the bundle layout itself (currently `0.1`) |
| `release_status` | `official` \| `pre-release` \| `draft` (currently `official`) |
| `base_path_template` | `/node/v{major}` → `/node/v0` for this release |
| `transports[]` | Supported transport bindings (`http/1.1`, `h2`, `h3`) |
| `sig_algs[]` | Accepted HTTP signature algorithms |
| `e2ee_suites[]` | Accepted HPKE suite identifiers |
| `default_limits` | Default limits (`json_max_bytes`, `content_max_bytes`, `chunk_max_bytes`, `frame_max_bytes`, `pre_signature_body_max_bytes`, `pending_pairing_max`, `heartbeat_sec`, `poll_wait_sec`, `offline_stop_sec`, `live_rate_limit_per_sec`) |
| `disabled[]` | Pinpoint kill-switch entries (empty initially); schema documented as `disabled_entry_schema` |
| `security_advisories[]` | Public security advisories `SNP-SA-<year>-<NNN>` (empty initially); schema documented as `security_advisory_schema` |
| `distribution_signature_note` | Ed25519 + `SHA256SUMS.txt` signing/auto-sync policy |

**`disabled[]` entry schema** (`disabled_entry_schema` in `protocol.json`):

```json
{"kind": "operation", "target": "std.fs.*", "reason": "...", "advisory_id": "SNP-SA-2027-001", "since": "v0.1.2"}
```

```json
{"kind": "e2ee_suite", "target": "hpke-base-p256-hkdf-sha256-aes-256-gcm", "reason": "...", "advisory_id": "SNP-SA-2027-001", "since": "v0.1.2"}
```

- `kind`: `operation` | `e2ee_suite` | `sig_alg` | `transport` | `experimental_feature`.
- `target`: exact name or trailing-`*` glob for operations; suite/alg/transport identifier; feature flag name.
- Effects: disabled operations are default-denied with **`AUT205`**; a disabled E2EE suite is no longer negotiated (production use fails with `CRP301`/`CRP302` as applicable); disabled `sig_algs`/`transports` are removed from negotiation; disabled `experimental_features` are forced OFF.

### operations.json

- Lists every standard `std.*` operation with `name`, `status` (`stable` | `dev` | `deprecated` | `blocked`), `since`, `deprecated_since`, `removed_in`, `risk`, `exclusive`, `idempotent`, `cancellable`, `summary`, `summary_ja`, `input_schema`, `output_schema` (JSON Schema).
- `dev.*` and `x.*` operations follow the same entry structure when declared in a Node manifest; only `std.*` appear in this file.

### errors.json

- Catalog of all `ABC123` codes. Every entry has `code`, `name`, `http_status`, `scope` (`http` | `result` | `both`), `retryable`, `deprecated`, `description_en`, `description_ja`.
- **No `message` / `message_ja` keys** — translations live in client dictionaries keyed by `code`.
- `scope`: `http` = HTTP error response envelope; `result` = job `result.error` (including ack rejection and job-scoped error objects); `both` = either.

### Distribution signature & auto-sync rules

- Releases SHOULD be signed with **Ed25519** and published with **`SHA256SUMS.txt`** (plus a detached Ed25519 signature over the release files) so implementations can verify updates.
- Consumers that auto-sync MUST: (1) only follow **non-breaking minor/patch releases within the same protocol major**; (2) verify the Ed25519 signature and `SHA256SUMS.txt`; (3) apply `disabled[]` immediately (pinpoint default-deny); (4) **never auto-jump to a new major** (human switch required). Pre-release / draft releases MUST NOT be auto-synced.

## 14. Reserved for Post-v0.1

- `/node/v0/streams` (WebRTC audio/video P2P with Server relay fallback)
- WebSocket transport binding
- Generic `io` binary duplex channel
- Hardware-specific real-time verification matrix (Windows WGC `captureHook`, DPAPI, UAC, multi-monitor, installer)
