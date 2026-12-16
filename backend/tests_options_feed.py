from django.test import SimpleTestCase
from backend.options_feed import normalize

class OptionsFeedTests(SimpleTestCase):
    def test_pair_and_large_ids(self):
        rows, rejected = normalize({"instrumentOptMarketWatch": [{
            "uaInsCode":"90071992547409930","lval30_UA":"وبملت",
            "insCode_C":"123","insCode_P":"456","lVal18AFC_C":"نمونه خرید",
            "lVal18AFC_P":"نمونه فروش","strikePrice":1000,"endDate":"20261220","remainedDay":4
        }]})
        self.assertEqual(len(rows),2)
        self.assertEqual(rejected,0)
        self.assertEqual(rows[0]["underlying_code"],"90071992547409930")
        self.assertEqual({r["option_type"] for r in rows},{"call","put"})
        self.assertTrue(all(r["decision"] == "NOT_READY" for r in rows))

    def test_invalid_envelope(self):
        with self.assertRaises(ValueError):
            normalize({"unexpected":[]})
