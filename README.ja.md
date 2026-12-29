<p align="center">
  <img src="https://raw.githubusercontent.com/SuzumeMCP/.github/main/assets/suzumemcp-banner.png" width="100%" alt="SuzumeMCP" />
</p>

<h1 align="center">Suzume Node Protocol</h1>
<p align="center"><b>📜 SuzumeMCP 公式 Node ⇔ Server プロトコル仕様書＆機械可読スキーマバンドル</b></p>

<p align="center">
  <a href="README.md">English</a> ・ <b>日本語</b>
</p>

> 📜 **Suzume Node Protocol** は、PC・スマートフォン・KVM・ローカル LLM・マイコンブリッジなどあらゆる端末やサービスを、外向き接続だけで SuzumeMCP Server に安全に接続し、機能（`operations[]`）を自己申告するためのオープン仕様です。
>
> リリース **`v0.2.0`**（ワイヤー版 `Node-Protocol: 0.2`、基準パス `/node/v0`）。

## ✨ Suzume Node Protocol とは

- 🐤 **外向き接続だけ** — 通信はすべて Node → Server の外向き。Node は待ち受けポートを開けません。
- 🧩 **Composable・Node 種別なし** — `node_type` enum はありません。全 Node が同じトランスポートを使い、自分ができる `operations[]` を自己申告します。
- 🪪 **ぜんぶ署名** — RFC 9421 HTTP Message Signatures ＋ RFC 9530 `Content-Digest`、任意で HPKE（RFC 9180）E2EE。
- 🌸 **3 プレフィックスだけ** — `std.<domain>.<action>`（公式安定）、`dev.<domain>.<action>`（実験用・既定 OFF）、`x.<reverse-domain>.<action>`（第三者・中央レジストリでの名前割り当て不要。`x.local.*` はローカル専用）。
- 🛟 **セキュリティ ＞ 互換性** — 緊急脆弱性は `patch` リリースの pinpoint `disabled[]` キルスイッチ（`AUT205` 既定拒否）＋公開 `SNP-SA-...` アドバイザリで即時停止できます。
- 🗂️ **文字コードを無損失で** — 2 層設計で Shift-JIS / CP932（`windows-31j`）/ EUC-JP / ISO-2022-JP や任意バイト列を最後までそのまま運びます。

## 🏷️ バージョンの早見表

| 対象 | 形式 | 本リリース |
| :--- | :--- | :--- |
| URL 基準パス | `/node/v{major}` | `/node/v0` |
| ワイヤーヘッダー | `Node-Protocol: {major}.{minor}` | `Node-Protocol: 0.2` |
| 仕様タグ／Release | `v{major}.{minor}.{patch}` | `v0.2.0` |

- 🔒 同一 major の minor 更新は**後方互換**（機能追加・非推奨化を記録し、非推奨機能は生かしたまま）。
- 💥 破壊的変更は**新しい major**（例: `/node/v1`）で行います。patch は誤字・明確化・翻訳・緊急セキュリティ停止のみで、ワイヤー互換を変えません。
- 🧪 プレリリース／開発ビルド（`0.1-alpha.1`、`0.1-draft`、`/node/unstable`、`experimental_features`）は明確に区別し、非互換変更がありえます。
- 🛠️ `suzume-node` / `suzume-server` のソフトウェア版数はプロトコル版数と**独立**。1 つのバイナリが複数 major を同時にサービスできます。

## 🧭 仕様書・スキーマファイル

| ファイル | 内容 |
| :--- | :--- |
| 📜 [`SPEC.md`](SPEC.md) | **英語正本仕様**（リリース `v0.2.0`） |
| 📖 [`SPEC.ja.md`](SPEC.ja.md) | **日本語版仕様**（併設版） |
| 🧭 [`protocol.json`](protocol.json) | プロトコル版、基準パステンプレート、トランスポート、署名アルゴリズム、E2EE スイート、既定上限、`disabled[]` キルスイッチ、`security_advisories[]` |
| 🧩 [`operations.json`](operations.json) | 全標準 `std.*` 操作の `status`・`since`・`risk`・`exclusive`・`idempotent`・`cancellable`・要約・JSON Schema |
| ⚠️ [`errors.json`](errors.json) | 構造化 `ABC123` エラーカタログ（`scope`・`http_status`・`retryable`・`deprecated`・日英説明。ワイヤー用 `message` なし） |

