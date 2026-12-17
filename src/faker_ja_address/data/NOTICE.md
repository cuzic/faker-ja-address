# 同梱データの出典 / Data attribution

このディレクトリの `addresses.tsv.gz` は、次の 2 つの元データを加工して作成したものです。
取得日と元ファイルの sha256 は `sources.json` にあります。作り方は `scripts/build_data.py` です。

## 郵便番号データ（日本郵便株式会社）

- 出典：日本郵便株式会社「郵便番号データ（住所の郵便番号、1レコード1行、UTF-8形式）」
  https://www.post.japanpost.jp/zipcode/download.html （2026年11月30日更新分）
- 日本郵便株式会社は郵便番号データについて著作権を主張しておらず、自由に配布できます。
- 加工内容：郵便番号・都道府県・市区町村・町域とその読みの列だけを残し、
  「以下に掲載がない場合」等を空の町域に、町域の括弧書きを除去し、高層ビルの階ごとの番号を除外しました。

## 市外局番の一覧（総務省）

- 出典：総務省「市外局番の一覧」（令和8年3月1日現在）
  https://www.soumu.go.jp/main_sosiki/joho_tsusin/top/tel_number/shigai_list.html
  （PDF 版 https://www.soumu.go.jp/main_content/000141817.pdf ）を加工して作成
- 利用条件：総務省ウェブサイトの利用規約（公共データ利用規約（第1.0版）、CC BY 4.0 互換）
- 加工内容：番号区画ごとの市外局番を、郵便番号データの各行（都道府県・市区町村・町域）に
  「ありうる市外局番の候補」として対応付けました。対応付けは機械的で粗く、誤りを含みえます。
- このデータは総務省が作成したものではありません。総務省はこの加工データについて責任を負いません。

---

`addresses.tsv.gz` is derived from Japan Post's postcode data (no copyright claimed,
freely redistributable) and from the Ministry of Internal Affairs and Communications (MIC)
"List of area codes" (as of 2026-03-01, Public Data License v1.0 / CC BY 4.0 compatible),
processed by this project. It is not produced by MIC.
