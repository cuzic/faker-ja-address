import unittest

from faker import Faker

from faker_ja_address import JaAddressProvider, _rows, deterministic_record


def make_fake(seed=None):
    fake = Faker("ja_JP")
    fake.add_provider(JaAddressProvider)
    if seed is not None:
        fake.seed_instance(seed)
    return fake


ROWS = {(r[0], r[1], r[2], r[3]): r[7].split(",") for r in _rows()}


class ProviderTest(unittest.TestCase):
    def setUp(self):
        self.fake = make_fake(1)

    def test_postcode_and_address_from_same_row_and_areacode_fits(self):
        for mark in (True, False):
            for _ in range(2000):
                r = self.fake.jp_address_record(mark=mark)
                key = (r.postcode.replace("-", ""), r.prefecture, r.city, r.town)
                self.assertIn(key, ROWS)
                self.assertIn(r.phone_number.split("-")[0], ROWS[key])

    def test_phone_is_10_digits(self):
        for mark in (True, False):
            for _ in range(2000):
                p = self.fake.jp_phone_number(mark=mark)
                self.assertRegex(p, r"^0\d+-\d+-\d{4}$")
                self.assertEqual(len(p.replace("-", "")), 10)

    def test_marked_phone_local_exchange_is_unassignable(self):
        # 指定済みの市内局番は 2〜9 で始まる。印ありは 0 で埋める
        for _ in range(2000):
            area, local, _sub = self.fake.jp_phone_number().split("-")
            self.assertEqual(local, "0" * (6 - len(area)))

    def test_unmarked_phone_local_exchange_is_realistic(self):
        for _ in range(2000):
            local = self.fake.jp_phone_number(mark=False).split("-")[1]
            self.assertIn(local[0], "23456789")

    def test_mobile(self):
        self.assertRegex(self.fake.jp_phone_number(mobile=True), r"^0[789]0-0000-\d{4}$")
        for _ in range(200):
            self.assertRegex(self.fake.jp_phone_number(mobile=True, mark=False), r"^0[789]0-[1-9]\d{3}-\d{4}$")

    def test_mark_is_default(self):
        r = self.fake.jp_address_record()
        self.assertRegex(r.chome_banchi, r"^[A-Z]{3}-[A-Z]{2}$")  # 英字とハイフンだけ、数字なし
        self.assertIn("架空", r.building)
        self.assertIn("架空", r.address)
        self.assertIn("架空", self.fake.jp_address())

    def test_unmarked(self):
        r = self.fake.jp_address_record(mark=False)
        self.assertRegex(r.chome_banchi, r"^\d-\d+-\d+$")
        self.assertNotIn("架空", r.building)

    def test_seed_reproducible(self):
        a, b = make_fake(42), make_fake(42)
        self.assertEqual([a.jp_address_record() for _ in range(20)], [b.jp_address_record() for _ in range(20)])
        self.assertNotEqual(make_fake(1).jp_address_record(), make_fake(2).jp_address_record())


class DeterministicTest(unittest.TestCase):
    def test_same_input_same_output(self):
        self.assertEqual(deterministic_record("山田太郎", b"k1"), deterministic_record("山田太郎", "k1"))
        self.assertEqual(make_fake(1).jp_address_record_for("x", "k"), make_fake(2).jp_address_record_for("x", "k"))

    def test_different_key_or_value_differs(self):
        a = deterministic_record("山田太郎", b"k1")
        self.assertNotEqual(a, deterministic_record("山田太郎", b"k2"))
        self.assertNotEqual(a, deterministic_record("山田次郎", b"k1"))

    def test_key_required(self):
        with self.assertRaises(ValueError):
            deterministic_record("x", b"")
        with self.assertRaises(ValueError):
            deterministic_record("x", "")

    def test_consistent(self):
        for i in range(500):
            r = deterministic_record(str(i), b"k")
            self.assertRegex(r.chome_banchi, r"^[A-Z]+-[A-Z]+$")
            key = (r.postcode.replace("-", ""), r.prefecture, r.city, r.town)
            self.assertIn(r.phone_number.split("-")[0], ROWS[key])

    def test_stable_value(self):
        # 同梱データを作り直したら更新する (アルゴリズムが黙って変わらないための固定値)
        r = deterministic_record("test", b"key")  # 既定は印あり
        self.assertEqual((r.postcode, r.city, r.town, r.chome_banchi, r.building, r.phone_number),
                         ("370-0886", "高崎市", "下大島町", "HUY-UV", "架空かえでマンション 909", "027-000-3257"))
        r = deterministic_record("test", b"key", mark=False)
        self.assertEqual((r.postcode, r.chome_banchi, r.phone_number), ("370-0886", "5-13-7", "027-963-0432"))


if __name__ == "__main__":
    unittest.main()