## 🔄 機械可読バンドルと安全な自動追従

- ✍️ リリースは **Ed25519** 署名＋**`SHA256SUMS.txt`** での公開を推奨。実装は自動追従時に検証できます。
- 🤖 **自動追従の範囲**: 同一 major 内の非破壊 minor/patch と `disabled[]` キルスイッチ更新のみ。**major の自動跨ぎは禁止**、プレリリース／ドラフトも自動追従禁止です。
- 📡 外部変更の広告は 2 箇所だけ: 接続前は `GET /.well-known/suzume-node`（`protocol_versions[]`・`transports[]`・`sig_algs[]`・`e2ee_suites[]`・`experimental_features{}`・`disabled[]`・`security_advisories[]`・`signed_bundle`）、接続後は `heartbeat` のフラグ（`security_reload: true` / `protocol_reload: true`）。署名なしの discovery は `signed_bundle` が指す Ed25519 署名済みリリースバンドルで裏付けます。

## 🔗 関連リンク

- 🏠 総合案内・仕様: <https://github.com/SuzumeMCP/suzumemcp>
- 📚 確定アーキテクチャ仕様: <https://github.com/SuzumeMCP/suzumemcp/blob/main/docs/architecture.md>
- 💎 コアエンジン: <https://github.com/SuzumeMCP/core>
- 🫧 WebUI クライアント: <https://github.com/SuzumeMCP/web>
- 🧸 プラグインレジストリ: <https://github.com/SuzumeMCP/plugins>
- 🌐 公式サイト: <https://suzumemcp.dttjp.com>
- 🎁 Releases: <https://github.com/SuzumeMCP/suzumemcp/releases>

## 🤝 コントリビューション

- [コントリビューションガイド](https://github.com/SuzumeMCP/.github/blob/main/CONTRIBUTING.md)
- [サポート](https://github.com/SuzumeMCP/.github/blob/main/SUPPORT.md)
- [セキュリティポリシー](https://github.com/SuzumeMCP/.github/blob/main/SECURITY.md)（脆弱性は Issue ではなく非公開で報告）
- [行動規範](https://github.com/SuzumeMCP/.github/blob/main/CODE_OF_CONDUCT.md)

## 🐤 セルフホスト専用

SuzumeMCP は **セルフホストのソフトウェア** です。SuzumeMCP に **公式のクラウド版・ホスト版・マネージド SaaS 版はありません**。SuzumeMCP Organization は、SuzumeMCP の名前を使う第三者のホスティングサービスを運営しておらず、推奨もしていません。

- ✅ 自前のサーバーでの運用、改修、自社製品への組み込み、自社の顧客や従業員への提供は、Apache License 2.0 の下で歓迎します（良識ある企業の利用も歓迎）。
- ⚠️ SuzumeMCP を使ったサービスを運用する場合でも、SuzumeMCP 公式のサービスであるかのように表示したり、公式の推奨・提携・関連があると示唆したりしないでください。
- 🚫 **Apache License 2.0 第6条** に基づき、事前の書面による許可なく、「SuzumeMCP」の名称・ワードマーク・ロゴを、ホスティングサービスの名称・ドメイン・ブランディングや、公式の推奨・提携の宣伝に使用することはできません。詳しくは [NOTICE](NOTICE) を見てね。

## 📜 ライセンス

**Apache License 2.0** — Copyright 2026 SuzumeMCP Contributors。詳しくは [LICENSE](LICENSE) と [NOTICE](NOTICE) を見てね。
