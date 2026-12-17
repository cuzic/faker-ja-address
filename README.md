# faker-ja-address

郵便番号・都道府県・市区町村・町域・電話番号（市外局番）が互いに整合した、日本の**架空の**住所と電話番号を作る [Faker](https://faker.readthedocs.io/) のプロバイダです。テストデータ作りや、個人情報のマスキング（決定的な置き換え）に使えます。

依存は `faker` だけです。

## 使い方

```python
from faker import Faker
from faker_ja_address import JaAddressProvider

fake = Faker("ja_JP")
fake.add_provider(JaAddressProvider)
fake.seed_instance(1)  # seed で再現できる

r = fake.jp_address_record()
r.postcode       # '019-2402'
r.prefecture     # '秋田県'
r.city           # '大仙市'
r.town           # '協和船沢'（町域がない行では ''）
r.chome_banchi   # 'UCJ-DR'（既定は印あり。英字だけの番地）
r.building       # '架空かえでレジデンス 704'
r.phone_number   # '018-000-7066'（市外局番はこの住所の候補、市内局番は 0 埋め）
r.address        # '秋田県大仙市協和船沢UCJ-DR 架空かえでレジデンス 704'
r._asdict()      # dict にしたいとき。読み (prefecture_kana など) も入っている

fake.jp_address_record(mark=False)   # 印なし: 番地 '2-9-4'、建物なしか 'かえでレジデンス 704'、電話 '018-906-6907' のような形
fake.jp_address_record(mobile=True)  # 電話番号を携帯にする: '080-0000-0681' のような形
fake.jp_address()                    # 住所 1 行
fake.jp_phone_number()               # 固定電話: '052-000-3915' のような形
fake.jp_phone_number(mobile=True)    # 携帯
fake.jp_postcode(); fake.jp_prefecture(); fake.jp_city()
```

個別メソッド（`jp_postcode` など）は呼ぶたびに別の行から取るので、**互いには整合しません**。整合した組が要るときは `jp_address_record` を使ってください。

### 決定的な置き換え（マスキング用）

```python
from faker_ja_address import deterministic_record

deterministic_record("東京都千代田区千代田1-1", key=b"secret")  # 同じ値と鍵ならいつも同じ組
fake.jp_address_record_for("元の値", key="secret")               # 同じもの。seed に影響されない
```

- 元の値と鍵から HMAC-SHA256 で行と番地・電話番号を選びます。鍵が違えば結果も変わります。
- **鍵は必須です**。空の鍵は `ValueError` になります（鍵なしだと、候補を総当たりして元の値を推測されうるため）。鍵は秘密にしてください。
- 同じ値と鍵なら Python や Faker の版によらず同じ結果ですが、同梱データを作り直す（新しい版に上げる）と結果は変わります。
- 住所は約 12 万通りしかないので、異なる元の値が同じ住所になることがあります（一意の置き換えではありません）。

### 架空だと分かる印

既定は**印あり**（`mark=True`）です。決定的関数 `deterministic_record` も同じです。

| 項目 | 印あり（既定） | 印なし（`mark=False`） |
|---|---|---|
| 番地 | 半角大文字の英字だけ（例 `UCJ-DR`） | `2-9-4` の形 |
| 建物 | 「架空」入り（例 `架空かえでレジデンス 704`） | なし、またはふつうの建物名 |
| 固定電話 | 市内局番を 0 で埋めた、割り当てられない形（例 `018-000-7066`、`01398-0-0837`） | 市内局番の先頭が 2〜9 の、実在しうる形 |
| 携帯 | `090-0000-xxxx` の形（割り当てられない） | `090-1234-5678` の形 |

印ありの番地は英字 3 文字と 2 文字をハイフンでつないだ形です（数字版の `9-30-20` と同じくらいの長さ）。英字だけの番地は実在しないので一目で仮と分かります。`AAA-AA` のような同じ文字の繰り返しにせず乱数にしたのは、複数件を並べたときに区別できるようにするためです（24 文字の 5 桁で約 800 万通り）。数字の 0・1 と見誤りやすい I と O は使いません。

印なしは見た目が本物と区別できないので、画面・帳票・外部に出るデータでは使わないでください。

## 電話番号の作り方と根拠

- 固定電話：`0` + 市外局番 + 市内局番 + 加入者番号 4 桁 = 合計 10 桁。市外局番は住所の候補から選んだ実在のものです。市内局番の桁数は総務省の一覧どおり（市外局番と市内局番で 0 を含め 6 桁）。
- 携帯：`090` / `080` / `070` + 8 桁 = 11 桁（`060` は使いません）。

**印ありの電話番号が実在しえない根拠**（2026-12-17 に一次資料で確認）

- 携帯：総務省「電気通信番号計画」（令和元年総務省告示第6号）の音声伝送携帯電話番号の構成は `0 90 CDEFGHJK` などで、「英字は十進数字（Ｃは０を除く。）」と定められています。`090-0…` の C は 0 なので、この形の携帯番号は計画上ありえません。総務省「電気通信番号指定状況」の 090・080・070 の表も、CD コードは 10〜99 だけで 0 で始まる行がありません。
  - 電気通信番号計画 https://www.soumu.go.jp/main_content/001063077.pdf
  - 電気通信番号指定状況 https://www.soumu.go.jp/main_sosiki/joho_tsusin/top/tel_number/number_shitei.html
- 固定電話：電気通信番号計画の固定電話番号は `0 ABCDEFGHJ`（英字は十進数字）で、市内局番は総務大臣が事業者ごとに指定します。**市内局番の先頭を 0 や 1 にしてはならないという明文は計画の中には見つかりませんでした。** 根拠にしているのは次の 2 点です。
  1. 総務省「電気通信番号指定状況」の固定電話の表（市外局番の先頭 1〜9 の 9 表、令和5年7月〜令和8年9月現在）を全件調べたところ、指定済みの市内局番の先頭は 2〜9 だけで、0 や 1 で始まるものは 1 件もありませんでした。
  2. 同じ番号区画への発信は国内プレフィックス（0）と市外局番を省いてダイヤルできる（電気通信番号計画 別表第1 注1、第5）ため、0 で始まる市内局番はプレフィックスと区別できません。1 で始まる番号は 110・119 などの 3 桁番号と重なります。
  - このため「現在は割り当てられておらず、番号の仕組みの上でも使えない形」とは言えますが、将来にわたって絶対に使われないことを保証する規定ではありません。

**下 4 桁（加入者番号）を乱数にした理由**：割り当てられない形にしているのは市内局番の 0 埋めで、そこだけで一目で仮と分かります（`018-000-7631`）。下 4 桁まで `0000` にすると見分けやすさは少し上がりますが、何件作っても同じ市外局番なら同じ番号になり、テストで重複扱いになったり、どのレコードの番号か区別できなくなります。そのため下 4 桁は乱数のままにしました。

## 限界と注意

- **実在と重なりえます。** 郵便番号・市区町村・町域は実在のものです。印あり（既定）の番地は英字だけ、電話番号は割り当てられない形なので、実在の住所・番号とは一致しません（郵便番号から町域までは実在）。印なし（`mark=False`）の番地・建物・電話番号は乱数で、たまたま実在の住所や電話番号と一致することがあります。作った電話番号に発信しないでください。
- **市外局番の対応は粗いです。** 市区町村と市外局番は 1 対 1 ではありません。総務省の一覧の番号区画（町域や丁目で分かれる所あり）を郵便番号データの町域に機械的に当てています。郵便番号データは丁目を持たないため、丁目で分かれる所や町域名の粒度が違う所では候補が 2 つになり（64 行）、どちらかを選びます。
- **データの基準日**：郵便番号データは 2026年11月30日更新分、市外局番は令和8年3月1日現在です。その後の市町村合併・番号変更は反映されていません。

## データの作り直し

```sh
uv run --no-project --with pypdf python scripts/build_data.py
# 手元のファイルを使う場合
uv run --no-project --with pypdf python scripts/build_data.py --ken-all utf_ken_all.zip --tel-pdf 000141817.pdf
```

`pypdf` は総務省の PDF を読むためだけの開発時依存で、配布物には入りません。取得日・元ファイルの sha256・件数（対応が付かなかった件数を含む）は `src/faker_ja_address/data/sources.json` に記録されます。現在のデータ：

| 項目 | 件数 |
|---|---|
| 郵便番号データの行（加工後） | 120,753 |
| 番号区画 | 582 |
| 町域まで含めて市外局番が対応した行 | 120,752 |
| 市区町村の単位に落として対応させた行 | 1 |
| 市外局番が付かず除外した行 | 0 |

## テスト

```sh
uv run --no-project --with faker --with-editable . python -m unittest discover tests
```

## 出典とライセンス

- コード：MIT License（`LICENSE`）。
- 同梱データ（`src/faker_ja_address/data/`）は各出典の条件に従います。詳しくは [`NOTICE.md`](src/faker_ja_address/data/NOTICE.md)。
  - 郵便番号データ：日本郵便株式会社 https://www.post.japanpost.jp/zipcode/download.html （日本郵便は著作権を主張せず、自由に配布できます）
  - 出典：総務省「市外局番の一覧」（令和8年3月1日現在）https://www.soumu.go.jp/main_sosiki/joho_tsusin/top/tel_number/shigai_list.html を加工して作成。公共データ利用規約（第1.0版）に基づき利用。**この加工データは総務省が作成したものではありません。**

---

## English

A [Faker](https://faker.readthedocs.io/) provider that generates **fictional** Japanese addresses and phone numbers where the postcode, prefecture, municipality, town and phone area code are consistent with each other. Depends only on `faker`.

```python
from faker import Faker
from faker_ja_address import JaAddressProvider, deterministic_record

fake = Faker("ja_JP")
fake.add_provider(JaAddressProvider)
fake.jp_address_record()              # NamedTuple: postcode, prefecture, city, town, chome_banchi, building, phone_number, ...
fake.jp_address_record(mark=False)    # realistic-looking (may coincide with real addresses/numbers)
fake.jp_phone_number(mobile=True)     # '080-0000-0681' 
deterministic_record("original value", key=b"secret")  # same input + key -> same record (HMAC-SHA256); key required
```

- Marked by default (`mark=True`, also for `deterministic_record`): street number made of uppercase letters only (e.g. `UCJ-DR`, random, excluding I and O), "架空" (fictional) in the building name, and an unassignable phone number. Fixed lines keep the real area code for the address and fill the local exchange code with zeros (e.g. `018-000-7631`); mobiles use `090-0000-xxxx`. The last 4 digits stay random so that records remain distinguishable.
- Grounds: MIC's Telecommunications Numbering Plan (Notice No. 6 of 2019) excludes 0 as digit C of mobile numbers (`090-C...`). For fixed lines the plan has no explicit rule, but in MIC's number-designation tables no local exchange code starting with 0 or 1 is designated, and same-area dialing omits the domestic prefix 0 (so a leading 0 would be ambiguous). This is "not assigned and not usable today", not a guarantee for the future.
- With `mark=False`, street numbers, buildings and phone numbers are random and may coincide with real ones. Do not call generated numbers.
- Area-code mapping is a coarse, automated mapping of MIC number areas onto postcode towns; where a boundary splits a town by chome, both candidates are kept.
- Data: Japan Post postcode data (2026-11-30 update; no copyright claimed) and MIC "List of area codes" (as of 2026-03-01; processed by this project, not produced by MIC). Code is MIT; data follows its sources' terms (see `NOTICE.md`).
