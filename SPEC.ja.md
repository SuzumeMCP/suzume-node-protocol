# Suzume Node Protocol v0.1（日本語併設版）

2026-12-29 · SuzumeMCP/suzume-node-protocol · 正式仕様 — リリース **v0.1.0**（ワイヤープロトコル `0.1`、基準パス `/node/v0`）

英語正本: [`SPEC.md`](SPEC.md) · 機械可読バンドル: [`protocol.json`](protocol.json) · [`operations.json`](operations.json) · [`errors.json`](errors.json)

> **バージョンの要点:** ワイヤープロトコルは `0.1`（major `0` / minor `1`）で、基準パスは `/node/v0`。同一 major 内の minor 更新は後方互換で、破壊的変更には新しい major（例: `/node/v1`）が必要です。`suzume-node` / `suzume-server` のソフトウェア版数はプロトコル版数と独立しています（§1.2）。

## 1. 設計原則・基本ルール

Suzume Node Protocol は SuzumeMCP の公開 Node ⇔ Server プロトコルです。**通信はすべて Node から Server への外向き**で、Node は待ち受けポートを開けません。

### 1.1 Node を特別扱いしない構成（Composable Profiles）

`node_type`（`pc` / `kvm` / `ai` / `mcu` 等）による種別固定は**行いません**。すべての Node が同一のトランスポートを使い、`manifest` の `operations[]` で**できる操作の組み合わせを自己申告**します。

- PC・KVM・Linuxサーバー・スマホ・マイコン変換器などが、`std.desktop.*`・`std.shell.*`・`std.fs.*`・`std.input.*`・`std.kvm.*`・`std.model.*` と、開発/実験用の `dev.*`、独自拡張の `x.<reverse-domain>.<action>` を自由に組み合わせられます。
- **ブリッジ／`target` パターン**: 通信上の単位は常に **`1接続主体（鍵ペア）＝ 1 node_id`**（同一PCで複数起動時は `--instance <name>`、表示グループ用に任意の `host` / `tags`）。複数マイコン（ESP32 等）を束ねる変換Nodeは、1 Node として接続しつつ `manifest.targets[]` とジョブ/イベントの `target_id` で配下機器を区別します。

### 1.2 プロトコル版数とソフトウェア版数の分離

**ソフトウェア版数はプロトコル版数と独立**です。`suzume-node` / `suzume-server` のソフトウェア版数をワイヤー交渉に使いません。1 つのソフトウェアバイナリが**複数の major を同時にサービス MAY** します（例: `/node/v0` と `/node/v1` の並行提供）。

**正式リリース規則**（この仕様のすべての正式リリースに適用）:

| 対象 | 形式 | 規則 |
| --- | --- | --- |
| URL 基準パス | `/node/v<major>`（例: `/node/v0`, `/node/v1`） | **破壊的変更**（基本的なトランスポート/形式変更、`std.*` 操作の削除など）のときだけ major を上げる |
| ワイヤーヘッダー | `Node-Protocol: <major>.<minor>`（2 要素のみ、例: `0.1`, `0.2`） | 同一 major は**後方互換**。minor は機能追加と非推奨化（非推奨機能は生かしたまま） |
| 仕様リポジトリのタグ／Release | `v<major>.<minor>.<patch>`（例: `v0.1.0`, `v0.1.1`） | patch は誤字・明確化・翻訳・緊急セキュリティ停止のみで、**ワイヤー互換を変えない** |

本リリースは **v0.1.0**: ワイヤー版 `0.1`、基準パス `/node/v0`。

**プレリリース／開発ビルド.** 正式でないビルド・版は明確に区別 MUST（例: `0.1-alpha.1` / `0.1-draft`、`/node/unstable`、`experimental_features` でゲートした機能）。いつでも非互換に変更される可能性があります。正式リリースとして公開した時点から上記の厳格な規則が適用されます。

**ネゴシエーション.** `GET /.well-known/suzume-node` が `protocol_versions[]`・`transports[]`・`sig_algs[]`・`e2ee_suites[]`・`experimental_features{}`・`disabled[]` を広告します（§3）。Node は相互対応する最も高いプロトコル版を選択し、選んだ major が URL 基準パス `/node/v<major>` を決めます。相互対応版がない場合（または未対応の `Node-Protocol` 値・パス）は、Server は `supported_versions[]` を含む **`426 TRN105`** を返します。

