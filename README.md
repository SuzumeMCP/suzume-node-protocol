<p align="center">
  <img src="https://raw.githubusercontent.com/SuzumeMCP/.github/main/assets/suzumemcp-banner.png" width="100%" alt="SuzumeMCP" />
</p>

<h1 align="center">SuzumeMCP</h1>
<p align="center"><b>📜 suzume-node-protocol — Official Suzume Node Protocol specification &amp; machine-readable schema bundle</b></p>

<p align="center">
  <a href="https://suzumemcp.dttjp.com">🌐 Official site</a> ・
  <a href="https://github.com/SuzumeMCP">♡ GitHub Organization</a> ・
  <a href="https://github.com/SuzumeMCP/suzumemcp/releases">🎁 Releases</a> ・
  <a href="https://github.com/SuzumeMCP/plugins">🧸 Plugins</a>
</p>

<p align="center">
  <b>English</b> ・ <a href="README.ja.md">日本語</a>
</p>

> 📜 This is the home of **Suzume Node Protocol** — the official, open Node ⇔ Server protocol specification for SuzumeMCP, plus its machine-readable schema bundle (`protocol.json` / `operations.json` / `errors.json`).
>
> ✨ *MCP, from any device.* — **v0.1.0** official spec (wire `0.1`, `/node/v0`), ready to flutter ♪

> 🚧 **SuzumeMCP is self-hosted only.** There is NO official cloud, hosted, or SaaS edition. See the "Self-hosted only" section below and [NOTICE](NOTICE) for the trademark terms.

## 🧭 Quick navigation

| Document | What's inside |
| :--- | :--- |
| 📜 [`SPEC.md`](SPEC.md) | **English specification** (normative), release `v0.1.0` |
| 📖 [`SPEC.ja.md`](SPEC.ja.md) | **日本語版仕様**（併設版） |
| 🧭 [`protocol.json`](protocol.json) | Protocol version, base path template, transports, signature algorithms, E2EE suites, default limits, `disabled[]` kill-switch and `security_advisories[]` |
| 🧩 [`operations.json`](operations.json) | All standard `std.*` operations with `status`, `since`, `risk`, `exclusive`, `idempotent`, `cancellable`, summaries and JSON Schemas |
| ⚠️ [`errors.json`](errors.json) | Structured `ABC123` error catalog (`scope`, `http_status`, `retryable`, `deprecated`, EN/JA descriptions — no wire `message` fields) |
| 📄 [`LICENSE`](LICENSE) | Apache License 2.0 (verbatim official English text) |
| 🏷️ [`NOTICE`](NOTICE) | Copyright notice and the Apache 2.0 §6 trademark / no-official-hosted-service notice |

## ✨ What is Suzume Node Protocol?

- 🐤 **Outbound only** — every connection goes from Node to Server; a Node never opens listening ports.
- 🧩 **Composable, no node types** — no `node_type` enum. Every Node uses the same transport and declares the `operations[]` it can perform.
- 🪪 **Signed everything** — RFC 9421 HTTP Message Signatures + RFC 9530 `Content-Digest`, with optional HPKE (RFC 9180) E2EE.
- 🌸 **Three prefixes only** — `std.<domain>.<action>` (official stable), `dev.<domain>.<action>` (experimental, default OFF), `x.<reverse-domain>.<action>` (third-party, no central registry assignment needed; `x.local.*` is local-only).
- 🛟 **Security > Compatibility** — urgent vulnerabilities can be disabled immediately in a patch release via the pinpoint `disabled[]` kill-switch (`AUT205` default-deny) plus a public `SNP-SA-...` advisory.
- 🗂️ **Lossless text handling** — two-layer character encoding keeps Shift-JIS / CP932 (`windows-31j`) / EUC-JP / ISO-2022-JP and arbitrary bytes intact end-to-end.

## 🏷️ Versioning at a glance

| Surface | Format | This release |
| :--- | :--- | :--- |
| URL base path | `/node/v<major>` | `/node/v0` |
| Wire header | `Node-Protocol: <major>.<minor>` | `Node-Protocol: 0.1` |
| Spec tag / Release | `v<major>.<minor>.<patch>` | `v0.1.0` |

