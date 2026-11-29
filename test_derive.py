import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import derive


class T(unittest.TestCase):
    def test_topn(self):
        v = [1, 5, 3, 9, 7]
        self.assertEqual(derive.topn(v, 2), 8.0)
        self.assertEqual(derive.topn(v, 2, False), 2.0)

    def test_float_blank_is_none(self):
        self.assertIsNone(derive.f(""))
        self.assertEqual(derive.f("1.5"), 1.5)

    def test_hourly_average(self):
        rows = [{"ts_utc": "2026-11-29T10:00:00Z", "price_eur_mwh": "100"},
                {"ts_utc": "2026-11-29T10:15:00Z", "price_eur_mwh": "200"}]
        h = derive.hourly_prices(rows)
        self.assertEqual(list(h.values()), [150.0])


if __name__ == "__main__":
    unittest.main()
