# Suzume Node Protocol v0.2（日本語併設版）

2026-12-29 · SuzumeMCP/suzume-node-protocol · 正式仕様書 — リリース **v0.2.0**（ワイヤー版 `0.2`、基準パス `/node/v0`）

英語正本: [`SPEC.md`](SPEC.md) · 機械可読バンドル: [`protocol.json`](protocol.json) · [`operations.json`](operations.json) · [`errors.json`](errors.json)

> **バージョニング要約:** ワイヤー版は `0.2`（major `0`, minor `2`）で、基準パスは `/node/v0` です。同一 major 内の minor 更新は後方互換です。破壊的変更は新しい major（例: `/node/v1`）で行います。`suzume-node` / `suzume-server` のソフトウェア版数はプロトコル版数と独立しています（§1.2）。

## 1. 設計原則・基本ルール

Suzume Node Protocol は SuzumeMCP の公開実装可能な Node ⇔ Server プロトコルです。**通信はすべて Node から Server への外向き**で、Node は待ち受けポートを開けません。

### 1.1 Node を特別扱いしない構成（No Special-Cased Node Types）

**`node_type` enum（`pc`, `kvm`, `ai`, `mcu` 等）は存在しません。** すべての Node が同一のトランスポートを使い、manifest の **`operations[]` でできる操作の組み合わせを自己申告**します。

- 物理 PC・ハードウェア KVM・ヘッドレス Linux・スマートフォン・ハイブリッドブリッジが、標準操作（`std.desktop.*`・`std.shell.*`・`std.fs.*`・`std.input.*`・`std.model.*` 等）と開発用実験操作（`dev.*`）、第三者拡張（`x.<reverse-domain>.<action>`）を自由に組み合わせられます。
- **ブリッジ／`target` パターン**: 通信上の単位は厳密に **1 接続主体（鍵ペア）＝ 1 `node_id`** です（同一 PC で複数起動時は `--instance <name>`、表示グループ用に任意の `host`/`tags` メタデータを使用）。複数マイコン（例: LAN/シリアル配下の ESP32）を束ねる 1 つのブリッジ Node は、manifest の任意の `targets[]` とジョブ/イベント/リクエストの `target_id` で論理子機器を公開できます（MAY）。

### 1.2 プロトコルバージョンとソフトウェア版数の分離

**ソフトウェア版数はプロトコル版数と独立しています。** `suzume-node` / `suzume-server` の版数はワイヤーネゴシエーションに使われません。1 つのバイナリが**複数プロトコル major を同時提供**できます（例: `/node/v0` と `/node/v1` の併設）。

**正式リリース規則:**

| 対象 | 形式 | ルール |
| --- | --- | --- |
| URL 基準パス | `/node/v{major}`（例: `/node/v0`, `/node/v1`） | **破壊的変更のときのみ** major を上げる（基本トランスポート/形式変更、`std.*` の削除など）。 |
| ワイヤーヘッダー | `Node-Protocol: <major>.<minor>`（2 要素のみ。例: `0.1`, `0.2`） | 同一 major は**後方互換**。minor 更新は機能追加と非推奨化（非推奨機能は維持）を行う。 |
| 仕様リポタグ／Release | `v<major>.<minor>.<patch>`（例: `v0.1.0`, `v0.1.1`） | patch は誤字・明確化・翻訳・緊急セキュリティ停止のみを行い、**ワイヤー互換を変えない**。 |

本リリースは **v0.2.0**（ワイヤー版 `0.2`、基準パス `/node/v0`）です。

**プレリリース／開発ビルド:** 正式版ではないビルドやバージョンは明確に区別しなければなりません（例: `0.1-alpha.1` / `0.1-draft`、`/node/unstable`、`experimental_features` によるゲート）。これらはいつでも非互換に変更され得ます。上記の厳格ルールは正式リリースとして公開された時点から適用されます。

**ネゴシエーション:** `GET /.well-known/suzume-node` が `protocol_versions[]`・`transports[]`・`sig_algs[]`・`e2ee_suites[]`・`experimental_features{}`・`disabled[]` を広告します（§3）。Node は双方対応の最高バージョンを選択し、その major で URL 基準パス `/node/v{major}` が決まります。共通バージョンがない場合（または非対応の `Node-Protocol` 値/パスの場合）、Server は error オブジェクトに `supported_versions[]` を含めて **`426 TRN105`** を返します。

**トランスポート進化と暗号アジリティ:** 意味論はトランスポート/暗号バインディングから分離されています。互換トランスポート更新（HTTP/1.1 → HTTP/2 → HTTP/3 → HTTP/4）ではプロトコル版数を上げません（`Alt-Svc` と `transports[]` で広告）。新しいバインディングや暗号スイートは minor ネゴシエーション（`transports[]`, `sig_algs[]`, `e2ee_suites[]`）で追加し、古いものの削除は次の major でのみ行います。

**セキュリティ ＞ 互換性:** 緊急脆弱性（コア仕様または外部 RFC/暗号依存）がある場合、`patch` リリースの `disabled[]` キルスイッチと公開セキュリティアドバイザリ（`SNP-SA-...`）により、影響する操作やスイートを即時停止できます（MAY）。無効化された操作は `AUT205` で既定拒否され、無効化された E2EE スイートはネゴシエーション対象から外れ、本番使用は該当 `CRP3xx` で失敗します。履歴は書き換えず、識別子は再利用しません。

**外部変更の広告（2 箇所のみ）:**
- **接続前**: `GET /.well-known/suzume-node` に `protocol_versions[]`・`transports[]`・`sig_algs[]`・`e2ee_suites[]`・`experimental_features{}`・`disabled[]` を集約。
- **接続後**: `heartbeat` 応答の `security_reload: true` / `protocol_reload: true` で、discovery の再取得と機能・キルスイッチの再適用を指示（§6）。

### 1.3 通信基盤（Transport Baseline）

- HTTPS **必須（MUST）**（非ループバック／ネットワーク越しの接続すべて）。同一ホスト内のループバック（`localhost` / `127.0.0.1` / `[::1]`）への通信は、開発時に限らず一般に平文 `http://` 可（MAY）。リモート・LAN など非ループバックのホストへは HTTPS 必須（MUST）。discovery メタデータから `https://` → `http://` へダウングレードしてはならない。RFC 9421 署名・HPKE E2EE・`signed_bundle` 検証の要件は変わらない。
- HTTP/1.1 以上。基準パステンプレートは `/node/v{major}` — 本リリースでは **`/node/v0`**。
- 未知の JSON フィールドは Node / Server 双方で**無視必須（MUST）**（厳格な `DisallowUnknownFields` 禁止）。
- プロトコルバージョンヘッダー: `Node-Protocol: <major>.<minor>`（数値 2 要素） — 本リリースは `Node-Protocol: 0.2`。
- 日時は RFC 3339（UTC）。ハッシュは `sha256:<小文字16進>`。base64url はパディングなし（RFC 4648 §5）。
- **署名は必須**（§4）。Bearer token は不使用。
- 全実装は署名付き平文に対応必須（**MUST**）。Server / Node はそれぞれ独立に本番エンドポイントの平文を拒否可能（§5）。
- E2EE 対応は任意（**MAY**）。双方がネゴシエーションで有効化した場合に使用する。

### 1.4 文字コードの 2 層設計（Shift-JIS / CP932 等の無損失透過）

RFC 準拠を保ちつつ **Shift-JIS / CP932 / EUC-JP / ISO-2022-JP / UTF-16LE / 任意の非 UTF-8 文字コードを無損失で保持**するため:

- **層 A（制御・フレーミング — 厳密な ASCII / UTF-8）**: JSON キー、ID、HTTP ヘッダー、RFC 8785（JCS）正規化入力、RFC 9421 署名ベース、HPKE AAD。JSON フレーミングへの BOM 混入禁止。
- **層 B（内部ペイロード・テキスト本文 — 無損失 / エンコーディング保持）**:
  - **厳密保持モード（既定）**: Server は暗黙の文字コード変換・BOM 除去/付与・改行正規化・不正バイトの `U+FFFD` 置換をしてはならない（**MUST NOT**）。生バイト列を端から端まで保持する。
  - **IANA 文字コード名の厳密区別**: 例として `shift_jis`（厳密な JIS X 0208）と `windows-31j`（Microsoft CP932 拡張。`～` U+301C/U+FF5E・`－` U+2212/U+FF0D・`―` U+2014/U+2015・`\`/`¥` などの往復差異に注意）を区別する。その他 `euc-jp`, `iso-2022-jp`, `iso-8859-1`, `utf-16le`, `utf-16be`, `utf-8`, `ascii`, `unknown`, `binary` が有効。正規 IANA 名は大文字小文字を区別せず、`cp932` / `ms932` は `windows-31j` へのエイリアス。
  - **UTF-8 自動変換（オプトイン）**: 厳密な文字コード分離が不要な呼び出し元や Node は、`output_encoding: "utf-8"` を要求するか境界で明示変換できる（MAY）。UTF-8 変換は**表示層での選択**であり、ワイヤー上の強制変換ではない。
  - **ワイヤー表現**: バイナリ口（`/content`・E2EE 本文）は生バイト列＋任意 MIME `charset` パラメータ（例: `text/plain; charset=windows-31j`）。JSON エンベロープ内（例: `events`）では `encoding: "utf8" | "base64"` に任意の `charset` および `charset_source`（`declared` | `os_default` | `detected` | `forced`）を併用する。
  - **マルチバイト分割則**: 受信側は **`(job_id, stream)` ごとに `seq` 順で生バイト列を結合してから**マルチバイト/状態付き文字コード（`windows-31j`, `shift_jis`, `euc-jp`, `iso-2022-jp`, `utf-8`, `utf-16le`）をデコードしなければならない（**MUST**）。

### 1.5 命名規則・名前空間（`std.` / `dev.` / `x.`）

**3 プレフィックスのみ — 中央レジストリでの名前割り当ては不要。**

| プレフィックス | 種別 | ルール |
| --- | --- | --- |
| `std.<domain>.<action>` | 公式安定標準 | 厳格な互換性ルール。minor で非推奨化し、次の major でのみ削除（またはセキュリティキルスイッチで停止）。 |
| `dev.<domain>.<action>` | 公式実験用／開発者専用 | **既定 OFF。本番／安定ビルドで有効化してはならない（MUST NOT）。** minor 間で自由に追加・変更・削除可。 |
| `x.<reverse-domain>.<action>` | 第三者カスタム拡張 | 自己申告の逆ドメイン名（例: `x.io.github.<user>.<action>`、`.dev` TLD なら `x.dev.google.<action>` で `dev.*` と衝突なし）。**中央割り当て不要**（任意で `SuzumeMCP/plugins` 等に掲載）。 |

- **`x.local.*` はローカルテスト専用**で、公開配布してはならない（MUST NOT）。
- 文字制約: 小文字 `[a-z0-9._-]` のみ、空セグメント（`..`）禁止、全長 128 文字以内、`x.` 名はドット区切りで **4** セグメント以上（`x.<reverse-domain>.<action>`、例: `x.dev.google.action`）。
- 同じ 3 プレフィックス規則が以下に適用される:
  - `manifest.operations[]` の操作名およびジョブの `operation` フィールド;
  - `exclusive` ロックグループ名（v0.2 標準グループ: `std.desktop.session`, `std.desktop.capture`, `std.kvm.power`）;
  - `result.usage` オープンオブジェクトのカスタムキー（予約コアキーは `unit`, `input`, `output`。追加キーは `std.*` / `dev.*` / `x.*` 必須）;
  - `experimental_features` のキー（通常 `dev.<domain>.<action>`、第三者フラグは `x.<reverse-domain>.<action>`）。値は boolean。

### 1.6 操作ライフサイクル: `dev` → `std` → 非推奨 → 削除

1. **`dev.*` 入り**: Issue/PR で目的・I/O スキーマ・リスク区分・エラーコードを明示。既定 OFF、本番ビルドで有効化禁止。
2. **`dev.*` → `std.*` 昇格**: (a) モックではなく実 Server+Node の E2E ペアが 1 組以上動作、(b) スキーマ/認証/エラー/セキュリティをレビューし破壊的変更が停止、(c) minor バンプで出荷（一時的に `dev.*` と併存可）。
3. **`std.*` 非推奨化**: minor で許可（機能は存続）。理由と移行手順（または「なし」の明記）を仕様・応答・ドキュメントで告知。機械可読表現は `status: "deprecated"` + `deprecated_since`。
4. **`std.*` 削除**: 次の major（`/node/v1` 等）でのみ実施 — **例外**は重大かつ修正不能なセキュリティ脆弱性で、`AUT205` の即時既定拒否と公開アドバイザリ（`SNP-SA-...`）で対応。履歴の無断書き換えや識別子の再利用は行わない。

## 2. エンドポイント一覧

`準備`（Setup）は E2EE ポリシーが `require` でも署名付き平文を許可します。`本番`（Production）は E2EE モードが `e2ee` のときにリクエスト/応答本文を暗号化します。

下記パスはすべて基準パス **`/node/v{major}`**（本リリースは **`/node/v0`**）相対です。

| メソッドとパス | 区分 | 役割 |
| --- | --- | --- |
| `GET /.well-known/suzume-node` | 準備（署名なし。セキュリティ項目は `signed_bundle` で検証） | discovery メタデータ、ネゴシエーション、上限値 |
| `POST /node/v0/pair` | 準備（Req 署名なし） | ペアリング開始（commitment） |
| `POST /node/v0/pair/{id}/reveal` | 準備 | Node 鍵の開示 |
| `GET /node/v0/pair/{id}` | 準備 | 承認結果の取得（`node_key` 署名必須） |
| `GET/PUT /node/v0/keys` | 準備 | サーバー鍵確認・鍵ローテーション |
| `GET/PUT /node/v0/e2ee` | 準備 | E2EE 対応・ポリシー・鍵のネゴシエーション |
| `POST /node/v0/ping` | 準備 | 疎通・時計ずれ確認 |
| `POST /node/v0/heartbeat` | 本番 | 生存確認・状態・設定 |
| `GET/PUT /node/v0/manifest` | 本番 | 操作・マウント・target・doc の申告／承認状態の取得 |
| `GET /node/v0/jobs` | 本番 | ジョブ・キャンセルの取得 |
| `POST /node/v0/jobs/{id}/ack` | 本番 | ジョブの引き受け／拒否 |
| `POST /node/v0/jobs/{id}/events` | 本番 | 出力ストリーム・進捗 |
| `POST /node/v0/jobs/{id}/result` | 本番 | 最終ジョブ結果 |
| `HEAD/PUT/GET /node/v0/jobs/{id}/content` | 本番 | 分割生バイナリ転送 |
| `POST /node/v0/jobs/{id}/live` | 本番 | ライブ画面フレーム送信 |
| `POST /node/v0/requests` | 本番 | 人の承認・入力依頼 |
| `GET/DELETE /node/v0/requests/{id}` | 本番 | 返事の取得・取り下げ |
| `POST /node/v0/events` | 本番 | ジョブ外通知 |
| `/node/v0/streams` | 予約 | 音声・映像ストリーム（v0.2 以降、WebRTC 等） |

WebSocket トランスポートと汎用 `io` チャンネルは **v0.2 以降へ予約**です。

### ロングポーリングの `wait` クエリパラメータ

`GET /node/v0/pair/{id}`・`GET /node/v0/jobs`・`GET /node/v0/requests/{id}` は任意のクエリパラメータ `?wait=<sec>`（ロングポーリング）を受け付けます:

- `<sec>` は秒単位の整数で `0..poll_wait_sec`（既定 `0` = 即時返却）。整数でない値や負の値は `400 TRN101` を返します。
- 広告された `poll_wait_sec` より大きい値は **クランプ**して `poll_wait_sec` として扱います（エラーにしない）。
- Server は対象の状態が変わるまで（`/jobs` はジョブまたはキャンセルが届く、`/pair/{id}` はペアリング状態が変わる、`/requests/{id}` は依頼が resolved・expired・cancelled になる）または待ち時間が尽きるまでリクエストを保持し、その時点の状態を返します。
- 待ち時間切れの応答: `/jobs` は `204`（配送するものなし）、`/pair/{id}` は現在の状態（例: `pending`）で `200`、`/requests/{id}` は現在の状態（例: `pending`）で `200`。
- Server 自身のリクエストタイムアウトは `poll_wait_sec` より長くする MUST（§6）。`wait` は `@query` 署名コンポーネントの対象です（§4）。
- `wait` を受け付けるのはこの 3 つの GET のみで、他のエンドポイントは無視します。

## 3. Discovery・ペアリング・鍵管理

フロー: `discovery → pair → reveal → 人がコード確認・承認 → e2ee → heartbeat & manifest → jobs`。
鍵は ECDSA P-256（公開鍵は JWK、`keyid` は RFC 7638 thumbprint）。秘密鍵は所有者の外に出しません。

ペアリング状態遷移: `committed → revealed → approved | denied | expired | discarded`。`GET /pair/{id}` の 200 応答の status として返るのは `pending`・`approved`・`denied` のみで、`expired` や `discarded` のペアリングは状態本文を返さず常に `410 AUT206` を返します（下記 `GET /node/v0/pair/{id}` 参照）。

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

- `protocol_versions[]`: Server が提供するワイヤー版（`<major>.<minor>`）の配列（例: `["0.2"]`、複数 major 提供時は `["0.2", "1.0"]`）。Node は双方対応の最高版を選び、その major で `/node/v{major}` が決まる。一致なし、または未対応の `Node-Protocol` 値／パスは **`426 TRN105`**（`supported_versions[]` 付き）。
- `transports[]`: 対応トランスポート。`http/1.1` は必須、`h2` / `h3` は互換アップグレード（`Alt-Svc` でも広告、版数は上げない）。
- `sig_algs[]`: 受け入れる HTTP メッセージ署名アルゴリズム（v0.2: `ecdsa-p256-sha256`）。
- `e2ee_suites[]`: 受け入れる HPKE スイート識別子（v0.2: `hpke-base-p256-hkdf-sha256-aes-256-gcm`）。
- `experimental_features{}`: 機能フラグ名（3 プレフィックス規則、通常 `dev.<domain>.<action>`）→ boolean のマップ。既定 OFF。
- `disabled[]`: ピンポイント停止リスト。エントリ形式は [`protocol.json`](protocol.json) の `disabled_entry_schema`（§13）。無効化操作は `AUT205` で既定拒否。discovery の値は検証済み署名バンドルの写しです（下記「署名済み discovery バンドルとキルスイッチ検証」）。
- `security_advisories[]`: `disabled[]` と提供中のプロトコル版に該当する公開セキュリティアドバイザリ（`SNP-SA-YYYY-NNN`、[`protocol.json`](protocol.json) の `security_advisory_schema`）。`disabled[]` と同様、discovery の値は検証済み署名バンドルと一致していなければなりません（MUST）。
- `signed_bundle`: セキュリティ関連の discovery 項目を認証する公式の署名済みリリースバンドルへの参照: `url`（署名対象バンドルのバイト列の HTTPS URL＝リリースの `protocol.json` アセット）、`sha256`（バンドル実バイト列の `sha256:<hex>`）、`sig_url`（分離 Ed25519 署名の HTTPS URL＝リリースの `protocol.json.sig` アセット）、`key_id`（`keys/Suzume-Node-Protocol.pub.pem` の PEM 実バイト列の SHA-256 を `sha256:<hex>` にしたもの。`PUBLIC_KEY_SHA256.txt` と同じ値）、任意で `public_key_url`（同じリリースタグの PEM 公開鍵）。
- `limits`: 必須の 4 キー（`json_max_bytes`, `content_max_bytes`, `chunk_max_bytes`, `frame_max_bytes`）に加え、残りの `default_limits` キー。既定値と異なる場合は Server が広告すべきです（SHOULD）: `pre_signature_body_max_bytes`（署名前の `POST /pair` 本文上限）、`pending_pairing_max`（承認待ちペアリング上限）、`heartbeat_sec`、`poll_wait_sec`、`offline_stop_sec`、`live_rate_limit_per_sec`（`/live` の 1 秒あたり最大フレーム数）。任意の `storage_max_bytes` は Server の総コンテンツ保存容量上限を表します（`DAT605`、§9）。Node は広告された値を優先し、なければ `protocol.json` の `default_limits` を使う MUST。
- `pairing` は `approval` または `closed`。`closed` 時の `POST /pair` は `403 AUT205`。

#### 署名済み discovery バンドルとキルスイッチ検証（MUST）

`GET /.well-known/suzume-node` は署名されないため、discovery 文書単体は信頼できません。discovery が運ぶセキュリティ関連項目（`disabled[]`, `security_advisories[]`, `sig_algs[]`, `e2ee_suites[]`, `transports[]`, `experimental_features{}`）はすべて、`signed_bundle` が示す署名済みバンドルで裏付けなければなりません（MUST）。署名済みバンドルは本リポジトリのリリース `protocol.json` アセットであり、プロトコルのリリース鍵（Ed25519）で署名されます — §13（「配布署名と自動追従ルール」）および [`CONTRIBUTING.md`](CONTRIBUTING.md) で説明する鍵・リリースアセット・`.sig` 署名と同じものです。

1. **リリース鍵のピン留め**: Node はプロトコルのリリース公開鍵（`keys/Suzume-Node-Protocol.pub.pem`）と `key_id` = `"sha256:" + lowercase_hex(SHA-256(PEM 実バイト列))`（各リリースの `PUBLIC_KEY_SHA256.txt` に載る値）をピン留めしなければなりません（MUST）。ビルド時に埋め込むことを推奨します（SHOULD）。新しい鍵は、現在ピン留めした鍵で検証できるリリースバンドルの中に含まれている場合にのみ受け入れます。鍵を discovery メタデータから取得してはなりません（MUST NOT）。
2. **取得**: `signed_bundle.url` からバンドル実バイト列、`signed_bundle.sig_url` から分離 Ed25519 署名を HTTPS で取得します（ダウングレード禁止。平文 `http://` は同一ホスト内ループバックの `localhost`/`127.0.0.1`/`[::1]` に限り可、非ループバックのホストは HTTPS 必須）。
3. **検証**: (a) `SHA-256(バンドル実バイト列)` が `signed_bundle.sha256` と一致、(b) `signed_bundle.key_id` がピン留めした `key_id` と一致、(c) 分離署名がピン留めした鍵でバンドル実バイト列に対して検証成功（リリースアセットでは `openssl pkeyutl -verify -pubin -inkey keys/Suzume-Node-Protocol.pub.pem -rawin -in protocol.json -sigfile protocol.json.sig`）。`public_key_url` を取得した場合、その SHA-256 が `key_id` と一致し、鍵本体がピン留めした鍵と一致しなければなりません（MUST）。
4. **適用**: 検証成功後にのみ、バンドル（`protocol.json`）を解析し、`protocol_major`/`protocol_minor` の互換性を確認し、バンドルの `disabled[]` と `security_advisories[]` を正本として扱います。discovery 応答の `disabled[]` と `security_advisories[]` は検証済みバンドルと一致しなければならず（MUST）、一致しなければ検証済みバンドルを使い、未署名の写しを適用してはなりません（MUST NOT）。無効化操作は `AUT205` で既定拒否です（§13）。
5. **fail-closed ／ スティッキー・キルスイッチ**: `signed_bundle` が無い、取得失敗、ダイジェスト／署名の検証失敗、またはバンドル非互換の場合、Node は未検証の discovery 文書からキルスイッチを適用・解除してはなりません（MUST NOT）。直前の検証済み `disabled[]` を保持し（未検証データで項目を削除・緩和しない）、直前の検証済みバンドルで無効だった操作・スイート・アルゴリズム・トランスポートを有効にしてはなりません（MUST NOT）。検証済みバンドルをまだ 1 度も持たない Node は fail-closed とし、署名済みバンドルが検証できるまでペアリング（`POST /pair`）の開始や本番ジョブの実行をしてはなりません（MUST NOT）。
6. **再読込**: heartbeat 応答の `security_reload: true`（§6）では、Node は discovery・署名済みバンドル・署名を再取得して検証し、`disabled[]` と `security_advisories[]` を再適用しなければなりません（MUST）。ペアリング前も同じ規則です: Node はセキュリティ関連の discovery 項目を適用する前に署名済みバンドルを検証しなければなりません（MUST）。

