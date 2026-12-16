from django.test import SimpleTestCase
from backend.options_quantitative import black_scholes, implied_volatility, research_context

class QuantitativeTests(SimpleTestCase):
    def test_reference_and_parity(self):
        c=black_scholes(100,100,1,.05,.2,"call")
        p=black_scholes(100,100,1,.05,.2,"put")
        self.assertAlmostEqual(c["price"],10.45058357,places=6)
        self.assertAlmostEqual(p["price"],5.573526,places=6)
        self.assertAlmostEqual(c["delta"]-p["delta"],1)
        self.assertAlmostEqual(implied_volatility(100,100,1,.05,c["price"],"call"),.2,places=6)
    def test_invalid(self):
        with self.assertRaises(ValueError):
            black_scholes(100,100,0,.05,.2,"call")
        self.assertIsNone(implied_volatility(100,100,1,.05,110,"call"))
    def test_gate(self):
        self.assertIsNone(research_context({"underlying_code":"123"},{})["greeks"])
