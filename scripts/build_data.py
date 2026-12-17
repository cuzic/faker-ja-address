"""同梱データ (src/faker_ja_address/data/) を元データから作り直す。

    uv run --no-project --with pypdf python scripts/build_data.py [--ken-all utf_ken_all.zip] [--tel-pdf 000141817.pdf]

ファイルを指定しなければ公式サイトから取得する。pypdf は PDF を読むためだけの
開発時依存で、配布物には入らない。
"""

from __future__ import annotations

import argparse
import csv
import datetime
import gzip
import hashlib
import io
import json
import re
import sys
import urllib.request
import zipfile
from pathlib import Path

KEN_ALL_URL = "https://www.post.japanpost.jp/service/search/zipcode/download/utf/zip/utf_ken_all.zip"
TEL_PDF_URL = "https://www.soumu.go.jp/main_content/000141817.pdf"
TEL_PAGE_URL = "https://www.soumu.go.jp/main_sosiki/joho_tsusin/top/tel_number/shigai_list.html"
OUT = Path(__file__).resolve().parent.parent / "src" / "faker_ja_address" / "data"

NORM = str.maketrans({"ヶ": "ケ", "ヵ": "カ", "ッ": "ツ", "２": "2", "３": "3"})
KANJI_NUM = "一二三四五六七八九十"
# 一覧と KEN_ALL で市区町村名が違う所 (改称、島名の有無)
ALIASES = {"篠山市": "丹波篠山市", "三宅村": "三宅島三宅村", "八丈町": "八丈島八丈町"}


def norm(s: str) -> str:
    return s.translate(NORM)


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "faker-ja-address build script"})
    with urllib.request.urlopen(req) as r:
        return r.read()


# ---------- KEN_ALL ----------

def strip_paren(s: str) -> str:
    return re.sub(r"（[^（）]*）", "", s)


def clean_town(town: str) -> str | None:
    """町域を番地の前に置ける形にする。使えない行 (高層ビルの階など) は None。"""
    if town == "以下に掲載がない場合" or "の次に番地がくる場合" in town:
        return ""
    if re.search(r"（[^）]*階[^）]*）", town):
        return None  # 高層ビルの階ごとの番号: 町域ではない
    if town.endswith("一円") and town != "一円":
        return ""
    return strip_paren(town).strip()


def load_ken_all(raw: bytes) -> list[tuple[str, ...]]:
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        name = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        text = z.read(name).decode("utf-8")
    rows: list[list[str]] = []
    for r in csv.reader(io.StringIO(text)):
        # 古い形式の複数行町域: 括弧が閉じていない行は同じ郵便番号の次の行とつなぐ
        prev = rows[-1] if rows else None
        if prev and prev[2] == r[2] and prev[8].count("（") > prev[8].count("）"):
            prev[5] += r[5]
            prev[8] += r[8]
            continue
        rows.append(r)
    out, seen = [], set()
    for r in rows:
        town = clean_town(r[8])
        if town is None:
            continue
        town_kana = "" if town == "" else strip_paren(r[5]).strip()
        rec = (r[2], r[6], r[7], town, r[3], r[4], town_kana)
        if rec[:4] not in seen:
            seen.add(rec[:4])
            out.append(rec)
    return out


# ---------- 市外局番の一覧 ----------

def load_tel_rows(raw: bytes) -> list[tuple[str, str, str, str]]:
    import pypdf  # 開発時のみ

    lines = []
    for page in pypdf.PdfReader(io.BytesIO(raw)).pages:
        lines += [ln.strip() for ln in page.extract_text().splitlines()]
    rows, cur = [], None
    for ln in lines:
        if not ln or ln in ("番号区画", "コード 番号区画 市外局番 市内局番") or "市外局番の一覧" in ln or "現在）" in ln:
            continue
        if cur is None:
            m = re.match(r"^(\d+(?:-\d+)?)(?: (.*))?$", ln)
            if not m:
                raise SystemExit(f"市外局番の一覧: 行頭が番号区画コードでない: {ln}")
            cur = [m.group(1), m.group(2) or ""]
        else:
            cur[1] += ln
        e = re.search(r"\s*(\d+) ([A-E]+)\s*$", cur[1])
        if e:
            area, local = e.group(1), e.group(2)
            if 1 + len(area) + len(local) + 4 != 10:
                raise SystemExit(f"桁数が 10 にならない: {cur}")
            rows.append((cur[0], cur[1][: e.start()].replace(" ", ""), "0" + area, local))
            cur = None
    if cur is not None:
        raise SystemExit(f"市外局番の一覧: 閉じていない行: {cur}")
    return rows


def split_top(s: str) -> list[str]:
    """括弧の外の「、」「及び」「並びに」で分ける。"""
    parts, depth, buf, i = [], 0, "", 0
    while i < len(s):
        ch = s[i]
        if ch == "（":
            depth += 1
        elif ch == "）":
            depth -= 1
        if depth == 0:
            for sep in ("、", "及び", "並びに"):
                if s.startswith(sep, i):
                    parts.append(buf)
                    buf, i = "", i + len(sep)
                    break
            else:
                buf += ch
                i += 1
            continue
        buf += ch
        i += 1
    parts.append(buf)
    return [p for p in parts if p]


def parse_item(s: str):
    """'夕張市（富野を除く。）' -> ('夕張市', 'exclude', [subitems])"""
    m = re.match(r"^(.*?)（(.*)(に限る|を除く)。）$", s)
    if not m:
        return (s, None, [])
    return (m.group(1), "only" if m.group(3) == "に限る" else "exclude", [parse_item(x) for x in split_top(m.group(2))])