### POST /node/v0/pair

Node は commitment のみ送信する（`node_commit` ＝ RFC 8785 JCS `{"node_key":...,"node_nonce":...}` の SHA-256、パディングなし base64url）。`node_nonce` は 32 バイト乱数（パディングなし base64url）。任意の `host` と `tags` は管理 UI でのグループ化に使う。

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

`201`（この本文に入っている `server_key` 自身で署名。`server_nonce` は 32 バイト乱数、パディングなし base64url）:

```json
{
  "pairing_id": "p_...",
  "server_key": {"kty": "EC", "crv": "P-256", "x": "...", "y": "..."},
  "server_nonce": "...",
  "expires_in": 600
}
```

#### 初期の信頼の錨 — `201` 応答の検証（MUST）

Node はまだピン留め済みの鍵を持たないため、`201` 応答は**この本文に入っている `server_key` 自身による自己署名**です（`keyid` = その `server_key` の RFC 7638 thumbprint。`created`・`nonce`・応答の対象コンポーネントは §4 に従いますが、`POST /pair` リクエストが未署名なので `"signature";req;key="sig1"` は省略されます）。`pairing_id`・`server_key`・`server_nonce`・`expires_in` を受け入れる前に、Node は以下を**しなければなりません（MUST）**:

1. `keyid` が本文の `server_key` の RFC 7638 thumbprint と一致することを確かめ、その `server_key` で応答署名を検証し、§4 に従って `created`（±60 秒）と応答 `nonce` を検査する。署名が無いか検証に失敗したら、Node は応答を破棄し（何もピン留めせず、`reveal` にも進まない）、必要なら新しいリクエストで `POST /pair` を再試行してよい。
2. 人が確認コードを確認するまでは、検証済みの鍵も未信頼（trust-on-first-use）として扱う。確認コードはこの正確な `server_key` を `pairing_id`・`node_key`・`node_nonce`・`server_nonce` とともにハッシュするため、Node は自身が検証したのと同じ `server_key` でコードを計算し、人が確認した鍵以外の鍵をピン留めしてはなりません（MUST NOT）。
3. `server_key` をピン留めするのは、`GET /pair/{id}` が同じ `server_key` で署名された 200 `approved` を返した後（§4 で検証）のみとする。ピン留め後は、すべての応答をその鍵（またはその鍵が配布した `next_server_key` — 下記「Node ライフサイクル・失効・復旧」）で検証しなければなりません（MUST）。

`201` の署名検証に失敗した場合、そのペアリング試行は失敗です: 何もピン留めされず、`node_key` も結び付かず、`reveal` は送られません。

### POST /node/v0/pair/{id}/reveal

Node は新しい `node_key` で署名する。Server は署名と `node_commit` を検証し、`204` を返す。`node_key`/`node_nonce` が `node_commit` と一致しない `reveal` はペアリングを破棄し、その場で **`410 AUT206`** を返します（以降のアクセスもすべて `410 AUT206`）。

**`reveal` の再送（べき等）**: 同じ `pairing_id` に対して同一の `node_key` と `node_nonce`（有効な署名）で `reveal` を送り直した場合、状態を変えずに `204` を返さなければなりません（MUST）。有効期限や確認コードの不一致回数はリセットされません。**別の内容**の 2 回目の `reveal` は不一致としてペアリングを破棄します（`410 AUT206`）。ペアリングが終端（`approved` または `denied`）に達した後の `reveal` は `410 AUT206` を返します。

```json
{
  "node_key": {"kty": "EC", "crv": "P-256", "x": "...", "y": "..."},
  "node_nonce": "..."
}
```

### 確認コード（Confirmation Code）

RFC 8785 JCS `{pairing_id, node_key, node_nonce, server_key, server_nonce}` の SHA-256 を計算し、**ダイジェスト先頭 40 ビットを最上位ビットから**取ります: ダイジェストの先頭 5 バイト `d[0..4]` を 1 つのビッグエンディアン 40 ビット値 `v = (d[0]<<32) | (d[1]<<24) | (d[2]<<16) | (d[3]<<8) | d[4]` とし、上位の 5 ビット組から順に 8 文字の **Crockford Base32** を出します: `ch = ALPHABET[(v >> (35 - 5*i)) & 0x1F]`（`i = 0..7`）。`ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"`（`I`/`L`/`O`/`U` を除外、`0`/`1` あり、入力時は `I`/`L→1`・`O→0` に正規化）。表示は `XXXX-XXXX` 形式（先頭 4 文字、ハイフン、後ろ 4 文字）。40 ビットは 8×5 ビットで割り切れるためパディングはありません。Node と Server の双方が独立に計算・表示し、**人の目視による完全一致でのみ承認を許可する（MUST）**。

**承認は `(pairing_id, code)` で指定する（MUST）**: 人は承認するペアリングの `pairing_id` と確認コードを一緒に提出します（例: 管理 UI に承認待ちペアリングを一覧表示し、選択した `pairing_id` に対して確認コードを照合する）。Server はコードだけのグローバル検索を受け付けてはならず（MUST NOT）、その正確な `pairing_id` に対して一致判定と不一致回数の加算を行わなければなりません（MUST）。

**不一致ロックアウト（MUST）**: Server は `pairing_id` ごとに確認コードの不一致回数をカウントします（拒否された `(pairing_id, code)` の提出ごとに、そのペアリングのカウンタを 1 増やす）。**3 回不一致**となった時点で即座に `discarded` へ遷移し、以降のその `pairing_id` へのアクセス（`GET /pair/{id}`・`reveal`・承認）はすべて **`410 AUT206`** を返します。

### GET /node/v0/pair/{id}?wait=30

**`node_key` での署名必須（MUST）**（`reveal` 後のみ有効）。

```json
{"status": "approved", "node_id": "n_..."}
```

`status`: `pending` | `approved` | `denied`（200 本文に `expired` / `discarded` という値は存在しません）。

- `pending`: 人の判断待ち。Node はポーリングを続けます（`wait` は `poll_wait_sec` まで）。
- `approved`: 終端。`node_id` を伴う。Node は `server_key`（`POST /pair` で検証し、確認コードで人が確認したのと同じ鍵）をピン留めし、Server は `node_key` の thumbprint を `node_id` に恒久紐付けする。
- `denied`: 終端。Node はペアリング状態（候補の `node_key`・`node_nonce` を含む）を破棄し、その `pairing_id` を再利用してはならず（MUST NOT）、新しく生成した `node_key`・`node_nonce` で `POST /pair` をやり直してよい。新しい `POST /pair` の前に少なくとも 5 秒待つことを推奨（SHOULD）し、`429 SYS801` の `Retry-After` には従わなければなりません（MUST）。
- **期限切れ／破棄（expired / discarded）**: 200 の status としては返らない。期限切れや破棄済みのペアリングへの `GET /pair/{id}` はすべて **`410 AUT206`** を返す。`410 AUT206` を受けた Node はペアリング状態を破棄し、同じ `pairing_id` を再試行してはならない（MUST NOT）。同じバックオフ規則で新しい `node_key`/`node_nonce` の `POST /pair` をやり直してよい。
- **`403 AUT205`（`pairing: "closed"`）**: discovery が再び `pairing: "approval"` を返すまで、Node は `POST /pair` を試みてはなりません（MUST NOT）。
- `reveal` 前の `GET /pair/{id}` は `401 AUT201`（§14）。

### GET/PUT /node/v0/keys

- `GET`: `{"server_key": ..., "next_server_key": null}`（現行 `server_key` で署名）。サーバー鍵ローテーション中は切替前に `next_server_key` を配布する（下記「サーバー鍵ローテーションと `next_server_key`」参照）。
- `PUT`: `{"node_key": ...}`。旧鍵（`sig1`）と新鍵（`sig2`）の**二重署名必須（MUST）**。同一鍵や他の `node_id`（失効済み `node_id` を含む）に紐付け済みの鍵は拒否（`409 TRN107`）。どちらかの署名が不正なら `401 AUT202`、`sig1`・`sig2` のどちらかで `nonce` が再利用されていれば `401 AUT203 SIGNATURE_REPLAY`（§14）。成功時は `204`。応答は現行の `server_key` が署名し `sig1` をバインドする（§4）。管理者はいつでも任意の Node を失効可能。

#### Node ライフサイクル・失効・復旧（MUST）

- **失効（`AUT201`）**: 管理者はいつでも任意の Node を失効させられます。以降 Server は、その `node_key` で署名されたすべてのリクエスト（`PUT /keys` を含む）に `401 AUT201`（現行 `server_key` で署名）を返します。検証済みの `AUT201` を受けた Node は MUST で: 新規ジョブの受け入れを止め実行中のジョブを終了または報告し（再試行しない）、保存済みの `node_key`・`e2ee_key`・キャッシュ済みのペアリング／`server_key` 状態を削除し、未ペアリング状態に入る。失効した鍵で再試行してはならない（MUST NOT）。復帰するには**新しい `node_key`** を生成し、`POST /pair` → `reveal` → 人の確認コード確認をやり直す MUST。ペアリング成功ごとに**新しい `node_id`** が作られ、失効した `node_id` と鍵 thumbprint は二度と再有効化・再紐付けされません（失効鍵での `PUT /keys` は `401 AUT201`、失効鍵をコミットする `reveal` は `409 TRN107`）。管理者は新しい `node_id` に権限を付け直します。旧記録は監査用に残ります。
- **秘密鍵の紛失／新しいマシン**: `node_key` を失った Node は `PUT /keys`（旧鍵による二重署名が必要）を行えず、既存の `node_id` の鍵を差し替えるプロトコル手順は**ありません**。復旧は失効＋再ペアリングです: 管理者が旧 `node_id` を失効・削除し、Node は新しい `node_key` で新しい同一性（新しい `node_id`）としてペアリングします。管理者は管理 UI で新しい `node_id` に権限を複製してよい（MAY）が、同一性の変更は必ず人の確認コードを通ります。
- **鍵漏えい／ローテーション失敗**: 旧鍵の漏えいが疑われる場合、管理者はまず `node_id` を失効させます。失効した鍵では `PUT /keys` を完了できません（`401 AUT201`）。`PUT /keys` が失敗した場合（`401 AUT201`/`AUT202`/`AUT203`、`409 TRN107`）Node は以前の状態のままです: Server がまだ受け付ける間だけ既存の `node_key` を使い続け、受け付けられなくなったら上記の失効フローに従います。
- **サーバー鍵ローテーションと `next_server_key` の切替**: `next_server_key` は現行の `server_key` で署名された応答（例: `GET /keys`。任意の署名付き応答に含めてもよい）の中でのみ配布されます。Node はまずその応答を現行 `server_key` で検証し、次に `next_server_key` を「認可済みだが未使用の Server 鍵」として記憶しなければなりません（MUST）。以後は `keyid` が現行 `server_key` **または**その `next_server_key` のどちらかである応答署名だけを受け入れ、それ以外は拒否します。`next_server_key` で署名された応答が届いたら、Node は MUST でこれを昇格させます: `server_key := next_server_key` とし、`next_server_key` を空にし、両方を永続化して新しい現行鍵で検証を続けます。昇格までは旧 `server_key` も有効です。配布手順を飛ばしたローテーションは未知の `keyid` となり検証失敗として拒否されます（§4）。Node はその場合あらためて `GET /keys` を呼んで鍵を学んでよい（応答は新しい現行鍵で署名される）。Node は再接続後に `GET /keys` を更新することを推奨します（SHOULD）。
- **`e2ee_key` ローテーションの猶予期間**: ピアが新しい `e2ee_key` を公開した（`PUT /e2ee`）とき、各ピアはその公開時点から既定 **300 秒**の猶予期間、直前の `e2ee_key` を進行中リクエストの復号用に保持しなければなりません（MUST）。猶予期間を過ぎた古い `kid` だけが `409 CRP304` を返し（`PUT /node/v0/e2ee` を誘発）、ピアは相手の最新の `e2ee_key` を入手したら速やかにそれで暗号化することを推奨します（SHOULD）。

### いたずら対策とペアリング時のエラー応答（MUST）

- ペアリング系エンドポイント（`POST /pair`、`POST /pair/{id}/reveal`、`GET /pair/{id}`）に IP ごと・全体のレート制限を適用します。レート制限超過時は `Retry-After` ヘッダー（秒。存在する場合は応答署名で保護）付きの **`429 SYS801 RATE_LIMITED`** を返します。ペアリングのレート制限のエラーコードはこれ一つだけです。
- **承認待ちペアリングキューの上限**: 承認待ち（pending／revealed）のペアリングは同時に `pending_pairing_max`（サーバー設定可、既定 `128`）件までです — `POST /pair` が作るペアリング 1 件につき 1 枠で、`GET /pair/{id}` のロングポーリングや `reveal` は追加の枠を消費しません。キューが満杯のとき `POST /pair` は `Retry-After` 付きの **`429 SYS801`** を返します（Server は最も早く期限切れになる待機ペアリングの残り時間以上を設定するとよい）。キュー満杯の拒否は容量の応答であり、IP 単位のいたずら判定や利用停止には**数えてはならない（MUST NOT）**。
- **期限切れの掃除**: 期限切れペアリングは自動的に削除され枠を解放します。削除済みの `pairing_id` へのアクセスは `410 AUT206` を返します（期限切れと区別しません）。
- **`pairing: "closed"`**: `POST /pair` は `403 AUT205`。すでに作成済みのペアリングは通常のライフサイクル（`reveal`・`GET /pair/{id}` ポーリング・承認／拒否・期限切れ）を続け、新規受付停止の影響を受けません。
- 署名前リクエスト本文上限: **4 KiB**。
- `name`: 最大 **64 UTF-8 ルーン（文字）**、制御文字禁止。
- 確認コードの不一致ロックアウト（`pairing_id` ごとに 3 回）はレート制限とは独立で、同じ試行に両方が適用され得ます。

## 4. HTTP メッセージ署名

**RFC 9421**（HTTP Message Signatures）と **RFC 9530**（`Content-Digest`）を使用。アルゴリズムは `ecdsa-p256-sha256`、署名形式は **raw 64 バイト `r || s`** のみ（ASN.1 DER 拒否）。署名なしの discovery と `POST /pair` リクエストを除き、全リクエスト・応答への署名が**必須（MUST）**。

| 方向 | 署名対象コンポーネント（存在するもの） |
| --- | --- |
| リクエスト | `@method` `@authority` `@path` `@query` `content-digest` `content-type` `content-range` `node-range` `range` `node-protocol` `node-e2ee` `node-frame-seq` `node-frame-meta` |
| 応答 | `@status` `content-digest` `content-type` `content-range` `retry-after` `location` `node-protocol` `node-e2ee` `node-range` `node-offset` `"signature";req;key="sig1"` |

```
Signature-Input: sig1=("@method" "@authority" "@path" "@query" "content-digest" "node-protocol");created=1798513200;nonce="...";keyid="...";alg="ecdsa-p256-sha256";tag="suzume-node"
Signature: sig1=:...:
```

- `created`: 許容ずれ `±60 秒`。超過時は error に `server_time` を含めて `401 AUT204`（`CLOCK_SKEW`）。Node は**メモリ内時計オフセット**を計算（OS 時計は変更しない）し、`AUT204` 応答自体のずれは例外として 1 回再試行してよい。
- `nonce`: 16 バイト以上の乱数（パディングなし base64url、最大 128 文字）。`keyid` ごとにリプレイウィンドウ（最低 180 秒保持、上限付き破棄）内で一意。
- `@authority`: 設定済み `base_url` の authority と一致必須（リバースプロキシ／トンネルで `Host` を保持する）。
- `@query`: クエリ文字列がある場合は常に含める（空の場合は送信側の `Signature-Input` で一貫して省略）。
- 空本文でも `Content-Digest: sha-256=:47DEQpj8HBSa+/TImW+5JCeuQeRkm5NMpJWZG3hSuFU=:` を付与必須 — **`204 No Content` を除く**。
- **`204 No Content` と `Content-Digest`**: プロキシが削除し得るため、`204` 応答での `Content-Digest` は**任意（OPTIONAL）**。ない場合は `@status` と `"signature";req;key="sig1"`（元リクエスト署名）の検証で十分。ある場合は必ず検証する。
- `Content-Encoding` 不使用。常に `Cache-Control: no-transform` を付与。
- Node は署名なし応答を拒否必須（プロキシの `502` 等は一時通信障害としてジッター付き指数バックオフ最大 `60 秒` で再試行）。

#### 応答署名（新しさの検査と検証）

すべての Server 応答 — エラー応答（`4xx`/`5xx`、例: `AUT201`–`AUT204`, `TRN105`, `SYS801`）および `204 No Content` を含む — は、現行の `server_key`（`GET/PUT /keys` でピン留めした鍵および pairing の `server_key`）で署名しなければなりません（MUST）。唯一の例外は署名なしの discovery 応答（§3）で、こちらは `signed_bundle` で認証します。

応答例（上記リクエスト例に対応）:

```
Signature-Input: sig1=("@status" "content-digest" "content-type" "node-protocol" "signature";req;key="sig1");created=1798513201;nonce="r3sP...";keyid="<server_key thumbprint>";alg="ecdsa-p256-sha256";tag="suzume-node"
Signature: sig1=:...:
```

- `keyid`: 署名を生成した Server 署名鍵（`server_key`）の RFC 7638 thumbprint。Server 鍵ローテーション中（`next_server_key`、§3）の応答は現行 `server_key` または `next_server_key` のどちらで署名してもよいが、Node はピン留めしたこれらの鍵のみを受け入れ、他の `keyid` を拒否しなければなりません（MUST）。
- `created`: すべての応答に必須。署名時刻（Unix 秒）。Node は自身の時計（`AUT204` で学んだメモリ内オフセット適用後）との差が `±60 秒` を超える応答を拒否しなければなりません（MUST）。例外は `AUT204` エラー応答自身のみで、その応答の `created` 窓は適用せずに署名付き本文（`server_time`）を受け入れます。
- `nonce`: すべての応答に必須。16 バイト以上の乱数（パディングなし base64url、最大 128 文字）で、Server の `keyid` ごとにリプレイウィンドウ（最低 180 秒保持、上限付き破棄）内で一意。Node は `keyid` ごとに応答 nonce を追跡し、既に見た nonce の応答（リプレイ応答）を拒否しなければなりません（MUST）。
- カバーするコンポーネントは上表の応答行と同じで、署名付きリクエストに対しては `"signature";req;key="sig1"`（元リクエスト署名）を含む。これが応答を 1 つのリクエストに結び付けるため、Node はこの紐付けを検証しなければなりません（MUST）。
- `PUT /keys`: 応答は現行の `server_key` が署名し（Node の旧鍵・新鍵ではない）、`"signature";req;key="sig1"` で旧鍵のリクエスト署名 `sig1` をバインドします。
- `POST /pair` `201`: 応答は自らの本文に入っている `server_key` で署名されます（自己署名の trust-on-first-use。`keyid` = その `server_key` の thumbprint）。リクエストが未署名のため `"signature";req;key="sig1"` コンポーネントは**ありません**。Node は使う前に本文の `server_key` で検証しなければならず（MUST）、ピン留めするのは承認後だけです（§3「初期の信頼の錨」）。
- Node は応答本文を使う前に、`@status`、`content-digest`（存在時）、`created`、`nonce`、`keyid`、署名を検証しなければなりません（MUST）。未署名または検証できない応答は検証失敗として拒否し、本文に基づく処理を行わず、通信障害として扱います（新しいリクエスト nonce で通常のバックオフ内に再試行してよい）。

## 5. エンドツーエンド暗号化（E2EE）

Node と Server 間のペイロードを暗号化します（Server は復号可能。AI / Admin 区間は対象外）。

### ポリシー

各ピア（Node と Server）は `{supported, policy, e2ee_key?}` を宣言します（`GET/PUT /e2ee` 参照）。交渉のオペランドは Node の状態と Server の状態で、規則は対称です。

| 値 | 意味 |
| --- | --- |
| `off` | このピアでは E2EE 無効。`supported: false` のときは必須。`supported: true` のピアも `policy: "off"` を指定可。 |
| `prefer` | 相手も対応していれば E2EE、そうでなければ署名付き平文。`supported: true` が必要。 |
| `require` | 本番エンドポイントで平文を拒否（ダウングレード禁止 **MUST NOT**）。`supported: true` が必要。 |

**交渉規則（対称 — Node と Server の順序に依存しない）:**

1. **どちらか**のピアが `policy: "require"` の場合:
   - 相手が `supported: false` → **ブロック**（本番エンドポイントで `CRP302`、HTTP `501`）;
   - 相手が `supported: true` で `policy: "off"` → **ブロック**（本番エンドポイントで `CRP301`、HTTP `403`）;
   - それ以外（相手が `supported: true` で `policy: "prefer"` または `"require"`）→ **`e2ee`**。
2. どちらも `require` でない場合:
   - 双方が `supported: true` で、少なくとも一方が `policy: "prefer"` → **`e2ee`**;
   - それ以外（どちらかが `policy: "off"`、またはどちらかが `supported: false`）→ **`plaintext`**。