**トランスポート更新と暗号アジリティ.** 意味論とトランスポート/暗号バインディングは分離します。互換トランスポート更新（HTTP/1.1 → HTTP/2 → HTTP/3 → HTTP/4）はプロトコル版数を**上げません**（`Alt-Svc` / `transports[]` で広告）。新しいバインディング・暗号スイートは minor で交渉して追加（`transports[]` / `sig_algs[]` / `e2ee_suites[]`）、旧いものは次の major でのみ削除します。

**セキュリティ ＞ 互換性.** 緊急の脆弱性（コアプロトコル、または外部 RFC/暗号ライブラリ）は、`patch` リリースの `disabled[]` キルスイッチ＋公開セキュリティアドバイザリ（`SNP-SA-...`）で、影響する操作・スイートを**即時停止**できます。無効化された操作は既定拒否として `AUT205` を返します。無効化された E2EE スイートは交渉されず、本番利用は該当する `CRP3xx` で失敗します。履歴を書き換えたり識別子を再利用したりしてはなりません。

**外部変更の広告は 2 箇所だけ.**
- **接続前**: `GET /.well-known/suzume-node` に `protocol_versions[]`・`transports[]`・`sig_algs[]`・`e2ee_suites[]`・`experimental_features{}`・`disabled[]` を集約。
- **接続後**: `heartbeat` 応答の `security_reload: true` / `protocol_reload: true` で、Node に再取得と機能・キルスイッチの再適用を促します（§6）。

### 1.3 通信基盤

- HTTPS **MUST**（`localhost` / `127.0.0.1` / `[::1]` 開発時のみHTTP可）。discovery 経由で `https://` → `http://` へダウングレードしてはならない。
- HTTP/1.1 以上、基準パステンプレート `/node/v<major>` — 本リリースは **`/node/v0`**。
- 未知のJSONフィールドは**無視 MUST**（厳格な `DisallowUnknownFields` 禁止）。
- プロトコル版ヘッダー: `Node-Protocol: <major>.<minor>`（数字2要素のみ）— 本リリースは `Node-Protocol: 0.1`。
- 日時は RFC 3339（UTC）、ハッシュは `sha256:<小文字16進>`、base64url はパディングなし（RFC 4648 §5）。
- **署名は必須**（4章）。Bearer token は不使用。全実装は署名付き平文に対応必須。E2EE は任意（MAY）。

### 1.4 文字コードの2層設計（Shift-JIS / CP932 等の無損失透過）

RFC準拠を保ちつつ、**Shift-JIS（JIS X 0208）・CP932（Windows-31J）・EUC-JP・ISO-2022-JP・UTF-16LE 等の非UTF-8を内部で無損失のまま流せる設計**です。