def covers(item, city: str, town: str, prefix: str, loose: bool) -> bool:
    """item がこの (市区町村, 町域) を含むか。loose=True は「含みうる」、False は「確実に含む」。"""
    head, kind, subs = item
    full = prefix + head
    if full in ("23区",):
        ok = city.endswith("区") and "市" not in city
        rest = ""
    elif city.startswith(full):
        ok, rest = True, ""
    elif full.startswith(city):
        ok, rest = True, full[len(city):]
    else:
        return False
    if rest:
        # 「中原一丁目」「梶野町一丁目から四丁目まで」など: KEN_ALL は丁目を持たないので部分一致扱い
        base = re.sub(f"[{KANJI_NUM}]+丁目.*$", "", rest)
        partial = base != rest
        if not base:
            return False  # 「三丁目」だけの続き要素: 直前の要素で扱い済み
        # 一覧が「天売相影」、KEN_ALL が「天売」のように KEN_ALL の方が粗い所は「含みうる」
        if not (town.startswith(base) or (loose and town and base.startswith(town))):
            return False
        if partial and not loose:
            return False
    if kind == "only":
        return ok and any(covers(x, city, town, full, loose) for x in subs)
    if kind == "exclude":
        return ok and not any(covers(x, city, town, full, not loose) for x in subs)
    return ok


def build_tel_items(tel_rows, prefs):
    """各行を (都道府県, item, 市外局番) に分ける。"""
    items = []
    for code, text, area, _local in tel_rows:
        pref = None
        for part in split_top(norm(text)):
            for p in prefs:
                if part.startswith(p):
                    pref, part = p, part[len(p):]
                    break
            if pref is None:
                raise SystemExit(f"都道府県が分からない: {code} {text}")
            # 「（市外局番を除く電気通信番号による発信については…）」は発信の扱いの注記なので外す
            part = re.sub(r"（[^（]*(?:（[^）]*）[^（]*)*電気通信番号.*）$", "", part)
            head, kind, subs = parse_item(part)
            items.append((pref, (ALIASES.get(head, head), kind, subs), area, code))
    return items


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ken-all", type=Path)
    ap.add_argument("--tel-pdf", type=Path)
    a = ap.parse_args()
    ken_raw = a.ken_all.read_bytes() if a.ken_all else fetch(KEN_ALL_URL)
    tel_raw = a.tel_pdf.read_bytes() if a.tel_pdf else fetch(TEL_PDF_URL)

    addrs = load_ken_all(ken_raw)
    tel_rows = load_tel_rows(tel_raw)
    prefs = sorted({r[1] for r in addrs}, key=len, reverse=True)
    items = build_tel_items(tel_rows, prefs)

    by_pref: dict[str, list] = {}
    for it in items:
        by_pref.setdefault(it[0], []).append(it)

    city_level: dict[tuple[str, str], set[str]] = {}
    exact: list[set[str]] = []
    for zipc, pref, city, town, *_ in addrs:
        c, t = norm(city), norm(town)
        exact.append({area for _, it, area, _ in by_pref.get(pref, []) if covers(it, c, t, "", True)})
        key = (pref, city)
        if key not in city_level:
            # 町域で分かれる所の粗い候補: 町域の条件を無視して市区町村が合う区画すべて
            city_level[key] = {area for _, it, area, _ in by_pref.get(pref, []) if covers((it[0], None, []), c, "", "", True)}

    unused = [(p, it[0], code) for p, it, _, code in items
              if not any(covers(it, norm(r[2]), norm(r[3]), "", True) for r in addrs if r[1] == p)]

    fell_back, dropped, out_lines = 0, 0, []
    for rec, cands in zip(addrs, exact):
        if not cands:
            cands = city_level[(rec[1], rec[2])]
            if cands:
                fell_back += 1
            else:
                dropped += 1
                print(f"  候補なしで除外: {rec[0]} {rec[1]}{rec[2]}{rec[3]}", file=sys.stderr)
                continue
        out_lines.append("\t".join([*rec, ",".join(sorted(cands))]))

    OUT.mkdir(parents=True, exist_ok=True)
    body = ("\n".join(out_lines) + "\n").encode("utf-8")
    # mtime=0 で gzip を毎回同じバイト列にする
    with open(OUT / "addresses.tsv.gz", "wb") as f, gzip.GzipFile(fileobj=f, mode="wb", mtime=0, filename="") as gz:
        gz.write(body)

    stats = {
        "ken_all_rows_used": len(addrs),
        "tel_number_areas": len(tel_rows),
        "tel_items": len(items),
        "tel_items_matching_no_address": len(unused),
        "rows_matched_by_town": len(addrs) - fell_back - dropped,
        "rows_fallback_to_city": fell_back,
        "rows_dropped_no_areacode": dropped,
        "rows_written": len(out_lines),
    }
    meta = {
        "retrieved": datetime.date.today().isoformat(),
        "sources": {
            "ken_all": {"url": KEN_ALL_URL, "sha256": hashlib.sha256(ken_raw).hexdigest()},
            "shigai_list": {"url": TEL_PDF_URL, "page": TEL_PAGE_URL, "as_of": "令和8年3月1日現在",
                            "sha256": hashlib.sha256(tel_raw).hexdigest()},
        },
        "stats": stats,
    }
    (OUT / "sources.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for p, head, code in unused:
        print(f"  住所に当たらない区画: {code} {p}{head}", file=sys.stderr)
    for k, v in stats.items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    main()