| Node 状態 × Server 状態 | `supported: false`（`policy: off`） | `supported: true`, `policy: off` | `prefer` | `require` |
| --- | --- | --- | --- | --- |
| `supported: false`（`policy: off`） | `plaintext` | `plaintext` | `plaintext` | **ブロック**（`CRP302`, 501） |
| `supported: true`, `policy: off` | `plaintext` | `plaintext` | `plaintext` | **ブロック**（`CRP301`, 403） |
| `prefer` | `plaintext` | `plaintext` | `e2ee` | `e2ee` |
| `require` | **ブロック**（`CRP302`, 501） | **ブロック**（`CRP301`, 403） | `e2ee` | `e2ee` |

とくに `prefer`（Node）× `require`（Server）— および `require`（Node）× `prefer`（Server）— は `e2ee` に negotiate され、どちらの側も平文へダウングレードしません。`off` × `require` はどちらが `require` でも**ブロック**（`CRP301`）です。

### GET/PUT /node/v0/e2ee

非対応実装を含む全実装が**公開必須（MUST）**。Node は起動時および `heartbeat` で `e2ee_recheck: true` を受けたときに `PUT` を呼ぶ。

リクエスト:

```json
{"supported": true, "policy": "require", "e2ee_key": {"kty": "EC", "crv": "P-256", "x": "...", "y": "..."}}
```

応答（`GET/PUT /node/v0/e2ee` は、交渉リクエスト自体が有効なら結果が `mode: "blocked"` の場合も含めて**常に HTTP `200`** を返す。ブロック状態は本文の `mode: "blocked"` と `error` = `CRP301` または `CRP302` で表し、**本番エンドポイント**は平文リクエストを対応する HTTP ステータスで拒否する: require 側の相手が `supported: true, policy: "off"` なら `403 CRP301`、`supported: false` なら `501 CRP302`）:

```json
{
  "server": {"supported": true, "policy": "prefer", "e2ee_key": {"kty": "EC", "crv": "P-256", "x": "...", "y": "..."}},
  "mode": "e2ee",
  "error": null
}
```

非対応ピアは `{"supported": false, "policy": "off"}` を送る。Node はジョブ実行前に、上記の対称規則を用いてローカルで `server.policy` と `mode` を自身のポリシーと照合必須（**MUST**）。応答が自身の計算と矛盾する場合、Node は本番ジョブを実行せず、`PUT /e2ee` を再実行しなければなりません（MUST）。`e2ee_key` は署名鍵とは別であり、ペアリング確認コードには含めない。`disabled[]` で停止されたスイートはネゴシエーションされない（本番使用は該当する `CRP301`/`CRP302` で失敗）。

### HPKE 構造

- **HPKE（RFC 9180）base mode**: スイート識別子 `hpke-base-p256-hkdf-sha256-aes-256-gcm` ＝ `DHKEM(P-256, HKDF-SHA256)`（`0x0010`）/ `HKDF-SHA256`（`0x0001`）/ `AES-256-GCM`（`0x0002`）。
- HTTP 本文ごとに新規コンテキスト。`info`: `suzume-node-e2ee-v1`。
- ワイヤー本文: `enc`（65 バイト非圧縮 P-256）＋暗号文。**81 バイト未満**（65 `enc` + 16 タグ）は即時拒否（`400 CRP303`）。
- `Content-Type: application/suzume-node-e2ee`。
- `Node-E2EE: kid="<受信者 keyid>", type="<元 MIME; 任意 charset=...>"`（RFC 9651 文字列エスケープ）。
  - **`kid` は受信者の `e2ee_key` の RFC 7638 thumbprint — 署名鍵ではない。**
- **AAD**（ASCII/UTF-8、LF `0x0A` 区切り、末尾 LF なし。未指定値は空文字）:
  - **リクエスト**: `method`, `@authority`, `path+query`, `sig keyid`, `nonce`, `node-e2ee`, `node-range`（なければ空）, `content-range`（なければ空）。
  - **応答**: `status`, `method`, `path+query`, `server keyid`, `original request nonce`, `node-e2ee`, `node-range`（応答の `Node-Range` 値。なければ空）。
- **暗号化してから署名する。** 空本文（`GET`, `204`）は暗号化しない。
- 鍵ローテーション: 各ピアは新しい鍵の公開後、既定 **300 秒**の猶予期間、進行中リクエストの復号用に直前の `e2ee_key` を保持しなければなりません（MUST）。猶予期間を過ぎた古い `kid` は `409 CRP304`（`PUT /node/v0/e2ee` を誘発、§3）。
- サイズ上限（`chunk_max_bytes`, `frame_max_bytes`）は +81 バイトの HPKE オーバーヘッド前の**平文サイズ**に適用。

## 6. Ping/Pong & Heartbeat

### POST /node/v0/ping

リクエスト `{"nonce": "abc"}` → 応答 `{"nonce": "abc", "server_time": "2026-12-29T03:00:00Z"}`。

### POST /node/v0/heartbeat

既定間隔 `15s`、`45s` でオフライン判定（`offline_stop_sec = 3 × heartbeat_sec`）。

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

- `stopped` は Node 側と Server 側の論理 OR。Server は Node ローカル停止を解除できない。
- 停止中は新規ジョブを開始してはならない（**MUST**）。
- `offline_stop_sec` 超過で通信途絶時、デスクトップ／ハードウェア制御操作を停止必須（**MUST**）。
- クライアント HTTP poll タイムアウトは `poll_wait_sec` より長くする（例: `poll_wait_sec + 15s = 45s`）。
- **リクエスト項目**（`stopped` 以外はすべて任意）: `software`（`suzume-node/0.2.0` 形式の版数文字列。毎回送ることを推奨 SHOULD、セルフアップデートで変わったときは必須 MUST）、`platform`（`<os>/<arch>`）、`elevated`（Node プロセスが管理者／root 権限で動いているとき true。Server が `std.shell.exec` の `elevated: false` を判断する材料）、`features{}`（boolean の機能マップ。キーは 3 プレフィックス規則。標準フラグ `std.input.overlay` = Node が `actor.overlay` 表示を目に見える形で出せる。Node がこのフラグを true と宣言していない限り、Server は `actor.overlay: true` を送ってはならない）、`limits{}`（Node 側上限、§7）、`targets[]`（manifest の各 target の可用性 `[{"id", "online"}]`。online として報告されない target はオフライン扱いで、その target へのジョブは `SYS804`）。
- **`metrics` の単位**: `cpu_percent` は `0..100`（CPU 全体に対する割合。コア数の 100 倍にはしない）。`mem_used` と `mem_total` は **バイト**（整数）で KiB ではない。
- **`manifest_required: true`**: Server がこの Node の使える manifest を持っていない（未受信、または Server 側状態の消失）。Node は次の heartbeat までに完全な `PUT /node/v0/manifest` を直ちに送らなければならず（MUST）、送るまでジョブを引き受けてはなりません（MUST NOT）。ジョブやタイマーを待ってはならない。操作・doc の承認状態のポーリングは `GET /node/v0/manifest`（§7）で行い、`manifest_required` はそれを示すフラグではありません。
- **`security_reload: true`**: `disabled[]` やアドバイザリ更新。Node は `GET /.well-known/suzume-node`、および `signed_bundle` が示す署名済みバンドルとその署名を再取得して検証し（§3）、検証済みキルスイッチを再適用（無効化操作を `AUT205` で既定拒否）し、信頼情報を更新しなければなりません（**MUST**）。検証に失敗した場合、直前の検証済み `disabled[]` が有効なまま残ります（スティッキー・キルスイッチ）。
- **`protocol_reload: true`**: 広告バージョン・トランスポート・署名アルゴリズム・E2EE スイート・実験機能の更新。Node は discovery を再取得して必要に応じて再ネゴシエーション必須（**MUST**）。両フラグとも既定 `false`。

Server から Node への能動疎通確認はジョブ操作 `std.node.ping` を使う。

## 7. Manifest（操作・マウント・target・隔離 doc）

### GET/PUT /node/v0/manifest

`PUT` は manifest 全体をアトミックに置換する。`GET /node/v0/manifest` は `PUT` 応答と同じ状態文書（`manifest_hash`・`operations[]`・`docs[]` の `approved | pending | rejected`）を返すため、Node は manifest を再送せずに承認／拒否状態をポーリングできます。`manifest_hash` は RFC 8785 JCS 正規化後の SHA-256。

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

応答:

```json
{
  "manifest_hash": "sha256:...",
  "operations": [{"name": "std.fs.read", "hash": "sha256:...", "status": "approved"}],
  "docs": [{"id": "overview", "hash": "sha256:...", "status": "approved"}]
}
```

- `status`: `approved` | `pending` | `rejected`。未承認操作は実行されない。操作定義が変わると `pending` に戻る。現在の状態は `GET /node/v0/manifest`（PUT 応答と同じ形式）でポーリングする。
- `risk`: `read` | `write` | `destructive`（参考値。認可は Server が握る）。
- **命名**: 3 プレフィックスのみ — `std.<domain>.<action>`（公式安定）、`dev.<domain>.<action>`（公式実験用・既定 OFF）、`x.<reverse-domain>.<action>`（第三者）。文字は小文字 `[a-z0-9._-]`、空セグメント禁止、128 文字以内、`x.` は 4 セグメント以上。§1.5 参照。
- **`mounts[]`**: 統一 POSIX マッピングと `std.fs.*` の `path_mode` 契約に必要。認可・大小文字比較は `path_style` と `case_sensitive` に従いネイティブ実パスで実行必須（**MUST**）。各マウントの項目:
  - `mount`（必須）: POSIX 仮想マウント点（`/`・`/c`・`/photos`）、パターン `^/(?:[a-zA-Z0-9._-]+(?:/[a-zA-Z0-9._-]+)*)?$`。`mount` の値は 1 つの manifest 内で一意でなければならない（重複は `400 TRN101` で拒否）。
  - `path_style`（必須）: `windows` | `posix` | `virtual_root`、`case_sensitive`（必須）: boolean。
  - `access`（必須）: `ro` | `rw` のみ。`ro`: 読み取り専用 — そのマウントへの書き込み系 `std.fs.*` 操作（`write`・`mkdir`・`move`・`delete`）は `OPS715 OS_ACCESS_DENIED` で失敗する。`rw`: マウント内の作成・変更・削除・移動が可能（各操作の規則に従う）。未定義だった `append` 値は削除しました。
  - `allowed_mime[]`（任意）: そのマウント上のファイルに対する MIME 許可リスト（`*` ワイルドカード付きの大文字小文字非依存 type/subtype パターン、`text/*`・`image/*`・`*/*`。`charset` などのパラメータは無視）。省略時は `["*/*"]`（全型許可）。`std.fs.write` のアップロード（`args.content.mime_type`）と `std.fs.read` のダウンロードで強制し、許可外の型は `OPS718 UNSUPPORTED_PARAMETER` で失敗する。
  - `backend`（任意）: 実装定義のバックエンド識別子（`local`・`smb`・`sftp`・`virtual` など）、既定 `local`。Server UI 向けの情報に過ぎず、Server は特定の値に依存してはならない（MUST NOT）。`std.fs.*` の意味はどのバックエンドでも同じです。
  - `max_file_bytes`（任意、整数 ≥ 0）: そのマウント上の 1 ファイルの最大サイズ（バイト）。`0` または省略 = マウント固有の上限なし（discovery の `content_max_bytes` は適用される）。`content.size` がこれを超える（または結果が超える）`std.fs.write` は `OPS719 ENCODE_TOO_LARGE`、上限より大きいファイルの `std.fs.read` も `OPS719` で失敗する。
  - `supports_if_match`（任意、boolean、既定 `false`）: そのマウントで `if_mode: "if_match"` の `std.fs.write` を対応するか。`false` のとき `if_mode: "if_match"` は `OPS718 UNSUPPORTED_PARAMETER`（`true` で SHA-256 が不一致なら従来どおり `DAT603`）。
  - `supports_symlinks`（任意、boolean、既定 `false`）: そのマウントに symlink／ジャンクションが存在し、または追従してよいか。`false` のとき symlink を経由するアクセスはすべて `OPS702 SYMLINK_FORBIDDEN`、`std.fs.*` は symlink を作成しません。`true` でもマウント外への脱出は `OPS701`/`OPS702` で拒否されます（§14）。
- **重なるプレフィックスのマウント解決（MUST）**: Server は POSIX パスを**セグメント単位の最長プレフィックス一致**でマウントに対応付けます — マウント `/`（ルート）と `/c` があるとき、`/c/Users/x` は `/c`、`/etc/hosts` は `/` に解決し、`/cfg` はマウント `/c` に一致しません（プレフィックスはパスセグメント全体で一致させる）。Server は勝った `mount` の値を `std.fs.*` 引数に渡します。manifest に宣言されていない `mount` 引数は Node が `OPS701 PATH_MISMATCH` で拒否します。
- **`targets[]`**（任意）: 別プロトコル層を増やさず、ブリッジ配下の論理子機器（ゲートウェイ配下のマイコン等）を申告します。各 target:
  - `id`（必須）: target 識別子（ジョブ・イベント・リクエストの `target_id` に使う）。`title`・`tags[]` は表示用メタデータ。
  - `operations[]`（任意）: その target 経由で公開する操作名パターンの許可リスト — 完全名または末尾 `*` のグロブ（例: `std.fs.*`・`std.node.*`）。省略または空 = Node manifest の全操作がその target で利用可能。この `target_id` のジョブは一致する操作だけを呼べ、Server は一致しないジョブを配送してはならず（MUST NOT）、Node はその ack を `OPS709` で拒否します。
  - `mounts[]`（任意）: その target 経由で使える `mounts[]` の `mount` 値の許可リスト。省略または空 = manifest の全マウント。この `target_id` のジョブはこれらのマウントだけを使えます。`mounts[]` に無い値がある manifest は無効です（`PUT /manifest` で `400 TRN101`）。
  - **可用性**: `PUT /manifest` は静的宣言です。`targets[]` を宣言する Node は、各 target の実行時の `online` 状態を毎回の heartbeat（`targets: [{id, online}]`、§6）で報告することを推奨（SHOULD）。online として報告されない target は Server がオフライン扱いとし、その target へのジョブは `SYS804 UNAVAILABLE` を返します。
- **`operations[].resources[]`**（任意）: その操作が触れるリソースの一覧で、承認のスコープ `(requester_id, node_id, operation, resource)`（§10）に使います。各項目は `{"arg": "<入力スキーマのプロパティ名>", "type": "<リソース種別>"}`。`arg` はリソース値（文字列または文字列の配列）を持つ入力プロパティ名。標準の `type`: `path`（ファイル／ディレクトリパス）、`process`（実行ファイル／コマンド）、`screen`（画面／ウィンドウのキャプチャ面）、`input`（キーボード／マウス入力の対象）、`clipboard`、`device`（KVM 電源やセンサーなどのハードウェア）、`model`（AI モデル識別子）、`network`（リモートのエンドポイント／URL）。カスタム種別名は 3 プレフィックス規則に従う MUST（例: `x.io.github.alice.gpu`）。`resources[]` を省略した操作は `(requester_id, node_id, operation)` のみで承認スコープされます。
- **`features{}`**（任意、manifest 直下）: boolean の Node 機能マップ。キーは 3 プレフィックス規則（`std.*`・`dev.*`・`x.*`）。標準フラグ `std.input.overlay` — Node が `actor.overlay` 表示を目に見える形で出せる。`false` または未宣言は未対応の宣言を意味する。**`actor.overlay` の既定は `false`** で、Node が `features["std.input.overlay"] = true` を宣言（manifest `features{}`・heartbeat `features`・`std.node.info` `features` のいずれか）していない限り、Server は `actor.overlay: true` を送ってはならない（MUST NOT）。それでも `overlay: true` が届いた場合、Node は `std.input.send` と `std.input.send_screen` の両方で fail-closed する: オーバーレイ機能が無い／false・ヘッドレス／KVM の非対応環境は `OPS709`、ロック・保護デスクトップは `OPS706`。同じマップを `heartbeat.features`（§6）と `std.node.info` 出力でも報告します。
- **`limits{}`**（任意、manifest 直下）: Node 側の上限 — `content_max_bytes`・`chunk_max_bytes`・`frame_max_bytes`・`screenshot_max_bytes`（整数 ≥ 1）。未指定項目は discovery `limits` / `default_limits` に従う。`screenshot_max_bytes` は Node が生成するエンコード済みスクリーンショットの最大サイズで、それより大きい `max_bytes` 要求は `OPS719` で失敗する。
- **`docs[]`**（任意）: Server は人の明示承認まで Node 提供文書を隔離された `node_docs` ストアに格納必須（**MUST**、`guides` / `briefing` へ混入させない）。
  - 各 doc は UTF-8 本文の `hash`（`sha256`）を持つ。Server は検証・再計算し、承認を `(doc id, hash)` 単位で管理する。
  - **内容が 1 文字でも変わったら `pending` に戻り、人の再承認まで再隔離される。**
  - doc の承認／拒否状態は `GET /node/v0/manifest` の `docs[].status`（`approved` | `pending` | `rejected`）で返る。
- **`exclusive`**: 同じ `exclusive` ロックグループを持つ操作は同時 1 セッションのみ。v0.2 標準グループは `std.desktop.session`, `std.desktop.capture`, `std.kvm.power`。
  - **ロックキー**: `(排他グループ, target_id ?? null)`。`target_id` があるジョブはその target スコープを、無いジョブは Node 既定スコープ（`null`）を占有します。異なる target スコープ同士（`null` と具体的な target を含む）は競合しません。
  - **誰がどこで拒否するか（Server が主体、Node は防御）**: Server は別の実行中ジョブがロックキーを占有しているジョブを配送（リース）してはならず（MUST NOT）、待機中のジョブは Server のキューに `queued` のまま残り、解放時に配送されます。同じロックキーの 2 ジョブを 1 つの Node へ同時に配送してもなりません。防御として（Server の状態喪失時など）、既に同じロックキーをローカルで保持している Node がそのジョブを受け取った場合は `ack` を `{"accepted": false, "error": {"code": "JOB503", "name": "RESOURCE_BUSY", "retryable": true}}` で拒否 MUST。ジョブを受理した後に競合が判明した場合は `state: "failed"`・`result.error` `JOB503` で報告します。`JOB503` をジョブ配送時の素の HTTP エラーとして返すことはありません。
  - **ライブ配信はロックを保持する**: `live: true` の `std.desktop.screenshot` はストリーム全体にわたって `std.desktop.capture` を保持します（ジョブ終了まで: `live_gone`・キャンセル・`max_frames`・エラー）。v0.2 にライブ専用のロックグループはありません: 同じロックキーの他の `std.desktop.screenshot` は Server のキューで待機し（または Node の防御で `JOB503`）、ストリーム終了まで実行されませんが、`std.desktop.session` の操作（`std.input.*`・`std.clipboard.*`・`std.desktop.window`）はブロックされません。
  - **解放とアイドル期限（リース）**: ロックはジョブ完了（result 受理）・キャンセル・Node のオフライン（`offline_stop_sec`）で即時解放されます。それ以外はロック保持ジョブが実行中である限り保持され、**30 秒**のアイドルタイマーは**ロック保持ジョブ自身の活動** — 受理された `events` バッチ、`/content` チャンク、`/live` フレーム — によってのみリセットされます。heartbeat はアイドルタイマーを延長しません（Node の heartbeat も、その中の `running_jobs` も同様）。その活動が無いまま 30 秒経過するとロックのリースが失効し、Server はロックを解放してジョブを `unknown`（`ack` 後の音信不通、自動再実行は MUST NOT）にします。リース失効で `unknown` になったジョブに後から届いた `result` も、その終了状態として受理されます。

### `std.fs.*` のパス契約（`path_mode`）

`std.fs.*` の引数は `{ path_mode, mount?, path }` を取る:

- **`path_mode: "posix"`（既定）**: Server は統一 POSIX 仮想ツリー（`/nodes/<node_id>/...`）上で動作し、`/nodes/<node_id>/` を剥がしてマウントを解決し、`{"path_mode": "posix", "mount": "/c", "path": "Users/me/report.txt"}` を Node へ渡す。**実パス解決は Node 側**（Windows ドライブ/UNC/`\\?\Volume{...}`、POSIX FS、Android/iOS 仮想ルート `/photos`/`/media`/`/files`、カスタムバックエンド）で行う。
- **`path_mode: "native"`**（`node_id` 明示）: Server は正規化せず素通しする。Node 側で解決し、曖昧／相対パスは **`OPS701`** で拒否、symlink・保護パス規則を強制する。Android/iOS の内部仮想ルートは Node 内で有効なまま。検証できないカスタムのネイティブパスは、ガードレールを黙って迂回させず、Node が安全に処理または拒否する。
- POSIX 変換は表示・入口のスキンに過ぎない。認可・保護パス判定・大小文字比較は必ず解決後のネイティブ実パスとマウントの `path_style` / `case_sensitive` で実行必須（**MUST**）。

## 8. ジョブ・ストリームイベント・結果

### GET /node/v0/jobs?wait=30

ジョブ・キャンセルがない場合は `204`。`?wait=<sec>` は §2 のロングポーリングパラメータで、待ち時間切れで配送するものが無ければ Server は `204` を返します。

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

Node は `operation_hash` が手元の manifest と一致しないジョブを拒否必須（`JOB502`）。

- **`ack_within_sec`**（整数 `1..300`）: 配送時（そのジョブを載せた `GET /jobs` の応答）から Node が `POST /ack` するまでの秒数。Server はこの期限が切れるまでジョブを再配送してはなりません（MUST NOT）。期限までに ack されないジョブは **`ack` 前の期限切れ**となり、再配送可能になります（下記 `POST /ack`）。
- **`timeout_sec`**（整数 `1..86400`）: 秒単位の実行時間上限。数えるのは実行時間のみ — `204` の ack 後に Node がジョブを開始してから — で、キュー待ちや ack 待ちは含みません。期限超過時、Node はジョブのプロセスツリーを終了し、保持しているロック・入力を解放して、`state: "failed"`・`result.error` `JOB504` で報告します（操作が `timed_out` を定義する場合は `output.timed_out: true`）。

### POST /node/v0/jobs/{id}/ack

引き受け `{"accepted": true}`、または拒否 `{"accepted": false, "error": {"code": "OPS709", "name": "UNSUPPORTED_OPERATION", "retryable": false}}`。成功時 `204`。**`204` を受け取る前に実行開始してはならない。**

- ack を受け付けられない場合は HTTP エラーエンベロープ付きの `409`:
  - `409 JOB505 JOB_CANCELLED` — ack の処理前にジョブがキャンセルされた場合（同じ `GET /jobs` 応答の `cancel[]` によるキャンセルを含む）。**キャンセルが ack に優先します**。Node は実行を開始してはなりません。
  - `409 JOB506 JOB_EXPIRED` — ack の到着前に `ack_within_sec` の期限が過ぎた場合（`ack` 前の期限切れで再配送可能）。Node は実行を開始してはなりません。
- 検証上の拒否は `{"accepted": false, "error": {...}}`（例: `OPS709`・`JOB502`・`JOB503`・`TRN101`・`AUT207`）。

