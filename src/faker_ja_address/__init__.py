"""郵便番号・住所・市外局番が整合した日本の架空の住所と電話番号を作る Faker プロバイダ。"""

from __future__ import annotations

import gzip
import hashlib
import hmac
from functools import lru_cache
from importlib import resources
from typing import Callable, NamedTuple

from faker.providers import BaseProvider

__all__ = ["JaAddressProvider", "JPAddress", "deterministic_record"]
__version__ = "0.1.0"

MOBILE_PREFIXES = ("090", "080", "070")
MARK_WORD = "架空"
# 印ありの番地に使う英字。数字の 0/1 と見誤りやすい I と O は除く
_BANCHI_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ"
_BUILDING_NAMES = ("さくら", "みどり", "ひかり", "あおば", "けやき", "ひばり", "つばき", "かえで", "すみれ", "あさひ")
_BUILDING_KINDS = ("ハイツ", "コーポ", "マンション", "レジデンス", "荘", "ビル")


class JPAddress(NamedTuple):
    postcode: str  # "123-4567"
    prefecture: str
    city: str
    town: str  # 町域。「以下に掲載がない場合」の行では空文字
    chome_banchi: str  # "1-2-3"
    building: str  # 建物名と部屋番号。なしなら空文字
    phone_number: str  # "03-1234-5678" など。合計 10 桁 (携帯は 11 桁)
    prefecture_kana: str
    city_kana: str
    town_kana: str

    @property
    def address(self) -> str:
        """郵便番号を除いた住所 1 行。"""
        tail = f" {self.building}" if self.building else ""
        return f"{self.prefecture}{self.city}{self.town}{self.chome_banchi}{tail}"


@lru_cache(maxsize=1)
def _rows() -> tuple[tuple[str, ...], ...]:
    raw = resources.files(__package__).joinpath("data/addresses.tsv.gz").read_bytes()
    return tuple(tuple(line.split("\t")) for line in gzip.decompress(raw).decode("utf-8").splitlines())


def _make(pick: Callable[[int], int], mark: bool, mobile: bool) -> JPAddress:
    """pick(n) は 0..n-1 の整数を返す。乱数源を差し替えて seed 再現と HMAC 決定性の両方に使う。"""
    zipc, pref, city, town, pref_k, city_k, town_k, areas = _rows()[pick(len(_rows()))]
    if mark:
        # 英字だけの番地、「架空」入りの建物名、実在しえない電話番号で、架空だと一目で分かるようにする
        banchi = f"{_letters(pick, 3)}-{_letters(pick, 2)}"
        building = f"{MARK_WORD}{_BUILDING_NAMES[pick(len(_BUILDING_NAMES))]}{_BUILDING_KINDS[pick(len(_BUILDING_KINDS))]} {1 + pick(9)}0{1 + pick(9)}"
    else:
        banchi = f"{1 + pick(9)}-{1 + pick(30)}-{1 + pick(20)}"
        building = ""
        if pick(2):
            building = f"{_BUILDING_NAMES[pick(len(_BUILDING_NAMES))]}{_BUILDING_KINDS[pick(len(_BUILDING_KINDS))]} {1 + pick(9)}0{1 + pick(9)}"
    if mobile:
        # 印あり: 090-0000-xxxx。電気通信番号計画で携帯番号の C (4 桁目) は 0 を除くので割り当てられない
        head = "0000" if mark else str(1 + pick(9)) + _digits(pick, 3)
        phone = f"{MOBILE_PREFIXES[pick(3)]}-{head}-{_digits(pick, 4)}"
    else:
        cands = areas.split(",")
        area = cands[pick(len(cands))]
        # 市外局番 (0 込み) + 市内局番 = 6 桁。指定済みの市内局番は 2〜9 で始まるので、
        # 印ありは市内局番を 0 で埋めて実在しえない形にする (README「電話番号」参照)
        n = 6 - len(area)
        local = "0" * n if mark else str(2 + pick(8)) + _digits(pick, n - 1)
        phone = f"{area}-{local}-{_digits(pick, 4)}"
    return JPAddress(f"{zipc[:3]}-{zipc[3:]}", pref, city, town, banchi, building, phone, pref_k, city_k, town_k)


def _letters(pick: Callable[[int], int], n: int) -> str:
    return "".join(_BANCHI_LETTERS[pick(len(_BANCHI_LETTERS))] for _ in range(n))


def _digits(pick: Callable[[int], int], n: int) -> str:
    return "".join(str(pick(10)) for _ in range(n))


def deterministic_record(value: str, key: bytes | str, *, mark: bool = True, mobile: bool = False) -> JPAddress:
    """元の値と鍵から、いつも同じ架空の組を返す (HMAC-SHA256)。鍵なしは許さない。

    同じ (value, key) なら Python や Faker の版によらず同じ結果になる。
    ただし同梱データを作り直すと結果は変わる。
    """
    if isinstance(key, str):
        key = key.encode("utf-8")
    if not key:
        raise ValueError("key が必要です (空の鍵では元の値を総当たりで推測されうるため)")
    seed = hmac.new(key, value.encode("utf-8"), hashlib.sha256).digest()
    counter = 0

    def pick(n: int) -> int:
        nonlocal counter
        counter += 1
        h = hashlib.sha256(seed + counter.to_bytes(4, "big")).digest()
        return int.from_bytes(h, "big") % n  # 256 bit を n で割るので偏りは無視できる

    return _make(pick, mark, mobile)


class JaAddressProvider(BaseProvider):
    """fake.add_provider(JaAddressProvider) で使う。乱数は Faker の seed に従う。"""

    def _pick(self, n: int) -> int:
        return self.generator.random.randrange(n)

    def jp_address_record(self, mark: bool = True, mobile: bool = False) -> JPAddress:
        """郵便番号・住所・電話番号が整合した 1 組。"""
        return _make(self._pick, mark, mobile)

    def jp_address_record_for(self, value: str, key: bytes | str, mark: bool = True, mobile: bool = False) -> JPAddress:
        """deterministic_record と同じ。seed には影響されない。"""
        return deterministic_record(value, key, mark=mark, mobile=mobile)

    # 個別メソッド: それぞれ別の行から取るので互いには整合しない。整合が要るなら jp_address_record を使う。
    def jp_postcode(self) -> str:
        return self.jp_address_record().postcode

    def jp_prefecture(self) -> str:
        return self.jp_address_record().prefecture

    def jp_city(self) -> str:
        return self.jp_address_record().city

    def jp_address(self, mark: bool = True) -> str:
        return self.jp_address_record(mark=mark).address

    def jp_phone_number(self, mobile: bool = False, mark: bool = True) -> str:
        return self.jp_address_record(mark=mark, mobile=mobile).phone_number
