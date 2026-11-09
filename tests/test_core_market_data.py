import unittest
from core_market_data.models import Level, OrderBook
from core_market_data.validation import validate_order_book
from core_market_data.profitability import estimate_arbitrage


class CoreMarketDataTests(unittest.TestCase):
    def test_valid_orderbook(self):
        book=OrderBook("venue","BTC/USDT",1000,(Level("99","2"),),(Level("101","3"),))
        self.assertEqual(validate_order_book(book)["spread"],"2")

    def test_reject_crossed_book(self):
        book=OrderBook("venue","BTC/USDT",1000,(Level("102","2"),),(Level("101","3"),))
        with self.assertRaises(ValueError): validate_order_book(book)

    def test_depth_and_fees(self):
        result=estimate_arbitrage([("100","1"),("102","1")],[("110","0.5"),("108","2")],"1.5","0.001","0.001")
        self.assertEqual(result["filled_quantity"],"1.5")
        self.assertTrue(result["depth_complete"])
        self.assertTrue(result["profitable_before_transfer_costs"])

    def test_incomplete_depth(self):
        result=estimate_arbitrage([("100","0.2")],[("110","1")],"1")
        self.assertFalse(result["depth_complete"])
        self.assertEqual(result["unfilled_quantity"],"0.8")


    def test_reject_empty_side(self):
        book=OrderBook("venue","BTC/USDT",1000,(Level("99","2"),),())
        with self.assertRaises(ValueError): validate_order_book(book)

    def test_reject_unsorted_bids(self):
        book=OrderBook("venue","BTC/USDT",1000,(Level("98","1"),Level("99","1")),(Level("101","1"),))
        with self.assertRaises(ValueError): validate_order_book(book)

    def test_reject_non_finite_price(self):
        book=OrderBook("venue","BTC/USDT",1000,(Level("NaN","1"),),(Level("101","1"),))
        with self.assertRaises(ValueError): validate_order_book(book)

    def test_reject_zero_quantity(self):
        book=OrderBook("venue","BTC/USDT",1000,(Level("99","0"),),(Level("101","1"),))
        with self.assertRaises(ValueError): validate_order_book(book)

    def test_reject_fee_out_of_range(self):
        with self.assertRaises(ValueError):
            estimate_arbitrage([("100","1")],[("110","1")],"1","1","0")

    def test_reject_non_positive_requested_quantity(self):
        with self.assertRaises(ValueError):
            estimate_arbitrage([("100","1")],[("110","1")],"0")


    def test_reject_boolean_timestamp(self):
        book=OrderBook("venue","BTC/USDT",True,(Level("99","2"),),(Level("101","3"),))
        with self.assertRaises(ValueError): validate_order_book(book)

    def test_reject_negative_sequence(self):
        book=OrderBook("venue","BTC/USDT",1000,(Level("99","2"),),(Level("101","3"),),sequence=-1)
        with self.assertRaises(ValueError): validate_order_book(book)


if __name__ == "__main__": unittest.main()