### POST /node/v0/jobs/{id}/events

1 リクエスト最大 **256 イベント**（`json_max_bytes` 以内）。

```json
{
  "events": [
    {"seq": 1, "type": "output", "stream": "stdout", "encoding": "base64", "charset": "windows-31j", "charset_source": "os_default", "data": "..."},
    {"seq": 2, "type": "progress", "current": 50, "total": 100, "message": "Copying"}
  ]
}
```

応答: `{"last_seq": 2, "cancel": false}`。

- `seq` はジョブごとに `1` から開始。重複 `seq` は無視（べき等）。
- 欠番時は `last_seq` 付きで **`409 JOB501`**（`SEQUENCE_GAP`）。Node は `last_seq + 1` から再送する。
- `stream`: `stdout` | `stderr`。`output` イベントでは必須、他の型では無視。
- **型ごとのイベントフィールド**（`$defs/job_event`）:

| `type` | 必須フィールド | 使うフィールド | 規則 |
| --- | --- | --- | --- |
| `output` | `seq`, `type`, `stream`, `data` | `encoding`, `charset`, `charset_source`, `data` | `encoding: "utf8"` は `data` が既にデコード済みの UTF-8 テキスト、`encoding: "base64"` は `charset`（と `charset_source`）で表される生バイトの base64。`encoding` 省略は `utf8`。 |
| `progress` | `seq`, `type` | `current`, `total`, `message` | `current`/`total` は操作定義の単位（バイト・件数、`total` が 100 なら % ポイント）の非負数で、固定単位はありません。`total` は不明時は省略（または `0`）可。`total > 0` のとき `current` は `total` を超えてはなりません。`message` は任意の人が読む進捗テキスト。 |
| `log` | `seq`, `type` と `message` または `data` のちょうど一方 | `message`（UTF-8 ログ行）または `data`（生バイトなら `encoding`/`charset`/`charset_source` も） | `message` と `data` の併用は不可。空の log イベントは無効。 |
| `model_delta` | `seq`, `type`, `delta` | `delta`, `finish_reason` | `delta` は増分のテキストチャンク（`data`・`message` は使わない）。`finish_reason`（非空。例: `stop`, `length`, `content_filter`, `tool_calls`）は生成の最後の `model_delta` イベントに付け、`finish_reason` を持つイベントの後に `model_delta` は続きません。`seq` 順に全 `delta` を連結したものが、最終 `result.output` で報告される生成テキストです。 |

- Server 保存領域の上限超過時は**古い `seq` を head-drop** し、Server 自身のジョブ記録に **Server 側**のフラグ `server_truncated: true` を記録します。`server_truncated` は Server が所有し、Node 報告の `result.truncated` には決して書き込みません。非コマンドの構造化結果を黙って全消去してはならない（超過時は `TRN103` で明示拒否）。
- キャンセル時、受信済みイベントは保持され、Node は最終バッファ分を送信してから `result` を提出してよい（MAY）。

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

- `usage` は Node 報告の消費量用**任意オープンオブジェクト**（トークン・クレジット・API 回数・時間・コスト等）。予約コアキーは `unit`, `input`, `output`、**カスタムキーは 3 プレフィックス規則必須**（例: `"x.io.github.alice.cost_usd": 0.02`）。Server は AI 固有の課金スキーマを強制しない。
- 同一ペイロードの再送は `204`、別内容は `409 TRN107`。
- **`last_seq` とイベント／result の順序**: `last_seq` は Node がそのジョブで生成した最大の `seq`（無ければ `0`）。Server はイベント `1..last_seq` が連続してすべて受信済みのときだけ result を受理します。`result.last_seq` が Server の連続受信済み `seq` を超える（イベントが輸送中または欠落）場合、Server は自身の `last_seq` を載せた `409 JOB501` で result を原子的に拒否します。Node は欠落イベントを `last_seq + 1` から再送し、同じ result を再提出します。result 受理後、`result.last_seq` を超える `seq` のイベントを含む `POST /events` バッチは（受信済みの重複 `seq` は従来どおり無視）受理済み `last_seq` を載せた `409 JOB501` で原子的に拒否されます。
- **`truncated`（Node 報告）**: `true` は Node がそのジョブで生成したイベントをすべては配送しなかった（Node 自身のイベントバッファの破棄や送出停止）ことを意味します。イベント配送だけの話で、操作出力とは別です: `std.shell.exec` の `output.truncated` はペイロードの切り詰めを表し、Server 側の head-drop は別に `server_truncated` として記録されます（`POST /events`）。省略または `false` は全イベント送信済み。
- **終了状態ごとのエラー規約**:
  - `succeeded`: `error` を省略 MUST。
  - `failed`: `error` が必須。タイムアウトは `state: "failed"`・`result.error` `JOB504`・（操作が `timed_out` を定義する場合は）`output.timed_out: true` で報告します（例: `std.shell.exec`）。起動後に非ゼロ終了したプロセスは `state: "failed"`・`OPS708`。
  - `cancelled`: `error` が必須で `code = JOB505`（`JOB_CANCELLED`）。Node はジョブのプロセスツリーを終了し、保持しているロック・入力を解放 MUST。
  - `unknown`: `error` を省略 MUST。Node は ack 済みジョブの結果を判断できない場合（例: 実行中に Node プロセスが再起動した）に `state: "unknown"` を提出します。Server もロックのリース失効時にジョブを `unknown` にします（§7）。Server は**自動再実行してはなりません**（MUST NOT）。
- ジョブ状態: `awaiting_approval → queued → leased → running`（`running ⇄ input_required`）。終了状態: `succeeded` | `failed` | `cancelled` | `unknown`。
- `ack` 前の期限切れは再配布可。`ack` 後の音信不通は `unknown`（**自動再実行禁止 MUST NOT**）。

## 9. バイナリ転送・ライブ画面

### /node/v0/jobs/{id}/content

`args.content: {direction, size, sha256, mime_type}` で参照（`mime_type` に `charset=...` 付与可）。大容量ファイルを base64 化しない。

- **`args.content.direction` は Server 視点**: `"download"` = Server が Node からダウンロードする（Node → Server。`std.fs.read` は `"download"`）、`"upload"` = Server が Node へアップロードする（Server → Node。`std.fs.write` は `"upload"`）。例: `std.fs.read` → `{"direction": "download", ...}`、`std.fs.write` → `{"direction": "upload", ...}`。

- 平文時: `application/octet-stream`（または申告 MIME）。E2EE 時: チャンクごとに暗号化。
- 1 リクエスト最大平文サイズ: `chunk_max_bytes`（`8 MiB`、HPKE +81B 前）。
- **`Node-Range`（平文バイト範囲）**: 方向・リクエスト・応答のすべてで単一の文法 `Node-Range: bytes <start>-<end>/<total>` を使います。`start` と `end` は両端を含む 0 始まりの平文バイト位置で `0 <= start <= end < total`、`<total>` は平文全体の長さ（ファイルサイズ。範囲付き `std.fs.read` のスライス転送ではスライスの長さ）。E2EE 有無に依存せず常に**平文バイト位置**で表現します。
  - 長さ 0 のコンテンツ（`total = 0`）: 範囲部分は `*` — 空ボディの `Node-Range: bytes */0` で `204`。`*` は total が `0` のときだけ有効。
  - `PUT /content` リクエスト: `Node-Range` は全チャンクで**必須**（単一チャンクのアップロードも含む）。`bytes <start>-<end>/<total>` がこのチャンクの平文範囲。途中 `202`、最終チャンク `204`。
  - `GET /content` リクエスト: `Node-Range: bytes <start>-<end>/<total>` でその 1 つの平文スライスを要求する（total は既知のファイルサイズ、例: `args.content.size`）。`Node-Range` が無ければファイル全体を要求（平文時 `200 OK`。`chunk_max_bytes` 超のファイルは `413 TRN103`、§14）。
  - `GET /content` 応答: `Node-Range: bytes <start>-<end>/<total>` で配信した平文スライスを返す。
- **再開と `HEAD`**: `HEAD /content` は空ボディの `200` とヘッダー `Node-Offset: <n>` を返します。`<n>` はそのジョブのコンテンツ転送で**受信側が既に受信・保存済みの平文バイト数**です: Node → Server 転送（`std.fs.read`、direction `download`）では受信側は Server、Server → Node 転送（`std.fs.write`、direction `upload`）では受信側は Node。送信側はそのオフセットから再開します（`Node-Offset` より前は保存済み）。`HEAD` はべき等で任意: オフセット 0 から始める転送に `HEAD` は不要で、再開する送信側が最初に呼んでもよい（MAY）。
- **不正レンジ**: 文法上は正しいが満たせない `Node-Range` — 受信済み平文オフセットより先から始まる `PUT` チャンク（穴あき）、`total` を超える `PUT`、宣言したコンテンツサイズと異なる `total`、`start >= size` の `GET` — は `416 DAT602` と応答ヘッダー `Node-Offset`（送信側が再開できるオフセット。EOF を越える `GET` ではコンテンツサイズ、不正な `PUT` では受信側が受信済みの平文オフセット）を返します。
- **ダウンロード（`GET /content`）**:
  - **平文モード**: `206 Partial Content`（`Content-Range`＋`Node-Range`）、または全文読みで `200 OK`。
  - **E2EE モード**: Server は**必ず `200 OK`**（`206` 禁止）、`Content-Length` は暗号文長（平文長 + 81B）、応答ヘッダーは `Node-Range`＋`Node-E2EE`。HTTP `Range`/`Content-Range` は不使用。
- **保存容量クォータ（`DAT605`）**: Server は保存するコンテンツの総量に上限を設けてもよく（MAY）、その上限を discovery（§3）の `limits.storage_max_bytes` で広告します。`PUT /content` がこの上限超過で受け入れられない場合、Server は `507 DAT605` を返し、上限が既知ならエラーオブジェクトに `storage_max_bytes` を含めます。Server は空きを作るために既存のコンテンツを自動削除してはなりません（MUST NOT）。本プロトコルは content-addressed（CAS）ストアやファイルのバージョニングモデルを定義しません: コンテンツは受信側が選ぶ期間、ジョブ／content 参照ごとに保持されます。
- **`Content-Digest`** は常に実ワイヤー本文（E2EE 時は暗号文）をハッシュする。
- **`PUT /content` 再開・再試行のべき等性**は暗号文 `Content-Digest` ではなく **平文 `Node-Range`＋最終 `sha256`**（`args.content.sha256` で宣言し、ファイルを使用可能にする前に検証）で判定する — 新しい HPKE 暗号化では試行ごとに暗号文とダイジェストが変わるため —。`args.content.size`/`args.content.sha256` は実際に転送するバイト列を表します: ファイル全体の転送（例: `std.fs.write`、または `offset`/`length`/`max_bytes` を指定しない `std.fs.read`）ではファイル全体、スライス読み（`offset`/`length`/`max_bytes` を指定した `std.fs.read`）では `args.content.sha256` は転送するスライスの SHA-256 で、ファイル全体の `size`/`sha256` はジョブ結果で報告されます（§14）。同じジョブのコンテンツ対象へ同じ平文範囲を再送した場合は、バイトを重複・破損させずべき等に受理しなければなりません（MUST）（部分は `202`、最終は `204`）。`args.content.sha256` との不一致は **`422 DAT601`** を返します。
- `Node-Range` は RFC 9421 署名および HPKE AAD の対象（§4, §5）。

### POST /node/v0/jobs/{id}/live

1 リクエスト 1 画像（`image/jpeg` | `image/png` | `image/webp`）。既定レート上限 `10 req/s`（discovery の `limits.live_rate_limit_per_sec` で設定変更可）。

- `Node-Frame-Seq`: ジョブの最初のフレームで `1` から始まり、実際に送ったフレームごとに `1` ずつ増える整数（ローカルで破棄したフレームは seq を消費しない。ジョブ内でリセットしない）。重複・逆順（`seq <= last_accepted_seq`）は破棄して `204`。
- 平文時メタデータ: `Node-Frame-Meta` ヘッダー＝パディングなし base64url の UTF-8 JSON `{capture_id, width, height, actual_capture_mode, rect?, coord_space?, capture_fallback_reason?, window_title?, app?, mime_type?}`。エンコード後のヘッダー値は **16 KiB**（16384 バイト）以下 MUST（E2EE meta と同じ上限）。Node は収まるよう `window_title`／`app` を UTF-8 文字境界で切り詰め、Server はこれを超えるヘッダーを `413 TRN103` で拒否してよい（MAY）。平文では HTTP `Content-Type` がメディアタイプの正本で、meta の `mime_type` は任意。
- E2EE 時: `Node-Frame-Meta` 省略、`Node-E2EE` の `type="application/x-suzume-live-frame"`。平文本文＝`4B BE meta長（最大 16 KiB）+ meta JSON + 画像バイト列`。E2EE 時は meta の `mime_type` が必須。
- `actual_capture_mode`（全フレームの meta で必須）、`capture_fallback_reason`、`coord_space`（既定 `physical_virtual_desktop`）は単発キャプチャと同じ定義（§12）。`rect` は `coord_space` の座標。
- ライブオプション: `live_options` を省略したとき `live_options.fps` は `5`（1..10）が既定。`live_options.max_frames` は任意で、省略時は無制限（`410 DAT604`・キャンセル・エラーまで継続）。終了結果は `frames_sent` と `last_frame_seq` を報告する。
- **終了条件**: `410 DAT604`（`stopped_reason: "live_gone"`）、`GET /jobs` の `cancel[]` または `/events` 応答の `cancel: true` によるキャンセル（`"cancelled"`、結果は `state: "cancelled"`・`error.code = JOB505`）、`max_frames` 到達（`"max_frames"`）、Node 側障害（`"error"`、結果は `state: "failed"` で `result.error` 必須）。`live_gone` と `max_frames` は `state: "succeeded"` で終わる。他の停止条件と同時にキャンセルを観測した場合は `cancelled` を優先する。配信中も Node は `GET /jobs` のポーリングと `/events` の `cancel` 確認を続け、`poll_wait_sec` 以内にキャンセルで停止すること（§12「ライブストリームのライフサイクル」）。
- **配信中の `429 SYS801`**: Node は次のフレームを送る前に少なくとも `Retry-After` 秒待ち、待機中に予定されたフレームを破棄する（バッファして再生しない。実際に送るフレームの seq は単調のまま）。待機後に継続してもよいし、`stopped_reason: "error"`・`state: "failed"`・`result.error` `SYS801`（再試行可）で終了してもよい。`Retry-After` は応答署名の対象（§4）。
- 成功時 `204`、視聴者なし時は **`410 DAT604`**（`LIVE_GONE`、Node は送信停止）。

## 10. 承認・入力依頼と通知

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

- `request_key` は `node_id` ごとにべき等（同内容は同 `request_id`、別内容は `409 TRN107`）。
- `type`: `approval` | `input`。`input` は `input_schema` を必須とし `options` を含めてはならず、解決応答に `value` を含みます。`approval` は `options`（1 件以上）を必須とし `input_schema` を含めてはなりません。違反は `400 TRN101`。
- `options[]`（approval のみ）: 各選択肢は `id`（リクエスト内で一意）、`kind`、`label` を持ちます。allow 選択肢（`allow_once` または `allow_session`）を少なくとも 1 つ、reject 選択肢（`reject_once` または `reject_always`）を少なくとも 1 つ含める MUST。無ければ `400 TRN101`。
  - `allow_once`: この依頼だけ許可。`allow_session`: 同じ `session.id` について同じ承認スコープ `(requester_id, node_id, operation, resource)` をセッション終了または取り消しまで許可 — 別セッションや別スコープには決して及ばない。`session` が無ければ `allow_once` と同じ。`reject_once`: この依頼を拒否。`reject_always`: 同じセッション・同じ要求者についてその承認スコープを取り消しまで拒否。
- `timeout_sec`: 既定 `600`（範囲 `60–86400`）。
- **承認スコープ**: Server 側の時限承認は **`(requester_id, node_id, operation, resource)`** 単位に限定必須（**MUST**）。
- 呼び出し主体 ID は Server 設定側で付与し、リクエスト本文の自己申告を信用しない。

### GET/DELETE /node/v0/requests/{id}?wait=30

approval には `{"state": "resolved", "option_id": "ok"}`、`type: "input"` には `{"state": "resolved", "value": ...}` を返します。`state`: `pending` | `resolved` | `expired` | `cancelled`。`?wait=` は §2 のロングポーリングパラメータで、待ち時間切れでは Server は現在の状態（例: `pending`）で `200` を返します。`timeout_sec` の経過で pending の依頼は `expired` になり、終了状態は二度と変わりません。`GET` はべき等で、`resolved`・`expired`・`cancelled` の依頼への再取得は毎回同じ終了応答を返します。

- **approval の回答**: `type: "approval"` で `state: "resolved"` のとき `option_id` は必須で、その依頼の `options[].id` のいずれかに一致 MUST。`type: "approval"` では、`option_id` が欠落・未知、または allow でない（`reject_*`）選択肢を指す解決応答はすべて拒否扱い MUST。
- **input の回答**: `type: "input"` の解決応答は `value`（`input_schema` に従う人の回答）を運び、`option_id` は含みません。allow 選択肢の規則は `type: "approval"` のみに適用され、input の回答には適用されません。
- **`DELETE`**: `pending` の依頼を取り下げると `204`、状態は `cancelled`。既に終了した依頼（`resolved`・`expired`・`cancelled`）への `DELETE` はべき等な `204` で状態を変えません（依頼を再び開いたり回答を消したりしない）。未知の `request_id` は `404 TRN106`。

### POST /node/v0/events

ジョブ外通知（`state_changed` | `activity` | `log`）。最大 **256 イベント／回**。全件検証（`204` または `400 TRN101`）。`node_id` ごとに `event_id` で重複排除。秘密情報を含めない。

## 11. 構造化エラーコード（`ABC123`）

形式は **`<CAT><NNN>`**（英大文字 3 文字＋数字 3 桁）。機械可読カタログの正本は [`errors.json`](errors.json)。

各エントリは `code`（再利用・用途変更禁止）・`name`・`http_status`・`scope`（`http` | `result` | `both`）・`retryable`・`deprecated`・`description_en`・`description_ja` を持つ。**`message` / `message_ja` キーは持たない**（表示文字列はクライアント辞書が `code` キーで管理）。

エラーエンベロープ（ワイヤー）:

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

- **ワイヤー上に必須の `message` / `message_ja` はない。** クライアントは `code` を鍵に自前の辞書で翻訳します。
- 任意 `detail`: 安全な人間向けデバッグ情報（秘密情報・トークン・鍵・生ペイロード禁止）。プログラム的にパースしない。
- 任意 `location`: `{ "file", "line", "column", "field" }`（すべて任意）。
- コード固有の追加メンバーも許可（例: `server_time`, `last_seq`, `supported_versions[]`, `storage_max_bytes`）。
- **`scope`**: `http`＝HTTP エラー応答エンベロープのみ; `result`＝ジョブ単位のエラーオブジェクト（ジョブの `result.error`、`ack` 拒否 `{"accepted": false, "error": ...}`、その他ジョブ単位のエラーオブジェクト）のみ; `both`＝両方。`AUT207 NODE_STOPPED` は `both` で、停止中の Node は新規ジョブを `ack` 拒否で `AUT207` を返し、実行中のジョブが途中で停止した場合は `result.error` で `AUT207` を報告します。
- **`result` scope コードの `http_status`**: 助言的（advisory）にすぎません。ジョブ結果は `POST /jobs/{id}/result` で送られ、成功時の HTTP は `204` です。`result` scope のコードがその呼び出しの HTTP ステータスとして送られることはありません。`http_status` は、Server API がその条件を HTTP 応答として表面化させる場合に使う最も近い HTTP ステータスです（例: `JOB504 JOB_TIMEOUT` は `408`、`JOB505 JOB_CANCELLED` は `409`、`OPS713`/`OPS719` は `413`、`SYS802` は `429`）。`OPS708 COMMAND_FAILED` が `200` なのは意図的で、ジョブが完走して結果を `result.error` で報告した（HTTP 交換自体は成功した）ことを表します。クライアントは `http_status` ではなく必ず `code` で分岐しなければなりません（MUST）。

| カテゴリ | プレフィックス | 範囲 |
| --- | --- | --- |
| 通信・フレーミング | `TRN1xx` | 構文、タイムアウト、上限、バージョン、競合 |
| 認証・ペアリング・署名 | `AUT2xx` | 認証、RFC 9421 署名、nonce リプレイ、時計ずれ、停止 |
| E2EE（HPKE） | `CRP3xx` | ポリシー、対応、復号失敗、鍵不一致 |
| 文字コード | `ENC4xx` | 非対応文字コード、厳密デコード失敗 |
| ジョブ・manifest | `JOB5xx` | seq 欠番、ハッシュ不一致、排他ロック競合 |
| 転送・ライブ・保存 | `DAT6xx` | ダイジェスト、レンジ、if_match、視聴者終了、保存容量超過（`507`）、I/O エラー |
| 操作固有 | `OPS7xx` | パス、symlink、キャプチャ、座標範囲、昇格、終了コード、OS・アクセス・パラメータエラー |
| システム・クォータ | `SYS8xx` | レート制限（`429`）、Node 固有クォータ、5xx |

### 11.1 エラーコード一覧（全55件）

