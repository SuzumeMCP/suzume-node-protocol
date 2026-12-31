<p align="center">
  <img src="https://raw.githubusercontent.com/SuzumeMCP/.github/main/assets/suzumemcp-banner.png" width="100%" alt="SuzumeMCP" />
</p>

# Suzume Node Protocol

<p align="center"><b>📜 Official Node ⇔ Server protocol specification &amp; machine-readable schema bundle for SuzumeMCP</b></p>

<p align="center">
  <a href="https://suzumemcp.dttjp.com">🌐 Official site</a> ・
  <a href="https://github.com/SuzumeMCP">♡ GitHub Organization</a> ・
  <a href="https://github.com/SuzumeMCP/suzumemcp/releases">🎁 Releases</a> ・
  <a href="https://github.com/SuzumeMCP/nodes">🧩 Nodes</a> ・
  <a href="https://github.com/SuzumeMCP/consoles">🖥️ Consoles</a>
</p>

<p align="center">
  <b>English</b> ・ <a href="README.ja.md">日本語</a>
</p>

> 📜 **Suzume Node Protocol** is an open, outbound-only protocol that lets any device or service—desktops, phones, KVM appliances, local LLMs, or microcontroller bridges—connect securely to a SuzumeMCP Server and advertise composable capabilities.
>
> Release **`v0.2.0`** (wire header `Node-Protocol: 0.2`, base path `/node/v0`).

## ✨ What is Suzume Node Protocol?

- 🐤 **Outbound only** — every connection goes from Node to Server; a Node never opens listening ports.
- 🧩 **Composable, no node types** — no `node_type` enum. Every Node uses the same transport and declares the `operations[]` it can perform.
- 🪪 **Signed everything** — RFC 9421 HTTP Message Signatures + RFC 9530 `Content-Digest`, with optional HPKE (RFC 9180) end-to-end encryption.
- 🌸 **Three prefixes only** — `std.<domain>.<action>` (official stable), `dev.<domain>.<action>` (experimental, default OFF), `x.<reverse-domain>.<action>` (third-party, no central registry assignment needed; `x.local.*` is local-only).
- 🛟 **Security > Compatibility** — urgent vulnerabilities can be disabled immediately in a patch release via the pinpoint `disabled[]` kill-switch (`AUT205` default-deny) plus a public `SNP-SA-...` advisory.
- 🗂️ **Lossless text handling** — two-layer character encoding keeps Shift-JIS / CP932 (`windows-31j`) / EUC-JP / ISO-2022-JP and arbitrary bytes intact end-to-end.

## 🏷️ Versioning at a glance

| Surface | Format | This release |
| :--- | :--- | :--- |
| URL base path | `/node/v{major}` | `/node/v0` |
| Wire header | `Node-Protocol: {major}.{minor}` | `Node-Protocol: 0.2` |
| Spec tag / Release | `v{major}.{minor}.{patch}` | `v0.2.0` |

- 🔒 Same-major minors are **backward-compatible** (features added, deprecations marked, deprecated features stay alive).
- 💥 Breaking changes require a **new major** (e.g. `/node/v1`). Patch releases cover typos, clarifications, translations, or urgent security disables without changing wire compatibility.
- 🧪 Unstable and experimental surfaces (`/node/unstable`, `experimental_features`, `dev.*` operations) are clearly distinguished from the stable `v0.2.0` line and may change incompatibly.
- 🛠️ Software versions of `suzume-node` / `suzume-server` are **independent** of the protocol version; one binary may serve multiple protocol majors at once.

## 🧭 Specification & schema files

| File | Description |
| :--- | :--- |
| 📜 [`SPEC.md`](SPEC.md) | **English specification** (normative), release `v0.2.0` |
| 📖 [`SPEC.ja.md`](SPEC.ja.md) | **Japanese specification** (companion translation) |
| 🧭 [`protocol.json`](protocol.json) | Protocol version, base path template, transports, signature algorithms, E2EE suites, default limits, `disabled[]` kill-switch and `security_advisories[]` |
| 🧩 [`operations.json`](operations.json) | All standard `std.*` operations with `status`, `since`, `risk`, `exclusive`, `idempotent`, `cancellable`, summaries and JSON Schemas |
| ⚠️ [`errors.json`](errors.json) | Structured `ABC123` error catalog (`scope`, `http_status`, `retryable`, `deprecated`, EN/JA descriptions — no wire `message` fields) |

## 🔄 Machine-readable bundle & safe auto-sync

- ✍️ Releases are signed with **Ed25519** and published with **`SHA256SUMS.txt`** so implementations can verify updates.
- 🤖 **Auto-sync is limited**: only non-breaking minor/patch releases **within the same protocol major** plus `disabled[]` kill-switch updates. It must **never auto-jump to a new major**, and must never auto-sync pre-release / draft builds.
- 📡 External changes are advertised in two places only: pre-connection via `GET /.well-known/suzume-node` (`protocol_versions[]`, `transports[]`, `sig_algs[]`, `e2ee_suites[]`, `experimental_features{}`, `disabled[]`, `security_advisories[]`, `signed_bundle`) and post-connection via `heartbeat` flags (`security_reload: true`, `protocol_reload: true`). The unsigned discovery fields are confirmed against the Ed25519-signed release bundle referenced by `signed_bundle`.

## 🔗 Related repositories

