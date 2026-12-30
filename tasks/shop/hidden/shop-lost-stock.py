from datetime import datetime, timezone

import pytest

from shop.cart import Cart
from shop.checkout import Checkout
from shop.coupons import CouponBook
from shop.stock import OutOfStock, Stock

NOW = datetime(2026, 6, 10, tzinfo=timezone.utc)


@pytest.mark.parametrize("wanted", [
    [("a", 1, 2), ("b", 1, 3)],
    [("a", 1, 2), ("c", 1, 1)],
    [("a", 1, 3), ("a", 2, 3)],  # one item at two prices: 6 wanted, 5 there
])
def test_refused_order_changes_nothing(wanted):
    shop, cart = Checkout(Stock({"a": 5, "b": 2, "c": 0}), CouponBook([])), Cart()
    for sku, price, quantity in wanted:
        cart.add(sku, price, quantity)
    with pytest.raises(OutOfStock):
        shop.place(cart, NOW)
    assert shop.stock.counts == {"a": 5, "b": 2, "c": 0}


def test_good_order_still_takes_stock():
    shop, cart = Checkout(Stock({"a": 5}), CouponBook([])), Cart()
    cart.add("a", 1, 5)
    shop.place(cart, NOW)
    assert shop.stock.available("a") == 0