- **層A（制御・フレーミング）**: JSONキー、ID、HTTPヘッダー、RFC 8785（JCS）対象、RFC 9421署名ベース、HPKE AAD は ASCII / UTF-8 固定（BOM禁止）。
- **層B（内部ペイロード）**:
  - **厳密保持モード（既定）**: Server は**暗黙の文字コード変換・`U+FFFD` 置換・BOM付与/除去・改行変換をしてはならない（MUST NOT）**。
  - **IANA文字コード名の厳密区別**: `shift_jis`（厳密な JIS X 0208）と `windows-31j`（CP932拡張：`～` / `－` / `―` / `\` の往復差異に注意）を区別します。`cp932` / `ms932` は `windows-31j` へのエイリアス。その他 `euc-jp`、`iso-2022-jp`、`iso-8859-1`、`utf-16le`、`utf-16be`、`utf-8`、`ascii`、`unknown`、`binary` を指定可。
  - **UTF-8 自動変換（オプトイン）**: 文字コードを厳密に分けたくない場合は、`output_encoding: "utf-8"` 等を明示指定して自動変換を使ってください。
  - **転送形式**: バイナリ口（`/content`・E2EE本文）は生バイト＋MIME `charset` パラメータ（例：`text/plain; charset=windows-31j`）。JSON内（`events` 等）は転送形式 `encoding`（`utf8` | `base64`）と内容文字コード `charset`・`charset_source`（`declared` | `os_default` | `detected` | `forced`）を分離します。
  - **マルチバイト分割則**: 受信側は **`(job_id, stream)` ごとに `seq` 順で生バイトを結合してから**マルチバイト／状態付き文字コードをデコードすること（MUST）。

### 1.5 名前空間規則（`std.` / `dev.` / `x.` の 3 プレフィックス限定・中央レジストリ不要）

| プレフィックス | 種別 | 規則 |
| --- | --- | --- |
| `std.<domain>.<action>` | 公式安定標準 | 厳格な互換規則。minor で非推奨化、次の major（またはセキュリティ停止）でのみ削除 |
| `dev.<domain>.<action>` | 公式実験・開発者向け | **既定 OFF。本番/安定ビルドで有効にしてはならない（MUST NOT）**。minor 間で自由に追加・削除・変更可 |
| `x.<reverse-domain>.<action>` | 第三者カスタム拡張 | 自己申告の逆ドメイン（例: `x.io.github.<user>.<action>`、`.dev` TLD は `x.dev.google.<action>` で `dev.*` と衝突ゼロ）。**中央レジストリでの名前割り当ては不要**。任意のカタログ掲載のみ（例: `SuzumeMCP/plugins`） |

- **`x.local.*` はローカルテスト専用**（公開配布禁止）。
- 文字規則: 小文字 `[a-z0-9._-]` のみ、空セグメント（`..`）禁止、最大 128 文字、`x.` は 3 セグメント以上必須。
- 同じ 3 プレフィックス規則（＋文字規則）を次にも適用します:
  - 操作名（`manifest.operations[]` とジョブの `operation`）
  - `exclusive` ロックグループ名（v0.1 の標準グループ: `std.desktop.session`、`std.kvm.power`）
  - `result.usage` のカスタムキー（予約コアキーは `unit` / `input` / `output`、それ以外の追加キーは `std.*` / `dev.*` / `x.*`）
  - `experimental_features` のキー（通常は `dev.<domain>.<action>`、第三者は `x.<reverse-domain>.<action>`、値は boolean）

### 1.6 操作ライフサイクル（`dev` → `std` → 非推奨 → 削除）

1. **`dev.*` へ**: Issue/PR に目的・I/O スキーマ・リスクレベル・エラーコードを記載。既定 OFF、本番/安定ビルドで有効化禁止。
2. **`dev.*` → `std.*` 昇格**: (a) 実際の Server+Node のエンドツーエンド動作ペアが 1 組以上（モックのみ不可）、(b) スキーマ・認証・エラー・セキュリティのレビュー完了と破壊的変更の停止、(c) minor バンプで出荷（`dev.*` との一時共存は任意）。
3. **`std.*` 非推奨化**: minor で可能（機能は生かしたまま）。理由と移行経路（または明示的な「なし」）が必要で、仕様・応答・ドキュメントで告知。機械可読: `status: "deprecated"` ＋ `deprecated_since`。
4. **`std.*` 削除**: 次の major（`/node/v1` 等）でのみ — **ただし** 修正不能な重大なセキュリティ脆弱性は、`AUT205` の即時既定拒否＋公開セキュリティアドバイザリ（`SNP-SA-...`）で対応。履歴の無言書き換え・識別子の再利用は禁止。

## 2. エンドポイント一覧

「準備」は E2EE 必須時でも署名付き平文で通信可。「本番」は E2EE 成立時に本文を暗号化します。下記パスは版付き基準パス **`/node/v<major>`**（本リリースは **`/node/v0`**）からの相対です。

| メソッドとパス | 区分 | 役割 |
| --- | --- | --- |
| `GET /.well-known/suzume-node` | 準備（署名なし） | 接続情報・ネゴシエーション・上限値 |
| `POST /node/v0/pair` | 準備（Req署名なし） | ペアリング開始（commitment） |
| `POST /node/v0/pair/{id}/reveal` | 準備 | Node鍵の開示 |
| `GET /node/v0/pair/{id}` | 準備 | 承認結果（`node_key` 署名必須） |
| `GET/PUT /node/v0/keys` | 準備 | 署名鍵の確認・交換 |
| `GET/PUT /node/v0/e2ee` | 準備 | E2EEネゴシエーション |
| `POST /node/v0/ping` | 準備 | 疎通・時計ずれ確認 |
| `POST /node/v0/heartbeat` | 本番 | 生存確認・状態・設定 |
| `PUT /node/v0/manifest` | 本番 | 操作・マウント・target・doc申告 |
| `GET /node/v0/jobs` | 本番 | ジョブ・キャンセル取得 |
| `POST /node/v0/jobs/{id}/ack` | 本番 | 引き受け / 拒否 |
| `POST /node/v0/jobs/{id}/events` | 本番 | 出力ストリーム・進捗 |
| `POST /node/v0/jobs/{id}/result` | 本番 | 最終結果・任意 `usage` |
| `HEAD/PUT/GET /node/v0/jobs/{id}/content` | 本番 | 分割バイナリ転送 |
| `POST /node/v0/jobs/{id}/live` | 本番 | ライブ画面フレーム送信 |
| `POST /node/v0/requests` | 本番 | 承認・入力の依頼 |
| `GET/DELETE /node/v0/requests/{id}` | 本番 | 返事の取得・取り下げ |
| `POST /node/v0/events` | 本番 | ジョブ外通知 |
| `/node/v0/streams` | 予約 | 音声・映像（WebRTC等・v0.1以降） |

WebSocket トランスポートと汎用 `io` チャネルは **v0.1 以降に予約**。

## 3. 接続・ペアリング・鍵管理

- 鍵は ECDSA P-256（JWK形式、`keyid` は RFC 7638 thumbprint）。秘密鍵は端末外へ出ません。
- 状態遷移：`committed → revealed → approved | denied | expired | discarded`。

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

- `protocol_versions[]`: この Server が提示するワイヤー版（`<major>.<minor>`）。Node が相互対応の最高版を選び、major で `/node/v<major>` が決まる。対応なし・未対応 `Node-Protocol` 値/パスは `supported_versions[]` 付きの **`426 TRN105`**。
- `transports[]`: 対応トランスポート（`http/1.1` 必須、`h2` / `h3` はプロトコル版を上げない互換アップグレードで `Alt-Svc` でも広告）。
- `sig_algs[]`: 署名アルゴリズム（v0.1: `ecdsa-p256-sha256`）。
- `e2ee_suites[]`: HPKE スイート ID（v0.1: `hpke-base-p256-hkdf-sha256-aes-256-gcm`）。
- `experimental_features{}`: 機能フラグ名（3プレフィックス規則、通常 `dev.<domain>.<action>`）→ boolean、既定 OFF。
- `disabled[]`: ピンポイント停止スイッチ。エントリは [`protocol.json`](protocol.json) の `disabled_entry_schema` に従う（§13）。無効化された操作は既定拒否で `AUT205`。
- `pairing` は `approval` または `closed`。`closed` のとき `POST /pair` は `403 AUT205`。

### POST /node/v0/pair

Node は commitment のみ送信（`node_commit` = JCS(`{"node_key":...,"node_nonce":...}`) の SHA-256、パディングなし base64url）。`node_nonce` は 32 バイト乱数。任意の `host` / `tags` は管理 UI のグルーピング用。

### POST /node/v0/pair/{id}/reveal

Node が新しい `node_key` で署名。Server は署名と `node_commit` を検証して `204`。不一致は即破棄（以後のアクセスは `AUT206`）。

### 確認コード

JCS(`{pairing_id, node_key, node_nonce, server_key, server_nonce}`) の SHA-256 先頭40ビットを **Crockford Base32** 8文字（`XXXX-XXXX`、`I/L/O/U` 除外、`0/1` あり、入力時は `I/L→1`, `O→0` で正規化）。Node と Server が独立に計算・表示し、**人の目視一致でのみ承認（MUST）**。

**不一致ロックアウト（MUST）**: Server は `pairing_id` ごとに確認コードの不一致回数を数え、**3 回目の不一致で即座に `discarded`** へ遷移させます。以後その `pairing_id` へのアクセスは **`410 AUT206`**。

### GET /node/v0/pair/{id}?wait=30

**`node_key` 署名必須**（`reveal` 後有効）。`status`: `pending` | `approved` | `denied` | `expired`。承認後、Node は `server_key` を固定し、Server は `node_id` と `node_key` thumbprint を恒久紐付け。

### GET/PUT /node/v0/keys

- `GET`: `{"server_key": ..., "next_server_key": null}`（現行 `server_key` 署名）。ローテーション時は切替前に `next_server_key` を配布。
- `PUT`: `{"node_key": ...}`。旧鍵（`sig1`）と新鍵（`sig2`）の二重署名必須。同一鍵・他Node登録済み鍵は `409 TRN107`。成功は `204`。管理者はいつでも Node を失効可能。

### いたずら対策（MUST）

- IP・全体レート制限、承認待ち上限（既定 `128`）、期限切れ自動削除、署名前本文 **4 KiB** 上限、`name` は **64 UTF-8文字（ルーン）**以内・制御文字禁止。

## 4. 署名（RFC 9421 / RFC 9530）

- アルゴリズムは `ecdsa-p256-sha256`、署名形式は **raw 64バイト `r || s` のみ**（ASN.1 DER 拒否）。
- 署名対象（存在するもの）:
  - リクエスト：`@method` `@authority` `@path` `@query` `content-digest` `content-type` `content-range` `node-range` `range` `node-protocol` `node-e2ee` `node-frame-seq` `node-frame-meta`
  - 応答：`@status` `content-digest` `content-type` `content-range` `retry-after` `location` `node-protocol` `node-e2ee` `node-range` `node-offset` `"signature";req;key="sig1"`
- `created` 許容ずれ **±60秒**（超過は `401 AUT204`＋`server_time`。NodeはOS時計を変更せずメモリ内オフセット補正して1回再試行可）。
- `nonce` は16バイト以上（最大128文字）、`keyid` ごとに最低180秒間一意性を保持。
- 空本文も `Content-Digest: sha-256=:47DEQpj8HBSa+/TImW+5JCeuQeRkm5NMpJWZG3hSuFU=:` を付与 — **ただし `204 No Content` を除く**。
- **`204 No Content` と `Content-Digest`**: プロキシが削除することがあるため、`204` 応答の `Content-Digest` は**任意（OPTIONAL）**。存在しない場合は `@status` と `"signature";req;key="sig1"`（元リクエストの署名）の検証で十分。存在する場合は必ず検証すること。
- `Content-Encoding` 不使用、`Cache-Control: no-transform` 必須。リバースプロキシは `Host`（`@authority`）を保持すること。
- 署名なし応答は信頼せず、ジッター付き指数バックオフ（最大60秒）で再試行。

## 5. E2EE（HPKE RFC 9180 base mode）

- スイート ID: `hpke-base-p256-hkdf-sha256-aes-256-gcm` = `DHKEM(P-256, HKDF-SHA256)` (`0x0010`) / `HKDF-SHA256` (`0x0001`) / `AES-256-GCM` (`0x0002`)。`info`: `suzume-node-e2ee-v1`。
- 最小本文長 **81バイト**（`enc` 65B＋GCMタグ 16B）。未満は `400 CRP303`。
- `PUT /node/v0/e2ee` はネゴシエーション自体は **HTTP `200`** で `mode: "e2ee" | "plaintext" | "blocked"` を返す。本番エンドポイントでの不適合は HTTP **`403 CRP301`**（平文拒否）または **`501 CRP302`**（非対応）。`disabled[]` で無効化されたスイートは交渉されない。
- `Node-E2EE: kid="...", type="<元MIME; 任意charset=...>"`。
  - **`kid` は受信者の `e2ee_key` の RFC 7638 thumbprint であり、署名鍵の thumbprint ではない。**
- **AAD**（ASCII/UTF-8、LF区切り、末尾LFなし、存在しない値は空文字列）:
  - **リクエスト**：`method`, `@authority`, `path+query`, `sig keyid`, `nonce`, `node-e2ee`, `node-range`（なければ空）, `content-range`（なければ空）
  - **応答**：`status`, `method`, `path+query`, `server keyid`, `original request nonce`, `node-e2ee`, `node-range`（応答 `Node-Range` ヘッダー値、なければ空）
- 暗号化してから署名。空本文（`GET`, `204`）は暗号化しない。
- 鍵交換時は直前の `e2ee_key` を短時間復号専用で保持推奨。猶予外は `409 CRP304`（`PUT /node/v0/e2ee` を再実行）。
- `chunk_max_bytes` / `frame_max_bytes` は**暗号化前の平文サイズ上限**。

## 6. Ping / Heartbeat と主要上限値

- `heartbeat_sec`: 既定 `15秒`、`poll_wait_sec`: 既定 `30秒`（クライアントHTTPタイムアウト `45秒`）、`offline_stop_sec`: 既定 `45秒`（`3 × 15秒`）。
- `stopped` は Node/Server の論理OR。Node側停止を Server は解除不可。停止中・`offline_stop_sec` 超過時は制御系を停止必須。
- `json_max_bytes`: `1 MiB` / `content_max_bytes`: `1 GiB` / `chunk_max_bytes`: `8 MiB` / `frame_max_bytes`: `8 MiB`（`/live` 用）。
- **再接続後の広告フラグ**: heartbeat 応答の `security_reload: true` は `disabled[]`・セキュリティ勧告の変更（Node は `/.well-known/suzume-node` と署名バンドルを再取得し、停止操作の既定拒否 `AUT205` と信頼情報を再適用）、`protocol_reload: true` は対応版・トランスポート・署名アルゴリズム・E2EEスイート・実験機能の変更（再取得・再交渉）を示します。既定はどちらも `false`。
- `std.node.ping` は Server→Node の生存確認ジョブ。

## 7. manifest（操作・マウント・target・隔離doc）

- `operations[]` に加え、`mounts[]`（`{mount, path_style, case_sensitive, access, allowed_mime, backend}`）、任意の `targets[]`（ブリッジ配下の子機器）、任意の `docs[]` を申告。
- 名前は 3 プレフィックス限定（`std.` 公式安定 / `dev.` 公式実験・既定OFF / `x.` 第三者逆ドメイン）。小文字 `[a-z0-9._-]`、空セグメント禁止、128文字以内、`x.` は3セグメント以上（§1.5）。
- **隔離 `node_docs` と再承認**: Node 供給の文書は Server の隔離 `node_docs` 表に保存し、人が明示承認するまで `guides` / `briefing` に混入させてはならない（MUST）。`docs[]` の各エントリは内容ハッシュ `hash`（UTF-8 内容バイトの SHA-256）を持ち、Server は `(doc id, hash)` で承認を管理。**内容が変わると（ハッシュ変更で）状態は `pending` に戻り**、人が再承認するまで隔離されます。
- 権限・保護パス・パス大小文字比較は `path_style` と `case_sensitive` に従いネイティブ実パスで判定。
- `exclusive` ロックは 3 プレフィックス規則。v0.1 標準グループは `std.desktop.session` と `std.kvm.power`（`target_id` がある場合は target 単位）。完了・キャンセル・オフラインで即時解放、無操作 **30秒**（実行中 `events` / `heartbeat` で延長）で自動解放。競合は `409 JOB503`。

### `std.fs.*` のパス契約（`path_mode`）

- **`path_mode: "posix"`（既定）**: Server は統一 POSIX 仮想ツリー（`/nodes/<node_id>/...`）から `/nodes/<node_id>/` を剥がし、マウント（`mount`、例 `/c`）に対応づけて `{"path_mode": "posix", "mount": "/c", "path": "Users/me/report.txt"}` を Node に渡します。**Node が実パスへ解決**（Windows ドライブ/UNC/`\\?\Volume{...}`、POSIX、Android/iOS の内部仮想ルート `/photos`・`/media`・`/files`、カスタムバックエンド）。`std.fs.*` 対応のカスタムバックエンドはこの POSIX 変換を **Node 側で**実装します。
- **`path_mode: "native"`**（`node_id` 明示）: Server は正規化しないパススルー。Node が解決・曖昧/相対パスの拒否（**`OPS701`**）・symlink/保護パス検査を担当。Android/iOS の内部仮想ルートは Node 内で有効のまま。検証不能なカスタムネイティブパスは、ガードレールを黙って迂回させず Node が安全に処理または拒否します。
- POSIX 変換は表示・入力の皮のみ。権限判定・保護パス・実パス照合は必ず解決後のネイティブ実パスに対して実行（MUST）。

## 8. ジョブ・イベント・結果

- `events` バッチ上限 **256件/回**。欠番は **`409 JOB501`**（`last_seq` 付き）。
- 出力上限超過時は古い `seq` を head-drop し `truncated: true`（非コマンド結果の全消去は禁止、過大結果は `TRN103`）。
- `result.usage` は任意のオープン形式（コア予約キー `unit` / `input` / `output`、カスタムキーは 3 プレフィックス規則）。**AI等の課金・予算・同時実行数は各 Node が自律管理**し、上限到達時は `SYS802`（`QUOTA_EXCEEDED`）を返す。
- `ack` 前の期限切れは再配布可、`ack` 後の音信不通は `unknown`（自動再実行禁止）。
- `ack` 拒否の error オブジェクトは `{"code":"OPS709","name":"UNSUPPORTED_OPERATION","retryable":false}` のように message なしで送れます（任意で `detail` / `location`）。

## 9. バイナリ転送・ライブ画面

- `/content`: `HEAD`（`Node-Offset` 再開位置、不正時は `416 DAT602`）。
- **`Node-Range`（常に平文バイト位置）** を `PUT`・`GET` の両方で使用:
  - `PUT` リクエスト: `Node-Range: bytes <start>-<end>/<total>`。途中は `202`、最終は `204`。
  - `GET` リクエスト: `Node-Range: bytes=<start>-<end>`（単一レンジ、RFC 9110 の Range 構文）。
  - `GET` 応答: `Node-Range: bytes <start>-<end>/<total>` で配信した平文スライスを返す。
- **E2EE の `GET /content` は必ず `200 OK`**（`206` は使わない）。`Content-Length` は**暗号文長**（平文スライス長＋81B HPKE オーバーヘッド）、本文は要求平文スライスの HPKE 暗号文、応答ヘッダーに `Node-Range` と `Node-E2EE`。E2EE では HTTP `Range` / `Content-Range` を使わない。
- 平文の `GET /content` は `206 Partial Content`（`Content-Range` と `Node-Range` 付き）、全ファイル取得は `200 OK`。
- `Content-Digest` は常に実ワイヤー本文（E2EE 時は暗号文）に対して計算。
- **`PUT /content` の再送・再開べき等性は「平文 `Node-Range` ＋最終フルファイル `sha256`」で判定**し、暗号文の `Content-Digest` は使いません（HPKE は毎回暗号文が変わるため）。同じジョブ content 対象への同じ平文レンジ再送は `202`/`204` でべき等受理し、重複・破損させないこと。全体 `sha256` 不一致は **`422 DAT601`**。
- `/live`: 既定 `10 req/s`。`Node-Frame-Seq` の重複・逆順は破棄して `204`。視聴者なしは **`410 DAT604`**（送信停止）。E2EE時は `Node-E2EE` `type="application/x-suzume-live-frame"`、本文は `4B BE meta長（最大16 KiB）+ meta JSON + 画像`。

## 10. 承認依頼・通知

- `POST /requests`: `request_key` は `node_id` ごとにべき等（別内容は `409 TRN107`）。`timeout_sec` 既定 `600秒`（`60–86400`）。時限承認は **`(requester_id, node_id, operation, resource)`** 単位でスコープ制限。
- `POST /events`: 最大 **256件/回**、`event_id` 重複排除、全件検証（all-or-nothing）。

## 11. 構造化エラーコード（`ABC123`）

形式は **`英大文字3文字（カテゴリ）＋数字3桁`**。正本は [`errors.json`](errors.json)。各エントリは `code`（再利用・転用禁止）、`name`、`http_status`、`scope`（`http` | `result` | `both`）、`retryable`、`deprecated`、`description_en`、`description_ja` を持ち、**`message` / `message_ja` は持ちません**（表示用の翻訳はクライアントの辞書が `code` で引く）。

ワイヤーのエラーエンベロープ:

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

- ワイヤーに必須の `message` / `message_ja` は**なし**。
- 任意 `detail`: 秘密情報を含まない安全なデバッグ用の人間向け文字列。
- 任意 `location`: `{ "file", "line", "column", "field" }`（各項目任意）。
- `server_time`・`last_seq`・`supported_versions[]` などコード固有の追加メンバーは可。

- `TRN1xx`: 通信・フレーミング / `AUT2xx`: 認証・ペアリング・署名 / `CRP3xx`: E2EE / HPKE / `ENC4xx`: 文字コード / `JOB5xx`: ジョブ・manifest・排他ロック / `DAT6xx`: 転送・ライブ・ストレージ / `OPS7xx`: 操作固有 / `SYS8xx`: システム・クォータ

## 12. 標準操作（`std.*`）

Node種別に依存せず、対応する操作だけを宣言します。完全な入出力 JSON Schema は [`operations.json`](operations.json) にあります（各項目: `name`, `status`, `since`, `deprecated_since`, `removed_in`, `risk`, `exclusive`, `idempotent`, `cancellable`, `summary`, `summary_ja`, `input_schema`, `output_schema`）。

- `std.node.ping` / `std.shell.exec`（`output_encoding`: 既定 `raw`・任意IANA名・`utf-8`）/ `std.fs.{list,read,write,delete}`（`list` 2000件＋`truncated`、非UTF-8名用に `raw_name_base64` / `name_charset`、`write` `if_match` 不一致 `412 DAT603`）
- `std.desktop.{windows,screenshot,elements,window}`（`elements` 最大500件）
- `std.input.send`（ウィンドウ対象、`capture_id` / `element_id` 必須、`actions` 1–100、待機計60s、`long_press` 50–30000 ms、`type_text` 4096 UTF-8 B、`paste` 256 KiB＋任意 `data_base64` / `charset`）
- **`std.input.send_screen`**（`screen` / `screen:all` / `monitor:n` は別権限・承認必須、`capture_id` と矩形チェック必須。空 `window_id` の `"screen"` フォールバック禁止）
- `std.clipboard.get` / `std.clipboard.set`（256 KiB、`text`＋任意 `data_base64` / `charset`）
- **`std.kvm.power`**（KVM/BMC/MCU等の電源操作：`on` / `off` / `reset` / `status`）
- **`std.model.list` / `std.model.generate`**（汎用推論・生成。予算・課金・同時実行・モデル一覧はすべて Node 自律管理、消費量は任意の `result.usage` で報告、上限超過は `SYS802`）

`exclusive` 標準グループは `std.desktop.session`（screenshot/window/input/clipboard）と `std.kvm.power`。`std.fs.*` のパス契約は §7 を参照。

## 13. 機械可読スキーマバンドル（`protocol.json` / `operations.json` / `errors.json`）

各リリースタグ `v<major>.<minor>.<patch>` に仕様と 3 つの JSON を同梱します。

- **`protocol.json`**: `protocol_major` / `protocol_minor` / `spec_patch`、`schema_version`、`release_status`（`official` | `pre-release` | `draft`）、`base_path_template`（`/node/v{major}`）、`transports[]`、`sig_algs[]`、`e2ee_suites[]`、`default_limits`、`disabled[]`（初期は空。`disabled_entry_schema` で `{"kind":"operation","target":"std.fs.*"}` / `{"kind":"e2ee_suite","target":"..."}` などの pinpoint 停止を定義）、`security_advisories[]`（`SNP-SA-<year>-<NNN>`）、`distribution_signature_note`（Ed25519＋`SHA256SUMS.txt` を推奨。自動追従は同一 major の非破壊 minor/patch と `disabled[]` のみ、major 自動跨ぎ禁止）。
  - `disabled[]` の効果: 操作は `AUT205` で既定拒否、E2EE スイートは交渉停止（本番は `CRP301`/`CRP302`）、`sig_algs`/`transports` は交渉から除去、`experimental_features` は強制 OFF。
- **`operations.json`**: 全 `std.*` 操作を `name`, `status`（`stable` | `dev` | `deprecated` | `blocked`）, `since`, `deprecated_since`, `removed_in`, `risk`, `exclusive`, `idempotent`, `cancellable`, `summary`, `summary_ja`, `input_schema`, `output_schema` で収録。
- **`errors.json`**: 全 `ABC123` の正本。`code`, `name`, `http_status`, `scope`（`http` | `result` | `both`）, `retryable`, `deprecated`, `description_en`, `description_ja`。**`message` / `message_ja` なし。**

**署名と自動追従ルール**: リリースは **Ed25519** 署名＋**`SHA256SUMS.txt`** を付与推奨。自動追従する実装は、(1) 同一 major の非破壊 minor/patch のみ、(2) Ed25519 署名と `SHA256SUMS.txt` を検証、(3) `disabled[]` を即時適用、(4) **major を自動跨ぎしない**（人の切替が必要）。プレリリース／ドラフトは自動追従禁止。

## 14. v0.1 以降への予約

- `/node/v0/streams`（WebRTC 音声・映像・Serverリレーフォールバック）
- WebSocket版トランスポート
- 汎用 `io` 双方向バイナリチャンネル
- Windows実機確認項目（WGC `captureHook`、DPAPI、UAC、マルチモニタ、インストーラー）
