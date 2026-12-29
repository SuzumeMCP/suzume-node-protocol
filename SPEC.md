# Suzume Node Protocol v0.2

2026-12-29 · SuzumeMCP/suzume-node-protocol · Official Specification — Release **v0.2.0** (wire protocol `0.2`, base path `/node/v0`)

Japanese companion: [`SPEC.ja.md`](SPEC.ja.md) · Machine-readable bundle: [`protocol.json`](protocol.json) · [`operations.json`](operations.json) · [`errors.json`](errors.json)

> **Versioning in one line:** the wire protocol is `0.2` (major `0`, minor `2`) and lives at `/node/v0`. Same-major minor updates are backward-compatible; breaking changes require a new major (e.g. `/node/v1`). Software versions of `suzume-node` / `suzume-server` are independent of the protocol version. See §1.2.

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
| URL base path | `/node/v{major}` (e.g. `/node/v0`, `/node/v1`) | Bump the major **ONLY on breaking changes** (fundamental transport/format change, removing `std.*` operations, etc.). |
| Wire header | `Node-Protocol: <major>.<minor>` (2 parts only, e.g. `0.1`, `0.2`) | Same major stays **backward-compatible**. A minor update adds features and marks deprecations (keeping deprecated features alive). |
| Spec repo tag / Release | `v<major>.<minor>.<patch>` (e.g. `v0.1.0`, `v0.1.1`) | Patch covers typos, clarifications, translations, or urgent security disables **without changing wire compatibility**. |

This release is **v0.2.0**: wire version `0.2`, base path `/node/v0`.

**Pre-release / Dev builds.** Builds and versions that are not official MUST be clearly distinguished (e.g. `0.1-alpha.1` / `0.1-draft`, `/node/unstable`, or features gated by `experimental_features`). They MAY change incompatibly at any time. The strict rules above apply from the moment a version is published as an official release.

**Negotiation.** `GET /.well-known/suzume-node` advertises `protocol_versions[]`, `transports[]`, `sig_algs[]`, `e2ee_suites[]`, `experimental_features{}` and `disabled[]` (§3). The Node selects the highest mutually supported protocol version; the selected major determines the URL base path `/node/v{major}`. If there is no mutually supported version (or a request uses an unsupported `Node-Protocol` value or path), the Server returns **`426 TRN105`** with `supported_versions[]` in the error object.

**Transport upgrades and crypto agility.** Semantics are separated from transport/crypto binding. Compatible transport upgrades (HTTP/1.1 → HTTP/2 → HTTP/3 → HTTP/4) do **NOT** bump the protocol version; they are advertised via `Alt-Svc` and `transports[]`. New bindings and cipher suites are added by minor negotiation (`transports[]`, `sig_algs[]`, `e2ee_suites[]`); old ones are removed only in the next major.

**Security > Compatibility.** Urgent vulnerabilities (in the core protocol or in an external RFC/crypto dependency) MAY disable the affected operations or suites immediately in a `patch` release through the `disabled[]` kill-switch plus a public security advisory (`SNP-SA-...`). Disabled operations are default-denied with `AUT205`; disabled E2EE suites are no longer negotiated and fail production use with the applicable `CRP3xx` error. History is never rewritten and identifiers are never reused.

**Advertising external changes (two places only).**
- **Pre-connection**: `GET /.well-known/suzume-node` aggregates `protocol_versions[]`, `transports[]`, `sig_algs[]`, `e2ee_suites[]`, `experimental_features{}` and `disabled[]`.
- **Post-connection**: `heartbeat` responses carry `security_reload: true` / `protocol_reload: true`, instructing the Node to re-fetch discovery and re-apply capabilities and kill-switches (§6).

### 1.3 Transport Baseline

- HTTPS **MUST** for all non-loopback / network connections. Plain `http://` is permitted for same-host loopback (`localhost` / `127.0.0.1` / `[::1]`) in general, not only during development; remote, LAN, and other non-loopback hosts MUST use HTTPS. Never downgrade `https://` to `http://` from discovery metadata. RFC 9421 signatures, HPKE E2EE, and `signed_bundle` verification are unchanged.
- HTTP/1.1 or newer. Base path template: `/node/v{major}` — for this release **`/node/v0`**.
- Unknown JSON fields **MUST** be ignored by both Node and Server (do **not** use strict `DisallowUnknownFields`).
- Protocol version header: `Node-Protocol: <major>.<minor>` (exactly two numeric parts) — for this release `Node-Protocol: 0.2`.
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
- Character rules: lowercase `[a-z0-9._-]` only; no empty segments (`..`); total length ≤ 128 characters; `x.` names require at least **4** dot-separated segments (`x.<reverse-domain>.<action>`, e.g. `x.dev.google.action`).
- The same 3-prefix rule (and character rules) applies to:
  - operation names in `manifest.operations[]` and job `operation` fields;
  - `exclusive` lock group names (standard groups in v0.2: `std.desktop.session`, `std.desktop.capture`, `std.kvm.power`);
  - custom keys of the open `result.usage` object (reserved core keys are `unit`, `input`, `output`; any additional key MUST be `std.*`, `dev.*`, or `x.*`);
  - keys of `experimental_features` (normally `dev.<domain>.<action>`; third-party flags use `x.<reverse-domain>.<action>`), whose values are booleans.

### 1.6 Operation Lifecycle: `dev` → `std` → Deprecated → Removed

1. **Enter `dev.*`**: The Issue/PR specifies purpose, I/O schema, risk level, and error codes. `dev.*` is default OFF and MUST NOT be enabled in production/stable builds.
2. **Promote `dev.*` → `std.*`**: Requires (a) at least one real Server+Node end-to-end working pair (not mock-only), (b) schema/auth/errors/security reviewed and breaking churn stopped, and (c) shipment in a minor bump (may temporarily coexist with `dev.*`).
3. **Deprecate `std.*`**: Allowed in a minor release; the feature stays alive. Requires a reason and a migration path (or an explicit "none"), announced in the spec, responses, and docs. Machine-readable: `status: "deprecated"` + `deprecated_since`.
4. **Remove `std.*`**: ONLY in the next major (`/node/v1`, etc.) — **except** critical, unfixable security vulnerabilities: those are immediately default-denied with `AUT205` and a public security advisory (`SNP-SA-...`). History is never silently rewritten and identifiers are never reused.

## 2. Endpoints

`Setup` endpoints allow signed plaintext even when E2EE policy is `require`. `Production` endpoints encrypt request/response bodies when E2EE mode is `e2ee`.

All paths below are relative to the versioned base path **`/node/v{major}`** — for this release, **`/node/v0`**.

| Method & Path | Class | Purpose |
| --- | --- | --- |
| `GET /.well-known/suzume-node` | Setup (unsigned; security fields verified via `signed_bundle`) | Discovery metadata, negotiation & limits |
| `POST /node/v0/pair` | Setup (request unsigned) | Start pairing (commitment) |
| `POST /node/v0/pair/{id}/reveal` | Setup | Reveal Node key |
| `GET /node/v0/pair/{id}` | Setup | Poll approval result (`node_key` signed) |
| `GET/PUT /node/v0/keys` | Setup | Check server key / rotate keys |
| `GET/PUT /node/v0/e2ee` | Setup | Negotiate E2EE support, policy & key |
| `POST /node/v0/ping` | Setup | Reachability & clock skew check |
| `POST /node/v0/heartbeat` | Production | Liveness, state & settings |
| `GET/PUT /node/v0/manifest` | Production | Declare operations, mounts, targets & docs / poll approval status |
| `GET /node/v0/jobs` | Production | Receive jobs & cancellations |
| `POST /node/v0/jobs/{id}/ack` | Production | Accept or reject job |
| `POST /node/v0/jobs/{id}/events` | Production | Streaming output & progress |
| `POST /node/v0/jobs/{id}/result` | Production | Final job result |
| `HEAD/PUT/GET /node/v0/jobs/{id}/content` | Production | Chunked raw binary transfer |
| `POST /node/v0/jobs/{id}/live` | Production | Live screen frame push |
| `POST /node/v0/requests` | Production | Request human approval / input |
| `GET/DELETE /node/v0/requests/{id}` | Production | Poll response / withdraw request |
| `POST /node/v0/events` | Production | Non-job notifications |
| `/node/v0/streams` | Reserved | Audio/video streams (post-v0.2, e.g., WebRTC) |

WebSocket transport and a generic `io` channel are **reserved for post-v0.2**.

### Long-poll `wait` query parameter

`GET /node/v0/pair/{id}`, `GET /node/v0/jobs`, and `GET /node/v0/requests/{id}` accept an optional query parameter `?wait=<sec>` (long-poll):

- `<sec>` is an integer number of seconds `0..poll_wait_sec` (default `0` = return immediately). A value that is not an integer or is negative returns `400 TRN101`.
- A value greater than the advertised `poll_wait_sec` is **clamped** to `poll_wait_sec` (not an error).
- The Server holds the request until the observed state changes (a job or cancellation becomes available for `/jobs`; the pairing status changes for `/pair/{id}`; the request is resolved, expired, or cancelled for `/requests/{id}`) or the wait elapses, then responds with the current state.
- On wait timeout: `/jobs` returns `204` (nothing to deliver); `/pair/{id}` returns `200` with the current status (for example `pending`); `/requests/{id}` returns `200` with the current state (for example `pending`).
- The Server's own request timeout MUST exceed `poll_wait_sec` (§6); `wait` is covered by the `@query` signature component (§4).
- `wait` is accepted only on these three GET endpoints; other endpoints ignore it.

## 3. Discovery, Pairing & Key Management

Flow: `discovery → pair → reveal → human verifies code & approves → e2ee → heartbeat & manifest → jobs`.
Keys are ECDSA P-256 (public key as JWK; `keyid` is RFC 7638 thumbprint). Private keys never leave the owner.

Pairing state machine: `committed → revealed → approved | denied | expired | discarded`. Only `pending`, `approved`, and `denied` are ever returned as a `GET /pair/{id}` 200 status; an `expired` or `discarded` pairing is never returned as a status body and always answers `410 AUT206` (see `GET /node/v0/pair/{id}` below).

### GET /.well-known/suzume-node

```json
{
  "protocol_versions": ["0.2"],
  "base_url": "https://example.com/node/v0",
  "pairing": "approval",
  "transports": ["http/1.1", "h2", "h3"],
  "sig_algs": ["ecdsa-p256-sha256"],
  "e2ee_suites": ["hpke-base-p256-hkdf-sha256-aes-256-gcm"],
  "experimental_features": {},
  "disabled": [],
  "security_advisories": [],
  "signed_bundle": {
    "url": "https://github.com/SuzumeMCP/suzume-node-protocol/releases/download/v0.2.0/protocol.json",
    "sha256": "sha256:<lowercase hex SHA-256 of the exact protocol.json bytes>",
    "sig_url": "https://github.com/SuzumeMCP/suzume-node-protocol/releases/download/v0.2.0/protocol.json.sig",
    "key_id": "sha256:<lowercase hex SHA-256 of keys/Suzume-Node-Protocol.pub.pem>",
    "public_key_url": "https://github.com/SuzumeMCP/suzume-node-protocol/blob/v0.2.0/keys/Suzume-Node-Protocol.pub.pem"
  },
  "limits": {
    "json_max_bytes": 1048576,
    "content_max_bytes": 1073741824,
    "chunk_max_bytes": 8388608,
    "frame_max_bytes": 8388608,
    "pre_signature_body_max_bytes": 4096,
    "pending_pairing_max": 128,
    "heartbeat_sec": 15,
    "poll_wait_sec": 30,
    "offline_stop_sec": 45,
    "live_rate_limit_per_sec": 10
  }
}
```

- `protocol_versions[]`: wire versions (`<major>.<minor>`) this Server offers (e.g. `["0.2"]`, or `["0.2", "1.0"]` when serving multiple majors). The Node picks the highest mutually supported version; the selected major determines `/node/v{major}`. No overlap or an unsupported `Node-Protocol` value/path returns **`426 TRN105`** with `supported_versions[]`.
- `transports[]`: transport bindings supported. `http/1.1` is mandatory; `h2` / `h3` are compatible upgrades (also advertised via `Alt-Svc`) that do **not** bump the protocol version.
- `sig_algs[]`: HTTP message signature algorithms accepted (v0.2: `ecdsa-p256-sha256`).
- `e2ee_suites[]`: HPKE suite identifiers accepted (v0.2: `hpke-base-p256-hkdf-sha256-aes-256-gcm`).
- `experimental_features{}`: map of feature flag name (3-prefix rule; normally `dev.<domain>.<action>`) to boolean; default OFF.
- `disabled[]`: pinpoint kill-switch list; entries follow `disabled_entry_schema` in [`protocol.json`](protocol.json) (see §13). Disabled operations are default-denied with `AUT205`. The discovery value is a mirror of the verified signed bundle (see "Signed discovery bundle & kill-switch verification" below).
- `security_advisories[]`: public security advisories (`SNP-SA-YYYY-NNN`, `security_advisory_schema` in [`protocol.json`](protocol.json)) that apply to the `disabled[]` entries and protocol versions offered. Like `disabled[]`, the discovery value MUST match the verified signed bundle.
- `signed_bundle`: pointer to the official signed release bundle that authenticates the security-relevant discovery fields: `url` (HTTPS URL of the signed bundle bytes — the release `protocol.json` asset), `sha256` (`sha256:<hex>` of the exact bundle bytes), `sig_url` (HTTPS URL of the detached Ed25519 signature, the release `protocol.json.sig` asset), `key_id` (`sha256:<hex>` = SHA-256 of the exact PEM bytes of `keys/Suzume-Node-Protocol.pub.pem`, the same value as `PUBLIC_KEY_SHA256.txt`), and optional `public_key_url` (PEM public key at the same release tag).
- `limits`: the four required keys (`json_max_bytes`, `content_max_bytes`, `chunk_max_bytes`, `frame_max_bytes`) plus the remaining `default_limits` keys, which a Server SHOULD advertise when they differ from the defaults: `pre_signature_body_max_bytes` (max `POST /pair` body before signature), `pending_pairing_max` (pending pairing queue cap), `heartbeat_sec`, `poll_wait_sec`, `offline_stop_sec`, and `live_rate_limit_per_sec` (max frames per second accepted on `/live`). `storage_max_bytes` (optional) advertises the Server's total content storage quota (`DAT605`, §9). Nodes MUST use the advertised values when present and fall back to `default_limits` in `protocol.json` otherwise.
- `pairing` is `approval` or `closed`. When `closed`, `POST /pair` returns `403` (`AUT205`).

#### Signed discovery bundle & kill-switch verification (MUST)

`GET /.well-known/suzume-node` is unsigned, so the discovery document on its own is not trustworthy. Every security-relevant field it carries (`disabled[]`, `security_advisories[]`, `sig_algs[]`, `e2ee_suites[]`, `transports[]`, `experimental_features{}`) MUST be confirmed against the signed bundle referenced by `signed_bundle`. The signed bundle is the release `protocol.json` asset of this repository, signed with the protocol release key (Ed25519) — the same key, release assets, and `.sig` signatures described in §13 ("Distribution signature & auto-sync rules") and in [`CONTRIBUTING.md`](CONTRIBUTING.md).

1. **Pinned release key.** Each Node MUST pin the protocol release public key (`keys/Suzume-Node-Protocol.pub.pem`) and its `key_id` = `"sha256:" + lowercase_hex(SHA-256(exact PEM file bytes))` (the value published as `PUBLIC_KEY_SHA256.txt` in each release). Nodes SHOULD embed the pinned key at build time. A new key is acceptable only when it arrives inside a release bundle that verifies with the currently pinned key. Keys MUST NOT be taken from discovery metadata.
2. **Fetch.** Fetch the exact bundle bytes from `signed_bundle.url` and the detached Ed25519 signature from `signed_bundle.sig_url` over HTTPS (never downgrade; plain `http://` is permitted for same-host loopback `localhost`/`127.0.0.1`/`[::1]`, while non-loopback hosts MUST use HTTPS).
3. **Verify.** (a) `SHA-256(bundle bytes)` MUST equal `signed_bundle.sha256`; (b) `signed_bundle.key_id` MUST equal the pinned `key_id`; (c) the Ed25519 signature MUST verify over the exact bundle bytes with the pinned key (for the release assets: `openssl pkeyutl -verify -pubin -inkey keys/Suzume-Node-Protocol.pub.pem -rawin -in protocol.json -sigfile protocol.json.sig`). If `public_key_url` is fetched, its SHA-256 MUST equal `key_id` and the key MUST equal the pinned key.
4. **Apply.** Only after verification succeeds: parse the bundle (`protocol.json`), confirm `protocol_major`/`protocol_minor` compatibility, and take the bundle's `disabled[]` and `security_advisories[]` as authoritative. The `disabled[]` and `security_advisories[]` in the discovery response MUST match the verified bundle; if they differ, the Node MUST use the verified bundle and MUST NOT apply the unsigned copy. Disabled operations are default-denied with `AUT205` (§13).
5. **Fail closed / sticky kill-switch.** If `signed_bundle` is absent, the fetch fails, the digest or signature does not verify, or the bundle is incompatible, the Node MUST NOT apply or clear any kill-switch from the unverified discovery document: it keeps the last verified `disabled[]` (never removes or weakens entries from unverified data) and MUST NOT enable an operation, suite, algorithm, or transport that was disabled in the last verified bundle. A Node that has no previously verified bundle MUST fail closed — it MUST NOT start pairing (`POST /pair`) or run production jobs until a signed bundle verifies.
6. **Reload.** On `security_reload: true` in a heartbeat response (§6), the Node MUST re-fetch discovery, the signed bundle, and its signature, verify them, and re-apply `disabled[]` and `security_advisories[]`. The same rules apply before pairing: a Node MUST verify the signed bundle before applying any security-relevant discovery field.

### POST /node/v0/pair

Node sends only a commitment (`node_commit` = unpadded base64url SHA-256 of RFC 8785 JCS `{"node_key":...,"node_nonce":...}`). `node_nonce` is 32 random bytes (unpadded base64url). Optional `host` and `tags` assist grouping in Admin UIs.

```json
{
  "name": "desk-pc",
  "platform": "windows/amd64",
  "software": "suzume-node/0.2.0",
  "protocol_versions": ["0.2"],
  "host": "workstation-1",
  "tags": ["office"],
  "node_commit": "..."
}
```

`201` (signed with the `server_key` carried in this body; `server_nonce` is 32 random bytes, unpadded base64url):