| Code | Name | HTTP | Scope | Retry | 説明 |
| --- | --- | --- | --- | --- | --- |
| `TRN101` | `INVALID_REQUEST` | 400 | `both` | `false` | JSONの構文エラー、必須フィールド欠落、ヘッダー構文違反時に返されます。未知のJSONフィールドは無視必須（MUST）であり、このエラーにしてはいけません。 また、std.input.send / std.input.send_screen のアクションの合計待機時間が 60 秒を超えた場合にも返されます。 |
| `TRN102` | `REQUEST_TIMEOUT` | 408 | `http` | `true` | アップロードやチャンク送信がServer側の受信タイムアウト内に完了しなかった場合に返されます。 |
| `TRN103` | `PAYLOAD_TOO_LARGE` | 413 | `both` | `false` | 署名前ペアリング本文（4 KiB）、JSON本文（既定1 MiB）、平文チャンク（既定8 MiB）、ライブフレーム（既定8 MiB）、または過大なジョブ結果の上限超過時に返されます。 |
| `TRN104` | `UNSUPPORTED_MEDIA_TYPE` | 415 | `http` | `false` | エンドポイントが想定外のメディア型を受信した場合（例：/live に画像以外、E2EE中に `application/suzume-node-e2ee` 以外など）に返されます。 |
| `TRN105` | `UNSUPPORTED_VERSION` | 426 | `http` | `false` | Node-Protocol のバージョンまたは URL パスが対応していません。エラーオブジェクトに Server が受け付ける supported_versions[]（例: ["0.2"]）を含めます。Node は GET /.well-known/suzume-node で交渉し、相互対応する最も高いバージョンを選択してください。 |
| `TRN106` | `NOT_FOUND` | 404 | `both` | `false` | 存在しない pairing_id / job_id / request_id / target_id / パスを指定した場合に返されます。 |
| `TRN107` | `CONFLICT` | 409 | `both` | `false` | 同一job_idへの別内容result再送、他node_id（失効済み node_id を含む）に登録済みの鍵の指定、同一request_keyへの別内容送信など状態競合時に返されます。 |
| `AUT201` | `UNAUTHORIZED` | 401 | `http` | `false` | 必須署名がない、keyidが承認済みnode_idと一致しない、またはNodeが失効している場合に返されます。検証済みの AUT201 を受けた Node は直ちに停止し、保存済みの node_key・e2ee_key を破棄して新しい node_key（新しい node_id）で再ペアリングしなければなりません。 |
| `AUT202` | `SIGNATURE_INVALID` | 401 | `http` | `false` | RFC 9421 ecdsa-p256-sha256（raw 64バイト r||s）検証失敗、@authority不一致、Content-Digest不一致時に返されます。 |
| `AUT203` | `SIGNATURE_REPLAY` | 401 | `http` | `false` | 各リクエストの nonce はリプレイ防止ウィンドウ（最低180秒）内で keyid ごとに一意でなければなりません。二重署名の PUT /keys では sig1・sig2 のどちらかで nonce が再利用された場合に AUT203 を返します（署名検証の失敗は AUT202）。 |
| `AUT204` | `CLOCK_SKEW` | 401 | `http` | `true` | エラーオブジェクトに server_time（RFC 3339 UTC）を含めます。NodeはOS時計を変更せずメモリ内オフセット補正を行い、1回再試行できます。 |
| `AUT205` | `FORBIDDEN` | 403 | `both` | `false` | ペアリング受付停止中（pairing: closed）、未承認操作の実行時、または disabled[] セキュリティキルスイッチで無効化された操作（既定拒否）の実行時に返されます。 |
| `AUT206` | `PAIRING_EXPIRED` | 410 | `http` | `false` | 期限切れ、node_commit または reveal の不一致で破棄された pairing_id、または確認コードの不一致が3回に達して破棄された pairing_id へのアクセス（reveal・状態ポーリング）すべてで返されます。 |
| `AUT207` | `NODE_STOPPED` | 403 | `both` | `false` | Node側またはServer側のどちらかが停止中の場合、新しいジョブを開始できません。停止中のNodeは新規ジョブを ack 拒否（accepted=false の error）で AUT207 を返し、実行中のジョブが途中で停止した場合は result.error で AUT207 を報告します。 |
| `CRP301` | `E2EE_REQUIRED` | 403 | `http` | `false` | 本番エンドポイントに平文でアクセスした場合、選択した E2EE スイートが disabled[] で無効化されている場合、または片側が policy=require でもう片方が supported=true・policy=off のため交渉がブロックされた場合に返されます。Node は PUT /node/v{major}/e2ee を再実行して状態を確認してください。 |
| `CRP302` | `E2EE_UNSUPPORTED` | 501 | `http` | `false` | どちらか一方が policy=require で相手が supported=false の場合に返されます（交渉はブロックされ、本番エンドポイントへの平文リクエストは HTTP 501 で失敗します）。 |
| `CRP303` | `E2EE_DECRYPT_FAILED` | 400 | `http` | `false` | 暗号文が81バイト未満（enc 65B + GCMタグ 16B）、AAD不一致、または本文破損時に返されます。 |
| `CRP304` | `E2EE_KEY_MISMATCH` | 409 | `http` | `true` | 鍵交換中に古い kid で暗号化され、猶予期間（既定 300 秒。相手が新しい e2ee_key を公開してから）を過ぎていた場合に返されます。PUT /node/v{major}/e2ee をやり直して再試行してください。 |
| `ENC401` | `UNSUPPORTED_CHARSET` | 415 | `both` | `false` | 生バイト透過モードでは発生しません。明示的なUTF-8変換などにおいて未対応charsetが指定された場合にのみ返されます。 |
| `ENC402` | `INVALID_ENCODING` | 422 | `both` | `false` | 厳密な文字コード変換が明示要求された場合のみ返されます。無損失転送では encoding=base64 で生バイトを保持してください。 |
| `JOB501` | `SEQUENCE_GAP` | 409 | `http` | `true` | エラーオブジェクトに last_seq（Server が連続して受信済みの最後の seq）を含めます。Node は last_seq + 1 から欠落イベントを再送してください。POST /jobs/{id}/events のバッチ内欠番（原子的拒否・部分書き込みなし）と、result.last_seq が Server の連続受信済み seq を超える POST /jobs/{id}/result で返されます。受理済み result の last_seq を超える seq のイベントも JOB501 で拒否されます。 |
| `JOB502` | `OPERATION_HASH_MISMATCH` | 409 | `both` | `false` | Node は operation_hash が手元 manifest の宣言と一致しないジョブを実行してはいけません。operation_hash は送信されたそのままの operation オブジェクトの RFC 8785 JCS に対する SHA-256 です（§14）。heartbeat の manifest_hash ではなく操作単位のハッシュです。 |
| `JOB503` | `RESOURCE_BUSY` | 409 | `both` | `true` | 3プレフィックス規則の排他ロックグループ（std.desktop.session や std.kvm.power など）を持つ操作で、そのロックキー（排他グループ, target_id ?? null）が別の実行中ジョブに占有されている場合に返されます。判定の主体は Server で、占有中のロックキーのジョブは配送せずキューに残します。それでも競合ジョブを受け取った Node は ack を accepted=false・error JOB503（再試行可）で拒否し、ack 後に競合が判明した場合は state="failed" の result.error に JOB503 を報告します。SPEC §7 参照。 |
| `DAT601` | `DIGEST_MISMATCH` | 422 | `both` | `true` | 未検証ファイルを破棄し、オフセット0から再転送してください。 |
| `DAT602` | `RANGE_NOT_SATISFIABLE` | 416 | `http` | `true` | 応答ヘッダーに Node-Offset（受信側が既に受信・保存済みの平文バイト数。Node → Server では Server、Server → Node では Node が受信側）を含め、送信側はその平文オフセットから再開できます。/content の Node-Range は全方向で単一の文法 "bytes <start>-<end>/<total>" を使い、常に平文バイト位置を表します。 |
| `DAT603` | `PRECONDITION_FAILED` | 412 | `both` | `false` | std.fs.write の if_match（明示、または if_mode を省略して if_match だけを渡した場合は if_match モードとみなす）と既存ファイルの SHA-256 が不一致の場合に返されます。if_match モードで対象が存在しない場合も返されます。 |
| `DAT604` | `LIVE_GONE` | 410 | `http` | `false` | 410 を受け取ったら、Node は POST /node/v{major}/jobs/{id}/live への送信を停止しなければなりません。 |
| `DAT605` | `INSUFFICIENT_STORAGE` | 507 | `http` | `false` | このコンテンツの受け入れ先の空き容量が足りず、アップロードを受け付けられない場合（ストレージ容量の上限超過）に返されます。総コンテンツ保存容量の上限を設ける Server は discovery の limits.storage_max_bytes で広告し、上限が既知の場合はこのエラーオブジェクトに storage_max_bytes を含めます。既存のコンテンツを空き容量のために自動削除してはいけません（MUST NOT）。 |
| `OPS701` | `PATH_MISMATCH` | 400 | `result` | `false` | シンボリックリンク・ジャンクション脱出の拒否に使用します。path_mode=native では、Node が曖昧または相対のネイティブパスを拒否した場合にも返されます。std.shell.exec の相対 cwd と、移動先が移動元ディレクトリの配下にある std.fs.move でも返されます。 |
| `OPS702` | `SYMLINK_FORBIDDEN` | 403 | `result` | `false` | シンボリックリンク経由の操作が禁止されている場合に result.error で返されます。 |
| `OPS703` | `STALE_CAPTURE` | 409 | `result` | `true` | 入力をやり直す前に最新のスクリーンショットを取得してください。 Node は入力時に取得済み rect に対してキャプチャ幾何を検証します。capture_id は TTL 満了（推奨 60 秒、上限 300 秒）や幾何・対象の変化で失効します。 |
| `OPS704` | `TARGET_OBSCURED` | 409 | `result` | `true` | 重なり検査によって対象座標が他ウィンドウに隠れていることが検出された場合に返されます。 |
| `OPS705` | `OUT_OF_BOUNDS` | 400 | `result` | `false` | ウィンドウ指定の std.input.send および画面指定の std.input.send_screen の両方に適用されます。 ウィンドウ対象の std.input.send の座標は対象キャプチャ rect からの相対、画面対象の std.input.send_screen の座標は coord_space の絶対座標で、対象画面の rect に対して範囲チェックされます（外側は OPS705）。 |
| `OPS706` | `SECURE_DESKTOP` | 403 | `result` | `false` | OSの保護されたデスクトップ表示中はキャプチャや入力を行えません。 |
| `OPS707` | `ELEVATION_FAILED` | 403 | `result` | `false` | 通常権限で失敗した際に、Nodeは勝手に管理者昇格してはいけません。 |
| `OPS708` | `COMMAND_FAILED` | 200 | `result` | `false` | ジョブの result.error に output.exit_code と併せて記録されます。 POST /node/v{major}/jobs/{id}/result では result.error に OPS708、result.output に exit_code を入れて state="failed" で報告します。 |
| `OPS709` | `UNSUPPORTED_OPERATION` | 501 | `both` | `false` | manifest に含まれない操作、または OS・ハードウェア非対応の操作時に返されます。 actor.overlay:true が features["std.input.overlay"]=true を宣言していない Node（オーバーレイ非対応環境）に送られた場合や、Node のプラットフォームで未対応の system_action でも返されます。 |
| `SYS801` | `RATE_LIMITED` | 429 | `both` | `true` | Retry-After 秒以上待ってから再試行してください。ペアリング系エンドポイント（POST /pair・reveal・GET /pair/{id}）のレート制限、および承認待ちペアリングキュー満杯（pending_pairing_max）時に使われます。キュー満杯による拒否は IP 単位のいたずら判定には数えません。存在する場合は応答署名で保護されます。 POST /jobs/{id}/live でライブフレームのレートが live_rate_limit_per_sec を超えたときにも返されます。Node は Retry-After を守って待機中のフレームを破棄するか、stopped_reason error と result.error SYS801 でストリームを終了します。Retry-After は応答署名の対象です。 |
| `SYS802` | `QUOTA_EXCEEDED` | 429 | `result` | `false` | AI推論の課金・APIクレジット・ハードウェア制限など、Node固有クォータ超過時の汎用エラーです。Node 側のクォータ・予算を使い切った場合に result.error で報告されます。 |
| `SYS803` | `INTERNAL_ERROR` | 500 | `both` | `true` | ジッター付きの指数バックオフ（最大60秒）で再試行してください。 |
| `SYS804` | `UNAVAILABLE` | 503 | `both` | `true` | Server、またはブリッジ配下の子機器（target）がオフライン・再起動中の場合に返されます。 |
| `JOB504` | `JOB_TIMEOUT` | 408 | `result` | `true` | Node 上のジョブ実行が timeout_sec を超過しました。Node はジョブのプロセスツリーを終了し、保持しているロック・入力状態を解放しなければなりません。state="failed"・result.error JOB504 で報告し、操作が timed_out を定義する場合（std.shell.exec など）は output.timed_out=true とします。timeout_sec は実行時間のみを数えます。 |
| `JOB505` | `JOB_CANCELLED` | 409 | `both` | `false` | Server またはユーザーの要求によりジョブ実行がキャンセルされました。Node はジョブのプロセスツリーを終了し、保持しているロック・入力状態を解放しなければなりません。キャンセル結果は state="cancelled" と result.error のコード JOB505 を必須とします。ack 処理前にキャンセルされたジョブへの POST /jobs/{id}/ack でも HTTP 409 エラーエンベロープとして返されます（ack よりキャンセルが優先）。 |
| `JOB506` | `JOB_EXPIRED` | 409 | `http` | `false` | POST /jobs/{id}/ack で、ジョブの ack_within_sec 期限を過ぎた（ack 前に期限切れとなり再配布可能になった）場合に HTTP 409 エラーエンベロープとして返されます。Node は実行を開始してはなりません。 |
| `OPS710` | `DIR_NOT_EMPTY` | 409 | `result` | `false` | 対象ディレクトリが空ではないため std.fs.delete が拒否されました（再帰削除は行いません）。 |
| `OPS711` | `ROOT_DELETE_FORBIDDEN` | 403 | `result` | `false` | 対象がドライブルート・マウントルート・UNC 共有ルート・ボリュームルートのため std.fs.delete が拒否されました。 |
| `OPS712` | `ELEMENT_AMBIGUOUS` | 409 | `result` | `true` | 指定された element_id が複数の UI 要素に一致したか、一致した要素が無効（disabled）です。 element_id は window_id 内の一意で有効な要素に解決される必要があり、不明な element_id や別ウィンドウの要素は OPS716 を返します。 |
| `OPS713` | `IMAGE_LIMIT_EXCEEDED` | 413 | `result` | `false` | スクリーンショットの解像度または総画素数が上限（16384x16384 かつ 64M 画素）を超過しました。 |
| `OPS714` | `ALREADY_EXISTS` | 409 | `result` | `false` | 対象が既に存在します: if_mode="create_only" の std.fs.write、parents が false で既存ディレクトリ（またはパス成分がファイル）に対する std.fs.mkdir、create_only または overwrite で dst が既存の std.fs.move（既存ディレクトリの dst は置き換えません）。 |
| `OPS715` | `OS_ACCESS_DENIED` | 403 | `result` | `false` | OS が対象へのアクセスを拒否した場合（ACL・権限不足、共有違反、読み取り専用ファイル、使用中のファイル）、または access が "ro" のマウントへ書き込み系 std.fs.* 操作を行った場合に返されます。 |
| `OPS716` | `TARGET_NOT_FOUND` | 404 | `result` | `false` | 対象が存在しない場合に返されます: std.fs.stat/read/move/delete のファイル・ディレクトリ、parents=false の std.fs.mkdir で親ディレクトリが無い場合、不明な window_id、不明な monitor:n、不明な element_id。job_id や pairing_id などのプロトコル識別子が不明な場合は TRN106 です。 |
| `OPS717` | `COMMAND_LAUNCH_FAILED` | 500 | `result` | `false` | std.shell.exec がプロセスを起動できない場合（実行ファイルやシェルが見つからない、spawn 失敗、cwd が存在しない・ディレクトリでない）に返されます。起動後に非ゼロ終了した OPS708 とは区別します。 |
| `OPS718` | `UNSUPPORTED_PARAMETER` | 400 | `result` | `false` | スキーマ上は有効なパラメータ値でも、この Node や OS では対応していない場合に返されます（例: format="webp"、pinch アクション、Linux での capture_mode="wgc"、supports_if_match=false のマウントでの if_mode="if_match"、マウントの allowed_mime 外の mime_type、ディレクトリへの std.fs.read、不正または期限切れの std.fs.list cursor、マウント／ボリュームをまたぐ std.fs.move）。操作自体が無い・OS 非対応の OPS709 とは区別します。 未対応の capture_mode 値、未対応の明示的スクリーンショット形式（例: WebP エンコーダの無い format="webp"）でも返されます。 |
| `OPS719` | `ENCODE_TOO_LARGE` | 413 | `result` | `false` | エンコード後の出力が要求された max_bytes の予算に収まらない場合（例: スクリーンショットやファイルのエンコード後サイズが max_bytes を超える）、またはマウントの max_file_bytes を超える場合（それを超える std.fs.write、より大きいファイルの std.fs.read）に返されます。解像度・画素数の上限である OPS713 とは区別します。 |
| `DAT606` | `IO_ERROR` | 500 | `result` | `true` | 転送中・書き込み中に下位の I/O が失敗した場合（ディスク満杯、broken pipe、読み書きエラー）に返されます。冪等な操作では再試行可能です。 |

### 11.2 `std.*` 障害時のエラーマッピング

| `std.*` の障害 | コード | Scope | 再試行 |
| --- | --- | --- | --- |
| OS がアクセス拒否: ACL／権限、共有違反、読み取り専用・使用中ファイル | `OPS715` `OS_ACCESS_DENIED` | `result` | 不可 |
| 対象が存在しない: ファイル／ディレクトリ、不明な `window_id`、不明な `monitor:n`、不明な `element_id` | `OPS716` `TARGET_NOT_FOUND` | `result` | 不可 |
| プロセス起動失敗: 実行ファイル／シェル不在、spawn 失敗（`std.shell.exec`） | `OPS717` `COMMAND_LAUNCH_FAILED` | `result` | 不可 |
| 値はスキーマ上有効だがこの Node／OS では未対応（`format: "webp"`、`pinch`、Linux での `capture_mode: "wgc"`） | `OPS718` `UNSUPPORTED_PARAMETER` | `result` | 不可 |
| エンコード後出力が `max_bytes` を超過（解像度ではなくサイズ） | `OPS719` `ENCODE_TOO_LARGE` | `result` | 不可 |
| 一般的 I/O 失敗: ディスク満杯、broken pipe、転送中の読み書きエラー | `DAT606` `IO_ERROR` | `result` | 可 |
| コマンドが起動して非ゼロ終了（`std.shell.exec`） | `OPS708` `COMMAND_FAILED` | `result` | 不可 |
| スクリーンショットの解像度・画素数が上限超過（16384x16384／64M px） | `OPS713` `IMAGE_LIMIT_EXCEEDED` | `result` | 不可 |
| 対象が既に存在（`std.fs.write` の `create_only`、`parents: false` の `std.fs.mkdir`） | `OPS714` `ALREADY_EXISTS` | `result` | 不可 |
| 不明なプロトコル識別子（`job_id`, `pairing_id`, `request_id`, `target_id`）またはエンドポイントパス | `TRN106` `NOT_FOUND` | `both` | 不可 |
| 操作が manifest に無い・OS 非対応 | `OPS709` `UNSUPPORTED_OPERATION` | `both` | 不可 |
| コンテンツのアップロード拒否: 受け入れ先の保存容量上限超過 | `DAT605` `INSUFFICIENT_STORAGE` | `http` | 不可 |

`OPS709` は操作レベルの条件（操作自体が提供されていない場合の HTTP `501`）、`OPS718` は対応済み操作の中でのパラメータ値レベルの条件（HTTP `400` 相当）です。`TRN106` はプロトコル識別子、`OPS716` は操作が到達する OS レベルの対象を対象にします。`OPS708` と `OPS717` は別物で、起動して非ゼロ終了したプロセスと、起動できなかったプロセスです。

## 12. 標準操作（`std.*`）