- 🏠 Umbrella & overview: [`SuzumeMCP/suzumemcp`](https://github.com/SuzumeMCP/suzumemcp)
- 🖥️ Server: [`SuzumeMCP/server`](https://github.com/SuzumeMCP/server) · [`server/docs/`](https://github.com/SuzumeMCP/server/tree/main/docs)
- 🧩 Nodes catalog: [`SuzumeMCP/nodes`](https://github.com/SuzumeMCP/nodes)
- 🎛️ Consoles: [`SuzumeMCP/consoles`](https://github.com/SuzumeMCP/consoles)
- 🌐 Official site: <https://suzumemcp.dttjp.com>
- 🎁 Releases: <https://github.com/SuzumeMCP/suzumemcp/releases>
---

## 🐦 About SuzumeMCP

**SuzumeMCP** is an open-source, self-hosted MCP (Model Context Protocol) ecosystem — *MCP, from any device.* It brings together a single **Server**, the outbound-only **Suzume Node Protocol** (`v0.2.0`), the administrative **consoles**, and a catalog of **Nodes** that let any device or service join a Server safely.

### 🏠 Repositories

| Repository | Role |
| :--- | :--- |
| [`SuzumeMCP/.github`](https://github.com/SuzumeMCP/.github) | Organization profile and shared community health files (Issue / PR templates, security policy, contribution guide) |
| [`SuzumeMCP/server`](https://github.com/SuzumeMCP/server) | SuzumeMCP Server — Go engine, four Profiles (MCP / Admin / API / Board), and the specifications in `docs/` |
| [`SuzumeMCP/suzume-node-protocol`](https://github.com/SuzumeMCP/suzume-node-protocol) | Official Suzume Node Protocol specification and machine-readable schema bundle (`v0.2.0`) |
| [`SuzumeMCP/nodes`](https://github.com/SuzumeMCP/nodes) | Catalog registry of official and community Nodes (`registry.json`) |
| [`SuzumeMCP/consoles`](https://github.com/SuzumeMCP/consoles) | Catalog of the administrative consoles — `console-web` and `console-cli` |
| [`SuzumeMCP/console-web`](https://github.com/SuzumeMCP/console-web) | Administrator WebUI / PWA (Admin Profile) |
| [`SuzumeMCP/console-cli`](https://github.com/SuzumeMCP/console-cli) | `suzumectl` — GUI-free administrator CLI with cross-OS builds |
| [`SuzumeMCP/suzumemcp`](https://github.com/SuzumeMCP/suzumemcp) | Umbrella repository: overview, architecture spec, API Single Source of Truth, and integrated Stable / PreRelease releases |
| [`SuzumeMCP/suzumemcp.github.io`](https://github.com/SuzumeMCP/suzumemcp.github.io) | Landing page, documentation site, and auto-update JSON (`/update/stable.json`, `/update/prerelease.json`) |
| [`SuzumeMCP/apt`](https://github.com/SuzumeMCP/apt) | APT repository metadata and public key for Debian / Ubuntu (`/apt/`) |
| [`SuzumeMCP/rpm`](https://github.com/SuzumeMCP/rpm) | DNF/RPM repository metadata and public key for Fedora / RHEL (`/rpm/`) |

### 🌐 Distribution & documents

- Official site: <https://suzumemcp.dttjp.com> · Organization: <https://github.com/SuzumeMCP>
- Releases: <https://github.com/SuzumeMCP/suzumemcp/releases>
- Auto-update JSON: `https://suzumemcp.dttjp.com/update/stable.json`, `https://suzumemcp.dttjp.com/update/prerelease.json`
- Package repositories: `https://suzumemcp.dttjp.com/apt/` (APT), `https://suzumemcp.dttjp.com/rpm/` (DNF/RPM)
- Shared conventions: [`REPOSITORY_LAYOUT.md`](https://github.com/SuzumeMCP/.github/blob/main/docs/REPOSITORY_LAYOUT.md) · [`CONVENTIONS.md`](https://github.com/SuzumeMCP/.github/blob/main/docs/CONVENTIONS.md)

### 🤝 Contributing

- [Contributing guide](https://github.com/SuzumeMCP/.github/blob/main/CONTRIBUTING.md) (Apache License 2.0 + DCO sign-off)
- [Support](https://github.com/SuzumeMCP/.github/blob/main/SUPPORT.md) · [Security policy](https://github.com/SuzumeMCP/.github/blob/main/SECURITY.md) · [Code of Conduct](https://github.com/SuzumeMCP/.github/blob/main/CODE_OF_CONDUCT.md)

## 🐤 Self-hosted only

SuzumeMCP is **self-hosted software**. There is **no official cloud, hosted, or managed SaaS edition** of SuzumeMCP, and the SuzumeMCP Organization does not operate or endorse any third-party hosted service that uses the SuzumeMCP name.

- ✅ Running SuzumeMCP on your own servers, modifying it, embedding it in your own products, or offering it to your own customers or employees is welcome under the Apache License 2.0 — including use by reputable companies.
- ⚠️ If you run a service based on SuzumeMCP, do not present it as an official SuzumeMCP service or imply endorsement, partnership, or affiliation.
- 🚫 Under **Apache License 2.0 Section 6**, the "SuzumeMCP" name, wordmark, and logos may not be used in the name, domain, or branding of a hosted service, or in claims of official endorsement / affiliation, without prior written permission. See [NOTICE](NOTICE).

## 📜 License

**Apache License 2.0** — Copyright 2026 SuzumeMCP Contributors. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