```json
{
  "pairing_id": "p_...",
  "server_key": {"kty": "EC", "crv": "P-256", "x": "...", "y": "..."},
  "server_nonce": "...",
  "expires_in": 600
}
```

#### Initial trust anchor — verifying the `201` response (MUST)

The Node has no pinned key yet, so the `201` response is **self-signed with the `server_key` carried in its own body** (`keyid` = RFC 7638 thumbprint of that `server_key`; `created`, `nonce`, and the response covered components follow §4, except that `"signature";req;key="sig1"` is omitted because the `POST /pair` request is unsigned). Before accepting `pairing_id`, `server_key`, `server_nonce`, or `expires_in`, the Node **MUST**:

1. Check that `keyid` equals the RFC 7638 thumbprint of the body's `server_key`, verify the response signature against that `server_key`, and check `created` (±60 s) and the response `nonce` per §4. If the signature is missing or invalid, the Node MUST discard the response (pin nothing, do not proceed to `reveal`); it may retry `POST /pair` with a fresh request.
2. Treat the verified key as untrusted (trust-on-first-use) until the human confirms the confirmation code. The confirmation code hashes this exact `server_key` together with `pairing_id`, `node_key`, `node_nonce`, `server_nonce`; the Node MUST compute the code over the same `server_key` it verified and MUST NOT pin a key other than the one the human confirmed.
3. Pin `server_key` only after `GET /pair/{id}` returns 200 `approved` signed by that same `server_key` (verified per §4). After pinning, every response must verify against it (or against a `next_server_key` distributed by it — "Node lifecycle, revocation & recovery" below).

If the `201` signature does not verify, the pairing attempt fails: nothing is pinned, no `node_key` is bound, and `reveal` is not sent.

### POST /node/v0/pair/{id}/reveal

Node signs with its new `node_key`. Server verifies signature and `node_commit`, returning `204`. A `reveal` whose `node_key`/`node_nonce` do not match `node_commit` discards the pairing and returns **`410 AUT206`** immediately (every later access also returns `410 AUT206`).

**`reveal` replay (idempotent)**: sending `reveal` again for the same `pairing_id` with the identical `node_key` and `node_nonce` (valid signature) MUST return `204` without changing state — it does not reset expiry or the confirmation-code mismatch counter. A second `reveal` with a **different** payload is a mismatch and discards the pairing (`410 AUT206`). Once the pairing is terminal (`approved` or `denied`), `reveal` returns `410 AUT206`.

```json
{
  "node_key": {"kty": "EC", "crv": "P-256", "x": "...", "y": "..."},
  "node_nonce": "..."
}
```

### Confirmation Code

Compute SHA-256 of RFC 8785 JCS `{pairing_id, node_key, node_nonce, server_key, server_nonce}`. Take the **leading 40 bits of the digest most-significant-bit-first**: digest bytes `d[0..4]` as one big-endian 40-bit value `v = (d[0]<<32) | (d[1]<<24) | (d[2]<<16) | (d[3]<<8) | d[4]`, then emit 8 **Crockford Base32** characters from the most significant 5-bit group to the least: `ch = ALPHABET[(v >> (35 - 5*i)) & 0x1F]` for `i = 0..7`, where `ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"` (excludes `I`, `L`, `O`, `U`; accepts `0`/`1`; normalizes input `I`/`L→1` and `O→0`). Display formatted `XXXX-XXXX` (first 4 chars, hyphen, last 4 chars). 40 bits divide evenly into 8×5 bits, so there is no padding. Both Node and Server compute and display independently; **approval is permitted only when a human confirms exact match (MUST)**.

**Approval is addressed by `(pairing_id, code)` (MUST)**: the human submits the confirmation code together with the `pairing_id` of the pairing being approved (e.g. the admin UI lists pending pairings and checks the code for the selected `pairing_id`). The Server **MUST NOT** accept a code-only global lookup, and **MUST** evaluate the match and count mismatches against that exact `pairing_id`.