Node 種別を固定せず、対応するサブセットだけを宣言します。共通型: `Rect {x,y,width,height}`（キャプチャの `coord_space` の整数座標。別の `coord_space` を報告しない限り物理ピクセル）、`Point {x,y}`、`sha256: "sha256:<hex>"`、`path`（ネイティブまたは `/` 区切り。Windows `\\?\Volume{...}\` と UNC 対応、曖昧な `\foo\bar` は拒否）。

完全な機械可読定義（JSON Schema）は [`operations.json`](operations.json)。各操作は `name`, `status`（`stable` | `dev` | `deprecated` | `blocked`）, `since`, `deprecated_since`, `removed_in`, `risk`, `exclusive`, `idempotent`, `cancellable`, `summary`, `summary_ja`, `input_schema`, `output_schema` を持つ。

| 操作 | risk | exclusive | べき等 | 概要 |
| --- | --- | --- | --- | --- |
| `std.node.ping` | read | — | true | `{"time": "..."}`（RFC 3339 UTC）を返す |
| `std.node.info` | read | — | true | 実行環境の OS・arch・timezone・`default_charset`・`supported_charsets[]`・`software` に加え、任意で `elevated`・`session_id`・`dpi_awareness`・`capture_backends[]`・`features{}`・`limits{}` を返す |
| `std.shell.exec` | destructive | — | false | コマンド実行（`command` ≤ 32 KiB, `cwd` ≤ 4 KiB 絶対パス, `shell?` 既定 `auto` = Windows は `cmd`・POSIX は `sh`, `args[]?` は `shell: "direct"` のときのみ, `env?`（null で解除）, `stdin?`/`stdin_base64?`, `elevated?`, `output_encoding?`: 既定 `"raw"` または IANA 名/`cp932`/`ms932`/`"utf-8"`）。出力は `shell_used`・`timed_out`・`signal`（Windows は `""`）を報告 |
| `std.fs.list` | read | — | true | 1 ページ最大 2000 件、名前の生バイト昇順。`truncated`＋`next_cursor`（`truncated: true` のときのみ `next_cursor` 必須）。不正な `cursor` は `OPS718`、`modified_at` は RFC 3339 UTC。非 UTF-8 名は任意で `raw_name_base64`（base64url）/ `name_charset` |
| `std.fs.stat` | read | — | true | 単一エントリのメタデータ（`exists`, `kind`, `size`, `modified_at`, `sha256` — 通常ファイルでは必須、非通常エントリでは省略） |
| `std.fs.read` | read | — | true | `/content` でファイル（またはスライス: `offset` 既定 0・`length`・`max_bytes` 超過分は `truncated: true` で切り詰め）をストリーム転送。`content` は任意（スライス記述子。省略時はメタデータのみ）。ファイル全体の `{size, sha256}` ＋ `{slice_offset, slice_size, eof, truncated?, charset?, charset_source?}` を返す。ディレクトリは `OPS718` |
| `std.fs.write` | write | — | false | `/content` ストリーム書込。`content`（**必須**）、`if_mode`（既定 `create_only` \| `if_match` \| `overwrite`）、`if_match?`（`DAT603`。`if_mode` を省略して `if_match` だけなら `if_match` 扱い、`if_match` で対象不在も `DAT603`）、`charset_hint?` |
| `std.fs.mkdir` | write | — | false | ディレクトリ作成（任意 `parents: true`）。`parents: false` は既存なら `OPS714`、親が無ければ `OPS716`。`parents: true` は既存なら created: false で成功、ファイル成分があれば `OPS714` |
| `std.fs.move` | write | — | false | 同一マウント内で `src` → `dst` をアトミック移動・リネーム（既定 `create_only` \| `overwrite`）。src 不在 → `OPS716`、dst 既存 → `OPS714`（既存ディレクトリの dst は置き換えない）、マウント／ボリュームまたぎ → `OPS718`、dst が src の配下 → `OPS701` |
| `std.fs.delete` | destructive | — | false | ファイル・symlink（リンク自体）・空ディレクトリの非再帰削除。ドライブ/マウント/ボリュームルート（`OPS711`）および空でないディレクトリ（`OPS710`）を拒否。対象不在は `OPS716`（`deleted: false` は返さない） |
| `std.desktop.monitors` | read | — | true | 接続モニタ一覧（`index`, `rect`, `work_area`, `primary`, `dpi`, `scale_factor`, `rotation`）。`index` は `std.desktop.screenshot` / `std.input.send_screen` の `monitor:<n>` が指す 0 始まりのインデックス |
| `std.desktop.windows` | read | — | true | `{"windows": [...]}`（任意 `foreground`/`minimized`/`elevated`/`monitor`/`dpi`/`scale_factor`、OS ハンドル再利用検出用の `pid`＋`created_at`）。`window_id` はウィンドウ存続中は不変 |
| `std.desktop.screenshot` | read | `std.desktop.capture` | false | `/content`（`live: true` 時は `/live`）。`window_id` XOR `screen`（両方省略時は `"screen"`＝プライマリ）。`format`: `auto` \| `png`（既定） \| `jpeg` \| `webp`（明示値は厳格・無言フォールバック禁止）。`capture_mode`: 既知のバックエンドまたは `^[a-z0-9_.-]+$` の実装定義名。結果は `actual_capture_mode` 必須。最大 `16384x16384`・`64M` 画素（`OPS713`）、`max_bytes` に収まらない場合は `OPS719` |
| `std.desktop.elements` | read | — | true | `{"elements": [...], "truncated": bool}`（最大 500 件・先行順。要素 `id` は 1 応答内で一意、任意で `parent_id`/`depth`/`bounds_norm`/`center`。`role` 完全一致・大小文字非区別／`name` 部分一致／`max_depth` フィルタ。0 件一致は空配列で 200。無効要素は `enabled: false` で列挙） |
| `std.desktop.window` | write | `std.desktop.session` | false | `focus` / `minimize` / `maximize` / `restore` / `close`（`force?`。`force: true` は `close` のみ＝所有プロセス強制終了） / `move`（`x,y` 必須＝仮想デスクトップ物理ピクセルの外枠左上） / `resize`（`width,height >= 1` 必須＝外枠の物理ピクセルサイズ）。`state` は操作後の状態。不明／閉じたウィンドウは `OPS716` |
| `std.input.send` | destructive | `std.desktop.session` | false | ウィンドウ対象入力。`window_id` ＋（`capture_id` または `element_id`）必須。pixel `x/y` は**対象キャプチャ `rect` 原点からの相対**、normalized 0..1000 は `rect.width/height` に写像。`element_id` での省略座標は要素中心。`actions` 1–100、待機計 ≤ 60s（超過は `TRN101`）、`long_press` 50–30000 ms、`type_text` ≤ 4096 UTF-8 B、`paste` ≤ 256 KiB |
| `std.input.send_screen` | destructive | `std.desktop.session` | false | `screen` / `screen:all` / `monitor:<n>`（`n` = `std.desktop.monitors[].index`）ごとに**別権限・別承認必須**。pixel `x/y` は**capture の `coord_space` の絶対座標**、normalized は対象画面の `rect` に写像。`capture_id` と対象画面 `rect` の範囲チェック必須（`OPS705`）。待機計 ≤ 60s（超過は `TRN101`）。空 `window_id` の `"screen"` フォールバック禁止 |
| `std.clipboard.get` | read | `std.desktop.session` | true | 最大 256 KiB。`{text}`＋任意 `sensitive` / `data_base64` / `charset` / `truncated`。機密除外マーカー付き内容は**返してはならない**: `{text: "", sensitive: true}`。切り詰め時は `truncated` を true に必須 |
| `std.clipboard.set` | write | `std.desktop.session` | true | 最大 256 KiB。`text` と `data_base64` の排他（`oneOf`）。`charset` は `data_base64` とのみ有効（`text` との併用禁止）。出力は `bytes_written` 必須 |
| `std.kvm.power` | destructive | `std.kvm.power` | false | 電源操作（`on` / `off` / `reset` / `cycle` / `status`、`off`/`reset`/`cycle` のみ `force` 可、任意 `boot_device`） |
| `std.model.list` | read | — | true | Node ローカルの利用可能モデル一覧・機能（`{"models": [...]}`） |
| `std.model.generate` | write | — | false | 汎用推論・生成（`model`, `messages` XOR `prompt`, `params?`, `stream?`）。`events`（`model_delta`）でストリーム、予算・課金は Node 自律管理（`SYS802`、`result.usage` は `output` と兄弟） |

### 座標空間と入力ジオメトリ（規範）

- **共通型**: `Rect {x,y,width,height}` と `Point {x,y}` はキャプチャの `coord_space` の整数座標を持ちます（別の `coord_space` を報告しない限り物理ピクセル）。`coord_space` の値: `physical_virtual_desktop`（既定。OS 仮想デスクトップの物理ピクセル、プライマリモニタ左上が `(0,0)`、その左／上にあるモニタは負の x/y）、`logical_points`（OS の論理ポイント。例: macOS/iOS のポイント）、`dp`（Android の density-independent pixels）、`framebuffer`（KVM/IPMI/v4l2/framebuffer の生フレームバッファピクセル、原点はフレームバッファ左上）。
- **スクリーンショットの幾何**: `std.desktop.screenshot` の結果で、`rect` は `coord_space` の取得領域（デスクトップでは仮想デスクトップの絶対座標）、`width`/`height` はエンコード画像のピクセル寸法で、`max_width` で縮小した場合は `rect.width`/`rect.height` より小さくなることがあります。座標計算（pixel・normalized・`bounds_norm`）は常に `rect` を使い、**`width`/`height` は使いません**。
- **`std.input.send`（ウィンドウ対象）**: pixel の `x`/`y` は**対象キャプチャの `rect` 原点からの相対**（左上 = `(0,0)`）で `coord_space` の単位です: 絶対座標 = `rect.x + x`、`rect.y + y`。有効範囲は `0 <= x < rect.width`、`0 <= y < rect.height`、外側は `OPS705`。`coord_mode: "normalized"` の `n`（`0..1000`）は `rect.width`/`rect.height` に対して `clamp(floor(n * (size - 1) / 1000), 0, size - 1)` で写像します（`n = 1000` が `OPS705` にならない）。`normalized` の座標は小数の数値も可、`pixel` の座標は整数です（`operations.json` の `$defs/input_action` の座標項目は `number` で、操作スキーマが `pixel` では integer、`normalized` では `0..1000` の `number` に絞ります）。
- **`std.input.send_screen`（画面対象）**: pixel の `x`/`y` は**キャプチャの `coord_space` の絶対座標**（仮想デスクトップの物理ピクセルは負になり得る）。`"screen"` = プライマリモニタ、`"screen:all"` = 仮想デスクトップ全体の外接矩形、`"monitor:<n>"` = `std.desktop.monitors` の `index` が `n` のモニタ。normalized の `n` は x を `rect.x + clamp(floor(n * (size - 1) / 1000), 0, size - 1)`（`rect.width` 使用）、y を `rect.y + clamp(floor(n * (size - 1) / 1000), 0, size - 1)`（`rect.height` 使用）で写像します。ここで `rect` は指定した画面対象の取得矩形です。pixel 座標は同じ `rect` で範囲チェックし、外側は `OPS705`。`screen` は `capture_id` の画面対象と一致しなければならず、不一致または失効した `capture_id` は `OPS703`。
- **`std.desktop.elements`**: `rect` と `center` は出力の `coord_space` の絶対座標、`bounds_norm` は参照矩形（対象ウィンドウの `rect`、`capture_id` 指定時はキャプチャの `rect`）に対する `0..1000` の整数 `Rect` です — `x = clamp(floor((rect.x - ref.x) * 1000 / max(ref.width - 1, 1)), 0, 1000)`、`width = clamp(round(rect.width * 1000 / ref.width), 0, 1000)`（y/height も `ref.y`/`ref.height` に対して同様）。要素の中心は `std.input.send` が `element_id` で省略座標を埋めるときに使う点です。
- **`std.desktop.window`**: `move` の `x`/`y` はウィンドウの**外枠**（タイトルバー・枠を含む）左上の**仮想デスクトップ物理ピクセル**、`resize` の `width`/`height` は**外枠**の物理ピクセルサイズ（クライアント領域ではない）です。`move`/`resize` の前に最小化／最大化ウィンドウは通常状態へ戻します。
- **`live_frame_meta`**: ライブフレームのメタデータは `coord_space`（既定 `physical_virtual_desktop`）と、その空間での `rect` を持ち、単発キャプチャと同じ定義を使います。

### キャプチャバックエンド・スクリーンショットオプション・capture_id 検証（規範）

- **`capture_mode` / `actual_capture_mode`**: `capture_mode`（リクエスト、既定 `"auto"`）と `actual_capture_mode`（結果、必須）は、既知の値 `wgc`, `gdi`, `screencapturekit`, `pipewire`, `xshm`, `mediaprojection`, `replaykit`, `v4l2`, `ipmi`, `framebuffer` と、**`^[a-z0-9_.-]+$` に一致する実装定義のバックエンド名**を受け付けます。未知の実装名はスキーマエラーにせずそのまま報告します（新しいバックエンドにプロトコルの bump は不要）。その Node が使えない値は `OPS718 UNSUPPORTED_PARAMETER`。`capture_mode: "auto"` は利用可能な最良のバックエンドを選んでフォールバックします（推奨順 — Windows: `wgc` → `gdi`、macOS: `screencapturekit`、Linux: `pipewire` → `xshm` → `framebuffer`、Android: `mediaprojection`、iOS: `replaykit`、ハードウェア: `v4l2`/`ipmi`/`framebuffer`）。`auto` のとき Node は選んだバックエンドを `actual_capture_mode` で必ず報告し（MUST）、明示した `capture_mode` からフォールバックした場合は `actual_capture_mode` が異なり `capture_fallback_reason` を設定 MUST。
- **`capture_fallback_reason` の語彙（非規範）**: 推奨値 `wgc_unsupported`, `wgc_denied`, `wgc_timeout`, `wgc_capture_failed`, `wgc_backoff`, `backend_unsupported`, `backend_denied`, `backend_timeout`, `backend_failed`, `auto_no_backend`, `policy_disabled`。`^[a-z0-9_.-]+$` に一致する他の小文字名も許容し、Server は未知の値を拒否してはなりません。要求したバックエンドを使えたとき（または `auto` でフォールバックなし）は省略します。
- **スクリーンショットのオプション**:
  - `format` の既定は `"png"`。明示した `png` / `jpeg` / `webp` は必ず守り（MUST）、別形式への無言フォールバックは禁止（エンコーダ未対応、例: `webp` は `OPS718`、`max_bytes` に収まらない場合は `OPS719`）。`format: "auto"` は Node が png/jpeg（または webp）を選び `mime_type` で報告します。
  - `quality`（1..100、既定 85）は非可逆の `jpeg`/`webp` に適用し、可逆の `png` では無視します。
  - `webp` は任意: WebP エンコーダを持たない Node は `OPS718` を返します。
  - `max_width` は縦横比を保って縮小し（拡大しない、`width <= max_width`、高さは最近接整数で 1 以上）、高品質フィルタ（bilinear 以上）を使います。
  - `max_bytes`: 明示形式では収まらなければ `OPS719`（品質・形式の無言変更なし）。`format: "auto"` では品質低下・縮小で収める努力をしてよく（MAY）、それでも収まらなければ `OPS719`。
  - `window_id` と `screen` の両方を省略すると `"screen"`（プライマリモニタ）。`std.input.send_screen` は常に明示的な `screen` が必要です。
- **`capture_id` の TTL と失効検出**: 60 秒の TTL は推奨（SHOULD、助言）、300 秒の上限は規範（MUST）。TTL は Node が強制し、スクリーンショット結果には報告しません。Server は 300 秒上限を超えて固定 TTL を仮定してはなりません。「フォーカス遷移」は**対象ウィンドウから他のウィンドウへ、または対象ウィンドウへ**フォアグラウンドが変わったことを意味します（無関係な場所でのフォーカス変更ではない）。Node はイベント購読を必須としません — 入力時の幾何検証で十分です: 現在のウィンドウ／モニタの `rect`・DPI・フォアグラウンドウィンドウを取得時の幾何と比較する（入力時のポーリング、またはリサイズ／移動・`WM_DPICHANGED`・フォアグラウンドウィンドウイベント・ディスプレイ構成変更・セッションロック／保護デスクトップイベントの購読）。変化・保護デスクトップ・停止／切断・TTL 満了のいずれかで `capture_id` を失効し、その後の使用は `409 OPS703`。`capture_id` は失効するまで複数回の入力呼び出しに使えます（次の 1 回限りではない）。

### デスクトップ要素モデルとウィンドウ同一性（規範）

- **要素モデル**: 各要素は必須で一意な `id` を持ち、任意で `role`, `name`, `rect`, `enabled`, `value`, `focused`, `bounds_norm`, `center`, `parent_id`, `depth` を持ちます。`depth` はトップレベル／ルート要素が 0、子が親の depth + 1。`parent_id` がある場合は同じ応答内の別要素の `id` と一致 MUST。要素は先行順（depth-first pre-order）で返します。`max_depth` は `depth <= max_depth` に絞り（上限内の親は含まれる）、`id` は 1 応答内で一意 MUST、取得／ウィンドウの幾何が変わらず `capture_id` の寿命内（推奨 60 秒、上限 300 秒）は後続の入力に使えます。不明・失効した `element_id` は `OPS716`。
- **ロール語彙（非規範）**: `window`, `dialog`, `menu`, `menubar`, `menuitem`, `toolbar`, `button`, `checkbox`, `radio`, `switch`, `text`, `textbox`, `password`, `combobox`, `list`, `listitem`, `table`, `cell`, `tree`, `treeitem`, `tab`, `tablist`, `slider`, `progressbar`, `image`, `link`, `scrollbar`, `group`, `pane`, `document`, `unknown`。`role` は自由文字列（プラットフォーム固有のロールも可）。
- **フィルタと 0 件**: `role` は完全一致・大小文字非区別、`name` は部分一致・大小文字非区別（Unicode simple case fold）。0 件一致は HTTP 200 で `{"elements": [], "truncated": false}`（エラーではない）。無効要素は `enabled: false` で含めます（無効要素を拒否するのは `element_id` 入力のみで `OPS712`）。500 件を超えて一致したら `truncated: true` とし、先行順の最初の 500 件を返します。
- **キャプチャ文脈**: `max_width` で縮小したスクリーンショットの `capture_id` も `std.desktop.elements` に使えます。入力に `capture_id` を渡した場合は応答でエコーし、`coord_space` を報告します。`rect`/`center` は `coord_space` の絶対座標、`bounds_norm` はキャプチャ／ウィンドウの `rect` を参照矩形とします（「座標空間」参照）。
- **`id` 以外のウィンドウ同一性**: `std.desktop.windows` の各要素は `pid`（1 以上の整数）と `created_at`（RFC 3339 UTC）を含める SHOULD。`window_id` はウィンドウ存続中は不変ですが、OS は閉じたウィンドウのハンドル id を新しいウィンドウに再利用できます。以前の `window_id` を時間をおいて再利用する前に、Server は以前のスナップショットと `pid`/`created_at` を比較するか、ウィンドウ一覧を再取得する SHOULD。

### ウィンドウ制御の意味論（規範）

- `std.desktop.window` の `move` は外枠左上の仮想デスクトップ物理ピクセル `x`,`y`、`resize` は外枠の物理ピクセル `width`,`height`（`1..32768`）。どちらも先に最小化／最大化ウィンドウを通常状態へ戻します。
- `force` は `action: "close"` でのみ有効: `force: false`（既定）は通常のクローズ要求を出し、有界の待機後の状態を報告します。`force: true` は穏当な経路を飛ばしてウィンドウの所有プロセスを強制終了します。`close` 以外で `force: true` は無効（`TRN101`）。
- 出力 `state` は**操作後**の状態: `normal` | `minimized` | `maximized` | `closed` | `unknown`。`close` では、操作後にウィンドウが存在しなければ `closed`（強制終了の成功時は常に。通常クローズは有界の待機後）、そうでなければ残っている状態を返します。`focus`/`minimize`/`maximize`/`restore`/`move`/`resize` は結果の状態を返します。不明または既に閉じた `window_id` は `OPS716 TARGET_NOT_FOUND`。

### 入力アクション・キー名・スクロール・システムアクションの意味論（規範）

- **ウィンドウ対象の座標**: 「座標空間」参照。pixel は対象キャプチャの `rect` 原点からの相対、normalized は `rect.width`/`rect.height` に写像します。
- **`element_id` による補完**: `std.input.send` に `element_id` がある場合、省略されたポインタ座標（`click`, `move`, `double_click`, `right_click`, `scroll`, `long_press`, `mouse_down`, `mouse_up`, `pinch` の `x`/`y`、および `drag`/`swipe` の省略された端点 `x1`/`y1`/`x2`/`y2`）は要素中心で補完されます。`element_id` は `window_id` 内で解決 MUST: 見つからない（別ウィンドウの要素を含む）→ `OPS716`、複数一致または無効要素 → `OPS712`。
- **`element_id` 無しでの省略座標**: `move`, `double_click`, `right_click`, `drag`/`swipe` は座標が必須（スキーマ。無ければ `TRN101`）。`click`（および他のポインタアクション）で `x`/`y` を省略した場合は現在のポインタ位置で action します。
- **キー名**: `$defs/canonical_key_names` は正規名のみの集合です: 修飾キー（`ctrl`, `shift`, `alt`, `meta`）、ナビゲーション、`f1..f24`、`a..z`、`0..9`、記号、テンキー（`numpad0..numpad9`, `numpad_add`, `numpad_subtract`, `numpad_multiply`, `numpad_divide`, `numpad_decimal`, `numpad_enter`）、ロック（`capslock`, `numlock`, `scrolllock`）、`printscreen`, `pause`, `menu`。入力は `$defs/key_name` の文書化された別名（`control`→`ctrl`, `super`/`win`/`cmd`/`command`→`meta`, `return`→`enter`, `esc`→`escape`, `del`→`delete`, `apps`→`menu`）も使え、Node と Server は正規名に解決します。`key` はキー名をちょうど 1 つだけ取り（`"ctrl+c"` のようなコード文字列は `TRN101` で拒否）、コードは `key_down`/`key_up` で表現します。未知のキー名は `OPS709`。`key_up` は列挙した順にキーを解放します（`key_down` の順序を逆にする必要はない）。エラー・キャンセル・ジョブ終了時には保持中の全キーを解放します。
- **`scroll`**: `delta_x`/`delta_y` は `-100..100` の整数で単位はホイールのノッチ。正の `delta_y` は**下**へ（ホイールを手前へ）スクロール、負の `delta_y` は**上**へ、正の `delta_x` は**右**へ、負の `delta_x` は**左**へスクロールします。1 単位 = 1 ホイールノッチ（Windows の 120 `WHEEL_DELTA` など。Node は符号と大きさを保つ MUST）。`x`/`y` があればポインタを先にそこへ移動し、その点でホイールを送ります（`element_id` なら要素中心、無ければ現在のポインタ位置）。横ホイールの無いプラットフォームでは Shift+ホイール等で符号を保って横スクロールをエミュレートします。ゼロの delta は no-op。
- **合計待機予算**: 1 回の `std.input.send` / `std.input.send_screen` 呼び出し内の `wait`、`long_press`（最大 30000 ms）、`drag`/`swipe`、`type_keys` 遅延の合計は 60 秒を超えてはならず（MUST NOT）、超過は **`TRN101 INVALID_REQUEST`**（400、scope `both`。ack 拒否または `result.error`）で拒否します — `OPS701` は使いません。
- **`system_action` のプラットフォーム対応表（非規範）** — 未対応アクションは `OPS709` を返す MUST:

| action | Windows | macOS | Linux | Android | iOS |
| --- | --- | --- | --- | --- | --- |
| `volume_up`, `volume_down`, `volume_mute` | yes | yes | partial（デスクトップ／音声サーバ依存） | yes | no |
| `home` | no | no | no | yes | no |
| `recents` | no | no | no | yes | no |
| `overview` | partial（Win+Tab エミュレーション） | partial | partial（デスクトップ依存） | yes | no |
| `back` | no | no | partial | yes | no |
| `lock_screen` | yes | yes | partial（loginctl／デスクトップ） | partial（デバイス管理者） | no |
| `sleep` | yes | yes | partial（systemd/logind） | no | no |
| `power` | partial（権限が必要） | partial | partial（権限が必要） | no | no |
| `escape` | yes | yes | yes | yes | partial |
| `notifications` | partial（Win+N エミュレーション） | partial | partial | yes | partial |
| `ctrl_alt_del` | no（Secure Attention Sequence は SendInput で合成不可） | no | no | no | no |

`yes` = OS API または文書化されたショートカットで通常可能、`partial` = デスクトップ・版・権限依存のベストエフォート、`no` = Node は `OPS709` を返す MUST。

### ライブストリームのライフサイクルとフレームメタデータ（規範）

- **既定値**: `live_options.fps` の既定は `5`（1..10）、`live_options.max_frames` は任意 — 省略時は無制限で `410 DAT604`、キャンセル、エラーまで続きます。フレームは Node がレート制御し、広告された `live_rate_limit_per_sec` を超えない SHOULD。
- **フレーム seq**: `Node-Frame-Seq` はジョブの最初のフレームで `1` から始まり、実際に送ったフレームごとに `1` ずつ増えます（破棄フレームは seq を消費しない。ジョブ内でリセットしない）。終了結果は `frames_sent`（`204` で受理されたフレーム数）と `last_frame_seq`（送った最大 seq、無ければ `0`）を報告します。
- **フレームメタデータ**: 各フレームの `live_frame_meta` は `capture_id`, `width`, `height`, `actual_capture_mode`（全モードで必須）と、任意で `rect`, `window_title`, `app`, `mime_type`, `capture_fallback_reason`, `coord_space` を持ちます。平文の `Node-Frame-Meta` ヘッダーはパディングなし base64url の UTF-8 JSON で **16 KiB**（16384 バイト、E2EE meta と同じ上限）以下 MUST。Node は収まるよう `window_title`/`app` を UTF-8 境界で切り詰め、Server は超えるヘッダーを `413 TRN103` で拒否してよい（MAY）。平文では HTTP `Content-Type`（`image/jpeg` | `image/png` | `image/webp`）がメディアタイプの正本で meta の `mime_type` は任意、E2EE では meta の `mime_type` が必須。`Node-Frame-Meta` は毎フレーム `capture_id` を持ちます（終了時のライブ結果のみ省略）。
- **終了条件と結果**: ストリームは次の最初の条件で終了します — `410 DAT604`（`stopped_reason: "live_gone"`）、`GET /jobs` の `cancel[]` または `/events` 応答の `cancel: true` によるキャンセル（`"cancelled"`、結果 `state: "cancelled"`・`error.code = JOB505`）、`live_options.max_frames` 到達（`"max_frames"`）、Node 側障害（`"error"`、結果 `state: "failed"`・`result.error` 必須）。`live_gone`/`max_frames` は `state: "succeeded"`・`error` なしで終わります。他の停止条件と同時にキャンセルを観測した場合は `cancelled` を優先します。
- **キャンセル遅延**: 配信中も Node は `GET /jobs` のポーリング（`poll_wait_sec` までの `wait` ロングポーリング）と各 `/events` 応答の `cancel` フラグの確認を続け、`poll_wait_sec` 以内にキャンセルで停止 MUST。キャンセル経路は `GET /jobs` と `/events` 応答です（`/live` に別のキャンセル通知は無い）。
- **配信中のレート制限（`429 SYS801`）**: `POST /live` の `Retry-After` 付き `429 SYS801` では、Node は次のフレームを送る前に少なくとも `Retry-After` 秒待ち、待機中に予定されたフレームを破棄します（バッファ・再生しない。実際に送るフレームの seq は単調のまま）。待機後に継続するか、`stopped_reason: "error"`・結果 `state: "failed"`・`result.error` `SYS801`（再試行可）で終了してよい。`Retry-After` は応答署名の対象（§4）。

### クリップボードの内容・機密性・復元（規範）

- **機密／パスワードマネージャーのクリップボード**: OS の機密マーカー（`ExcludeClipboardContentFromMonitorProcessing`, `org.nspasteboard.ConcealedType`, `x-kde-passwordManagerHint`, `EXTRA_IS_SENSITIVE`）が付いた内容に対し、`std.clipboard.get` は内容を返してはならず（MUST NOT）、`{"text": "", "sensitive": true}` を返して `data_base64` と `charset` を省略します。`sensitive` の既定は `false`。
- **結果の形（`std.clipboard.get`）**: `text` は必須でデコード済みの Unicode テキスト（`sensitive: true` のときは空文字列）。256 KiB で切り詰めた場合は `truncated` が `true` MUST（それ以外は false か省略）。`data_base64`（パディング付き標準 base64）は生バイトで、内容が Unicode テキストでない、または `text` と `charset` で無損失に表せない場合に含めます。`charset` は生クリップボードバイトの IANA エンコーディング名（例: `utf-8`, `windows-31j`, `utf-16le`）で、`text` は常にデコード済み Unicode です。
- **`std.clipboard.set`**: `text` XOR `data_base64`。`charset` は `data_base64` とのみ有効で `text` との併用は禁止（`paste` と同じ。それ以外は `TRN101`）。出力は `bytes_written` 必須、`truncated` の既定は `false`。
- **`paste` と `restore_clipboard`**: 既定 `true`。Node は成功・エラー・キャンセル・タイムアウトの全終了経路で元のクリップボードを復元します。貼り付け中にクリップボードが変わっていた場合（OS のシーケンス番号が異なる）は新しい内容を上書きしてはなりません（MUST NOT）。元のクリップボードが機密／sensitive だった場合は読み取りもスナップショットもせず（MUST NOT）、復元を省略してよく（MAY）、機密内容を漏らしてはなりません。

### モデル生成ストリーミングの意味論（規範）

- **非ストリーム（`stream: false`、既定）**: Node は `model_delta` イベントを送ってはならず（MUST NOT）、`result.output.text` を必ず含め（空の補完では空文字列 `""` 可）、`result.output.finish_reason` を含めることを推奨します（SHOULD）。
- **ストリーム（`stream: true`）**: 生成テキストは **`model_delta` イベントでのみ**届きます — 各イベントは増分の `delta` 文字列を持ち（`data`・`message` は使わない。`delta: ""` は可）、最後の `model_delta` イベントが非空の `finish_reason`（例: `stop`, `length`, `content_filter`, `tool_calls`, `cancelled`, `error`）を持ちます。`finish_reason` を持つイベントの後に `model_delta` は続きません。終端の `result.output` は `text` ＝ `seq` 順の全 `delta` 値の連結（delta が 1 つも無ければ `""`）と、`finish_reason` ＝ その最終 `model_delta` イベントの `finish_reason` を MUST で含みます。つまり全文はイベントと `result.output.text` の両方に現れ、どちらで読んでも構いません。
- **空の補完**: `result.output.text` は `""` で構いません。出力スキーマは `text` **または** `finish_reason` を要求し（`text` に `minLength` は無い）、`{"text": ""}` も `{"finish_reason": "stop"}` も有効です。`text: ""` かつ `finish_reason: "stop"` は正当な空の補完を表します。
- **ストリーム中のキャンセルと失敗**: キャンセル時、Node は生成を停止し（MUST）、それ以上の `delta` テキストを送ってはなりません（MUST NOT）。まだ `finish_reason` を持つ `model_delta` を送っていなければ、`delta: ""`・`finish_reason: "cancelled"` の最終 `model_delta` を 1 つ送ることを推奨します（SHOULD）。ジョブは `state: "cancelled"`・`result.error` `JOB505` で終了し（§7）、`result.output.text` は実際に送った delta の連結（無ければ `""`）、`result.output.finish_reason` は `"cancelled"` を MUST で持ちます。Node 側の失敗ではジョブは `state: "failed"`（`result.error` 必須）で終了し、`result.output.text` はそれまでに送った分、`result.output.finish_reason` は `"error"` です。
- **`result.usage`**: `result.output` の兄弟フィールドで、開かれたオブジェクトです（キーは実装定義。例: `input`/`output` のトークン数）。キャンセルや失敗時は、実際に生成した最後の delta までの消費トークンを報告することを推奨します（SHOULD）。その値は最善努力であり、完全とは仮定してはなりません。

### KVM 電源の意味論（規範）

- **アクション**: `on` は電源投入、`off` は電源切断、`reset` はリセット、`cycle` は電源を切ってから再び入れる（1 ジョブで実行）、`status` は現在の `state` を返す非破壊の照会です。
- **`boot_device` の適用範囲**: `boot_device`（`disk` | `cd` | `pxe` | `bios`）は次の起動のブートデバイスを選び、**`on`・`reset`・`cycle` のみ**で有効です。`off` や `status` と組み合わせた場合は無効なリクエストとして Node が **`TRN101 INVALID_REQUEST`** で拒否し（スキーマ `allOf`）、黙って無視してはなりません。
- **`force` と猶予待機**: `force` は `off`・`reset`・`cycle` のみで有効です（`on`/`status` で `force: true` は無効 → `TRN101`）。`force: false`（既定）のとき Node はまず対象に穏やかなシャットダウン／リセットを要求し、結果を返すまで有界の猶予期間 — **既定 10 秒、最大 30 秒（MUST NOT exceed）** — まで待ちます。`force: true` のときは穏当な経路を待たず直ちに電源を断つ／リセットを指示します。
- **結果の `state`**: `on` | `off` | `transitioning` | `unknown` を**アクション後**の状態として返します。呼び出し中に対象が要求状態に達した場合は `on`/`off`。呼び出しが終わった時点で対象がまだ変化中なら `transitioning` です — 例えば `force: false` の猶予期間が満了しても対象が状態に達しなかった場合や、`force: true` の遮断効果がまだ観測できない場合。この結果は終端であり、呼び出し側は `action: "status"` で再度ポーリングします。状態を判定できない場合（BMC 到達不能など）は `unknown`。`status` は現在の状態を返します。

## 13. 機械可読スキーマバンドル（`protocol.json`, `operations.json`, `errors.json`）

本リポジトリの各リリースタグ `v<major>.<minor>.<patch>` には、仕様書に加えて実装が自動組み込み・検証に使える 3 つの JSON ファイルが含まれます。

### protocol.json

| フィールド | 意味 |
| --- | --- |
| `protocol_major`, `protocol_minor`, `spec_patch` | プロトコル版数要素（現在 `0`, `2`, `0` → ワイヤー `0.2`, Release `v0.2.0`） |
| `schema_version` | バンドル形式自体の版数（現在 `0.1`） |
| `release_status` | `official` \| `pre-release` \| `draft`（現在 `official`） |
| `base_path_template` | `/node/v{major}` → 本リリースでは `/node/v0` |
| `transports[]` | 対応トランスポート（`http/1.1`, `h2`, `h3`） |
| `sig_algs[]` | 受け入れる HTTP 署名アルゴリズム |
| `e2ee_suites[]` | 受け入れる HPKE スイート識別子 |
| `default_limits` | 既定上限（`json_max_bytes`, `content_max_bytes`, `chunk_max_bytes`, `frame_max_bytes`, `pre_signature_body_max_bytes`, `pending_pairing_max`, `heartbeat_sec`, `poll_wait_sec`, `offline_stop_sec`, `live_rate_limit_per_sec`） |
| `disabled[]` | ピンポイント停止リスト（初期は空）。スキーマは `disabled_entry_schema` |
| `security_advisories[]` | 公開セキュリティアドバイザリ `SNP-SA-<year>-<NNN>`（初期は空）。スキーマは `security_advisory_schema` |
| `distribution_signature_note` | Ed25519 + `SHA256SUMS.txt` 署名・自動追従ポリシー |
| `wire_schemas` | 全エンドポイント送受信・ワイヤーエンベロープの Draft 2020-12 JSON Schema（`$defs` + `endpoints`） |

**`disabled[]` エントリスキーマ**（`protocol.json` の `disabled_entry_schema`）:

```json
{"kind": "operation", "target": "std.fs.*", "reason": "...", "advisory_id": "SNP-SA-2027-001", "since": "v0.1.2"}
```

```json
{"kind": "e2ee_suite", "target": "hpke-base-p256-hkdf-sha256-aes-256-gcm", "reason": "...", "advisory_id": "SNP-SA-2027-001", "since": "v0.1.2"}
```

- `kind`: `operation` | `e2ee_suite` | `sig_alg` | `transport` | `experimental_feature`。
- `target`: 操作の完全名または末尾 `*` glob、スイート／アルゴリズム／トランスポート識別子、または機能フラグ名。
- 効果: 無効化された操作は **`AUT205`** で既定拒否。無効化された E2EE スイートはネゴシエーション対象外（本番利用は `CRP301`/`CRP302`）。無効化された `sig_algs`/`transports` はネゴシエーション対象外、無効化された `experimental_features` は強制 OFF。

### operations.json

- 全標準 `std.*` 操作の `name`, `status`（`stable` | `dev` | `deprecated` | `blocked`）, `since`, `deprecated_since`, `removed_in`, `risk`, `exclusive`, `idempotent`, `cancellable`, `summary`, `summary_ja`, `input_schema`, `output_schema`（JSON Schema）を収録。
- `dev.*` と `x.*` も Node manifest 申告時は同じエントリ構造を使うが、本ファイルには `std.*` のみ掲載。

### errors.json

- 全 `ABC123` コードのカタログ。各エントリは `code`, `name`, `http_status`, `scope`（`http` | `result` | `both`）, `retryable`, `deprecated`, `description_en`, `description_ja` を持つ。
- **`message` / `message_ja` キーなし** — 翻訳はクライアント辞書側で `code` キー管理。
- `scope`: `http`＝HTTP エラー応答、`result`＝ジョブ `result.error`（ack 拒否等含む）、`both`＝両方。

### 配布署名と自動追従ルール

- リリースは **Ed25519** 署名＋**`SHA256SUMS.txt`**（および分離 Ed25519 署名）での公開を推奨（SHOULD）。
- 自動追従する実装は次を守る必須（**MUST**）: (1) **同一 major 内の非破壊 minor/patch リリースのみ**追従、(2) Ed25519 署名と `SHA256SUMS.txt` を検証、(3) `disabled[]` を即時適用（ピンポイント既定拒否）、(4) **新しい major へ自動移行してはならない**（人間の切替が必要）。プレリリース／ドラフトも自動追従禁止。
- discovery（§3）の `signed_bundle` は、まさにこのリリースアセットを指します — `protocol.json` アセット（`url` ＋ `sha256`）、その分離 Ed25519 署名 `protocol.json.sig`（`sig_url`）、およびリリース公開鍵（`key_id` ＝ PEM バイト列の SHA-256、`PUBLIC_KEY_SHA256.txt` と同じ値）。Node は discovery の `disabled[]` や `security_advisories[]` を適用する前に、ピン留めしたリリース鍵でそのバンドルを検証します。検証できない discovery 文書でキルスイッチの状態を変えてはなりません（§3）。

## 14. v0.2 規範的明確化（ワイヤー層・`std.*` 相互運用性）

- **`operation_hash` と `manifest_hash`**：`manifest_hash` は `"sha256:" + lowercase_hex(SHA-256(RFC 8785 JCS(送信されたそのままの manifest オブジェクト)))`（デフォルト値補完なし・未知フィールド削除なし）。`operation_hash`（および `PUT /manifest` 応答の `operations[].hash`）は `"sha256:" + lowercase_hex(SHA-256(RFC 8785 JCS(送信されたそのままの operation オブジェクト)))` とします。
- **HPKE AAD のバイト列正規化**：LF（`0x0A`）区切り UTF-8、末尾 LF なし。`method` は大文字 HTTP メソッド（`GET`/`PUT`/`POST`）、`@authority` は小文字 `host[:non-default-port]`、`path+query` は先頭 `/` 付きの生ターゲット（クエリなしなら `?` を省略）、`keyid` と `nonce` は引用符なし、`Node-E2EE` は OWS をトリムした生ヘッダ値、`status` は 10 進 ASCII、`node-range`/`content-range` 不在時は空文字列行 `""` とします。
- **Discovery・ペアリング・署名のエッジケース**：`GET /.well-known/suzume-node` は `Node-Protocol` ヘッダを必須とせず無視します。`POST /pair` で `protocol_versions` の一致がない場合は `426 TRN105`。`reveal` 前の `GET /pair/{id}` は `401 AUT201`、期限切れ `pairing_id` は `410 AUT206`。確認コードの JCS 入力では nonce を unpadded base64url 文字列、鍵を 4 メンバー JWK（`crv`, `kty`, `x`, `y`）とします。未署名リクエスト（`POST /pair`）への応答では `"signature";req;key="sig1"` を省略します。`PUT /keys` の `sig1`・`sig2` は独立した `nonce` を使い `keyid` ごとにリプレイ管理（署名不正は `401 AUT202`、どちらかの nonce 再利用は `401 AUT203 SIGNATURE_REPLAY`、応答は `sig1` をバインドし現行の `server_key` が署名）。`AUT204` リトライは必ず新しい `nonce` と再計算した `created` を使います。初回 `PUT` 前の `GET /e2ee` は Server ポリシーが `off`/`prefer` なら `mode: "plaintext"`、`require` なら `mode: "blocked"` を返します。
- **ジョブ・イベント・`/content` / `/live` のエッジケース**：`POST /jobs/{id}/events` は欠番を含むバッチを原子的に拒否します（`409 JOB501`、部分書き込みなし）。`model_delta` は `delta` を使い、同一イベントで `data` と `delta` を混在させません。`result` のリプレイ同一性判定は RFC 8785 JCS で行います。`args.content.direction` は **Server 視点**（`"download"` = Server が Node からダウンロード、Node → Server、`std.fs.read` が使用。`"upload"` = Server が Node へアップロード、Server → Node、`std.fs.write` が使用）で、`operations.json` の `const`（`std.fs.read` = `"download"`、`std.fs.write` = `"upload"`）と同じ規約です。0 バイトアップロードは空ボディ＋`Node-Range: bytes */0` で `PUT /content` を送り `204` を返します。`chunk_max_bytes` 超ファイルへの範囲なし `GET /content` は `413 TRN103`。`frame_max_bytes` は E2EE 平文フレーム全体（`4B BE長 + meta JSON + 画像バイト`）に適用します。E2EE ライブ時は `live_frame_meta.mime_type`（`image/jpeg` | `image/png` | `image/webp`）が必須です。`capture_id` を省略するのは `live: true` 終了結果のみで、各フレームの `Node-Frame-Meta` には引き続き必須です。`POST /requests` は新規 `201`、冪等リプレイ `200`。
- **正規化座標・シェル・オーバーレイ規定**：`coord_mode: "normalized"` の `0..1000` は `clamp(floor(n * (size - 1) / 1000), 0, size - 1)` でピクセルへ変換します（`n = 1000` で `OPS705` にならない。`size` = `rect.width`/`rect.height`、操作ごとの pixel 原点は §12「座標空間と入力ジオメトリ」参照）。合計待機時間 60 秒超過は **`TRN101`**（`OPS701` は使いません）。`std.shell.exec` の `shell: "direct"` は `command` を実行ファイル、`args[]` を後続引数として起動し、`shell: "auto"`（既定）は Windows で `cmd`、POSIX/macOS で `sh` を選び、`cp932`/`ms932` の報告 `charset` は `"windows-31j"` に正規化します。`actor.overlay` の既定は `false` で、Node が `features["std.input.overlay"] = true`（manifest・heartbeat・`std.node.info`）を宣言していない限り Server は `actor.overlay: true` を送ってはなりません（MUST NOT）。`std.input.send` / `std.input.send_screen` で `actor.overlay: true` が描画できない（または機能が未宣言の）場合、ロック・保護デスクトップは `OPS706`、オーバーレイ非対応のヘッドレス／KVM 環境は `OPS709` で fail-closed に拒否します。
- **独立検証可能な `wire_schemas`**：`protocol.json` の `wire_schemas` は単独で完結する Draft 2020-12 スキーマです（全 `$ref` が `#/$defs/...` 相対参照）。RFC 3339 UTC 日時は `rfc3339_utc` の正規表現でも強制します。

