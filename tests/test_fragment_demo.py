import unittest

from fragment_demo import simulate_fragment_purchase


class FragmentDemoTests(unittest.TestCase):
    def test_stars_demo_does_not_claim_real_purchase(self):
        result = simulate_fragment_purchase("@sample_user", "stars", 100)
        self.assertEqual(result.status, "demo_completed")
        self.assertEqual(result.username, "sample_user")
        self.assertFalse(result.real_purchase)
        self.assertFalse(result.balance_changed)
        self.assertFalse(result.transaction_sent)

    def test_premium_demo(self):
        result = simulate_fragment_purchase("sample_user", "premium", 3)
        self.assertEqual(result.product_type, "premium")
        self.assertEqual(result.quantity, 3)

    def test_rejects_invalid_quantity(self):
        with self.assertRaises(ValueError):
            simulate_fragment_purchase("sample_user", "stars", 10)

    def test_rejects_invalid_username(self):
        with self.assertRaises(ValueError):
            simulate_fragment_purchase("bad username", "stars", 50)


if __name__ == "__main__":
    unittest.main()
