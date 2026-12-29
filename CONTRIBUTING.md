# Contributing to Suzume Node Protocol

<p align="center">
  <a href="#english">English</a> ・ <a href="#日本語">日本語</a>
</p>

This repository holds the official Suzume Node Protocol specification and its
machine-readable bundle. Implementation bugs in the SuzumeMCP Server/Node belong
in the implementation repositories, not here — use the contact links shown when
opening an issue.

## English

### Branch model

| Branch | Purpose |
| :--- | :--- |
| `main` | Latest stable released specification. Release tags `v*` live here. Protected — open a PR instead of pushing directly. |
| `dev` | Integration branch for the next release. Target normal PRs here. |

### Change and release flow

```text
Normal release:
  dev → release/vX.Y.0 PR → main → tag vX.Y.0

Urgent patch / SNP-SA-... kill-switch:
  main → hotfix/vX.Y.Z PR → main → tag vX.Y.Z → back-merge main into dev
```

- Normal specification changes, clarifications, and `dev.*` proposals target `dev`.
- Only urgent patches and `SNP-SA-...` security kill-switch updates target `main`
  via a `hotfix/*` branch.
- Every PR to `main` or `dev` must pass the required `validate` check and the
  `pr-title` check.

### Pull requests

- Use a Conventional Commits PR title: `type(scope): description`, where `type`
  is one of `spec`, `feat`, `fix`, `docs`, `ci`, `build`, `chore`, `refactor`,
  `test`, `perf`, `style`, or `revert`. Scope is optional.
- For a breaking change, add `!` before the colon and describe the break with a
  `BREAKING CHANGE:` footer in the PR body.
- Use the pull request template checklist. In particular, keep
  [`SPEC.md`](SPEC.md) and [`SPEC.ja.md`](SPEC.ja.md) in sync, and update
  [`protocol.json`](protocol.json), [`operations.json`](operations.json), and
  [`errors.json`](errors.json) consistently.
- Never reuse an error code, and never add `message` or `message_ja` keys to
  [`errors.json`](errors.json). Deprecations and `disabled[]` entries must include
  a migration path or security advisory reference.

### Local validation

```bash
python3 -m pip install 'jsonschema>=4,<5'
python3 scripts/validate.py
```

The `validate` workflow runs the same script on `main`, `dev`, and pull requests.

### Signed releases

Pushing a tag matching `v*` (or manually running the `release` workflow for an
existing tag) runs `.github/workflows/release.yml`. It validates the bundle,
checks that the tag matches the version in [`protocol.json`](protocol.json),
builds the `dist/` release assets, writes `PUBLIC_KEY_SHA256.txt` (the SHA-256
of the release public key) and `SHA256SUMS.txt`, and — when the `release`
environment secret is configured — creates a detached Ed25519 signature
(`.sig`) for **every bundled asset** (`SPEC.md`, `SPEC.ja.md`, `protocol.json`,
`operations.json`, `errors.json`, `LICENSE`, `NOTICE`, `PUBLIC_KEY_SHA256.txt`,
and `SHA256SUMS.txt`) using OpenSSL 3.

The release public key is committed to the repository at
[`keys/Suzume-Node-Protocol.pub.pem`](keys/Suzume-Node-Protocol.pub.pem) and is
**not** attached as a Release asset. Releases link to it at
`https://github.com/SuzumeMCP/suzume-node-protocol/blob/<tag>/keys/Suzume-Node-Protocol.pub.pem`
and print its SHA-256 in the Release notes so it can be verified before use.

To enable signed releases, add an environment secret named exactly
**`RELEASE_ED25519_PRIVATE_KEY`** containing a PEM-encoded Ed25519 private key
to the `release` environment (Settings → Environments → release → Environment
secrets → Add secret). The `release` environment only allows deployments from
`v*` tags. The private key must match the committed public key
(`keys/Suzume-Node-Protocol.pub.pem`); the workflow refuses to publish
signatures otherwise. For example:

```bash
openssl genpkey -algorithm ED25519 -out release-ed25519.pem
openssl pkey -in release-ed25519.pem -pubout -out keys/Suzume-Node-Protocol.pub.pem
```

Never commit the private key. If the secret is not configured, the release
workflow still succeeds with a warning annotation and publishes unsigned assets
so the workflow is ready as soon as the key is added.

Pre-release tags containing `-` (for example `v0.2.0-rc.1`) are marked as
pre-releases automatically.

## 日本語

このリポジトリは Suzume Node Protocol の公式仕様と機械可読バンドルを管理します。
SuzumeMCP の Server／Node 実装の不具合は実装側のリポジトリへ報告し、Issue 作成画面の
連絡先リンクから移動してください。