- **`x.*` 命名**: `x.*` 名はドット区切りで 4 セグメント以上（`x.<reverse-domain>.<action>`）。`operations.json` の `namespace_rules.x_min_segments` は 4 で、`protocol.json` の `prefixed_name` もこれに一致します。
- **前方互換性**: 未知の JSON フィールドは無視必須（MUST）。`operations.json` のスキーマを `additionalProperties: false` でコンパイルしてはならない。
- **バイト上限**: `type_text`（4096 B）・`command`（32 KiB）・`cwd`（4 KiB）・`clipboard` / `paste`（256 KiB）などの上限は、文字数（JSON Schema の `maxLength`）ではなく **UTF-8 / 生バイト長** で判定する。
- **パス規則（`std.fs.*`）**: マウントルートは `"/"` または `"."`。`path_mode: "native"` では `mount` を禁止。Windows 固有の禁則（`CON`/`PRN`/`AUX`/`NUL`/`COM1..9`/`LPT1..9`・末尾ドット/空白・ADS `:`・ワイルドカード）は `path_style: "windows"` のマウントにのみ適用する。`..`・制御文字・曖昧な相対パスは `OPS701` で拒否する。`std.fs.write` は `if_mode` と `if_match` の両方を省略したとき既定で `if_mode: "create_only"`（`O_CREAT|O_EXCL`、既存なら `OPS714`）。`if_mode` を省略して `if_match` だけを渡した場合は `if_mode: "if_match"` とみなす。`if_mode: "if_match"` は `if_match` 必須（`create_only`/`overwrite` との併用不可）で、存在しないファイルへの `if_match` は `412 DAT603`。`overwrite` は同一 FS の `0600` 一時ファイル＋`fsync`＋アトミックリネームで書き込み、失敗・キャンセル時は削除する。
- **ファイルシステム操作（`std.fs.*`）— 範囲・ページング・エラー・原子性**: `std.fs.read` のスライス: `offset` 既定 0（EOF 以上なら空スライスで `eof: true`）、`length` は EOF にクランプ、`max_bytes` はエラーにせずスライスを `max_bytes` に切り詰め（`truncated: true`・`eof: false`）、`length` と `max_bytes` の両方があればスライス長は `min(length, max_bytes, 残り)`. 結果の `size`/`sha256` はファイル全体、`slice_offset`/`slice_size`/`eof` は返したスライスを表し、`args.content` がある場合は転送するスライスを表す（`content.size`/`sha256` はスライスのもの）。`content` を省略するとメタデータのみ。ディレクトリは `OPS718`。`std.fs.list` は 1 ページ最大 2000 件で名前の生バイト昇順、`truncated: true` のとき `next_cursor` 必須・`false` のときは持たない、不正 cursor は `OPS718`、`modified_at` は RFC 3339 UTC。`std.fs.mkdir` は `parents: true` で既存ディレクトリなら `created: false`、`parents: false` で親不在は `OPS716`・既存は `OPS714`。`std.fs.move` が原子的なのは同一マウント内のみで、src 不在は `OPS716`、dst 既存は `OPS714`（`overwrite` が置き換えるのはファイルの dst のみで、ディレクトリの dst は決して置き換えない）、マウント／ボリュームまたぎは `OPS718`、dst が src 配下は `OPS701`、symlink はリンクとして移動する（最終成分は追従しない）。`std.fs.delete` は対象不在を `OPS716` とし（`deleted: false` は返さない）、symlink はリンク先ではなくリンクを削除する。`std.fs.stat` の `sha256` は通常ファイルのみ。
- **権限と終了コード（`std.shell.exec`）**: Node 本体が管理者権限で動いている場合に `elevated: false` が指定されたら、通常権限へ降格して実行するか `OPS707` で失敗させる（暗黙に管理者権限で実行してはならない）。終了コード非ゼロは `result.error` に `OPS708`、`result.output` に `exit_code` を入れて `state: "failed"` で報告する。`output_encoding` は大文字小文字非依存で扱い、`cp932` / `ms932` は `windows-31j` へ正規化する。
- **シェル実行の詳細（`std.shell.exec`）**: `shell: "auto"`（既定）は Windows で `cmd`、POSIX/macOS で `sh` を使い、実際に使ったインタプリタを `result.output.shell_used` で報告します。`args[]` は `shell: "direct"` のときだけ有効で、それ以外のシェル（または `shell` 省略）で `args` を渡した場合は Node が ack を `TRN101` で拒否します。`env` は Node が継承する環境に追加され、`null` 値は継承変数を解除します。Windows では名前の大小文字を区別せず、大小文字だけが違う継承変数を上書きします。`cwd` は絶対ネイティブパス必須（相対は `OPS701`）、存在しない・ディレクトリでない `cwd` は `OPS717 COMMAND_LAUNCH_FAILED`。`stdin`/`stdin_base64`（base64 では NUL 可、どちらも `json_max_bytes` 上限）は全量を書き込んでから子の stdin を閉じます（EOF）。`output_encoding: "raw"` は `encoding: "base64"` の生バイトと最善努力の `charset` で `output` イベントを出し、名前付き charset や `"utf-8"` は文字境界を保って UTF-8 へ変換してからチャンク化し、`encoding: "utf8"`・`charset: "utf-8"`・`charset_source: "forced"` で `output` イベントを出します。キャンセル（`JOB505`）やタイムアウト（`JOB504`）では、Node はプロセスツリー全体（POSIX はプロセスグループ、Windows は Job Object）を終了 MUST。タイムアウト時は `state: "failed"`・`JOB504`・`output.timed_out: true` で報告します。Windows の `signal` は `""` で、強制終了は `exit_code` に出ます（例: `3221225786` = `0xC000013A`）。
- **デスクトップ・ロック分離・入力（`std.desktop.*` / `std.input.*`）**: `std.desktop.screenshot` は `exclusive: "std.desktop.capture"` とし、`live: true` 配信中も `std.input.send`（`std.desktop.session`）をブロックしない。クロスプラットフォームな `capture_mode` / `actual_capture_mode`（既知値 `wgc`, `gdi`, `screencapturekit`, `pipewire`, `xshm`, `mediaprojection`, `replaykit`, `v4l2`, `ipmi`, `framebuffer` に加え `^[a-z0-9_.-]+$` の実装定義名。結果の `actual_capture_mode` は必須）と `coord_space`（`physical_virtual_desktop`, `logical_points`, `dp`, `framebuffer`）に対応。最大 `16384x16384` かつ `64M` 画素（超過は `OPS713`）。`output_schema` は `oneOf` で分岐（単発キャプチャ vs `live: true`）。`std.desktop.elements` は 500 件超過時に `truncated: true`。`std.desktop.window` は `move` で `x`/`y`、`resize` で `width`/`height`（`>= 1`）必須。`std.input.send` は非空の `window_id` と `capture_id` または `element_id` が必須（`window_id` 内で見つからなければ `OPS716`、曖昧/無効要素は `OPS712`）。押しっぱなしのキー・マウスボタンはエラー・キャンセル・ジョブ終了時に必ず解放する。`wait`・`long_press`（上限 `30000` ms）・`drag`/`swipe`・`type_keys` 遅延の合計は 60 秒以内（超過は `TRN101`）。キー名は `$defs/canonical_key_names`（＋`$defs/key_name` の文書化された別名。非対応は `OPS709`）に従う。§12 の Wave 4 規範節（座標空間、キャプチャバックエンド・スクリーンショットオプション・`capture_id` 検証、要素モデル・ウィンドウ同一性、ウィンドウ制御、入力アクション・キー・スクロール・`system_action` の意味論、ライブストリームのライフサイクルと 429 対応、クリップボードの機密性）を適用します。
- **クリップボード・機密保護**: `std.clipboard.set` は `text` と `data_base64` の排他（`oneOf`）、`charset` は `data_base64` とのみ有効（`text` との併用禁止）、出力は `bytes_written` 必須。`std.clipboard.get` と `paste` は OS のパスワードマネージャー／機密除外マーカー（`ExcludeClipboardContentFromMonitorProcessing`, `org.nspasteboard.ConcealedType`, `x-kde-passwordManagerHint`, `EXTRA_IS_SENSITIVE`）を尊重必須: 機密内容は決して返さず、`std.clipboard.get` は `data_base64`/`charset` を省いて `{text: "", sensitive: true}` を返します。
- **KVM・モデル**: `std.kvm.power` は `on`/`off`/`reset`/`cycle`/`status`、任意 `boot_device`（`on`/`reset`/`cycle` のみ有効。`off`/`status` は `TRN101`）、`force`（`off`/`reset`/`cycle` のみ）、操作後の `state`（`transitioning` を含む）に対応し、`force: false` では最大 30 秒（既定 10 秒）の猶予期間まで待って返します。`std.model.generate` は `messages`（`minItems: 1`）と `prompt` の排他（`oneOf`）で、`stream: true` のときテキストは `model_delta` イベントでのみ届き（最終イベントが `finish_reason` を持ち、その後に `model_delta` は続かない）、`result.output` に連結した全文と `finish_reason` を繰り返します（`text: ""` 可。キャンセルは `finish_reason: "cancelled"` と `JOB505`）；`result.usage` は `result.output` と兄弟フィールドです。
- **`operations.json` の補助スキーマ**: `$defs` に `content_ref`（`args.content`）・`manifest_mount`・`manifest_target`・`manifest_doc`・`actor`・`job_event`・`node_event`・`canonical_key_names`・`key_name`・`norm_rect`・`prefixed_name`・`feature_flags`・`node_limits` を収録（`actor`・`feature_flags`・`node_limits` は `protocol.json` と同じ定義）。
- **エラーコードと scope**: `TRN101`・`TRN103`・`TRN106`・`TRN107`・`AUT205`・`AUT207`・`DAT601`・`DAT603`・`SYS801`・`JOB505` は `scope: "both"`。新規に `JOB504`（`JOB_TIMEOUT`）・`JOB505`（`JOB_CANCELLED`）・`JOB506`（`JOB_EXPIRED`、`http`）・`OPS710`（`DIR_NOT_EMPTY`）・`OPS711`（`ROOT_DELETE_FORBIDDEN`）・`OPS712`（`ELEMENT_AMBIGUOUS`）・`OPS713`（`IMAGE_LIMIT_EXCEEDED`）・`OPS714`（`ALREADY_EXISTS`）・`OPS715`（`OS_ACCESS_DENIED`）・`OPS716`（`TARGET_NOT_FOUND`）・`OPS717`（`COMMAND_LAUNCH_FAILED`）・`OPS718`（`UNSUPPORTED_PARAMETER`）・`OPS719`（`ENCODE_TOO_LARGE`）・`DAT606`（`IO_ERROR`、再試行可）を追加。`JOB502` の名前は `OPERATION_HASH_MISMATCH`（コード `JOB502` は不変。v0.1.0 の `MANIFEST_HASH_MISMATCH` は誤解を招く名称でした）。heartbeat の `manifest_hash` 不一致は Server が `manifest_required` で扱い（§6）、`JOB502` ではありません。`result` scope コードの `http_status` は助言にすぎません（§11）。
- **ペアリングの信頼・状態・ロックアウト**: `POST /pair` の `201` 応答は本文の `server_key` 自身による自己署名（`keyid` = その鍵の thumbprint、`"signature";req` 省略）。Node は使う前に検証し、`server_key` のピン留めは人が確認コードを確認した承認後のみ。`GET /pair/{id}` の 200 は `pending` | `approved` | `denied` のみで、`expired`／`discarded`（commitment・reveal の不一致、確認コード 3 回不一致を含む）は常に `410 AUT206`（同一内容の `reveal` 再送はべき等 `204`、別内容は破棄して `410 AUT206`）。確認コードは SHA-256 先頭 5 バイトのビッグエンディアン 40 ビット値を最上位ビットから 8 文字の Crockford Base32（`(v >> (35 - 5*i)) & 0x1F`）にしたもの。承認は `(pairing_id, code)` で指定し、不一致は `pairing_id` ごとに数える。`pending_pairing_max` 超過とペアリングのレート制限は `Retry-After` 付き `429 SYS801`、キュー満杯の拒否は IP 単位のいたずら判定に数えない。`pairing: "closed"` は新規 `POST /pair` だけを拒否し（`403 AUT205`）、既存ペアリングは継続する。`denied` や `410 AUT206` の後はペアリング状態を破棄し、新しい `node_key` で `POST /pair` をやり直す（少なくとも 5 秒待ち、`Retry-After` に従う）。
- **Node ライフサイクルと鍵ローテーション**: 検証済みの `401 AUT201`（失効または未知の鍵）で Node は停止し、保存鍵を削除して新しい `node_key` → 新しい `node_id` で再ペアリングする。失効した `node_id` と鍵 thumbprint は二度と再利用せず、紛失した鍵の差し替え手順は無い（失効＋再ペアリング）。`next_server_key` は現行 `server_key` で署名された応答で受け取ったときだけ信頼し、Node は両方の鍵を受け入れて、`next_server_key` で署名された応答が届いたら昇格させる。`e2ee_key` ローテーションの猶予期間は 300 秒。
- **ジョブ・排他ロック・承認（Wave 3）**: `exclusive` のロックキーは `(排他グループ, target_id ?? null)`。Server が主体で、競合ジョブは配送せずキューに残し、Node は競合する ack を `JOB503` で拒否します。`live: true` はストリーム全体にわたって `std.desktop.capture` を保持します。30 秒のアイドルリースはロック保持ジョブ自身の活動（`events`・`/content` チャンク・`/live` フレーム、heartbeat は除く）でのみリセットされ、失効するとロックを解放してジョブを `unknown` にします。`ack_within_sec`（1..300）は配送時から数え、期限まで再配送せず、遅れた ack は `409 JOB506 JOB_EXPIRED`、キャンセル済みジョブの ack は `409 JOB505 JOB_CANCELLED`（ack よりキャンセル優先）、`timeout_sec`（1..86400）は実行時間のみを数えます。`wait` は共通のロングポーリングパラメータです（§2）。`result.truncated` は Node 報告（Node が送り切らなかったイベント）で、Server の head-drop は `server_truncated`。`last_seq` が受信済みイベントを超える result は `409 JOB501` で拒否し、受理済み `last_seq` を超えるイベントも `409 JOB501` で拒否します。終了状態のエラー: `failed` は `error` 必須（タイムアウトは `JOB504` ＋ `output.timed_out`）、`cancelled` は `error.code = JOB505` 必須、`unknown` は `error` を省略。`type: "approval"` は `options`（allow と reject を各 1 以上）必須で `input_schema` を禁止、`type: "input"` は `input_schema` 必須で `options` を禁止、allow 選択肢の既定拒否規則は approval のみに適用。終了済み依頼への `DELETE` はべき等な `204`。
- **Heartbeat・manifest・node info**: `heartbeat` は任意で `software`・`platform`・`elevated`・`features{}`・`limits{}`・`targets[]` を運び、`metrics.cpu_percent` は 0..100、`mem_used`/`mem_total` はバイト。`manifest_required: true` は直ちに完全な `PUT /manifest` を義務付け（送るまでジョブ不可）、承認状態は `GET /manifest` でポーリングする。manifest の `mounts[]` 項目は §7 に従う（`access` は `ro` | `rw` で `append` は削除、`allowed_mime` 既定 `["*/*"]`、`backend` 既定 `local`、`max_file_bytes` → `OPS719`、`supports_if_match` false → `OPS718`、`supports_symlinks` false → `OPS702`）。重なるマウントはセグメント単位の最長プレフィックスで解決。`targets[].operations[]`/`mounts[]` は target を絞り込み、可用性は heartbeat の `targets[]` で報告する（オフラインは `SYS804`）。`manifest_operation.resources[].type` の標準語彙は `path`・`process`・`screen`・`input`・`clipboard`・`device`・`model`・`network`（カスタム値は 3 プレフィックス規則）。`std.node.ping` の `time` は `rfc3339_utc` パターンを使い、`std.node.info` に任意で `elevated`・`session_id`・`dpi_awareness`・`capture_backends[]`・`features{}`・`limits{}` を追加。
- **Wave 4 デスクトップ・ライブ・入力・クリップボード**: 座標空間は §12 が規範です。`std.input.send` の pixel `x/y` は対象キャプチャ `rect` 原点からの相対、`std.input.send_screen` の pixel `x/y` はキャプチャの `coord_space` の絶対座標、`monitor:<n>` は `std.desktop.monitors[].index` を指し、normalized は `rect.width/rect.height` に写像します（縮小画像ではない）。normalized は小数可（`input_action` の座標項目は `number`）。`capture_mode`/`actual_capture_mode` は既知値＋`^[a-z0-9_.-]+$` の実装定義名を受け付け、`actual_capture_mode` は単発結果とライブフレーム meta で必須、`capture_fallback_reason` は推奨語彙（`wgc_unsupported`, `wgc_denied`, `wgc_timeout`, ...）。スクリーンショットは明示 `format`（既定 `png`）を厳格に守り（無言フォールバックなし、`format: "auto"` は Node 選択可）、`quality` は jpeg/webp のみ、`webp` は任意（`OPS718`）、`max_width` は縦横比を保ち高品質フィルタ、明示形式で `max_bytes` に入らなければ `OPS719`。`capture_id` は入力時に取得済み rect と幾何検証し、60 秒は助言・300 秒が上限。要素は `parent_id`/`depth`、1 応答内で一意な `id`、`role` 語彙、`role` 完全一致・大小文字非区別と `name` 部分一致、0 件は空配列 200、無効要素は `enabled:false`、`capture_id` エコーと `coord_space` を追加。ウィンドウは `pid`/`created_at`、`move`/`resize` は外枠の仮想デスクトップ物理ピクセル、`force` は `close` のみ（`force: true` はプロセス強制終了）、`state` は操作後の状態。`element_id` は省略座標を要素中心で補完（スキーマ緩和。`element_id` 無しの `move`/drag は座標必須、座標なし `click` は現在のポインタ位置、要素は `window_id` 内で解決）。`canonical_key_names` は正規名のみでテンキー・ロック・printscreen・pause・menu を追加し、`key_name` が別名を持ちます。`key` は単一キーのみ。`scroll` は符号・単位・ポインタ位置規則を定義、`system_action` はプラットフォーム対応表付き（`ctrl_alt_del` は全プラットフォーム不可）。ライブは `fps` 既定 5・`max_frames` 任意、`Node-Frame-Seq` は 1 から、キャンセルは `/jobs`/`/events`、`stopped_reason` と結果状態の対応、平文 `Node-Frame-Meta` は 16 KiB 上限、配信中 `429 SYS801` は `Retry-After` を守って破棄または `SYS801` で終了。クリップボードは機密内容に `{text: "", sensitive: true}`、切り詰め時 `truncated` 必須、`charset` は `data_base64` のみ、`std.clipboard.set` は `bytes_written` 必須、`paste` の復元規則を定義。
- **モデル生成ストリーミング・KVM 電源（Wave 5）**: `std.model.generate` を `stream: true` で使うとテキストは `model_delta` イベントでのみ届き（最終イベントが `finish_reason` を持ち、その後に何も続かない）、`result.output.text` は `seq` 順の全 `delta` 値の連結、`result.output.finish_reason` はその `finish_reason` と一致します。`text: ""` は有効（`minLength` なし）。キャンセルされたストリームは `state: "cancelled"` ＋ `JOB505`、`finish_reason: "cancelled"`、それまでに送った部分テキストで終了します。`std.kvm.power` は `cycle` を含む 5 アクションを列挙し、`boot_device` は `on`/`reset`/`cycle` のみ（`off`/`status` は `TRN101`）、`force: false` は有界の猶予期間（既定 10 秒・最大 30 秒）を待ち、結果の `state` は操作後の状態です（変化中は `transitioning` — `status` で再ポーリング）。

