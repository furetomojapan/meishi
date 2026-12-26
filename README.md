# NEXUA（ネクア） — デジタル名刺サイト

> 人と情報を、あなたのためにつなぐ。
> NEXUA ＝ Nexus（結びつき）× U（You / User / Unity）× Access（情報へアクセス）

スマホで見せる・送れるデジタル名刺。GitHub Pages（静的フロント）+ Google Apps Script（API）+ Googleスプレッドシート（データ）で動作。

- 本番サイト: https://nexua.tech/
- 現行バージョン: フロント v5.45 / GAS v4.20

## 構成（フェーズ4: Viteビルド）

```
index.html        … Viteエントリ（OGPメタ・フォント・Tailwind CDN・スタイル）
welcome.html      … メール自己登録ページ（Viteのマルチページとしてビルド）
src/
  main.jsx        … 起動（createRoot）
  App.jsx         … アプリ本体（閲覧・編集・管理画面）
  lib/core.jsx    … 定数・正規化・ヘルパー・SNS定義
  components/     … misc(QR/シェア/フリーカード) pickers(各種ピッカー) flipcard forms(共通フォーム)
public/           … カード背景 hai1〜10.png、旧デモ画像 image1_/image2_*（フェーズ6で整理予定）
gas_backend.js    … GAS用コード（Apps Scriptに貼り付けて使用。リポジトリはマスターコピー）
legacy/           … 旧単一ファイル版（v5.10）の保全コピー
.github/workflows/deploy.yml … mainへのpushで自動ビルド→Pages公開
.github/workflows/conoha-deploy.yml … mainへのpushで nexua.tech（ConoHa WING）へ自動公開。Secret: CONOHA_FTP_PASSWORD
scripts/deploy_conoha.py … 上記の本体。変わったファイルだけ送り、公開後に照合（サーバー上の削除はしない）
docs/             … セッションログ・計画書・スモークテスト・各種資料
```

## 開発コマンド

```
npm install      # 初回のみ
npm run dev      # ローカル開発サーバー
npm run build    # 本番ビルド（dist/）
```

## 認証の仕組み（概要）

- 利用者: 6桁PIN → セッショントークン（30日端末記憶）。5回失敗で15分ロック
- 管理者: パスワード（SHA-256ハッシュ保存・初期値は強制変更）
- 名刺URLは2種類: フルURL（`#zz…`）と、タグ仲間向け限定URL（`#zt…` 電話・住所はタグ用の値に差し替え）

## デプロイ手順

### フロント（GitHub Pages）
`main` に push すると GitHub Actions が自動でビルドして公開（数分で反映）。
Pages の Source は「GitHub Actions」（リポジトリ Settings → Pages）。

### GAS（バックエンド）— 自動デプロイ
`gas_backend.js` を変更して `main` に push すると、GitHub Actions（gas-deploy.yml）が clasp で Apps Script に反映し、本番デプロイを新バージョンに更新する。ワークフローが `?action=version` で反映確認まで行う。

- 認証: リポジトリSecret `CLASPRC_JSON`（furetomojapanアカウントのOAuthトークン。無効化は https://myaccount.google.com/permissions ）
- マニフェスト: `gas/appsscript.json`（公開設定を含むため変更注意）
- **シート列が増える変更のみ**、Apps Script エディタで `initSheets()` を1回手動実行が必要
- ⚠️ **Apps Scriptエディタでコードを直接編集・保存しないこと**。エディタのタブが古い内容を表示したまま保存すると、CIがpushした最新コードを古い内容で上書きしてしまう事故が起きる（2026-08-21に実際に発生）。関数の手動実行が必要な場合は、必ず先にタブを開き直して最新コードが表示されていることを確認し、実行だけ行う（編集はリポジトリ側で行いpushする）
- **Stripe連携（v4.16〜）**: Apps Scriptエディタの「プロジェクトの設定」→「スクリプトプロパティ」に `STRIPE_API_KEY`（制限付きキー・Events読取＋Customers読み書き権限）を設定。StripeダッシュボードのWebhookエンドポイントは `{GAS_URL}?stripe_webhook=1`、監視イベントは `checkout.session.completed` と `customer.subscription.deleted`

### ロールバック
- フロント: `git revert` して push（基準点タグ: `v5.10-stable`）
- GAS: デプロイ管理から旧バージョンを選び直す
- データ: バックアップシート（meisi_backup_*）から復元

## 開発ルール

- 変更のたびに `docs/session_log.md` へ追記（履歴は消さない）
- デプロイ後は `docs/smoke_test.md` のチェックリストを実施
- リファクタリングは `docs/refactoring_plan.md` のフェーズ計画に従う
- 秘密情報（トークン・キー類）はリポジトリに置かない（`.gitignore` 参照）