### ブランチ構成

| ブランチ | 役割 |
| :--- | :--- |
| `main` | 最新の安定リリース仕様。リリースタグ `v*` はここに付きます。保護されているため直接 push せず PR を作成してください。 |
| `dev` | 次のリリースに向けた統合ブランチ。通常の変更はここへ PR を出します。 |

### 変更・リリースの流れ

```text
通常リリース:
  dev → release/vX.Y.0 PR → main → tag vX.Y.0

緊急パッチ / SNP-SA-... キルスイッチ:
  main → hotfix/vX.Y.Z PR → main → tag vX.Y.Z → main を dev へバックマージ
```

- 通常の仕様変更・明確化・`dev.*` 提案は `dev` を対象にします。
- `main` へ直接 PR を出すのは、緊急パッチと `SNP-SA-...` セキュリティキルスイッチの
  `hotfix/*` ブランチだけです。
- `main`／`dev` への PR は必須チェックの `validate` と `pr-title` を通過する必要があります。

### プルリクエスト

- PR タイトルは Conventional Commits 形式 `type(scope): description` にしてください
  （`type` は `spec`, `feat`, `fix`, `docs`, `ci`, `build`, `chore`, `refactor`,
  `test`, `perf`, `style`, `revert` のいずれか。`scope` は任意）。
- 破壊的変更ではコロンの前に `!` を付け、PR 本文に `BREAKING CHANGE:` フッターを書いてください。
- PR テンプレートのチェックリストを使ってください。特に
  [`SPEC.md`](SPEC.md) と [`SPEC.ja.md`](SPEC.ja.md) の同期、および
  [`protocol.json`](protocol.json)・[`operations.json`](operations.json)・
  [`errors.json`](errors.json) の整合性を確認してください。
- エラーコードを再利用しないでください。[`errors.json`](errors.json) に
  `message`／`message_ja` キーを追加してはいけません。非推奨化や `disabled[]` には
  移行手順またはセキュリティアドバイザリを添えてください。

### ローカル検証

```bash
python3 -m pip install 'jsonschema>=4,<5'
python3 scripts/validate.py
```

`validate` ワークフローも `main`・`dev`・Pull Request で同じスクリプトを実行します。

### 署名付きリリース

`v*` に一致するタグを push するか、既存タグに対して `release` ワークフローを手動実行すると
`.github/workflows/release.yml` が動きます。バンドルを検証し、タグと
[`protocol.json`](protocol.json) の版が一致するか確認したうえで `dist/` のリリース素材、
`PUBLIC_KEY_SHA256.txt`（リリース用公開鍵の SHA-256）、`SHA256SUMS.txt` を作成します。
`release` 環境のシークレットが設定されていれば、OpenSSL 3 で **同梱する全アセット**
（`SPEC.md`・`SPEC.ja.md`・`protocol.json`・`operations.json`・`errors.json`・`LICENSE`・
`NOTICE`・`PUBLIC_KEY_SHA256.txt`・`SHA256SUMS.txt`）の分離 Ed25519 署名（`.sig` ファイル）も
作成します。

リリース用の公開鍵はリポジトリの
[`keys/Suzume-Node-Protocol.pub.pem`](keys/Suzume-Node-Protocol.pub.pem) に置き、Release アセット
には含めません。Release ノートには
`https://github.com/SuzumeMCP/suzume-node-protocol/blob/<tag>/keys/Suzume-Node-Protocol.pub.pem`
へのリンクと SHA-256 を記載するので、使用前に検証できます。

署名付きリリースを有効にするには、`release` 環境に名前に **`RELEASE_ED25519_PRIVATE_KEY`** を
指定した環境シークレットとして PEM 形式の Ed25519 秘密鍵を登録してください
（Settings → Environments → release → Environment secrets → Add secret）。`release` 環境は
`v*` タグからのデプロイのみを許可します。秘密鍵はコミット済みの公開鍵
（`keys/Suzume-Node-Protocol.pub.pem`）と一致している必要があり、一致しない場合は署名を
公開せず失敗します。例:

```bash
openssl genpkey -algorithm ED25519 -out release-ed25519.pem
openssl pkey -in release-ed25519.pem -pubout -out keys/Suzume-Node-Protocol.pub.pem
```

秘密鍵は絶対にコミットしないでください。シークレットが未設定でもワークフローは警告アノテーションを
出して成功し、未署名の素材を公開します。鍵を登録するだけで署名付きリリースを開始できます。

`-` を含むプレリリースタグ（例: `v0.2.0-rc.1`）は自動的にプレリリースとして扱われます。