## 15. 相互運用性・適合性チェックリスト（独立実装向け）

本仕様書だけを読んで別々に実装された Server と Node が前提の食い違いなく正しく通信するために、双方が以下を MUST で満たします。

- **JWK サムプリント（`keyid` / `kid`）**：RFC 7638 に従い、空白なし・必須メンバー辞書順の UTF-8 JSON `{"crv":"P-256","kty":"EC","x":"...","y":"..."}` の SHA-256 を unpadded base64url 化します。署名 `keyid` は署名鍵、`Node-E2EE` の `kid` は受信側の `e2ee_key` から計算します。
- **二重署名による鍵ローテーション（`PUT /node/v0/keys`）**：`Signature-Input` / `Signature` に旧鍵の `sig1` と新鍵の `sig2` の両方を載せ、同一の対象コンポーネント（`@method`、`@authority`、`@path`、`@query`、`content-digest`、`content-type`、`node-protocol`、存在すれば `node-e2ee`）をカバーします。
- **日時フォーマット検証**：RFC 3339 UTC の `date-time` 文字列は明示的に検証します（デフォルトで `format: "date-time"` を素通りするバリデータに依存しない）。
- **POSIX/macOS の権限降格（`std.shell.exec`）**：`elevated: false` かつ Node が root/UID 0 で動作している場合、`exec` 前に明示的な非 root ユーザー（設定された `run_as_user` またはセッション UID/GID）へ `setgroups`/`setgid`/`setuid` で降格するか、`OPS707` で失敗させます。暗黙に昇格権限のまま実行してはいけません。
- **`capture_id` の TTL・失効条件（`std.desktop.screenshot`）**：Node はウィンドウ／モニタのリサイズ・移動・DPI 変更・対象ウィンドウから他へ／他から対象ウィンドウへのフォアグラウンド変更・保護デスクトップ遷移・停止／切断・TTL 満了（60 秒は推奨・助言、300 秒が上限 MUST。TTL は Node が強制し結果には報告しない）で `capture_id` を失効させる MUST。Node は入力時に取得済み `rect` と幾何検証します（入力時ポーリングまたはイベント購読。`WM_DPICHANGED`・フォアグラウンドウィンドウ・ディスプレイ構成・セッションイベントは例であって必須ではない）。失効済み・期限切れ・不明な `capture_id` を使う入力は `409 OPS703` を返す MUST。`capture_id` は失効するまで複数回の入力に使えます。
- **`actor.overlay` の機能宣言と fail-closed（`std.input.send` / `std.input.send_screen`）**：`actor.overlay` の既定は `false` で、Node が `features["std.input.overlay"] = true`（manifest `features{}`・heartbeat `features`・`std.node.info` `features`）を宣言していない限り、Server は `actor.overlay: true` を送ってはなりません（MUST NOT）。`actor.overlay: true` が届いて操作中表示を描画できない（ヘッドレス、オーバーレイ機能の未宣言／false、オーバーレイ非対応 KVM 等）場合、Node は `OPS709` で、ロック・保護デスクトップでは `OPS706` で fail-closed に拒否し MUST、無表示のまま入力を通してはなりません。
- **応答署名の検証**：Node はすべての Server 応答署名をピン留めした `server_key` の `keyid` に対して検証し、`created` が ±60 秒外（`AUT204` 応答を除く）の応答を拒否し、Server の `keyid` ごとのリプレイウィンドウ内で応答 `nonce` の再利用を拒否し、`"signature";req;key="sig1"` によるリクエストへの紐付けを検証しなければなりません（MUST）。
- **discovery の信頼**：discovery のセキュリティ項目（`disabled[]`, `security_advisories[]`, `sig_algs[]`, `e2ee_suites[]`, `transports[]`, `experimental_features{}`）は、ピン留めしたリリース鍵で `signed_bundle` の署名済みバンドルと突き合わせて確認しなければなりません（MUST）。検証できない discovery 文書でキルスイッチの状態を変えてはなりません（fail-closed または直前の検証済み `disabled[]` を保持）。
- **ペアリング応答の検証とライフサイクル**：`POST /pair` 201 応答は本文の `server_key` で検証してから使うこと。`server_key` のピン留めは、その正確な鍵に対する人の確認コード確認の後だけ。`denied` と `410 AUT206` はその `pairing_id` の終端として扱い、検証済みの `401 AUT201` では停止・鍵の消去・新しい `node_id` での再ペアリングを行い、`next_server_key` は署名付き応答で受け取ったときだけ受け入れて昇格させること。
- **manifest と機能報告**：heartbeat で `software`/`platform` を送り、`manifest_required: true` には直ちに完全な `PUT /manifest` で応え、承認状態は `GET /manifest` でポーリングし、`features{}`（`std.input.overlay` のオーバーレイ対応を含む）と `limits{}` を宣言し、§7 のマウント意味論（`ro`/`rw`、`allowed_mime`、`max_file_bytes`、`supports_if_match`、`supports_symlinks`、最長プレフィックスのマウント解決）と target・resource スコープを実装すること。
- **ジョブ・コンテンツ・承認**：`/pair/{id}`・`/jobs`・`/requests/{id}` の `?wait=` ロングポーリングを実装し、`ack_within_sec` は配送時から、`timeout_sec` は実行時間のみで計測し、排他ロックキー `(グループ, target_id ?? null)` を Server は競合ジョブを配送せず Node は競合する ack を `JOB503` で拒否することで守り、30 秒のロックリースはロック保持ジョブ自身の活動でのみリセットし、`result.truncated` は Node 報告のイベント未送信・Server の head-drop は `server_truncated` として扱い、連続受信済みイベントを超える `last_seq` の result は `409 JOB501` で拒否し、`cancelled` は `JOB505`、タイムアウトは `failed`＋`JOB504`＋`output.timed_out`、`unknown` は `error` なしで報告し、`options` は `type: "approval"` のみ（allow と reject を各 1 以上）、`input_schema` は `type: "input"` のみに送ること。
- **ワイヤー層スキーマ検証**：エンドポイント送受信ペイロードは `protocol.json` の `wire_schemas.endpoints`（Draft 2020-12）で検証しつつ、前方互換性のため未知 JSON フィールドは無視します。
- **デスクトップ・ライブ・入力・クリップボード（Wave 4）**：§12 の Wave 4 規範節を実装すること — `std.input.send` の pixel 座標は取得 `rect` 原点からの相対、`std.input.send_screen` は `coord_space` の絶対座標、normalized は `rect.width/rect.height` に写像。`actual_capture_mode` 必須と `capture_fallback_reason` 語彙。スクリーンショットの `format` 厳格性（`auto` は任意）、`quality` は jpeg/webp 用、`max_width` は縦横比維持、`max_bytes` は `OPS719`。要素 `id` の一意性、`parent_id`/`depth`、`role`/`name` フィルタ規則と 0 件時 200。`pid`/`created_at` によるウィンドウ同一性。`window` の `force` は `close` のみと操作後 `state`。`element_id` の中心補完は `window_id` 内で解決。正規キー＋`key_name` 別名（テンキー・ロック・printscreen・pause・menu）。`scroll` の符号・ノッチ・ポインタ規則。`system_action` 未対応は `OPS709`。ライブの既定（`fps` 5、`max_frames` 省略時は無制限）、seq は 1 から、キャンセルポーリング、`stopped_reason` と結果状態の対応、平文 `Node-Frame-Meta` 16 KiB、`429 SYS801` 対応。クリップボードは機密内容に `{text: "", sensitive: true}`、切り詰め時 `truncated` 必須、`charset` は `data_base64` のみ、`bytes_written` 必須。合計入力待機 60 秒超は `TRN101`。
- **モデル生成ストリーミング・KVM 電源（Wave 5）**: `stream: true` ではテキストを `model_delta` イベントのみで送り、最終 `model_delta` に `finish_reason` を載せ、連結した全文と `finish_reason` を `result.output` に反映する。空の `text` を許容する。キャンセル時は停止し、部分テキストとともに `JOB505` ＋ `finish_reason: "cancelled"` を報告する。`std.kvm.power` は `on`/`reset`/`cycle` のみで `boot_device` を受け付け（それ以外は `TRN101`）、`force: false` の猶予待機を有界（既定 10 秒・最大 30 秒）にし、`transitioning` を含む操作後の `state` を報告する。


## 16. v0.2 以降への予約

- `/node/v0/streams`（WebRTC 音声/映像 P2P＋Server 中継フォールバック）
- WebSocket トランスポートバインディング
- 汎用 `io` バイナリ双方向チャネル
- 実機検証マトリクス（Windows WGC `captureHook` / DPAPI / UAC / マルチモニタ / インストーラ）