**Mismatch lockout (MUST)**: The Server counts confirmation-code mismatches per `pairing_id` (each rejected `(pairing_id, code)` submission increments that pairing's counter). After **3 mismatched attempts** on a `pairing_id`, the pairing is immediately transitioned to `discarded`; any further access to that `pairing_id` (`GET /pair/{id}`, `reveal`, or approval) returns **`410 AUT206`**.

### GET /node/v0/pair/{id}?wait=30

**MUST be signed with `node_key`** (valid only after `reveal`).

```json
{"status": "approved", "node_id": "n_..."}
```

`status`: `pending` | `approved` | `denied` (there is no `expired` or `discarded` value in the 200 body).

- `pending`: still awaiting the human decision; the Node keeps polling (honoring `wait` up to `poll_wait_sec`).
- `approved`: terminal. `node_id` is present; the Node pins `server_key` (the exact key it verified at `POST /pair` and that the human confirmed in the confirmation code), and the Server permanently binds `node_key`'s thumbprint to `node_id`.
- `denied`: terminal. The Node MUST discard the pairing state (including the candidate `node_key` and `node_nonce`), MUST NOT reuse that `pairing_id`, and MAY start a fresh `POST /pair` with a newly generated `node_key` and `node_nonce`. It SHOULD wait at least 5 seconds before the new `POST /pair` and MUST honor `429 SYS801` `Retry-After`.
- **Expired / discarded**: never a 200 status. Any `GET /pair/{id}` on an expired or discarded pairing returns **`410 AUT206`**. After `410 AUT206` the Node MUST discard the pairing state and MUST NOT retry the same `pairing_id`; it MAY start a fresh `POST /pair` with a new `node_key`/`node_nonce` under the same backoff rule.
- **`403 AUT205` (`pairing: "closed"`)**: the Node MUST stop attempting `POST /pair` until discovery again reports `pairing: "approval"`.
- A pre-reveal `GET /pair/{id}` returns `401 AUT201` (§14).

### GET/PUT /node/v0/keys

- `GET`: `{"server_key": ..., "next_server_key": null}` (signed by active `server_key`). During server key rotation, `next_server_key` is distributed before cutover (see "Server key rotation & `next_server_key`" below).
- `PUT`: `{"node_key": ...}`. **MUST** be dual-signed by old key (`sig1`) and new key (`sig2`). Reject identical key or key already bound to another `node_id` — including a revoked `node_id` — (`409 TRN107`). An invalid signature on either signature returns `401 AUT202`; a replayed `nonce` on either `sig1` or `sig2` returns `401 AUT203 SIGNATURE_REPLAY` (§14). Success returns `204`; the response is signed by the active `server_key` and binds `sig1` (§4). Administrators may revoke any Node at any time.

#### Node lifecycle, revocation & recovery (MUST)

- **Revocation (`AUT201`)**: an administrator may revoke any Node at any time; the Server then returns `401 AUT201` (signed with the active `server_key`) to every request signed by that `node_key`, including `PUT /keys`. On a verified `AUT201` the Node MUST: stop accepting new jobs and terminate or report any running jobs (do not retry them), delete the stored `node_key`, `e2ee_key` and cached pairing/`server_key` state, and enter the unpaired state. It MUST NOT retry the revoked key. To return to service, the Node MUST generate a **new `node_key`** and complete a fresh `POST /pair` → `reveal` → human confirmation. Every successful pairing creates a **new `node_id`**; a revoked `node_id` and its key thumbprint are never reactivated or rebound (a `PUT /keys` presenting a revoked key fails with `401 AUT201`, and a `reveal` committing a revoked key with `409 TRN107`). Administrators re-grant permissions to the new `node_id`; the old record stays for audit.
- **Lost private key / new machine**: a Node without its `node_key` cannot `PUT /keys` (the dual signature requires the old key) and there is **no** protocol flow to replace the key of an existing `node_id`. Recovery is revocation + re-pair: the administrator revokes/removes the old `node_id`, and the Node pairs as a new identity with a new `node_key` (new `node_id`). An administrator MAY copy grants to the new `node_id` in the admin UI, but the identity change always goes through the human confirmation code.
- **Compromised key / rotation failure**: if the old key may be compromised, the administrator revokes the `node_id` first; a revoked key can no longer complete `PUT /keys` (`401 AUT201`). A `PUT /keys` that fails (`401 AUT201`/`AUT202`/`AUT203`, `409 TRN107`) leaves the Node in its previous state: the Node keeps using the existing `node_key` only while the Server still accepts it, otherwise it follows the revocation flow above.
- **Server key rotation & `next_server_key` cutover**: `next_server_key` is delivered only inside a response signed by the current `server_key` (e.g. `GET /keys`; it MAY be included in any signed response). The Node MUST verify that response with the current `server_key` first, then remember `next_server_key` as an authorized, not-yet-active Server key. From then on it MUST accept response signatures whose `keyid` is the current `server_key` **or** that exact `next_server_key`, and reject all others. When a response arrives signed by `next_server_key`, the Node MUST promote it: `server_key := next_server_key`, clear `next_server_key`, persist both, and keep verifying against the new active key. Until promotion happens the old `server_key` stays valid. A rotation that skips the distribution step yields an unknown `keyid` and is rejected as a verification failure (§4); the Node may then `GET /keys` again to learn the key (signed by the new active key). The Node SHOULD refresh `GET /keys` after reconnect.
- **`e2ee_key` rotation grace period**: when a peer publishes a new `e2ee_key` (`PUT /e2ee`), each peer MUST keep the previous `e2ee_key` available for decrypting requests for a default grace period of **300 seconds** from that publication; only after the grace period does a stale `kid` return `409 CRP304` (which triggers `PUT /node/v0/e2ee`). Peers SHOULD encrypt with the peer's newest received `e2ee_key` as soon as it is known.

### Abuse Protection & pairing error responses (MUST)

- Per-IP and global rate limits apply to the pairing endpoints (`POST /pair`, `POST /pair/{id}/reveal`, `GET /pair/{id}`). A request over a rate limit returns **`429 SYS801 RATE_LIMITED`** with a `Retry-After` header (seconds; covered by the response signature when present). This is the single error code for pairing rate limiting.
- **Pending pairing queue cap**: at most `pending_pairing_max` (server-configurable, default `128`) pairings may be pending/revealed at once — one slot per pairing created by `POST /pair`; `GET /pair/{id}` long-polls and `reveal` do not consume extra slots. When the queue is full, `POST /pair` returns **`429 SYS801`** with `Retry-After` (the Server SHOULD use at least the time until the earliest pending pairing expires). Queue-full rejections are a capacity response: they MUST NOT count toward per-IP abuse bans or suspension.
- **Expiry purge**: expired pairings are purged automatically and free their slot; any access to a purged `pairing_id` returns `410 AUT206` (indistinguishable from an expired pairing).
- **`pairing: "closed"`**: `POST /pair` returns `403 AUT205`. Pairings already created keep their normal lifecycle (`reveal`, `GET /pair/{id}` polling, approval/denial, expiry) and are not blocked by closing new pairings.
- Pre-signature request body cap: **4 KiB**.
- `name`: max **64 UTF-8 runes**, no control characters.
- The confirmation-code mismatch lockout (3 attempts per `pairing_id`) is independent of rate limiting; both may apply to the same attempt.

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

#### Response signatures (freshness & verification)

Every Server response — including error responses (`4xx`/`5xx`, e.g. `AUT201`–`AUT204`, `TRN105`, `SYS801`) and `204 No Content` — MUST be signed with the active `server_key` (the key pinned from `GET/PUT /keys` and the pairing `server_key`). The unsigned discovery response (§3) is the only exception; it is authenticated via `signed_bundle` instead.

Response example (for the request example above):

```
Signature-Input: sig1=("@status" "content-digest" "content-type" "node-protocol" "signature";req;key="sig1");created=1798513201;nonce="r3sP...";keyid="<server_key thumbprint>";alg="ecdsa-p256-sha256";tag="suzume-node"
Signature: sig1=:...:
```

- `keyid`: the RFC 7638 thumbprint of the Server signing key (`server_key`) that produced the signature. During a Server key rotation (`next_server_key`, §3) a response MAY be signed by the current `server_key` or the `next_server_key`; the Node MUST accept only these pinned keys and MUST reject any other `keyid`.
- `created`: REQUIRED on every response; Unix seconds at signing time. The Node MUST reject a response whose `created` is more than `±60s` from its own clock (with the in-memory offset learned from `AUT204`). The `AUT204` error response itself is the one exception: the Node accepts its signed body (to read `server_time`) without enforcing the window on that response.
- `nonce`: REQUIRED on every response; minimum 16 random bytes (unpadded base64url, max 128 chars), unique per Server `keyid` within the replay window (retained ≥ 180s with bounded eviction). The Node MUST track response nonces per `keyid` and MUST reject a response whose nonce was already seen (a replayed response).
- Covered components are those in the response row of the table above, including `"signature";req;key="sig1"` (the original request signature) whenever the request was signed. This binds the response to one request, and the Node MUST verify that binding.
- `PUT /keys`: the response is signed by the active `server_key` (not by the Node's old or new key) and binds the old key's request signature `sig1` via `"signature";req;key="sig1"`.
- `POST /pair` `201`: the response is signed with the `server_key` carried in its own body (self-signed trust-on-first-use; `keyid` = thumbprint of that `server_key`), with **no** `"signature";req;key="sig1"` component because the request is unsigned. The Node MUST verify it against the body's `server_key` before use and pins it only after approval (§3 "Initial trust anchor").
- The Node MUST verify `@status`, `content-digest` (when present), `created`, `nonce`, `keyid`, and the signature before using the response body. An unsigned or unverifiable response is rejected as a verification failure: the Node MUST NOT act on its body and treats it like a transport failure (it may retry with a fresh request nonce, up to the usual backoff).

## 5. End-to-End Encryption (E2EE)

Encrypts payloads between Node and Server (Server can read payloads; AI/Admin hops are out of scope).

### Policies

Each peer (Node and Server) declares `{supported, policy, e2ee_key?}` (see `GET/PUT /e2ee`). The operands of the negotiation are the Node's state and the Server's state; the rule is symmetric.

| Value | Meaning |
| --- | --- |
| `off` | E2EE disabled for this peer. Mandatory when `supported: false`; a peer with `supported: true` may also set `policy: "off"`. |
| `prefer` | Use E2EE when the peer supports it; otherwise signed plaintext. Requires `supported: true`. |
| `require` | Refuse plaintext on production endpoints (`MUST NOT` downgrade). Requires `supported: true`. |

**Negotiation rule (symmetric — the order of Node and Server does not matter):**

1. If **either** side has `policy: "require"`:
   - the other side has `supported: false` → **blocked** (`CRP302`, HTTP `501` on production endpoints);
   - the other side has `supported: true` and `policy: "off"` → **blocked** (`CRP301`, HTTP `403` on production endpoints);
   - otherwise (the other side is `supported: true` with `policy: "prefer"` or `"require"`) → **`e2ee`**.
2. Otherwise (no side is `require`):
   - both sides have `supported: true` and at least one side has `policy: "prefer"` → **`e2ee`**;
   - otherwise (either side has `policy: "off"`, or either side has `supported: false`) → **`plaintext`**.

| Node state × Server state | `supported: false` (`policy: off`) | `supported: true`, `policy: off` | `prefer` | `require` |
| --- | --- | --- | --- | --- |
| `supported: false` (`policy: off`) | `plaintext` | `plaintext` | `plaintext` | **blocked** (`CRP302`, 501) |
| `supported: true`, `policy: off` | `plaintext` | `plaintext` | `plaintext` | **blocked** (`CRP301`, 403) |
| `prefer` | `plaintext` | `plaintext` | `e2ee` | `e2ee` |
| `require` | **blocked** (`CRP302`, 501) | **blocked** (`CRP301`, 403) | `e2ee` | `e2ee` |

In particular `prefer` (Node) × `require` (Server) — and `require` (Node) × `prefer` (Server) — negotiates `e2ee`; neither side downgrades to plaintext. `off` × `require` is **blocked** (`CRP301`) regardless of which side is `require`.

### GET/PUT /node/v0/e2ee

Every implementation (including unsupported ones) **MUST** expose this endpoint. Node calls `PUT` on startup and whenever `heartbeat` sets `e2ee_recheck: true`.

Request:

```json
{"supported": true, "policy": "require", "e2ee_key": {"kty": "EC", "crv": "P-256", "x": "...", "y": "..."}}
```

Response (`GET/PUT /node/v0/e2ee` always returns **HTTP `200`** when the negotiation request itself is valid — including when the result is `mode: "blocked"`; the blocked state is reported in the body as `mode: "blocked"` with `error` = `CRP301` or `CRP302`, and **production endpoints** refuse plaintext requests with the matching HTTP status: `403 CRP301` when the requiring side faces `supported: true, policy: "off"`, or `501 CRP302` when it faces `supported: false`):

```json
{
  "server": {"supported": true, "policy": "prefer", "e2ee_key": {"kty": "EC", "crv": "P-256", "x": "...", "y": "..."}},
  "mode": "e2ee",
  "error": null
}
```

Unsupported peer sends `{"supported": false, "policy": "off"}`. Node **MUST** verify `server.policy` and `mode` locally against its own policy using the symmetric rule above before running jobs; if the response is inconsistent with the Node's own computation, the Node MUST NOT run production jobs and MUST re-run `PUT /e2ee`. `e2ee_key` is distinct from signing key and excluded from the pairing confirmation code. A suite disabled by `disabled[]` is not negotiated (production use fails with `CRP301`/`CRP302` as applicable).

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
- Key rotation: peers MUST retain the previous `e2ee_key` for decrypting in-flight requests for a default grace period of **300 seconds** after publishing the new key; a stale `kid` beyond the grace period returns `409 CRP304` triggering `PUT /node/v0/e2ee` (§3).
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
  "software": "suzume-node/0.2.0",
  "platform": "windows/amd64",
  "elevated": true,
  "features": {"std.input.overlay": true},
  "limits": {"screenshot_max_bytes": 20971520, "content_max_bytes": 1073741824},
  "targets": [{"id": "esp32-lab-1", "online": true}],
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
- **Request fields** (all optional except `stopped`): `software` (version string like `suzume-node/0.2.0`; SHOULD be sent on every heartbeat and MUST be sent when it changes after a self-update), `platform` (`<os>/<arch>`), `elevated` (true while the Node process runs with administrator/root privileges — used by the Server when it judges `std.shell.exec` `elevated: false`), `features{}` (boolean capability map, keys follow the 3-prefix rule; standard flag `std.input.overlay` = the Node can visibly display the `actor.overlay` indicator; a Server MUST NOT send `actor.overlay: true` unless the Node declared this flag true), `limits{}` (Node-side limits, §7), and `targets[]` (`[{"id", "online"}]` availability of each manifest target; a target not reported online is treated as offline and jobs for it get `SYS804`).
- **`metrics` units**: `cpu_percent` is `0..100` (percent of total CPU capacity, not scaled to 100×cores); `mem_used` and `mem_total` are **bytes** (integers), not KiB.
- **`manifest_required: true`**: the Server has no usable manifest for this Node (never received, or Server state was lost). The Node MUST immediately send the complete `PUT /node/v0/manifest` before its next heartbeat and MUST NOT accept any job until it has; it MUST NOT wait for a job or a timer. Approval status of operations/docs is polled with `GET /node/v0/manifest` (§7) — that is not signalled by `manifest_required`.
- **`security_reload: true`**: `disabled[]` or security advisories changed; the Node MUST re-fetch `GET /.well-known/suzume-node`, fetch and verify the signed bundle referenced by `signed_bundle` (§3), re-apply the verified kill-switch (default-deny disabled operations with `AUT205`), and refresh trust material. If verification fails, the last verified `disabled[]` stays in force (sticky kill-switch).
- **`protocol_reload: true`**: advertised protocol versions, transports, signature algorithms, E2EE suites, or experimental features changed; the Node MUST re-fetch discovery and re-negotiate if needed. Both flags default to `false`.

Active Server-to-Node liveness probe uses job operation `std.node.ping`.

## 7. Manifest (Capabilities, Mounts, Targets & Docs)

### GET/PUT /node/v0/manifest

`PUT` replaces the full manifest atomically. `GET /node/v0/manifest` returns the same status document as the `PUT` response (`manifest_hash`, `operations[]`, `docs[]` with `approved | pending | rejected`) so a Node can poll approval/rejection status without re-sending the manifest. `manifest_hash` is the SHA-256 of the RFC 8785 JCS canonicalized manifest.

```json
{
  "targets": [
    {"id": "esp32-lab-1", "title": "Lab Sensor", "tags": ["mcu", "ble"], "operations": ["std.node.*", "std.fs.stat"], "mounts": ["/"]}
  ],
  "mounts": [
    {
      "mount": "/c",
      "path_style": "windows",
      "case_sensitive": false,
      "access": "rw",
      "allowed_mime": ["*/*"],
      "backend": "local",
      "max_file_bytes": 1073741824,
      "supports_if_match": false,
      "supports_symlinks": false
    }
  ],
  "features": {"std.input.overlay": true},
  "limits": {"screenshot_max_bytes": 20971520, "content_max_bytes": 1073741824},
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

- `status`: `approved` | `pending` | `rejected`. Unapproved operations never execute. Changing an operation's definition resets its status to `pending`. Poll the current status with `GET /node/v0/manifest` (same response shape as the PUT response).
- `risk`: `read` | `write` | `destructive` (advisory; Server owns authorization).
- **Naming**: 3 prefixes only — `std.<domain>.<action>` (official stable), `dev.<domain>.<action>` (official experimental, default OFF), `x.<reverse-domain>.<action>` (third-party). Characters: lowercase `[a-z0-9._-]`, no empty segments, ≤ 128 chars, `x.` needs ≥ 4 segments. See §1.5.
- **`mounts[]`**: Required for the unified POSIX mapping and the `std.fs.*` `path_mode` contract (§7). Authorization and path-case comparisons **MUST** run against native paths using `path_style` and `case_sensitive`. Each mount entry:
  - `mount` (required): POSIX virtual mount point (`/`, `/c`, `/photos`), pattern `^/(?:[a-zA-Z0-9._-]+(?:/[a-zA-Z0-9._-]+)*)?$`. Mount values MUST be unique within a manifest (duplicate `mount` values are rejected with `400 TRN101`).
  - `path_style` (required): `windows` | `posix` | `virtual_root`; `case_sensitive` (required): boolean.
  - `access` (required): `ro` | `rw` only. `ro`: read-only — any mutating `std.fs.*` operation (`write`, `mkdir`, `move`, `delete`) on the mount fails with `OPS715 OS_ACCESS_DENIED`. `rw`: create, modify, delete, and move within the mount are permitted (subject to the operation's own rules). The earlier, undefined `append` value is removed.
  - `allowed_mime[]` (optional): MIME allow-list of case-insensitive type/subtype patterns with `*` wildcards (`text/*`, `image/*`, `*/*`; parameters such as `charset` are ignored). Default `["*/*"]` (all types). Enforced on `std.fs.write` uploads (`args.content.mime_type`) and `std.fs.read` downloads; a disallowed type fails with `OPS718 UNSUPPORTED_PARAMETER`.
  - `backend` (optional): implementation-defined backend identifier (`local`, `smb`, `sftp`, `virtual`, ...), default `local`. Informational for Server UIs only; the Server MUST NOT depend on specific values, and `std.fs.*` semantics are identical for every backend.
  - `max_file_bytes` (optional integer ≥ 0): maximum size of a single file on the mount in bytes; `0` or absent = no mount-specific limit (discovery `content_max_bytes` still applies). A `std.fs.write` whose `content.size` exceeds the limit (or would grow the file past it) fails with `OPS719 ENCODE_TOO_LARGE`, and `std.fs.read` of a file larger than the limit also fails with `OPS719`.
  - `supports_if_match` (optional boolean, default `false`): whether `std.fs.write` with `if_mode: "if_match"` is supported on this mount. When `false`, `if_mode: "if_match"` fails with `OPS718 UNSUPPORTED_PARAMETER` (when `true`, a SHA-256 mismatch still returns `DAT603`).
  - `supports_symlinks` (optional boolean, default `false`): whether symlinks/junctions exist or may be followed on this mount. When `false`, any access that resolves through a symlink fails with `OPS702 SYMLINK_FORBIDDEN`, and no `std.fs.*` operation creates symlinks. When `true`, symlinks may exist but escaping the mount still fails with `OPS701`/`OPS702` (§14).
- **Mount resolution with overlapping prefixes (MUST)**: the Server maps a POSIX path to the mount with the **longest segment-wise prefix match** — with mounts `/` (root) and `/c`, `/c/Users/x` resolves to mount `/c` and `/etc/hosts` to `/`; `/cfg` does not match mount `/c` (prefixes match on whole path segments only). The Server passes the winning `mount` value in `std.fs.*` args. A `mount` argument not declared in the manifest is rejected by the Node with `OPS701 PATH_MISMATCH`.
- **`targets[]`** (optional): Declares bridged sub-devices (e.g., MCUs behind a gateway Node) without inventing a separate protocol layer. Each target:
  - `id` (required): target identifier (also used as `target_id` on jobs/events/requests); `title` and `tags[]` are display metadata.
  - `operations[]` (optional): allow-list of operation-name patterns exposed through this target — exact names or trailing-`*` globs (e.g. `std.fs.*`, `std.node.*`). Absent or empty: every operation in the Node manifest is available through the target. A job with this `target_id` may invoke only matching operations; the Server MUST NOT dispatch a non-matching job and the Node rejects such an ack with `OPS709`.
  - `mounts[]` (optional): allow-list of `mount` values from `mounts[]` available through this target. Absent or empty: all manifest mounts. A job with this `target_id` may use only these mounts; a value not declared in `mounts[]` makes the manifest invalid (`400 TRN101` on `PUT /manifest`).
  - **Availability**: `PUT /manifest` is a static declaration; a Node that declares `targets[]` SHOULD report each target's runtime `online` state in every heartbeat (`targets: [{id, online}]`, §6). The Server treats a target not reported online as offline and returns `SYS804 UNAVAILABLE` for jobs targeting it.
- **`operations[].resources[]`** (optional): lists the resources an operation touches, used for approval scoping `(requester_id, node_id, operation, resource)` (§10). Each entry is `{"arg": "<input-schema property name>", "type": "<resource kind>"}`; `arg` names the input property holding the resource value (string, or array of strings). Standard `type` values: `path` (file/directory path), `process` (executable/command), `screen` (screen/window capture surface), `input` (keyboard/mouse injection target), `clipboard`, `device` (hardware device such as KVM power or a sensor), `model` (AI model identifier), `network` (remote endpoint/URL). Custom type names MUST follow the 3-prefix naming rule (e.g. `x.io.github.alice.gpu`). When `resources[]` is omitted the operation is approval-scoped to `(requester_id, node_id, operation)` only.
- **`features{}`** (optional, top-level manifest): boolean Node capability map, keys follow the 3-prefix naming rule (`std.*`, `dev.*`, `x.*`). Standard flag: `std.input.overlay` — the Node can visibly display the `actor.overlay` indicator. Absent or `false` means the feature is not declared. **`actor.overlay` defaults to `false`**, and a Server MUST NOT send `actor.overlay: true` unless the Node declared `features["std.input.overlay"] = true` (in manifest `features{}`, heartbeat `features` or `std.node.info` `features`). When `overlay: true` arrives anyway, the Node fails closed for both `std.input.send` and `std.input.send_screen`: `OPS709` when overlay capability is absent/false or the environment is headless/KVM without overlay, `OPS706` on a locked/secure desktop. The same map is reported in `heartbeat.features` (§6) and `std.node.info` output.
- **`limits{}`** (optional, top-level manifest): Node-side limits — `content_max_bytes`, `chunk_max_bytes`, `frame_max_bytes`, `screenshot_max_bytes` (integers ≥ 1); absent fields fall back to discovery `limits` / `default_limits`. `screenshot_max_bytes` is the maximum encoded screenshot size the Node produces; a larger `max_bytes` request fails with `OPS719`.
- **`docs[]`** (optional): Server **MUST** quarantine Node-supplied documentation in an isolated `node_docs` store (never mixed into `guides` / `briefing`) until explicitly approved by a human.
  - Each doc entry carries a content hash (`hash`, `sha256` of the UTF-8 content bytes). The Server verifies/recomputes it and keys approval by `(doc id, hash)`.
  - **Any content change resets the doc's status to `pending`** (quarantined again until a human re-approves it).
  - Docs approval/rejection status is returned in `GET /node/v0/manifest` (`docs[].status`: `approved` | `pending` | `rejected`).
- **`exclusive`**: Operations sharing the same `exclusive` lock group allow one active session at a time. Lock group names follow the 3-prefix rule; standard groups in v0.2 are `std.desktop.session`, `std.desktop.capture`, and `std.kvm.power`.
  - **Lock key**: `(exclusive group, target_id ?? null)`. A job with `target_id` present locks its own target scope; a job without `target_id` locks the Node-default scope (`null`). Different target scopes (including `null` versus a concrete target) never contend with each other.
  - **Who rejects and where (Server authoritative, Node guard)**: the Server MUST NOT deliver (lease) a job whose lock key is held by another active job — the waiting job stays `queued` on the Server and is delivered when the lock is released — and MUST NOT deliver two jobs of the same lock key concurrently to one Node. As a guard (for example after Server state loss), a Node that receives a job whose lock key it already holds locally MUST reject the `ack` with `{"accepted": false, "error": {"code": "JOB503", "name": "RESOURCE_BUSY", "retryable": true}}`. If contention is detected after a job was accepted, the job reports `state: "failed"` with `result.error` `JOB503`. `JOB503` is never a bare HTTP error on job delivery.
  - **Live capture holds the lock**: `std.desktop.screenshot` with `live: true` holds `std.desktop.capture` for the entire stream (until the job ends: `live_gone`, cancellation, `max_frames`, or error). There is no separate lock group for live streaming in v0.2: other `std.desktop.screenshot` jobs on the same lock key stay queued on the Server (or are rejected with `JOB503` by the Node guard) until the stream ends, while `std.desktop.session` operations (`std.input.*`, `std.clipboard.*`, `std.desktop.window`) are not blocked.
  - **Release and idle expiry (lease)**: the lock is released immediately on job completion (result accepted), cancellation, or when the Node goes offline (`offline_stop_sec`). Otherwise it is held while the lock-holding job is active; the **30-second** idle timer is reset ONLY by activity of the lock-holding job itself — its accepted `events` batches, its `/content` chunks, or its `/live` frames. Heartbeats never extend the idle timer (neither the Node heartbeat nor `running_jobs` in it). When 30 s pass with no such activity the lock lease expires: the Server releases the lock and marks the job `unknown` (lost contact after `ack`; MUST NOT auto-retry). A late `result` for a job marked `unknown` by lease expiry is still accepted as its terminal state.

### Path contract for `std.fs.*` (`path_mode`)

`std.fs.*` arguments carry `{ path_mode, mount?, path }`:

- **`path_mode: "posix"` (default)**: The Server works on the unified POSIX virtual tree (`/nodes/<node_id>/...`). It strips `/nodes/<node_id>/`, matches the mount (`mount`, e.g. `/c`), and passes `{"path_mode": "posix", "mount": "/c", "path": "Users/me/report.txt"}` to the Node. **The Node resolves it to the real path** (Windows drive/UNC/`\\?\Volume{...}`, POSIX filesystem, Android/iOS internal virtual roots such as `/photos`, `/media`, `/files`, or a custom backend). Custom backends supporting `std.fs.*` implement this POSIX mapping inside the Node.
- **`path_mode: "native"`** (`node_id` explicit): The Server does **NOT** normalize (pure pass-through); the Node handles resolution, rejects ambiguous or relative paths with **`OPS701`**, and enforces symlink and protected-path rules. Android/iOS internal virtual roots stay active inside the Node. Unverifiable custom native paths are handled or rejected safely by the Node rather than silently bypassing guardrails.
- POSIX mapping is a view/input skin only. Authorization, protected-path checks, and path-case comparisons **MUST** run against the resolved native path using the mount's `path_style` and `case_sensitive`.

## 8. Jobs, Streaming Events & Results

### GET /node/v0/jobs?wait=30

Returns `204` if no jobs or cancellations. `?wait=<sec>` is the long-poll parameter of §2; on timeout with nothing to deliver the Server returns `204`.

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

- **`ack_within_sec`** (integer `1..300`): seconds from delivery (the `GET /jobs` response that carried the job) for the Node to `POST /ack`. The Server MUST NOT redispatch the job before this deadline. A job not acked by the deadline is **expired before `ack`** and becomes eligible for redispatch (§ `POST /ack` below).
- **`timeout_sec`** (integer `1..86400`): execution time limit in seconds. It counts execution only — from the Node starting the job after a `204` ack — not queue or ack wait time. On expiry the Node terminates the job's process tree, releases held locks/inputs, and reports `state: "failed"` with `result.error` `JOB504` (and `output.timed_out: true` where the operation defines it).

### POST /node/v0/jobs/{id}/ack

Accept `{"accepted": true}` or reject `{"accepted": false, "error": {"code": "OPS709", "name": "UNSUPPORTED_OPERATION", "retryable": false}}`. Returns `204` on success. **Never begin execution before receiving `204`.**

- `409` with the HTTP error envelope when the ack cannot be accepted:
  - `409 JOB505 JOB_CANCELLED` — the job was cancelled before the ack was processed (including a cancellation carried as `cancel[]` in the same `GET /jobs` response): **cancel wins over ack**; the Node MUST NOT begin execution.
  - `409 JOB506 JOB_EXPIRED` — the `ack_within_sec` deadline passed before the ack arrived (the job expired before `ack` and is eligible for redispatch); the Node MUST NOT begin execution.
- A validation rejection uses `{"accepted": false, "error": {...}}` (e.g. `OPS709`, `JOB502`, `JOB503`, `TRN101`, `AUT207`).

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
- `stream`: `stdout` | `stderr`; required for `output` events, ignored for other types.
- **Event fields by type** (`$defs/job_event`):

| `type` | required fields | used fields | rules |
| --- | --- | --- | --- |
| `output` | `seq`, `type`, `stream`, `data` | `encoding`, `charset`, `charset_source`, `data` | `encoding: "utf8"` means `data` is already-decoded UTF-8 text; `encoding: "base64"` means `data` is base64 of raw bytes whose charset is `charset` (with `charset_source`). Omitted `encoding` means `utf8`. |
| `progress` | `seq`, `type` | `current`, `total`, `message` | `current`/`total` are non-negative numbers in an operation-defined unit (bytes, items, or percentage points when `total` is 100); there is no fixed unit. `total` may be omitted (or `0`) when unknown; when `total > 0`, `current` MUST NOT exceed `total`. `message` is an optional human-readable status text. |
| `log` | `seq`, `type`, and exactly one of `message` or `data` | `message` (UTF-8 log line) or `data` (+ `encoding`/`charset`/`charset_source` for raw bytes) | `message` and `data` MUST NOT both be present; an empty log event is invalid. |
| `model_delta` | `seq`, `type`, `delta` | `delta`, `finish_reason` | `delta` is an incremental text chunk (`data` and `message` MUST NOT be used). `finish_reason` (non-empty, e.g. `stop`, `length`, `content_filter`, `tool_calls`) is sent on the final `model_delta` event of a generation; no further `model_delta` follows an event carrying `finish_reason`. The concatenation of all `delta` strings in `seq` order is the generated text reported in the final `result.output`. |

- When streaming overflows server storage, **head-drop oldest `seq` entries** and record a **Server-side** flag `server_truncated: true` on the Server's job record. `server_truncated` is owned by the Server and is never written into `result.truncated` (which is Node-reported). Non-command structured results **MUST NOT** be silently wiped; reject oversized results explicitly with `TRN103`.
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
- **`last_seq` and event/result ordering**: `last_seq` is the highest `seq` the Node generated for the job (`0` when none). The Server accepts the result only when every event `1..last_seq` has been received contiguously. If `result.last_seq` exceeds the Server's last contiguous `seq` (events still in flight or lost), the Server rejects the result atomically with `409 JOB501` carrying its `last_seq`; the Node resends the missing events from `last_seq + 1` and then resubmits the same result. After a result is accepted, any `POST /events` batch containing an event with `seq > result.last_seq` (an already-received duplicate is still ignored) is rejected atomically with `409 JOB501` carrying the accepted `last_seq`.
- **`truncated` (Node-reported)**: `true` means the Node did not deliver all events it generated for the job (its own event buffer dropped or stopped emitting events). It is about event delivery only, not about operation output: `std.shell.exec` `output.truncated` reports payload truncation, and Server-side event head-drop is recorded separately as `server_truncated` (`POST /events`). Absent or `false` means all events were sent.
- **Error convention by terminal state**:
  - `succeeded`: `error` MUST be omitted.
  - `failed`: `error` is REQUIRED. A timeout is reported as `state: "failed"` with `result.error` `JOB504` and `output.timed_out: true` where the operation defines `timed_out` (e.g. `std.shell.exec`). A process that started and exited non-zero is `state: "failed"` with `OPS708`.
  - `cancelled`: `error` is REQUIRED with `code = JOB505` (`JOB_CANCELLED`). The Node MUST terminate the job's process tree and release held locks/inputs.
  - `unknown`: `error` MUST be omitted. The Node submits `state: "unknown"` when it cannot determine the outcome of an acked job (e.g. the Node process restarted while the job was running); the Server also marks a job `unknown` when a lock lease expires (§7). The Server **MUST NOT** auto-retry.
- Job states: `awaiting_approval → queued → leased → running` (`running ⇄ input_required`). Terminal: `succeeded` | `failed` | `cancelled` | `unknown`.
- Expired before `ack`: eligible for redispatch. Lost contact after `ack`: `unknown` — **MUST NOT** auto-retry.

## 9. Binary Content & Live Frames

### /node/v0/jobs/{id}/content

Referenced via `args.content: {direction, size, sha256, mime_type}` (where `mime_type` MAY include `charset=...`). Never base64-encode bulk files.

- **`args.content.direction` is Server-perspective**: `"download"` = the Server downloads from the Node (Node → Server; `std.fs.read` sends `"download"`), `"upload"` = the Server uploads to the Node (Server → Node; `std.fs.write` sends `"upload"`). For example `std.fs.read` → `{"direction": "download", ...}` and `std.fs.write` → `{"direction": "upload", ...}`.

- Plaintext: `application/octet-stream` (or declared MIME). E2EE: encrypt per chunk.
- Max plaintext payload per request: `chunk_max_bytes` (`8 MiB`, before +81B HPKE overhead).
- **`Node-Range` (plaintext byte range)**: there is ONE grammar for every direction and for requests and responses alike: `Node-Range: bytes <start>-<end>/<total>`, where `start` and `end` are inclusive 0-based plaintext byte offsets with `0 <= start <= end < total`, and `<total>` is the full plaintext length (the file size; for a ranged `std.fs.read` slice transfer it is the slice length). `Node-Range` always expresses offsets in **plaintext bytes**, independent of E2EE.
  - Zero-length content (`total = 0`): the range part is `*` — `Node-Range: bytes */0` with an empty body returns `204`. `*` is valid only with total `0`.
  - `PUT /content` request: `Node-Range` is **required** on every chunk (including a single-chunk upload). `bytes <start>-<end>/<total>` is the plaintext range of this chunk. Partial returns `202`; final chunk returns `204`.
  - `GET /content` request: `Node-Range: bytes <start>-<end>/<total>` requests that single plaintext slice (total is the known file size, e.g. `args.content.size`). Without `Node-Range` the whole file is requested (plaintext: `200 OK`; a file larger than `chunk_max_bytes` is `413 TRN103`, §14).
  - `GET /content` response: `Node-Range: bytes <start>-<end>/<total>` echoes the plaintext slice delivered.
- **Resume and `HEAD`**: `HEAD /content` returns `200` with an empty body and the header `Node-Offset: <n>` — the number of plaintext bytes **the receiving side has already received and stored** for this job's content transfer: for a Node → Server transfer (`std.fs.read`, direction `download`) the receiving side is the Server; for a Server → Node transfer (`std.fs.write`, direction `upload`) the receiving side is the Node. The sender resumes at that offset (bytes before `Node-Offset` are already stored). `HEAD` is idempotent and optional: a transfer starting from offset 0 needs no `HEAD`; a resuming sender MAY call it first.
- **Invalid range**: a syntactically valid `Node-Range` that cannot be satisfied — a `PUT` chunk starting beyond the plaintext offset already received (gap) or beyond `total`, a `total` different from the declared content size, or a `GET` range with `start >= size` — returns `416 DAT602` with the response header `Node-Offset` set to the offset the sender can resume from (for a `GET` range past EOF, the content size; for an invalid `PUT` range, the receiver's plaintext offset already received).
- **Download (`GET /content`)**:
  - **Plaintext mode**: `206 Partial Content` with `Content-Range: bytes <start>-<end>/<total>` and `Node-Range: bytes <start>-<end>/<total>` (or `200 OK` for a full-file read).
  - **E2EE mode**: the Server **MUST return `200 OK`** (never `206`) with `Content-Length` equal to the **ciphertext length** (plaintext slice length + 81 bytes HPKE overhead), body = HPKE ciphertext of the requested plaintext slice, and response headers `Node-Range: bytes <start>-<end>/<total>` + `Node-E2EE`. HTTP `Range` / `Content-Range` are not used in E2EE mode.
- **Storage quota (`DAT605`)**: A Server MAY enforce a total storage limit for the content it keeps and advertises it as `limits.storage_max_bytes` in discovery (§3). When a `PUT /content` cannot be accepted because that quota is exhausted, the Server returns `507 DAT605` and includes `storage_max_bytes` in the error object when the quota is known. The Server MUST NOT auto-delete previously accepted content to make room. The protocol defines no content-addressed (CAS) store and no file-versioning model: content is retained per the job/content reference for as long as the receiving side chooses.
- **`Content-Digest`** always hashes the exact wire body (ciphertext when E2EE is active).
- **`PUT /content` resume & retry idempotency** is determined by the **plaintext `Node-Range` + final `sha256`** (declared in `args.content.sha256` and verified before the file becomes usable) — **NOT** by ciphertext `Content-Digest` (fresh HPKE encryption yields different ciphertext and digest on each attempt). `args.content.size`/`args.content.sha256` describe the bytes actually transferred: for a full-file transfer (e.g. `std.fs.write`, or a `std.fs.read` without `offset`/`length`/`max_bytes`) that is the whole file; for a slice read (`std.fs.read` with `offset`/`length`/`max_bytes`), `args.content.sha256` is the SHA-256 of the transferred slice, and the whole-file `size`/`sha256` are reported in the job result (§14). Re-sending the same plaintext range for the same job content target MUST be accepted idempotently (`202` partial / `204` final) without duplicating or corrupting bytes. A `sha256` mismatch against `args.content.sha256` returns **`422 DAT601`**.
- `Node-Range` is covered by RFC 9421 signatures and HPKE AAD (§4, §5).

### POST /node/v0/jobs/{id}/live

One image per request (`image/jpeg` | `image/png` | `image/webp`). Default rate cap: `10 req/s` (server-configurable via discovery `limits.live_rate_limit_per_sec`).

- `Node-Frame-Seq`: integer starting at `1` for the first frame of the job and increasing by `1` per frame actually sent (dropped frames consume no seq; never reset within a job). Duplicate or out-of-order frames (`seq <= last_accepted_seq`) are silently dropped returning `204`.
- Plaintext metadata: `Node-Frame-Meta` header = unpadded base64url UTF-8 JSON `{capture_id, width, height, actual_capture_mode, rect?, coord_space?, capture_fallback_reason?, window_title?, app?, mime_type?}`. The encoded header value MUST be at most **16 KiB** (16384 bytes); the Node truncates `window_title`/`app` on a UTF-8 boundary to fit and the Server MAY reject a larger header with `413 TRN103` (same 16 KiB limit as E2EE meta). In plaintext mode the HTTP `Content-Type` is authoritative for the media type and meta `mime_type` is optional.
- E2EE mode: omit `Node-Frame-Meta` header. Set `Node-E2EE` `type="application/x-suzume-live-frame"`. Plaintext body = `4-byte big-endian meta length` (max **16 KiB**) + `meta JSON` + `image bytes`. In E2EE mode meta `mime_type` is REQUIRED.
- `actual_capture_mode` (required in every frame meta), `capture_fallback_reason` and `coord_space` (default `physical_virtual_desktop`) use the same definitions as a single capture (§12). `rect` is in `coord_space`.
- Live options: `live_options.fps` defaults to `5` (1..10) when `live_options` is omitted; `live_options.max_frames` is optional — omitted means unlimited until `410 DAT604`, cancellation or error. Terminal result reports `frames_sent` and `last_frame_seq`.
- **End conditions**: `410 DAT604` (`stopped_reason: "live_gone"`), job cancellation via `GET /jobs` `cancel[]` or a `/events` response `cancel: true` (`"cancelled"`; result `state: "cancelled"` with `error.code = JOB505`), reaching `max_frames` (`"max_frames"`), or a Node-side failure (`"error"`; result `state: "failed"` and `result.error` REQUIRED). `live_gone` and `max_frames` end with `state: "succeeded"`. If cancellation is observed at the same time as another stop condition, `cancelled` wins. While streaming, the Node MUST keep polling `GET /jobs` and check `/events` `cancel` so cancellation stops the stream within `poll_wait_sec` (§12 "Live stream lifecycle").
- **`429 SYS801` mid-stream**: the Node MUST wait at least `Retry-After` seconds before sending another frame and drop frames scheduled during the wait (no buffering/replay; seq stays monotonic for frames actually sent), or end the stream with `stopped_reason: "error"`, result `state: "failed"` and `result.error` `SYS801`. `Retry-After` is covered by the response signature (§4).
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
- `type`: `approval` | `input`. An `input` request MUST provide `input_schema` and MUST NOT include `options`; its resolved response carries `value`. An `approval` request MUST include `options` (min 1 entry) and MUST NOT include `input_schema`; a violation is `400 TRN101`.
- `options[]` (approval only): each option has `id` (unique within the request), `kind`, and `label`. At least one allow option (`allow_once` or `allow_session`) and at least one reject option (`reject_once` or `reject_always`) MUST be present; otherwise `400 TRN101`.
  - `allow_once`: allow this request only. `allow_session`: allow the same approval scope `(requester_id, node_id, operation, resource)` for the same `session.id` until the session ends or is revoked — never for another session or another scope; without a `session` it behaves as `allow_once`. `reject_once`: reject this request. `reject_always`: reject that approval scope for the same session and requester until revoked.
- `timeout_sec`: default `600` (range `60–86400`).
- **Approval scoping**: Server-side timed approvals **MUST** be scoped by `(requester_id, node_id, operation, resource)` — never across unrelated operations.
- Caller identity is assigned by Server configuration, never self-claimed in the request body.

### GET/DELETE /node/v0/requests/{id}?wait=30

Returns `{"state": "resolved", "option_id": "ok"}` for an approval, or `{"state": "resolved", "value": ...}` for `type: "input"`. `state`: `pending` | `resolved` | `expired` | `cancelled`. `?wait=` is the long-poll parameter of §2; on timeout the Server returns `200` with the current state (e.g. `pending`). `timeout_sec` expiry moves a pending request to `expired`; a terminal state never changes. `GET` is idempotent: repeating `GET` for a `resolved`, `expired`, or `cancelled` request returns the same terminal response every time.

- **Approval answer**: `option_id` is REQUIRED when `state: "resolved"` for `type: "approval"` and MUST equal one of the request's `options[].id`. For `type: "approval"`, a resolved response whose `option_id` is missing, unknown, or names a non-allow (`reject_*`) option **MUST** be treated as denied.
- **Input answer**: for `type: "input"`, the resolved response carries `value` (the human's answer conforming to `input_schema`) and no `option_id`. The allow-option rule applies only to `type: "approval"`; it does not apply to input answers.
- **`DELETE`**: withdraws a `pending` request → `204`, state becomes `cancelled`. `DELETE` on an already terminal request (`resolved`, `expired`, `cancelled`) is an idempotent `204` that leaves the state unchanged (it never reopens the request or erases the answer). An unknown `request_id` returns `404 TRN106`.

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
- Code-specific extra members remain allowed (e.g. `server_time`, `last_seq`, `supported_versions[]`, `storage_max_bytes`).
- **`scope`**: `http` = returned only as an HTTP error response envelope; `result` = returned inside a job-scoped error object — job `result.error`, an `ack` rejection (`{"accepted": false, "error": ...}`), or another job-scoped error object; `both` = either. `AUT207 NODE_STOPPED` is `both`: a stopped Node refuses a new job by rejecting `ack` with `AUT207`, or reports it in `result.error` when a running job is stopped mid-run.
- **`http_status` for `result`-scope codes**: advisory only. A job result travels in `POST /jobs/{id}/result`, which is HTTP `204` on success; a `result`-scope code is never sent as the HTTP status of that call. `http_status` is the closest HTTP status a Server API may use if it surfaces the condition as an HTTP response (e.g. `408` for `JOB504 JOB_TIMEOUT`, `409` for `JOB505 JOB_CANCELLED`, `413` for `OPS713`/`OPS719`, `429` for `SYS802`). `OPS708 COMMAND_FAILED` deliberately carries `200`: the job ran to completion and reported its outcome in `result.error` (the HTTP exchange itself succeeded). Clients MUST dispatch on `code`, never on `http_status`.

| Category | Prefix | Scope |
| --- | --- | --- |
| Transport & Framing | `TRN1xx` | Syntax, timeouts, limits, version, conflict |
| Auth, Pairing & Sig | `AUT2xx` | Auth, RFC 9421 sig, nonce replay, clock skew, stop |
| E2EE (HPKE) | `CRP3xx` | Policy, support, decrypt failure, key mismatch |
| Encoding / Charset | `ENC4xx` | Unsupported charset, strict decode failure |
| Jobs & Manifest | `JOB5xx` | Sequence gap, hash mismatch, exclusive busy |
| Content / Live / Storage | `DAT6xx` | Digest, range, if_match, live gone, storage quota (`507`), I/O error |
| Operations | `OPS7xx` | Paths, symlinks, capture, bounds, elevation, exit code, OS/access/parameter errors |
| System & Quota | `SYS8xx` | Rate limits (`429`), Node-local quota, 5xx |

### 11.1 Complete Error Code Catalog Summary

| Code | Name | HTTP | Scope | Retry | Description |
| --- | --- | --- | --- | --- | --- |
| `TRN101` | `INVALID_REQUEST` | 400 | `both` | `false` | Returned when JSON cannot be parsed, a required protocol field is missing, or a header violates syntax. Unknown JSON fields MUST be ignored rather than triggering this error. Also returned when the combined wait duration of std.input.send / std.input.send_screen actions exceeds 60 seconds. |
| `TRN102` | `REQUEST_TIMEOUT` | 408 | `http` | `true` | Returned when a slow or stalled upload fails to complete within the server's per-request timeout. |
| `TRN103` | `PAYLOAD_TOO_LARGE` | 413 | `both` | `false` | Applies to pre-signature pairing bodies (4 KiB), JSON bodies (json_max_bytes, default 1 MiB), plaintext chunks (chunk_max_bytes, default 8 MiB), live frames (frame_max_bytes, default 8 MiB), or oversized job results. |
| `TRN104` | `UNSUPPORTED_MEDIA_TYPE` | 415 | `http` | `false` | Returned when an endpoint receives an unexpected media type (e.g., non-image type on /live, or missing `application/suzume-node-e2ee` when E2EE is active). |
| `TRN105` | `UNSUPPORTED_VERSION` | 426 | `http` | `false` | The Node-Protocol version or URL path is not supported. The error object includes supported_versions[] listing the versions the Server accepts (e.g. ["0.2"]). The Node negotiates via GET /.well-known/suzume-node and selects the highest mutually supported version. |
| `TRN106` | `NOT_FOUND` | 404 | `both` | `false` | Returned for unknown pairing_id, job_id, request_id, target_id, or endpoint path. |
| `TRN107` | `CONFLICT` | 409 | `both` | `false` | Returned on mismatched duplicate submissions (e.g., different result payload for same job_id, duplicate node_key bound to another node_id including a revoked node_id, or conflicting request_key payload). |
| `AUT201` | `UNAUTHORIZED` | 401 | `http` | `false` | Returned when a required signature is missing, keyid is not bound to an approved node_id, or the node has been revoked. On a verified AUT201 a Node MUST stop, discard its stored node_key/e2ee_key and re-pair with a new node_key (new node_id). |
| `AUT202` | `SIGNATURE_INVALID` | 401 | `http` | `false` | Returned when RFC 9421 ecdsa-p256-sha256 (raw 64-byte r||s) verification fails, @authority does not match configured base_url, or Content-Digest does not match wire octets. |
| `AUT203` | `SIGNATURE_REPLAY` | 401 | `http` | `false` | Each request nonce must be unique per keyid within the replay window (minimum 180 seconds). On dual-signed PUT /keys, a replayed nonce on either sig1 or sig2 returns AUT203 (invalid signatures return AUT202). |
| `AUT204` | `CLOCK_SKEW` | 401 | `http` | `true` | Error object includes server_time (RFC 3339 UTC). The Node computes an in-memory clock offset without altering the OS clock and may retry once. |
| `AUT205` | `FORBIDDEN` | 403 | `both` | `false` | Also returned when pairing is closed, an unapproved operation is invoked, or an operation is disabled by the disabled[] security kill-switch (default-deny). |
| `AUT206` | `PAIRING_EXPIRED` | 410 | `http` | `false` | Returned on any access (reveal or status polling) to an expired or discarded pairing_id: expired before approval, discarded by a commitment/reveal mismatch, or discarded after 3 mismatched confirmation-code attempts. |
| `AUT207` | `NODE_STOPPED` | 403 | `both` | `false` | No new jobs may start while either Node-side or Server-side stopped is true. A stopped Node refuses a new job with AUT207 in the ack rejection (accepted=false with error) or reports AUT207 in result.error when a job stops mid-run. |
| `CRP301` | `E2EE_REQUIRED` | 403 | `http` | `false` | Returned on production endpoints when policy requires E2EE and the request was sent in plaintext, when the selected E2EE suite is disabled by disabled[], or when negotiation is blocked because one side has policy=require and the other has supported=true with policy=off (blocked mode). The Node should re-run PUT /node/v{major}/e2ee. |
| `CRP302` | `E2EE_UNSUPPORTED` | 501 | `http` | `false` | Returned when either side enforces policy=require against a peer with supported=false (negotiation is blocked and plaintext production requests fail with HTTP 501). |
| `CRP303` | `E2EE_DECRYPT_FAILED` | 400 | `http` | `false` | Returned when the encrypted body is shorter than 81 bytes (65-byte enc + 16-byte GCM tag), AAD mismatches, or ciphertext is corrupted. |
| `CRP304` | `E2EE_KEY_MISMATCH` | 409 | `http` | `true` | Triggered during key rotation when a peer uses a stale kid outside the grace period (default 300 seconds after the peer published its new e2ee_key). Re-run PUT /node/v{major}/e2ee and retry. |
| `ENC401` | `UNSUPPORTED_CHARSET` | 415 | `both` | `false` | Raw passthrough modes never fail with this error; it is returned only when explicit transcoding is requested for an unknown or unsupported charset. |
| `ENC402` | `INVALID_ENCODING` | 422 | `both` | `false` | Returned only when strict transcoding is explicitly requested. For lossless transport, use encoding=base64 with raw bytes and charset=unknown or the declared IANA name. |
| `JOB501` | `SEQUENCE_GAP` | 409 | `http` | `true` | Error object includes last_seq (the Server's last contiguous seq). The Node must resend missing events starting from last_seq + 1. Returned by POST /jobs/{id}/events for a gap within a batch (atomic rejection, no partial write) and by POST /jobs/{id}/result when result.last_seq exceeds the Server's last contiguous seq; events with seq greater than the accepted result's last_seq are also rejected with JOB501. |
| `JOB502` | `OPERATION_HASH_MISMATCH` | 409 | `both` | `false` | Node MUST refuse to execute jobs whose operation_hash differs from its declared manifest. operation_hash is the SHA-256 of RFC 8785 JCS of the exact operation object as sent (§14); this is the per-operation hash, not the heartbeat manifest_hash. |
| `JOB503` | `RESOURCE_BUSY` | 409 | `both` | `true` | Applies to operations declaring an exclusive lock group (a 3-prefix name such as std.desktop.session or std.kvm.power) whose lock key (exclusive group, target_id ?? null) is currently held by another active job. The Server is authoritative: it does not deliver a job whose lock key is held and keeps it queued. A Node that still receives a contended job rejects the ack with accepted=false and error JOB503 (retryable); contention found after ack is reported as state="failed" with result.error JOB503. See SPEC §7. |
| `DAT601` | `DIGEST_MISMATCH` | 422 | `both` | `true` | Discard the unverified file and restart the transfer from byte offset 0. |
| `DAT602` | `RANGE_NOT_SATISFIABLE` | 416 | `http` | `true` | Response includes Node-Offset, the plaintext byte offset the receiving side has already received and stored (the Server for Node → Server transfers, the Node for Server → Node transfers: the Node resumes from the Server's actual received plaintext offset), so the sender can resume from there. Node-Range uses the single grammar "bytes <start>-<end>/<total>" on /content in every direction and always expresses plaintext byte offsets. |
| `DAT603` | `PRECONDITION_FAILED` | 412 | `both` | `false` | Returned when std.fs.write specifies if_match (explicitly, or implied when if_match is supplied without if_mode) and the existing file's SHA-256 differs; also returned when the target does not exist in if_match mode. |
| `DAT604` | `LIVE_GONE` | 410 | `http` | `false` | Node MUST stop sending frames to POST /node/v{major}/jobs/{id}/live upon receiving 410. |
| `DAT605` | `INSUFFICIENT_STORAGE` | 507 | `http` | `false` | Returned when the receiving side has no room to accept this content upload (storage quota exhausted). A Server that enforces a total content storage quota advertises it as limits.storage_max_bytes in discovery and includes storage_max_bytes in this error object when the quota is known. Previously accepted content MUST NOT be auto-deleted to make room. |
| `OPS701` | `PATH_MISMATCH` | 400 | `result` | `false` | Used to reject symlink/junction escapes; in path_mode=native it is also returned when a Node rejects an ambiguous or relative native path. Also returned for a relative cwd in std.shell.exec and for a std.fs.move whose destination is inside the source directory. |
| `OPS702` | `SYMLINK_FORBIDDEN` | 403 | `result` | `false` | Returned in result.error when symlink traversal is disallowed. |
| `OPS703` | `STALE_CAPTURE` | 409 | `result` | `true` | Capture a new screenshot before retrying input. The Node validates the capture geometry at input time against the captured rect; capture_id is invalidated by TTL expiry (recommended 60 s, max 300 s) and geometry/target changes. |
| `OPS704` | `TARGET_OBSCURED` | 409 | `result` | `true` | Returned by desktop input operations when occlusion checks detect an overlapping window. |
| `OPS705` | `OUT_OF_BOUNDS` | 400 | `result` | `false` | Applies to both window-targeted std.input.send and screen-targeted std.input.send_screen. Window-targeted std.input.send coordinates are relative to the target capture rect; screen-targeted std.input.send_screen coordinates are absolute in coord_space and bounds-checked against the named screen rect (OPS705 when outside). |
| `OPS706` | `SECURE_DESKTOP` | 403 | `result` | `false` | Node cannot capture or inject input while the OS displays a protected desktop. |
| `OPS707` | `ELEVATION_FAILED` | 403 | `result` | `false` | Nodes MUST NOT silently elevate when standard-privilege execution fails. |
| `OPS708` | `COMMAND_FAILED` | 200 | `result` | `false` | Reported in job result.error alongside output.exit_code. In POST /node/v{major}/jobs/{id}/result, report state="failed" with OPS708 in result.error and exit_code in result.output. |
| `OPS709` | `UNSUPPORTED_OPERATION` | 501 | `both` | `false` | Returned when an operation is absent from the node manifest or platform-unsupported. Also returned when actor.overlay:true is sent to a Node that has not declared features["std.input.overlay"]=true (overlay-less environment), and for a system_action that is not supported on the Node's platform. |
| `SYS801` | `RATE_LIMITED` | 429 | `both` | `true` | Wait at least Retry-After seconds before retrying. Used for rate limits on pairing endpoints (POST /pair, reveal, GET /pair/{id}) and when the pending pairing queue is full (pending_pairing_max); queue-full rejections do not count toward IP bans. Retry-After is covered by the response signature when present. Also returned by POST /jobs/{id}/live when the live frame rate exceeds live_rate_limit_per_sec; the Node MUST honor Retry-After (dropping frames during the wait) or end the stream with stopped_reason error and result.error SYS801. Retry-After is covered by the response signature. |
| `SYS802` | `QUOTA_EXCEEDED` | 429 | `result` | `false` | Generic error for Node-local quotas (e.g., AI inference billing, API credits, hardware duty cycle). Reported in result.error when the Node's quota or budget is exhausted. |
| `SYS803` | `INTERNAL_ERROR` | 500 | `both` | `true` | Retry with exponential backoff up to 60 seconds with jitter. |
| `SYS804` | `UNAVAILABLE` | 503 | `both` | `true` | Returned when the server or a bridged sub-device (target) is offline or restarting. |
| `JOB504` | `JOB_TIMEOUT` | 408 | `result` | `true` | Job execution exceeded timeout_sec on the Node; the Node MUST terminate the job's process tree and release held locks/inputs. Reported as state="failed" with result.error JOB504 and output.timed_out=true where the operation defines timed_out (e.g. std.shell.exec). timeout_sec counts execution only. |
| `JOB505` | `JOB_CANCELLED` | 409 | `both` | `false` | Job execution was cancelled by Server or user request. The Node MUST terminate the job's process tree and release held locks/inputs. A cancelled result MUST carry state="cancelled" with result.error code JOB505. Also returned as the HTTP 409 error envelope by POST /jobs/{id}/ack when the job was cancelled before the ack was processed (cancel wins over ack). |
| `JOB506` | `JOB_EXPIRED` | 409 | `http` | `false` | Returned as the HTTP 409 error envelope by POST /jobs/{id}/ack when the job's ack_within_sec deadline has passed (expired before ack; eligible for redispatch). The Node MUST NOT begin execution. |
| `OPS710` | `DIR_NOT_EMPTY` | 409 | `result` | `false` | std.fs.delete refused because the target directory is not empty (non-recursive delete only). |
| `OPS711` | `ROOT_DELETE_FORBIDDEN` | 403 | `result` | `false` | std.fs.delete refused because the target is a drive root, mount root, UNC share root, or volume root. |
| `OPS712` | `ELEMENT_AMBIGUOUS` | 409 | `result` | `true` | The specified element_id matched multiple UI elements or the matched element is disabled. element_id must resolve to a unique enabled element within window_id; an unknown element_id, or an element belonging to another window, returns OPS716. |
| `OPS713` | `IMAGE_LIMIT_EXCEEDED` | 413 | `result` | `false` | Screenshot dimensions or total pixel count exceeded the limit (16384x16384 and 64M pixels). |
| `OPS714` | `ALREADY_EXISTS` | 409 | `result` | `false` | Target already exists: std.fs.write with if_mode="create_only", std.fs.mkdir when the directory exists and parents is false (or a path component exists as a file), and std.fs.move when dst exists with create_only or overwrite (an existing directory dst is never replaced). |
| `OPS715` | `OS_ACCESS_DENIED` | 403 | `result` | `false` | Returned when the OS denies access to the target (ACL/permission denied, sharing violation, read-only or in-use file) or when a mutating std.fs.* operation targets a mount whose access is "ro". |
| `OPS716` | `TARGET_NOT_FOUND` | 404 | `result` | `false` | Returned when the target does not exist: a file or directory for std.fs.stat/read/move/delete, a missing parent directory for std.fs.mkdir with parents=false, an unknown window_id, an unknown monitor:n, or an unknown element_id. Protocol identifiers such as job_id or pairing_id use TRN106 instead. |
| `OPS717` | `COMMAND_LAUNCH_FAILED` | 500 | `result` | `false` | Returned when std.shell.exec cannot start the process (executable or shell not found, spawn failed, or cwd does not exist or is not a directory). Distinct from OPS708, which reports a process that started and exited non-zero. |
| `OPS718` | `UNSUPPORTED_PARAMETER` | 400 | `result` | `false` | Returned when a parameter value is valid per the schema but is not supported on this Node or OS (e.g., format="webp", a pinch action, capture_mode="wgc" on Linux, if_mode="if_match" on a mount with supports_if_match=false, a mime_type outside the mount's allowed_mime, std.fs.read on a directory, an invalid or expired std.fs.list cursor, or a std.fs.move across different mounts/volumes). Distinct from OPS709, which is for an absent or platform-unsupported operation. Also returned for an unsupported capture_mode value or an unsupported explicit screenshot format (e.g. format="webp" without a WebP encoder). |
| `OPS719` | `ENCODE_TOO_LARGE` | 413 | `result` | `false` | Returned when the encoded output cannot fit the requested max_bytes budget (e.g., a screenshot or file whose encoded size exceeds max_bytes) or when a file exceeds the mount's max_file_bytes (std.fs.write that would exceed it, std.fs.read of a larger file). Distinct from OPS713, which is about dimensions and pixel count. |
| `DAT606` | `IO_ERROR` | 500 | `result` | `true` | Returned when an underlying I/O operation fails mid-transfer or mid-write (disk full, broken pipe, read/write error). Retryable for idempotent operations. |

### 11.2 Error Mapping for `std.*` Failures

| `std.*` failure | Code | Scope | Retryable |
| --- | --- | --- | --- |
| OS access denied: ACL/permission, sharing violation, read-only or in-use file | `OPS715` `OS_ACCESS_DENIED` | `result` | no |
| Target not found: file/directory, unknown `window_id`, unknown `monitor:n`, unknown `element_id` | `OPS716` `TARGET_NOT_FOUND` | `result` | no |
| Process launch failed: executable/shell missing, spawn failed (`std.shell.exec`) | `OPS717` `COMMAND_LAUNCH_FAILED` | `result` | no |
| Parameter value valid but unsupported on this Node/OS (`format: "webp"`, `pinch`, `capture_mode: "wgc"` on Linux) | `OPS718` `UNSUPPORTED_PARAMETER` | `result` | no |
| Encoded output exceeds `max_bytes` (not dimensions) | `OPS719` `ENCODE_TOO_LARGE` | `result` | no |
| Generic I/O failure: disk full, broken pipe, read/write error mid-transfer | `DAT606` `IO_ERROR` | `result` | yes |
| Command started and exited non-zero (`std.shell.exec`) | `OPS708` `COMMAND_FAILED` | `result` | no |
| Screenshot dimensions or pixel count over the limit (16384x16384 / 64M px) | `OPS713` `IMAGE_LIMIT_EXCEEDED` | `result` | no |
| Target already exists (`std.fs.write` `create_only`, `std.fs.mkdir` with `parents: false`) | `OPS714` `ALREADY_EXISTS` | `result` | no |
| Unknown protocol identifier (`job_id`, `pairing_id`, `request_id`, `target_id`) or endpoint path | `TRN106` `NOT_FOUND` | `both` | no |
| Operation absent from the manifest or platform-unsupported | `OPS709` `UNSUPPORTED_OPERATION` | `both` | no |
| Content upload refused: receiving side storage quota exhausted | `DAT605` `INSUFFICIENT_STORAGE` | `http` | no |

`OPS709` is an operation-level condition (HTTP `501` when the operation itself is not offered); `OPS718` is a parameter-value condition inside an otherwise supported operation (HTTP `400` equivalent). `TRN106` covers protocol identifiers; `OPS716` covers OS-level targets reached by an operation. `OPS708` is distinct from `OPS717`: a process that started and exited non-zero versus a process that could not start.

## 12. Composable Standard Operations (`std.*`)

Nodes declare whichever subset of `std.*` they support — **no Node-type hardcoding**. Common types: `Rect {x,y,width,height}` (integer coordinates in the capture's `coord_space`, physical pixels unless another `coord_space` is reported), `Point {x,y}`, `sha256: "sha256:<hex>"`, `path` (native or `/` separated; Windows `\\?\Volume{...}\` and UNC supported, ambiguous `\foo\bar` rejected).

Canonical machine-readable definitions (full JSON Schemas) are in [`operations.json`](operations.json). Each operation entry has `name`, `status` (`stable` | `dev` | `deprecated` | `blocked`), `since`, `deprecated_since`, `removed_in`, `risk`, `exclusive`, `idempotent`, `cancellable`, `summary`, `summary_ja`, `input_schema`, `output_schema`.

| Operation | Risk | Exclusive | Idempotent | Summary |
| --- | --- | --- | --- | --- |
| `std.node.ping` | read | — | true | Returns `{"time": "..."}` (RFC 3339 UTC) |
| `std.node.info` | read | — | true | Returns runtime OS, arch, timezone, `default_charset`, `supported_charsets[]`, `software`, plus optional `elevated`, `session_id`, `dpi_awareness`, `capture_backends[]`, `features{}`, `limits{}` |
| `std.shell.exec` | destructive | — | false | Execute command (`command` ≤ 32 KiB, `cwd` ≤ 4 KiB absolute, `shell?` default `auto` = `cmd` on Windows / `sh` on POSIX, `args[]?` only with `shell: "direct"`, `env?` (null unsets), `stdin?`/`stdin_base64?`, `elevated?`, `output_encoding?`: `"raw"` default or IANA name / `cp932` / `ms932` / `"utf-8"`); output reports `shell_used`, `timed_out`, `signal` (`""` on Windows) |
| `std.fs.list` | read | — | true | Max 2000 entries per page, ordered by raw name bytes ascending; `truncated` + `next_cursor` (`next_cursor` required iff `truncated: true`); `cursor` invalid → `OPS718`; `modified_at` RFC 3339 UTC; optional `raw_name_base64` (unpadded base64url) / `name_charset` |
| `std.fs.stat` | read | — | true | Single-entry metadata (`exists`, `kind`, `size`, `modified_at`, `sha256` — required for files, omitted for non-regular entries) |
| `std.fs.read` | read | — | true | Stream the file (or a slice: `offset` default 0, `length`, `max_bytes` truncates with `truncated: true`) via `/content`; `content` optional (slice descriptor; omitted = metadata only); returns whole-file `{size, sha256}` + `{slice_offset, slice_size, eof, truncated?, charset?, charset_source?}`; directory → `OPS718` |
| `std.fs.write` | write | — | false | Stream via `/content`; `content` (**required**), `if_mode` (`create_only` default \| `if_match` \| `overwrite`), `if_match?` (`DAT603`; `if_match` without `if_mode` implies `if_match`; non-existent target in `if_match` → `DAT603`), `charset_hint?` |
| `std.fs.mkdir` | write | — | false | Create directory (optional `parents: true`); `parents: false` fails with `OPS714` if exists and `OPS716` if the parent is missing; `parents: true` succeeds with `created: false` if it already exists; a file component → `OPS714` |
| `std.fs.move` | write | — | false | Atomically move/rename `src` → `dst` within the same mount (`create_only` default \| `overwrite`); src missing → `OPS716`; dst exists → `OPS714` (a directory dst is never replaced); cross-mount/volume → `OPS718`; dst inside src → `OPS701` |
| `std.fs.delete` | destructive | — | false | Non-recursive delete of a file, symlink (the link itself), or empty dir; refuses drive/mount/volume roots (`OPS711`) and non-empty dirs (`OPS710`); missing target → `OPS716` (never `deleted: false`) |
| `std.desktop.monitors` | read | — | true | List connected monitors (`index`, `rect`, `work_area`, `primary`, `dpi`, `scale_factor`, `rotation`); `index` is the zero-based index used by `monitor:<n>` in `std.desktop.screenshot` / `std.input.send_screen` |
| `std.desktop.windows` | read | — | true | `{"windows": [...]}` (optional `foreground`/`minimized`/`elevated`/`monitor`/`dpi`/`scale_factor`, and `pid` + `created_at` to detect OS handle reuse); `window_id` is stable while the window exists |
| `std.desktop.screenshot` | read | `std.desktop.capture` | false | Stream via `/content` (or `/live` when `live: true`); `window_id` XOR `screen` (omitting both defaults to `"screen"` = primary); `format`: `auto` \| `png` (default) \| `jpeg` \| `webp` — explicit values strict, no silent fallback; `capture_mode`: known backends or implementation-defined `^[a-z0-9_.-]+$`; result requires `actual_capture_mode`; max `16384x16384` and `64M` px (`OPS713`), `max_bytes` not fit → `OPS719` |
| `std.desktop.elements` | read | — | true | `{"elements": [...], "truncated": bool}` (max 500 elements, pre-order; element `id` unique per response, optional `parent_id`/`depth`/`bounds_norm`/`center`; `role` exact case-insensitive / `name` substring / `max_depth` filters; 0 matches → empty list 200; disabled listed `enabled: false`) |
| `std.desktop.window` | write | `std.desktop.session` | false | `focus` / `minimize` / `maximize` / `restore` / `close` (`force?`, `force: true` only with `close` = force-terminate owning process) / `move` (`x,y` = virtual-desktop physical pixels, outer frame top-left) / `resize` (`width,height >= 1` = outer frame physical pixels); `state` = state after the action; unknown/closed window → `OPS716` |
| `std.input.send` | destructive | `std.desktop.session` | false | Window-scoped input; `window_id` + (`capture_id` or `element_id`) **MUST**; pixel `x/y` **relative to the target capture `rect` origin**, normalized 0..1000 onto `rect.width/height`; omitted coordinates with `element_id` = element center; `actions` 1–100, combined wait ≤ 60s (exceeding → `TRN101`), `long_press` 50–30000 ms, `type_text` ≤ 4096 UTF-8 B, `paste` ≤ 256 KiB |
| `std.input.send_screen` | destructive | `std.desktop.session` | false | **Separate permission/approval** for `screen` / `screen:all` / `monitor:<n>` (`n` = `std.desktop.monitors[].index`); pixel `x/y` **absolute in capture `coord_space`**, normalized maps onto the named screen `rect`; `capture_id` and named screen `Rect` bounds check **MUST** (`OPS705`); combined wait ≤ 60s (exceeding → `TRN101`). Empty `window_id` defaulting to `"screen"` is **forbidden** |
| `std.clipboard.get` | read | `std.desktop.session` | true | Max 256 KiB; `{text}` + optional `sensitive` / `data_base64` / `charset` / `truncated`; concealed/password-manager content **MUST NOT** be returned: `{text: "", sensitive: true}`; `truncated` MUST be true when cut |
| `std.clipboard.set` | write | `std.desktop.session` | true | Max 256 KiB; `text` XOR `data_base64` (`oneOf`); `charset` only with `data_base64` (forbidden with `text`); output requires `bytes_written` |
| `std.kvm.power` | destructive | `std.kvm.power` | false | Hardware power control (`on` / `off` / `reset` / `cycle` / `status`, optional `force` for `off`/`reset`/`cycle`, optional `boot_device`) |
| `std.model.list` | read | — | true | Returns Node-local available models & capabilities (`{"models": [...]}`) |
| `std.model.generate` | write | — | false | Generic inference/completion (`model`, `messages` XOR `prompt`, `params?`, `stream?`). Streams via `events` (`model_delta`); quota/billing owned by Node (`SYS802`; `result.usage` sibling of `output`) |

### Coordinate spaces and input geometry (normative)

- **Common types**: `Rect {x,y,width,height}` and `Point {x,y}` carry integer coordinates in the capture's `coord_space` (physical pixels unless the capture reports `logical_points`, `dp` or `framebuffer`). `coord_space` values: `physical_virtual_desktop` (default; physical pixels of the OS virtual desktop, primary monitor top-left `(0,0)`, monitors left of or above it have negative x/y), `logical_points` (OS logical points, e.g. macOS/iOS points), `dp` (Android density-independent pixels), `framebuffer` (raw device framebuffer pixels for KVM/IPMI/v4l2/framebuffer, origin at framebuffer top-left).
- **Screenshot geometry**: in a `std.desktop.screenshot` result, `rect` is the captured area in `coord_space` (absolute virtual-desktop coordinates for desktop spaces); `width`/`height` are the encoded image pixel dimensions, which may be smaller than `rect.width`/`rect.height` when `max_width` downscaled the image. All coordinate math (pixel, normalized, `bounds_norm`) uses `rect`, **never** `width`/`height`.
- **`std.input.send` (window-scoped)**: pixel `x`/`y` are **relative to the target capture `rect` origin** (top-left = `(0,0)`), in `coord_space` units: absolute = `rect.x + x`, `rect.y + y`; valid range `0 <= x < rect.width`, `0 <= y < rect.height`, outside → `OPS705`. With `coord_mode: "normalized"`, `n` in `0..1000` maps onto `rect.width`/`rect.height` as `clamp(floor(n * (size - 1) / 1000), 0, size - 1)` (so `n = 1000` never hits `OPS705`); normalized values may be fractional numbers in `coord_mode: "normalized"`, while `pixel` coordinates are integers (in `operations.json`, `$defs/input_action` coordinate fields are `number`; the operation schemas narrow them to integer for `pixel` and to `0..1000` for `normalized`).
- **`std.input.send_screen` (screen-scoped)**: pixel `x`/`y` are **absolute in the capture's `coord_space`** (virtual-desktop physical pixels may be negative). `"screen"` = the primary monitor; `"screen:all"` = the bounding rect of the whole virtual desktop; `"monitor:<n>"` = the monitor whose `index` equals `n` in `std.desktop.monitors`. Normalized `n` maps to `rect.x + clamp(floor(n * (size - 1) / 1000), 0, size - 1)` for x (using `rect.width`) and `rect.y + clamp(floor(n * (size - 1) / 1000), 0, size - 1)` for y (using `rect.height`), where `rect` is the named screen target's captured rect. Pixel coordinates are bounds-checked against that same `rect`, outside → `OPS705`. `screen` must match the `capture_id`'s screen target; a mismatched or stale `capture_id` → `OPS703`.
- **`std.desktop.elements`**: `rect` and `center` are absolute in the output `coord_space`; `bounds_norm` is an integer `Rect` with members `0..1000` relative to the reference rect (the target window's `rect`, or the capture `rect` when `capture_id` is supplied) — `x = clamp(floor((rect.x - ref.x) * 1000 / max(ref.width - 1, 1)), 0, 1000)` and `width = clamp(round(rect.width * 1000 / ref.width), 0, 1000)` (y/height likewise against `ref.y`/`ref.height`). The center of an element is the point used when `std.input.send` fills omitted coordinates from `element_id`.
- **`std.desktop.window`**: `move` `x`/`y` are the position of the window's outer frame (including title bar and borders) top-left in **virtual-desktop physical pixels**; `resize` `width`/`height` are the **outer window frame** size in physical pixels (not the client area). A minimized/maximized window is restored to normal before `move`/`resize`.
- **`live_frame_meta`**: live frame metadata carries `coord_space` (default `physical_virtual_desktop`) and `rect` in that space, using the same definitions as a single capture.

### Capture backends, screenshot options, and capture_id validation (normative)

- **`capture_mode` / `actual_capture_mode`**: `capture_mode` (request, default `"auto"`) and `actual_capture_mode` (result, REQUIRED) accept the known values `wgc`, `gdi`, `screencapturekit`, `pipewire`, `xshm`, `mediaprojection`, `replaykit`, `v4l2`, `ipmi`, `framebuffer` and **implementation-defined backend names matching `^[a-z0-9_.-]+$`**; unknown implementation names are reported, not rejected as schema errors (a new backend does not need a protocol bump). A value this Node cannot use returns `OPS718 UNSUPPORTED_PARAMETER`. `capture_mode: "auto"` selects the best available backend and falls back (recommended order — Windows: `wgc` → `gdi`; macOS: `screencapturekit`; Linux: `pipewire` → `xshm` → `framebuffer`; Android: `mediaprojection`; iOS: `replaykit`; hardware: `v4l2`/`ipmi`/`framebuffer`). With `auto` the Node MUST report the chosen backend in `actual_capture_mode`; when an explicit `capture_mode` falls back, `actual_capture_mode` differs and `capture_fallback_reason` MUST be set.
- **`capture_fallback_reason` vocabulary (non-normative)**: recommended values `wgc_unsupported`, `wgc_denied`, `wgc_timeout`, `wgc_capture_failed`, `wgc_backoff`, `backend_unsupported`, `backend_denied`, `backend_timeout`, `backend_failed`, `auto_no_backend`, `policy_disabled`; any other lowercase name matching `^[a-z0-9_.-]+$` is allowed and a Server MUST NOT reject unknown values. Omitted when the requested backend was used (or `auto` succeeded without fallback).
- **Screenshot options**:
  - `format` default `"png"`; explicit `png` / `jpeg` / `webp` MUST be honored — silent fallback to another format is forbidden (`OPS718` if the encoder is unsupported, e.g. `webp`; `OPS719` if the image cannot fit `max_bytes`). `format: "auto"` lets the Node choose png or jpeg (or webp) and report it in `mime_type`.
  - `quality` (1..100, default 85) applies to lossy `jpeg`/`webp` and is ignored for lossless `png`.
  - `webp` is optional: a Node without a WebP encoder returns `OPS718`.
  - `max_width` downscales proportionally (aspect ratio preserved, never upscaled, `width <= max_width`, height rounded to nearest integer ≥ 1) using any high-quality filter (bilinear or better).
  - `max_bytes`: explicit format → `OPS719` when it cannot fit, no silent quality/format change; `format: "auto"` → the Node MAY lower quality/downscale to fit, else `OPS719`.
  - `window_id` and `screen` both omitted → `"screen"` (primary monitor). `std.input.send_screen` always requires an explicit `screen`.
- **`capture_id` TTL and invalidation detection**: the 60 s TTL is advisory (recommended, SHOULD); the 300 s maximum is normative (MUST). The TTL is enforced by the Node and is not reported in the screenshot result; a Server MUST NOT assume a fixed TTL beyond the 300 s maximum. "Focus transition" means the foreground window changed **away from or into the target window** (not arbitrary focus changes elsewhere). The Node does not need event subscriptions: validating geometry at input time is sufficient — compare the current window/monitor `rect` and DPI and the current foreground window with the captured geometry (polling at input time, or subscribing to resize/move, `WM_DPICHANGED`, foreground-window events, display-topology change and session lock/secure-desktop events). Any change, a secure desktop, stop/disconnect, or TTL expiry invalidates `capture_id`; using it then returns `409 OPS703`. A `capture_id` remains valid for multiple input calls until invalidated (not only the next call).

### Desktop elements and window identity (normative)

- **Element model**: each element has required unique `id`; optional `role`, `name`, `rect`, `enabled`, `value`, `focused`, `bounds_norm`, `center`, `parent_id`, `depth`. `depth` is 0 for top-level/root elements and parent depth + 1 for children; `parent_id`, when present, MUST equal the `id` of another element in the same response. Elements are returned in depth-first pre-order. `max_depth` filters to `depth <= max_depth` (parents within the limit stay included). `id` MUST be unique within one response and stays valid for subsequent input while the capture/window geometry is unchanged and within the `capture_id` lifetime (recommended 60 s, max 300 s); an unknown or expired `element_id` returns `OPS716`.
- **Role vocabulary (non-normative)**: `window`, `dialog`, `menu`, `menubar`, `menuitem`, `toolbar`, `button`, `checkbox`, `radio`, `switch`, `text`, `textbox`, `password`, `combobox`, `list`, `listitem`, `table`, `cell`, `tree`, `treeitem`, `tab`, `tablist`, `slider`, `progressbar`, `image`, `link`, `scrollbar`, `group`, `pane`, `document`, `unknown`. `role` is a free string (platform-native roles allowed).
- **Filters and empty results**: `role` matches exactly and case-insensitively; `name` matches as a case-insensitive substring (Unicode simple case fold). Zero matches returns HTTP 200 with `{"elements": [], "truncated": false}` — not an error. Disabled elements are returned with `enabled: false` (only `element_id` input refuses a disabled element, with `OPS712`). `truncated: true` when more than 500 elements match; the first 500 in pre-order are returned.
- **Capture context**: `capture_id` from a `max_width`-downscaled screenshot is accepted for `std.desktop.elements`; the response echoes `capture_id` when given, and reports `coord_space`. `rect`/`center` are absolute in `coord_space`; `bounds_norm` uses the capture/window `rect` as reference (see "Coordinate spaces").
- **Window identity beyond `id`**: `std.desktop.windows` entries SHOULD include `pid` (integer ≥ 1) and `created_at` (RFC 3339 UTC). `window_id` is opaque and stable across calls while the window exists, but the OS may reuse the handle id of a closed window for a new window; a Server reusing a stored `window_id` after a gap SHOULD compare `pid`/`created_at` with its earlier snapshot or re-list windows.

### Window control semantics (normative)

- `std.desktop.window` `move` takes `x`,`y` of the outer frame top-left in virtual-desktop physical pixels; `resize` takes `width`,`height` of the outer frame in physical pixels (`1..32768`); both restore a minimized/maximized window to normal first.
- `force` is valid only with `action: "close"`: `force: false` (default) requests a normal close and reports the state after a bounded wait; `force: true` skips the graceful path and forcibly terminates the window's owning process. `force: true` with any other action is invalid (`TRN101`).
- Output `state` is the state **after** the action: `normal` | `minimized` | `maximized` | `closed` | `unknown`. For `close`, `closed` means the window no longer exists after the action (always for a successful forced termination; after a bounded wait for a graceful close), otherwise the remaining state; `focus`/`minimize`/`maximize`/`restore`/`move`/`resize` report the resulting state. An unknown or already-closed `window_id` returns `OPS716 TARGET_NOT_FOUND`.

### Input action semantics, key names, scroll, and system actions (normative)

- **Window-scoped coordinates**: see "Coordinate spaces": pixel is relative to the target capture `rect` origin; normalized maps onto `rect.width`/`rect.height`.
- **`element_id` fill**: when `element_id` is present on `std.input.send`, any omitted pointer coordinate (`x`/`y` on `click`, `move`, `double_click`, `right_click`, `scroll`, `long_press`, `mouse_down`, `mouse_up`, `pinch`; and any omitted endpoint `x1`/`y1`/`x2`/`y2` of `drag`/`swipe`) is filled with the element center. `element_id` MUST resolve within `window_id`: not found (including an element that belongs to another window) → `OPS716`; multiple matches or a disabled element → `OPS712`.
- **Omitted coordinates without `element_id`**: `move`, `double_click`, `right_click` and `drag`/`swipe` require their coordinates (schema; `TRN101` otherwise). `click` (and the other pointer actions) with `x`/`y` omitted act at the current pointer position.
- **Key names**: `$defs/canonical_key_names` is the canonical set only: modifiers (`ctrl`, `shift`, `alt`, `meta`), navigation, `f1..f24`, `a..z`, `0..9`, punctuation, keypad (`numpad0..numpad9`, `numpad_add`, `numpad_subtract`, `numpad_multiply`, `numpad_divide`, `numpad_decimal`, `numpad_enter`), locks (`capslock`, `numlock`, `scrolllock`), `printscreen`, `pause`, `menu`. Inputs may also use the documented aliases in `$defs/key_name` (`control`→`ctrl`, `super`/`win`/`cmd`/`command`→`meta`, `return`→`enter`, `esc`→`escape`, `del`→`delete`, `apps`→`menu`), which the Node and Server resolve to the canonical name. `key` takes exactly one key name — chord strings such as `"ctrl+c"` are rejected (`TRN101`); chords use `key_down`/`key_up`. Unknown key names return `OPS709`. `key_up` releases the listed keys in the order given (it does not have to mirror `key_down` order); all held keys are still released on error, cancellation, or job completion.
- **`scroll`**: `delta_x`/`delta_y` are integer wheel notches in `-100..100`. Positive `delta_y` scrolls **down** (wheel toward the user), negative `delta_y` scrolls **up**; positive `delta_x` scrolls **right**, negative scrolls **left**. One unit is one wheel notch (e.g. 120 `WHEEL_DELTA` on Windows; a Node MUST preserve sign and magnitude). If `x`/`y` are given the pointer is first moved there and the wheel is sent at that point (element center with `element_id`; otherwise current pointer position). On platforms without a horizontal wheel the Node emulates horizontal scroll (e.g. Shift+wheel) preserving the sign. A zero delta is a no-op.
- **Combined input wait budget**: the combined duration of `wait`, `long_press` (max 30000 ms), `drag`/`swipe` and `type_keys` delays across one `std.input.send` / `std.input.send_screen` call MUST NOT exceed 60 s; exceeding it is rejected with **`TRN101 INVALID_REQUEST`** (400, scope `both`; ack rejection or `result.error`) — never `OPS701`.
- **`system_action` platform support matrix (non-normative)** — unsupported actions MUST return `OPS709`:

| action | Windows | macOS | Linux | Android | iOS |
| --- | --- | --- | --- | --- | --- |
| `volume_up`, `volume_down`, `volume_mute` | yes | yes | partial (desktop/audio server dependent) | yes | no |
| `home` | no | no | no | yes | no |
| `recents` | no | no | no | yes | no |
| `overview` | partial (Win+Tab emulation) | partial | partial (desktop dependent) | yes | no |
| `back` | no | no | partial | yes | no |
| `lock_screen` | yes | yes | partial (loginctl/desktop) | partial (device-admin) | no |
| `sleep` | yes | yes | partial (systemd/logind) | no | no |
| `power` | partial (privileges required) | partial | partial (privileges required) | no | no |
| `escape` | yes | yes | yes | yes | partial |
| `notifications` | partial (Win+N emulation) | partial | partial | yes | partial |
| `ctrl_alt_del` | no (Secure Attention Sequence cannot be synthesized with SendInput) | no | no | no | no |

`yes` = normally achievable through the OS API or a documented shortcut; `partial` = best effort, desktop/version/privilege dependent; `no` = the Node MUST return `OPS709`.

### Live stream lifecycle and frame metadata (normative)

- **Defaults**: `live_options.fps` defaults to `5` (1..10); `live_options.max_frames` is optional — when omitted the stream is unlimited and runs until `410 DAT604`, cancellation, or error. Live frames are rate-paced by the Node; the Node SHOULD NOT exceed the advertised `live_rate_limit_per_sec`.
- **Frame sequence**: `Node-Frame-Seq` starts at `1` for the first frame of the job and increases by `1` per frame actually sent (dropped frames consume no seq); it is never reset within a job. The terminal result reports `frames_sent` (frames accepted with `204`) and `last_frame_seq` (highest seq sent, `0` if none).
- **Frame metadata**: every frame's `live_frame_meta` carries `capture_id`, `width`, `height`, `actual_capture_mode` (required in all modes) plus optional `rect`, `window_title`, `app`, `mime_type`, `capture_fallback_reason`, `coord_space`. The plaintext `Node-Frame-Meta` header is unpadded base64url UTF-8 JSON capped at **16 KiB** (16384 bytes, same as the E2EE meta limit); the Node MUST truncate `window_title`/`app` on a UTF-8 boundary so the encoded header fits, and the Server MAY reject a larger header with `413 TRN103`. In plaintext mode the HTTP `Content-Type` (`image/jpeg` | `image/png` | `image/webp`) is authoritative for the media type and meta `mime_type` is optional; in E2EE mode meta `mime_type` is REQUIRED. `Node-Frame-Meta` carries `capture_id` in every frame (only the terminal live result omits it).
- **End conditions and result**: the stream ends on the first of: `410 DAT604` (`stopped_reason: "live_gone"`), job cancellation observed via `GET /jobs` `cancel[]` or a `/events` response `cancel: true` (`"cancelled"`; result `state: "cancelled"` with `error.code = JOB505`), reaching `live_options.max_frames` (`"max_frames"`), or a Node-side failure (`"error"`; result `state: "failed"` and `result.error` REQUIRED). `live_gone`/`max_frames` end with result `state: "succeeded"` and no `error`. If a cancellation is observed at the same time as another stop condition, `cancelled` wins.
- **Cancellation latency**: while streaming, the Node MUST continue polling `GET /jobs` (long-poll `wait` up to `poll_wait_sec`) and check each `/events` response `cancel` flag so cancellation stops the stream within `poll_wait_sec`; `GET /jobs` and `/events` responses are the cancellation channels (there is no separate cancel push on `/live`).
- **Mid-stream rate limiting (`429 SYS801`)**: on `429 SYS801` with `Retry-After` from `POST /live`, the Node MUST wait at least `Retry-After` seconds before sending another frame, dropping frames scheduled during the wait (not buffering/replaying them; seq stays monotonic for frames actually sent). The Node MAY continue the stream after the wait, or end it with `stopped_reason: "error"`, result `state: "failed"` and `result.error` `SYS801` (retryable). `Retry-After` is covered by the response signature (§4).

### Clipboard content, sensitivity, and restore (normative)

- **Concealed / password-manager clipboard**: when the clipboard content carries an OS concealment marker (`ExcludeClipboardContentFromMonitorProcessing`, `org.nspasteboard.ConcealedType`, `x-kde-passwordManagerHint`, `EXTRA_IS_SENSITIVE`), `std.clipboard.get` MUST NOT return the content: it returns `{"text": "", "sensitive": true}` and omits `data_base64` and `charset`. `sensitive` defaults to `false`.
- **Result shape (`std.clipboard.get`)**: `text` is required — the decoded Unicode text (empty string when `sensitive: true`). `truncated` MUST be `true` when the content was cut at 256 KiB (false or omitted otherwise). `data_base64` (standard base64 with padding) is the raw bytes and is included when the payload is not Unicode text or cannot be represented losslessly in `text` with `charset`. `charset` names the IANA encoding of the raw clipboard bytes (e.g. `utf-8`, `windows-31j`, `utf-16le`); `text` is always the decoded Unicode content.
- **`std.clipboard.set`**: `text` XOR `data_base64`; `charset` is valid only with `data_base64` and is forbidden with `text` (same as `paste`; `TRN101` otherwise). Output requires `bytes_written`; `truncated` defaults to `false`.
- **`paste` and `restore_clipboard`**: default `true`. The Node restores the previous clipboard on every terminal path (success, error, cancellation, timeout). If the clipboard changed during the paste (OS sequence number differs), the Node MUST NOT overwrite the newer content. If the previous clipboard was concealed/sensitive, the Node MUST NOT read or snapshot it; restoration MAY be skipped and concealed content MUST NOT leak.

### Model generation streaming semantics (normative)

- **Non-streaming (`stream: false`, default)**: the Node MUST NOT send `model_delta` events; `result.output.text` MUST be present (the empty string `""` is allowed for an empty completion) and `result.output.finish_reason` SHOULD be present.
- **Streaming (`stream: true`)**: the generated text arrives **only** in `model_delta` events — each carries an incremental `delta` string (`data` and `message` MUST NOT be used; `delta: ""` is allowed). The final `model_delta` event carries a non-empty `finish_reason` (e.g. `stop`, `length`, `content_filter`, `tool_calls`, `cancelled`, `error`); no `model_delta` follows it. The terminal `result.output` MUST contain `text` = the concatenation of all `delta` values in `seq` order (`""` when no delta was emitted) and `finish_reason` = the `finish_reason` of that final `model_delta` event. The full text is therefore in both the events and `result.output.text`; callers may consume either.
- **Empty completions**: `result.output.text` may be `""`; the output schema requires `text` **or** `finish_reason` (no `minLength` on `text`), so `{"text": ""}` and `{"finish_reason": "stop"}` are both valid. `text: ""` with `finish_reason: "stop"` reports a legitimately empty completion.
- **Cancellation and failure mid-stream**: on cancellation the Node MUST stop generating and MUST NOT send further `delta` text; if no `model_delta` carrying `finish_reason` was sent yet, the Node SHOULD emit one final `model_delta` with `delta: ""` and `finish_reason: "cancelled"`. The job ends `state: "cancelled"` with `result.error` `JOB505` (§7); `result.output.text` MUST be the concatenation of the deltas actually emitted (`""` if none) and `result.output.finish_reason` MUST be `"cancelled"`. On a Node-side failure the job ends `state: "failed"` with `result.error` required, `result.output.text` as emitted so far, and `result.output.finish_reason: "error"`.
- **`result.usage`**: a sibling of `result.output`, an open object (keys are implementation-defined; e.g. `input`/`output` token counts). On cancellation or failure the Node SHOULD report the tokens consumed up to the last delta actually produced; such counts are best-effort and MUST NOT be assumed complete.

### KVM power semantics (normative)

- **Actions**: `on` powers the target on; `off` powers it off; `reset` resets it; `cycle` powers it off and then back on (performed as one job); `status` is a non-destructive query of the current `state`.
- **`boot_device` applicability**: `boot_device` (`disk` | `cd` | `pxe` | `bios`) selects the boot device for the next boot and is valid **only** with `on`, `reset`, and `cycle`. With `off` or `status` the request is invalid: the Node rejects it with **`TRN101 INVALID_REQUEST`** (schema `allOf`); it is not silently ignored.
- **`force` and the graceful wait**: `force` is valid only with `off`, `reset`, and `cycle` (`force: true` with `on`/`status` is invalid → `TRN101`). With `force: false` (default) the Node first requests a graceful shutdown/reset from the target and waits up to a bounded grace period — **default 10 seconds, MUST NOT exceed 30 seconds** — before producing the result. With `force: true` the Node cuts power / asserts reset immediately without waiting for the graceful path.
- **Result `state`**: `on` | `off` | `transitioning` | `unknown`, reported **after** the action. `on`/`off` are reported when the target reached the requested state within the call. `transitioning` is reported when the call ends while the target is still changing — for example a `force: false` graceful attempt whose grace period expired without the target reaching the state, or a `force: true` cut whose effect is not yet observable; such a result is terminal and the caller polls again with `action: "status"`. `unknown` is reported when the state cannot be determined (e.g. BMC unreachable). `status` returns the current state.

## 13. Machine-Readable Schema Bundle (`protocol.json`, `operations.json`, `errors.json`)

Every release tag `v<major>.<minor>.<patch>` of this repository ships the specification plus three JSON files that implementations may auto-embed and validate against.

### protocol.json

| Field | Meaning |
| --- | --- |
| `protocol_major`, `protocol_minor`, `spec_patch` | Protocol version components (currently `0`, `2`, `0` → wire `0.2`, Release `v0.2.0`) |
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
| `wire_schemas` | Draft 2020-12 JSON Schemas for all endpoint payloads and wire envelopes (`$defs` + `endpoints`) |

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
- The `signed_bundle` field of discovery (§3) points at exactly these release assets — the `protocol.json` asset (`url` + `sha256`), its detached Ed25519 signature `protocol.json.sig` (`sig_url`), and the release public key (`key_id` = SHA-256 of the PEM bytes, the same value as `PUBLIC_KEY_SHA256.txt`). A Node verifies that bundle with its pinned release key before applying `disabled[]` or `security_advisories[]` from discovery; an unverifiable discovery document MUST NOT change the kill-switch state (§3).

## 14. v0.2 Normative Clarifications (Wire & `std.*` Interoperability)

- **`operation_hash` & `manifest_hash`**: `manifest_hash` is `"sha256:" + lowercase_hex(SHA-256(RFC 8785 JCS(exact_manifest_object_as_sent)))` (no default injection, no stripping unknown fields). `operation_hash` (and `PUT /manifest` response `operations[].hash`) is `"sha256:" + lowercase_hex(SHA-256(RFC 8785 JCS(exact_operation_object_as_sent)))`.
- **HPKE AAD byte-level canonicalization**: LF (`0x0A`) delimited UTF-8 with NO trailing LF. Use uppercase HTTP `method` (`GET`/`PUT`/`POST`), lowercase `@authority` (`host[:non-default-port]`), raw target `path[?query]` with leading `/` (omit `?` when query is empty), unquoted `keyid` and `nonce`, trimmed raw `Node-E2EE` header value, decimal ASCII `status`, and empty string `""` lines when `node-range`/`content-range` are absent.
- **Discovery, pairing & signature edge cases**: `GET /.well-known/suzume-node` does not require `Node-Protocol` and ignores it. Incompatible `protocol_versions` on `POST /pair` returns `426 TRN105`. Pre-reveal `GET /pair/{id}` returns `401 AUT201`; expired `pairing_id` returns `410 AUT206`. Confirmation code JCS uses nonces as unpadded base64url strings and keys as 4-member JWK (`crv`, `kty`, `x`, `y`). `"signature";req;key="sig1"` is omitted on responses to unsigned requests (`POST /pair`). `PUT /keys` uses independent `nonce` values on `sig1` and `sig2` (tracked per `keyid`; an invalid signature returns `401 AUT202`, a replayed nonce on either signature returns `401 AUT203 SIGNATURE_REPLAY`; the response binds `sig1` and is signed by the active `server_key`). `AUT204` retry MUST use a fresh `nonce` and recomputed `created`. Initial `GET /e2ee` before any `PUT` returns `mode: "plaintext"` when Server policy is `off`/`prefer` or `mode: "blocked"` when `require`.
- **Jobs, events & `/content` / `/live` edge cases**: `POST /jobs/{id}/events` rejects batches containing gaps atomically (`409 JOB501`, no partial writes); `model_delta` uses `delta` (do not mix `data` and `delta` on the same event); `result` replay equality uses RFC 8785 JCS. `args.content.direction` is **Server-perspective** (`"download"` = the Server downloads from the Node, Node → Server, used by `std.fs.read`; `"upload"` = the Server uploads to the Node, Server → Node, used by `std.fs.write`) — the same convention as the `const` values in `operations.json` (`std.fs.read` `"download"`, `std.fs.write` `"upload"`). For 0-byte uploads, send `PUT /content` with empty body and `Node-Range: bytes */0` returning `204`. Un-ranged `GET /content` on a file > `chunk_max_bytes` returns `413 TRN103`. `frame_max_bytes` caps the entire E2EE plaintext live frame (`4B BE len + meta JSON + image bytes`). In E2EE live mode, `live_frame_meta.mime_type` MUST be set (`image/jpeg` | `image/png` | `image/webp`). `capture_id` is omitted only from terminal `live: true` job results and remains required per frame in `Node-Frame-Meta`. `POST /requests` returns `201` (new) or `200` (idempotent replay).
- **Normalized coordinates & shell/overlay rules**: For `coord_mode: "normalized"`, map integer/number `n` in `0..1000` to pixel `clamp(floor(n * (size - 1) / 1000), 0, size - 1)` so `n = 1000` never hits `OPS705` (see §12 "Coordinate spaces" for the exact `size` = `rect.width`/`rect.height` and the pixel origin per operation). Exceeding the 60s combined input wait budget returns **`TRN101`** (never `OPS701`). On `std.shell.exec`, `shell: "direct"` runs `command` as executable with `args[]` as trailing arguments; `shell: "auto"` (default) selects `cmd` on Windows and `sh` on POSIX/macOS; `cp932`/`ms932` normalize reported `charset` to `"windows-31j"`. `actor.overlay` defaults to `false`, and a Server MUST NOT send `actor.overlay: true` unless the Node declared `features["std.input.overlay"] = true` (manifest, heartbeat, `std.node.info`). On `std.input.send` and `std.input.send_screen`, when `actor.overlay: true` cannot be shown (or the capability is not declared), locked/secure desktops fail closed with `OPS706` and overlay-less/headless/KVM environments fail closed with `OPS709`.
- **Standalone `wire_schemas`**: `protocol.json`'s `wire_schemas` object is self-contained (all `$ref`s are relative `#/$defs/...`). Validate RFC 3339 UTC timestamps explicitly (regex enforced in `rfc3339_utc` as well as `format: "date-time"`).

- **`x.*` naming**: `x.*` names require at least 4 dot-separated segments (`x.<reverse-domain>.<action>`); `operations.json` `namespace_rules.x_min_segments` is 4 and `protocol.json` `prefixed_name` matches.
- **Forward compatibility**: Consumers MUST ignore unknown JSON fields and MUST NOT compile `operations.json` schemas with `additionalProperties: false`.
- **Byte-length limits**: Caps described as UTF-8 bytes or raw bytes (`type_text` 4096 B, `command` 32 KiB, `cwd` 4 KiB, `clipboard` / `paste` 256 KiB) MUST be enforced on byte length, not Unicode code point count (`maxLength`).
- **Path rules (`std.fs.*`)**: Mount roots are addressed with `"/"` or `"."`. In `path_mode: "native"`, `mount` is forbidden. Windows-specific filename prohibitions (`CON`/`PRN`/`AUX`/`NUL`/`COM1..9`/`LPT1..9`, trailing dots/spaces, ADS `:`, wildcards) apply only to mounts with `path_style: "windows"`. Reject traversal (`..`), control chars, and ambiguous/relative native paths with `OPS701`. `std.fs.write` defaults to `if_mode: "create_only"` (`O_CREAT|O_EXCL`, `OPS714` on collision) when both `if_mode` and `if_match` are omitted; supplying `if_match` without `if_mode` implies `if_mode: "if_match"`; `if_mode: "if_match"` requires `if_match` (forbidden on `create_only`/`overwrite`), and an `if_match` against a non-existent file fails with `412 DAT603`; `overwrite` uses a same-filesystem `0600` temp file + `fsync` + atomic rename, cleaned up on failure/cancel.
- **Filesystem operations (`std.fs.*`) — ranges, pagination, errors, atomicity**: `std.fs.read` slices: `offset` defaults to 0 (at or beyond EOF yields an empty slice, `eof: true`), `length` is clamped to EOF, `max_bytes` truncates the slice to `max_bytes` (`truncated: true`, `eof: false`) without error, and with both `length` and `max_bytes` the slice is `min(length, max_bytes, available)`. Result `size`/`sha256` are the whole file; `slice_offset`/`slice_size`/`eof` describe the returned slice; `args.content` (when present) describes the transferred slice (its `size`/`sha256` are the slice's), and omitting `content` returns metadata only; a directory target is `OPS718`. `std.fs.list` pages contain at most 2000 entries ordered by raw name bytes ascending; `next_cursor` is required when `truncated: true` and absent when `false`; an invalid cursor is `OPS718`; `modified_at` is RFC 3339 UTC. `std.fs.mkdir` with `parents: true` returns `created: false` if the directory already exists; with `parents: false` a missing parent is `OPS716` and an existing target `OPS714`. `std.fs.move` is atomic only within the same mount: src missing is `OPS716`, an existing dst is `OPS714` (only a file dst is replaced by `overwrite`; a directory dst is never replaced), cross-mount/cross-volume is `OPS718`, dst inside src is `OPS701`, and symlinks are moved as links (final component not followed). `std.fs.delete` on a missing target is `OPS716` (never `deleted: false`) and removes a symlink as a link, not its target. `std.fs.stat` includes `sha256` for regular files only.
- **Process privilege & exit code (`std.shell.exec`)**: When `elevated: false` and the Node itself runs elevated, the Node MUST de-escalate to a standard user privilege/identity or fail with `OPS707` (never silently run elevated). Non-zero exit codes report `state: "failed"` with `OPS708` in `result.error` and `exit_code` in `result.output`. `output_encoding` matches case-insensitively and normalizes `cp932` / `ms932` to `windows-31j`.
- **Shell execution details (`std.shell.exec`)**: `shell: "auto"` (default) uses `cmd` on Windows and `sh` on POSIX/macOS; the interpreter actually used is reported in `result.output.shell_used`. `args[]` is valid only with `shell: "direct"` — with any other shell (or with `shell` omitted) the Node rejects the ack with `TRN101`. `env` is added on top of the Node's inherited environment; a `null` value unsets an inherited variable, and on Windows names are case-insensitive (an entry overrides an inherited variable differing only in case). `cwd` must be an absolute native path (relative → `OPS701`); a missing or non-directory `cwd` fails with `OPS717 COMMAND_LAUNCH_FAILED`. `stdin`/`stdin_base64` (NUL allowed in base64; both capped by `json_max_bytes`) are written in full and the child's stdin is then closed (EOF). `output_encoding: "raw"` emits `output` events with `encoding: "base64"` raw bytes and a best-effort `charset`; a named charset or `"utf-8"` transcodes on complete characters before chunking and emits `encoding: "utf8"`, `charset: "utf-8"`, `charset_source: "forced"`. On cancellation (`JOB505`) or timeout (`JOB504`) the Node MUST terminate the whole process tree (POSIX process group; Windows Job Object) and report `state: "failed"` with `JOB504` and `output.timed_out: true` on timeout; on Windows `signal` is `""` and forced termination appears in `exit_code` (e.g. `3221225786` = `0xC000013A`).
- **Desktop, lock separation & input (`std.desktop.*` / `std.input.*`)**: `std.desktop.screenshot` uses `exclusive: "std.desktop.capture"` so `live: true` streams do not block `std.input.send` (`std.desktop.session`). Supports cross-platform `capture_mode` / `actual_capture_mode` (known values `wgc`, `gdi`, `screencapturekit`, `pipewire`, `xshm`, `mediaprojection`, `replaykit`, `v4l2`, `ipmi`, `framebuffer`, plus implementation-defined `^[a-z0-9_.-]+$`; `actual_capture_mode` required in results) and `coord_space` (`physical_virtual_desktop`, `logical_points`, `dp`, `framebuffer`). Enforces max `16384x16384` and `64M` pixels (`OPS713`). `output_schema` branches via `oneOf` (single capture vs `live: true`). `std.desktop.elements` returns `truncated: true` when > 500 elements exist. `std.desktop.window` requires `x`/`y` for `move` and `width`/`height` (`>= 1`) for `resize`. `std.input.send` requires non-empty `window_id` and `capture_id` or `element_id` (`OPS716` when not found in `window_id`, `OPS712` on ambiguous/disabled element). Held keys/mouse buttons MUST be released on error, cancellation, or job completion. Combined wait duration across `wait`, `long_press` (max `30000` ms), `drag`/`swipe`, and `type_keys` delays MUST NOT exceed 60s (`TRN101`). Key names follow `$defs/canonical_key_names` (+ documented aliases in `$defs/key_name`; `OPS709` if unsupported). The Wave 4 normative subsections of §12 (coordinate spaces, capture backends/screenshot options/`capture_id` validation, elements model/window identity, window control, input action/key/scroll/system_action semantics, live stream lifecycle and 429 handling, clipboard sensitivity) apply.
- **Clipboard & security**: `std.clipboard.set` accepts `text` XOR `data_base64` (`oneOf`); `charset` is valid only with `data_base64` (forbidden with `text`); output requires `bytes_written`. `std.clipboard.get` and `paste` MUST respect OS password-manager/concealed clipboard exclusion markers (`ExcludeClipboardContentFromMonitorProcessing`, `org.nspasteboard.ConcealedType`, `x-kde-passwordManagerHint`, `EXTRA_IS_SENSITIVE`): concealed content is never returned — `std.clipboard.get` returns `{text: "", sensitive: true}` without `data_base64`/`charset`.
- **KVM & Model**: `std.kvm.power` supports `on`/`off`/`reset`/`cycle`/`status`, optional `boot_device` (valid only with `on`/`reset`/`cycle`; `off`/`status` → `TRN101`), `force` (restricted to `off`/`reset`/`cycle`), and `state` after the action including `transitioning`; with `force: false` the Node waits at most a 30 s grace period (default 10 s) before returning. `std.model.generate` accepts `messages` (`minItems: 1`) XOR `prompt` (`oneOf`); with `stream: true` the text arrives only in `model_delta` events whose final event carries `finish_reason`, and `result.output` repeats the concatenated text and `finish_reason` (`text: ""` is allowed; cancellation ends with `finish_reason: "cancelled"` and `JOB505`); `result.usage` is a sibling of `result.output`.
- **Supporting schemas in `operations.json`**: `$defs` includes machine-readable schemas for `content_ref` (`args.content`), `manifest_mount`, `manifest_target`, `manifest_doc`, `actor`, `job_event`, `node_event`, `canonical_key_names`, `key_name`, `norm_rect`, `prefixed_name`, `feature_flags`, and `node_limits` (`actor`, `feature_flags`, and `node_limits` mirror `protocol.json`).
- **Error codes & scopes**: `TRN101`, `TRN103`, `TRN106`, `TRN107`, `AUT205`, `AUT207`, `DAT601`, `DAT603`, `SYS801`, and `JOB505` have `scope: "both"`. Added `JOB504` (`JOB_TIMEOUT`), `JOB505` (`JOB_CANCELLED`), `JOB506` (`JOB_EXPIRED`, `http`), `OPS710` (`DIR_NOT_EMPTY`), `OPS711` (`ROOT_DELETE_FORBIDDEN`), `OPS712` (`ELEMENT_AMBIGUOUS`), `OPS713` (`IMAGE_LIMIT_EXCEEDED`), `OPS714` (`ALREADY_EXISTS`), `OPS715` (`OS_ACCESS_DENIED`), `OPS716` (`TARGET_NOT_FOUND`), `OPS717` (`COMMAND_LAUNCH_FAILED`), `OPS718` (`UNSUPPORTED_PARAMETER`), `OPS719` (`ENCODE_TOO_LARGE`), and `DAT606` (`IO_ERROR`, retryable). `JOB502` is named `OPERATION_HASH_MISMATCH` (the code `JOB502` is unchanged; the v0.1.0 name `MANIFEST_HASH_MISMATCH` was misleading). A heartbeat `manifest_hash` mismatch is handled by the Server with `manifest_required` (§6), not by `JOB502`. `http_status` of `result`-scope codes is advisory only (§11).
- **Pairing trust, states & lockout**: the `POST /pair` `201` response is self-signed by the `server_key` in its own body (`keyid` = that key's thumbprint; `"signature";req` omitted); the Node verifies it before use and pins `server_key` only after approval with the human-confirmed confirmation code. `GET /pair/{id}` returns 200 only for `pending` | `approved` | `denied`; `expired` and `discarded` pairings — including commitment/reveal mismatch and 3 mismatched confirmation-code attempts — always return `410 AUT206` (a `reveal` replay with the identical payload is idempotent `204`; a different payload discards the pairing and returns `410 AUT206`). Confirmation codes are the first 5 SHA-256 digest bytes as a big-endian 40-bit value, emitted MSB-first as 8 Crockford Base32 characters (`(v >> (35 - 5*i)) & 0x1F`). Approval is addressed by `(pairing_id, code)` and mismatches are counted per `pairing_id`. `pending_pairing_max` overflow and pairing rate limits return `429 SYS801` with `Retry-After`; queue-full rejections do not count toward IP bans; `pairing: "closed"` blocks only new `POST /pair` (`403 AUT205`) and leaves existing pairings running. After `denied` or `410 AUT206` the Node discards the pairing state and uses a fresh `POST /pair` with a new `node_key` (backoff ≥ 5 s, honoring `Retry-After`).
- **Node lifecycle & key rotation**: a verified `401 AUT201` (revoked or unknown key) requires the Node to stop, delete its stored keys, and re-pair with a new `node_key` → new `node_id`; revoked `node_id`s and key thumbprints are never reused, and there is no in-place key replacement for a lost key (revoke + re-pair). `next_server_key` is trusted only when received inside a response signed by the current `server_key`; the Node accepts either key and promotes `next_server_key` when a response arrives signed by it. The `e2ee_key` rotation grace period is 300 seconds.
- **Jobs, exclusive locks & approvals (Wave 3)**: the `exclusive` lock key is `(exclusive group, target_id ?? null)`; the Server is authoritative (it does not deliver a contended job and keeps it queued) and the Node rejects a contended ack with `JOB503`; `live: true` holds `std.desktop.capture` for the whole stream; the 30 s idle lease is reset only by activity of the lock-holding job (its `events`, `/content` chunks, `/live` frames — never heartbeats) and expiry releases the lock and marks the job `unknown`. `ack_within_sec` (1..300) runs from delivery, the Server does not redispatch before it expires, a late ack is `409 JOB506 JOB_EXPIRED`, a cancelled job's ack is `409 JOB505 JOB_CANCELLED` (cancel wins over ack), and `timeout_sec` (1..86400) counts execution only. `wait` is a common long-poll parameter (§2). `result.truncated` is Node-reported (events not sent by the Node) while Server head-drop is `server_truncated`; a result whose `last_seq` exceeds the events received is rejected with `409 JOB501`; events beyond an accepted `last_seq` are rejected with `409 JOB501`. Terminal-state errors: `failed` requires `error` (`JOB504` + `output.timed_out` on timeout), `cancelled` requires `error.code = JOB505`, `unknown` omits `error`. `type: "approval"` requests require `options` (at least one allow and one reject) and must omit `input_schema`; `type: "input"` requires `input_schema` and forbids `options`; the allow-option deny-by-default rule applies to approvals only; `DELETE` on a terminal request is an idempotent `204`.
- **Heartbeat, manifest & node info**: `heartbeat` carries optional `software`, `platform`, `elevated`, `features{}`, `limits{}`, `targets[]`; `metrics.cpu_percent` is 0..100 and `mem_used`/`mem_total` are bytes. `manifest_required: true` obliges an immediate full `PUT /manifest` (no jobs until sent); approval status is polled via `GET /manifest`. Manifest `mounts[]` fields follow §7 (`access` is `ro` | `rw` — `append` removed; `allowed_mime` default `["*/*"]`; `backend` default `local`; `max_file_bytes` → `OPS719`; `supports_if_match` false → `OPS718`; `supports_symlinks` false → `OPS702`), overlapping mounts resolve by longest segment-wise prefix; `targets[].operations[]`/`mounts[]` narrow a target and targets report availability via heartbeat `targets[]` (`SYS804` when offline); `manifest_operation.resources[].type` uses the standard vocabulary `path`, `process`, `screen`, `input`, `clipboard`, `device`, `model`, `network` (custom values use the 3-prefix naming rule). `std.node.ping` `time` uses the `rfc3339_utc` pattern; `std.node.info` adds optional `elevated`, `session_id`, `dpi_awareness`, `capture_backends[]`, `features{}`, `limits{}`.
- **Wave 4 desktop, live, input & clipboard**: coordinate spaces are normative in §12: `std.input.send` pixel `x/y` are relative to the target capture `rect` origin; `std.input.send_screen` pixel `x/y` are absolute in the capture's `coord_space`; `monitor:<n>` refers to `std.desktop.monitors[].index`; normalized maps onto `rect.width/rect.height` (never the scaled image); normalized values may be fractional (`input_action` coordinate fields are `number`). `capture_mode`/`actual_capture_mode` accept known values plus `^[a-z0-9_.-]+$` implementation-defined names, `actual_capture_mode` is required in single-capture results and live frame meta, and `capture_fallback_reason` has a recommended vocabulary (`wgc_unsupported`, `wgc_denied`, `wgc_timeout`, ...). Screenshot option semantics: explicit `format` (default `png`) is strict (no silent fallback; `format: "auto"` allows Node choice), `quality` applies to jpeg/webp only, `webp` is optional (`OPS718`), `max_width` preserves aspect ratio with a high-quality filter, `max_bytes` with explicit format → `OPS719`. `capture_id` invalidation is validated at input time against the captured rect; 60 s is advisory, 300 s is the maximum. Elements gain `parent_id`/`depth`, unique `id` per response, `role` vocabulary, `role` exact case-insensitive and `name` substring filters, empty result 200, disabled listed `enabled:false`, `capture_id` echo and `coord_space`. Windows gain `pid`/`created_at`, `move`/`resize` virtual-desktop physical pixels of the outer frame, `force` only on `close` (`force: true` terminates the process), and `state` = state after the action. `element_id` fills omitted coordinates with the element center (schema relaxed; `move`/drag without `element_id` require coordinates; `click` without coordinates uses the current pointer; element resolved within `window_id`). `canonical_key_names` is canonical-only with numpad/lock/printscreen/pause/menu keys and `key_name` carries aliases; `key` is single-key only. `scroll` signs/units/pointer positioning are defined; `system_action` has a platform support matrix (`ctrl_alt_del` unsupported everywhere). Live: `fps` default 5, `max_frames` optional, `Node-Frame-Seq` starts at 1, cancellation via `/jobs`/`/events`, `stopped_reason` ↔ result state rules, plaintext `Node-Frame-Meta` capped at 16 KiB, `429 SYS801` mid-stream honors `Retry-After` or ends with `SYS801`. Clipboard: concealed content returns `{text: "", sensitive: true}`, `truncated` MUST be true when cut, `charset` only with `data_base64`, `std.clipboard.set` requires `bytes_written`, `paste` restore rules defined.
- **Model generation streaming & KVM power (Wave 5)**: `std.model.generate` with `stream: true` sends text only in `model_delta` events (final event carries `finish_reason`, nothing follows it), and `result.output.text` equals the concatenation of all `delta` values in `seq` order with `result.output.finish_reason` equal to that finish_reason; `text: ""` is valid (no `minLength`); a cancelled stream ends `state: "cancelled"` + `JOB505` with `finish_reason: "cancelled"` and the partial text sent so far. `std.kvm.power` lists all five actions including `cycle`; `boot_device` applies only to `on`/`reset`/`cycle` (`TRN101` for `off`/`status`); `force: false` waits a bounded grace period (default 10 s, max 30 s); the result `state` is post-action (`transitioning` while still changing — poll with `status`).

## 15. Interoperability & Conformance Checklist (Independent Implementations)

To ensure two independent codebases reading only this specification interoperate cleanly without out-of-band assumptions, both MUST satisfy:

- **JWK thumbprint (`keyid` / `kid`)**: Compute RFC 7638 SHA-256 thumbprint over the exact UTF-8 JSON object with lexicographically sorted required members and no whitespace: `{"crv":"P-256","kty":"EC","x":"...","y":"..."}`. Encode unpadded base64url. Note that signing `keyid` hashes the signing key while `Node-E2EE` `kid` hashes the recipient `e2ee_key`.
- **Dual-signature key rotation (`PUT /node/v0/keys`)**: Send both `sig1` (old `node_key`) and `sig2` (new `node_key`) in `Signature-Input` and `Signature` covering the same request components (`@method`, `@authority`, `@path`, `@query`, `content-digest`, `content-type`, `node-protocol`, `node-e2ee` when present).
- **Timestamp validation**: Validate RFC 3339 UTC `date-time` strings explicitly (do not rely on validators that skip `format: "date-time"` by default).
- **POSIX/macOS privilege de-escalation (`std.shell.exec`)**: When `elevated: false` and the Node runs as root/UID 0, it MUST drop privileges to an explicit non-root target user (e.g., configured `run_as_user` or session UID/GID) via `setgroups`/`setgid`/`setuid` before `exec`, or fail with `OPS707`. Never silently run elevated.
- **`capture_id` TTL & invalidation (`std.desktop.screenshot`)**: Node MUST invalidate `capture_id` on window/monitor resize, move, DPI change, foreground-window change away from or into the target window, secure-desktop transition, stop/disconnect, or TTL expiry (60 s recommended/advisory, 300 s maximum MUST; Node-enforced and not reported in the result). The Node validates geometry at input time against the captured `rect` (polling or event subscriptions; `WM_DPICHANGED`/foreground-window/display-topology/session events are examples, not required). Subsequent input referencing an invalidated, expired or unknown `capture_id` MUST return `409 OPS703`. `capture_id` stays usable for multiple input calls until invalidated.
- **Actor overlay capability & fail-closed (`std.input.send` / `std.input.send_screen`)**: `actor.overlay` defaults to `false`; a Server MUST NOT send `actor.overlay: true` unless the Node declared `features["std.input.overlay"] = true` (manifest `features{}`, heartbeat `features`, `std.node.info` `features`). When `actor.overlay: true` arrives and the indicator cannot be shown (headless session, overlay capability absent/false, or KVM path without overlay support), the Node MUST fail closed with `OPS709`; on a locked/secure desktop it fails closed with `OPS706`. It MUST NOT silently inject unindicated input.
- **Response signature verification**: The Node MUST verify every Server response signature against a pinned `server_key` `keyid`, reject `created` outside ±60s (except on the `AUT204` response), reject replayed response `nonce` values per Server `keyid` within the replay window, and verify the `"signature";req;key="sig1"` binding to the request.
- **Discovery trust**: Discovery security fields (`disabled[]`, `security_advisories[]`, `sig_algs[]`, `e2ee_suites[]`, `transports[]`, `experimental_features{}`) MUST be confirmed against the signed bundle in `signed_bundle` with the pinned release key; an unverifiable discovery document MUST NOT change the kill-switch state (fail closed or keep the last verified `disabled[]`).
- **Pairing response verification & lifecycle**: verify the `POST /pair` 201 response against the `server_key` in its body before using it; pin `server_key` only after the human-confirmed confirmation code over that exact key; treat `denied` and `410 AUT206` as terminal for that `pairing_id`; on a verified `401 AUT201` stop, wipe keys and re-pair with a new `node_id`; accept and promote `next_server_key` only as received in a signed response.
- **Manifest & capability reporting**: send `software`/`platform` in heartbeats, honor `manifest_required: true` with an immediate full `PUT /manifest`, poll `GET /manifest` for approval status, declare `features{}` (including `std.input.overlay` overlay readiness) and `limits{}`, and implement the §7 mount semantics (`ro`/`rw`, `allowed_mime`, `max_file_bytes`, `supports_if_match`, `supports_symlinks`, longest-prefix mount resolution) and target/resource scoping.
- **Jobs, content & approvals**: honor the `?wait=` long-poll parameter on `/pair/{id}`, `/jobs`, and `/requests/{id}`; measure `ack_within_sec` from delivery and enforce `timeout_sec` on execution only; apply the exclusive lock key `(group, target_id ?? null)` with the Server refusing to deliver contended jobs and the Node rejecting a contended ack with `JOB503`; reset the 30 s lock lease only on activity of the lock-holding job; treat `result.truncated` as Node-reported events and Server head-drop as `server_truncated`; reject a result with `last_seq` beyond the contiguous events (`409 JOB501`); report `cancelled` with `JOB505`, timeout as `failed` with `JOB504` + `output.timed_out`, and `unknown` without `error`; send `options` only for `type: "approval"` (at least one allow and one reject option) and `input_schema` only for `type: "input"`.
- **Wire schema validation**: Validate endpoint payloads against `protocol.json` `wire_schemas.endpoints` (Draft 2020-12) while ignoring unknown JSON fields for forward compatibility.
- **Desktop, live, input & clipboard (Wave 4)**: implement the §12 Wave 4 subsections — pixel coordinates relative to the capture `rect` for `std.input.send` and absolute in `coord_space` for `std.input.send_screen`; normalized mapping onto `rect.width/rect.height`; `actual_capture_mode` required and `capture_fallback_reason` vocabulary; screenshot `format` strictness (`auto` optional), `quality` for jpeg/webp, `max_width` aspect-preserving, `max_bytes` → `OPS719`; element `id` uniqueness, `parent_id`/`depth`, `role`/`name` filter rules and empty result 200; `pid`/`created_at` window identity; `force` only on `window` `close` and post-action `state`; `element_id` center fill resolved within `window_id`; canonical keys + `key_name` aliases (numpad/locks/printscreen/pause/menu); `scroll` sign/notch/pointer rules; `system_action` unsupported → `OPS709`; live defaults (`fps` 5, `max_frames` unlimited when omitted), seq from 1, cancellation polling, `stopped_reason` ↔ result state, 16 KiB plaintext `Node-Frame-Meta`, `429 SYS801` handling; clipboard concealed → `{text: "", sensitive: true}`, `truncated` MUST when cut, `charset` only with `data_base64`, `bytes_written` required; combined input wait > 60 s → `TRN101`.
- **Model generation streaming & KVM power (Wave 5)**: with `stream: true` emit text only in `model_delta` events, put `finish_reason` on the final `model_delta` and mirror the concatenated text and `finish_reason` into `result.output`; accept empty `text`; on cancellation stop, report `JOB505` + `finish_reason: "cancelled"` with partial text. For `std.kvm.power` accept `boot_device` only with `on`/`reset`/`cycle` (else `TRN101`), bound the `force: false` grace wait (default 10 s, max 30 s), and report the post-action `state` including `transitioning`.


## 16. Reserved for Post-v0.2

- `/node/v0/streams` (WebRTC audio/video P2P with Server relay fallback)
- WebSocket transport binding
- Generic `io` binary duplex channel
- Hardware-specific real-time verification matrix (Windows WGC `captureHook`, DPAPI, UAC, multi-monitor, installer)