- 🔒 Same-major minors are **backward-compatible** (features added, deprecations marked, deprecated features stay alive).
- 💥 Breaking changes require a **new major** (e.g. `/node/v1`). Patch releases cover typos, clarifications, translations, or urgent security disables without changing wire compatibility.
- 🧪 Pre-release / dev builds (`0.1-alpha.1`, `0.1-draft`, `/node/unstable`, `experimental_features`) are clearly distinguished and may change incompatibly.
- 🛠️ Software versions of `suzume-node` / `suzume-server` are **independent** of the protocol version; one binary may serve multiple protocol majors at once.

## 🔄 Machine-readable bundle & safe auto-sync

- 🧭 **`protocol.json`** — `protocol_major` / `protocol_minor` / `spec_patch`, `schema_version`, `release_status`, `base_path_template`, `transports[]`, `sig_algs[]`, `e2ee_suites[]`, `default_limits`, `disabled[]`, `security_advisories[]`, and `distribution_signature_note`.
- 🧩 **`operations.json`** — every standard `std.*` operation with full input/output JSON Schemas.
- ⚠️ **`errors.json`** — every `ABC123` code with `scope` (`http` | `result` | `both`); localized strings live in client dictionaries, not on the wire.
- ✍️ Releases are intended to be signed with **Ed25519** and published with **`SHA256SUMS.txt`** so implementations can verify updates.
- 🤖 **Auto-sync is limited**: only non-breaking minor/patch releases **within the same protocol major** plus `disabled[]` kill-switch updates. It must **never auto-jump to a new major**, and must never auto-sync pre-release / draft builds.
- 📡 External changes are advertised in two places only: pre-connection via `GET /.well-known/suzume-node` (`protocol_versions[]`, `transports[]`, `sig_algs[]`, `e2ee_suites[]`, `experimental_features{}`, `disabled[]`) and post-connection via `heartbeat` flags (`security_reload: true`, `protocol_reload: true`).

## 🔗 Related links

- 🏠 Overview & specs: <https://github.com/SuzumeMCP/suzumemcp>
- 📚 Confirmed architecture spec: <https://github.com/SuzumeMCP/suzumemcp/blob/main/docs/architecture.md>
- 💎 Core engine: <https://github.com/SuzumeMCP/core>
- 🫧 WebUI client: <https://github.com/SuzumeMCP/web>
- 🧸 Plugin registry: <https://github.com/SuzumeMCP/plugins>
- 🌐 Official site: <https://suzumemcp.dttjp.com>

## 🐤 Self-hosted only

SuzumeMCP is **self-hosted software**. There is **no official cloud, hosted, or managed SaaS edition** of SuzumeMCP, and the SuzumeMCP Organization does not operate or endorse any third-party hosted service that uses the SuzumeMCP name.

- ✅ Running SuzumeMCP on your own servers, modifying it, embedding it in your own products, or offering it to your own customers or employees is welcome under the Apache License 2.0 — including use by reputable companies.
- ⚠️ If you run a service based on SuzumeMCP, do not present it as an official SuzumeMCP service or imply endorsement, partnership, or affiliation.
- 🚫 Under **Apache License 2.0 Section 6**, the "SuzumeMCP" name, wordmark, and logos may not be used in the name, domain, or branding of a hosted service, or in claims of official endorsement / affiliation, without prior written permission. See [NOTICE](NOTICE).

## 🤝 Contributing

- [Contributing guide](https://github.com/SuzumeMCP/.github/blob/main/CONTRIBUTING.md)
- [Support](https://github.com/SuzumeMCP/.github/blob/main/SUPPORT.md)
- [Security policy](https://github.com/SuzumeMCP/.github/blob/main/SECURITY.md) (report vulnerabilities privately, not in Issues)
- [Code of Conduct](https://github.com/SuzumeMCP/.github/blob/main/CODE_OF_CONDUCT.md)

## 📜 License

**Apache License 2.0** — Copyright 2026 SuzumeMCP Contributors. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
