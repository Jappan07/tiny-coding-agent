from datetime import date, datetime, timezone

import pytest

from shop.cart import Cart
from shop.checkout import Checkout
from shop.coupons import Coupon, CouponBook, CouponError
from shop.money import percent_of, show
from shop.stock import OutOfStock, Stock

NOON = datetime(2026, 6, 10, 12, tzinfo=timezone.utc)


def make():
    book = CouponBook([Coupon("TEN", 10, date(2026, 6, 30), minimum=1000)])
    return Checkout(Stock({"pen": 10, "book": 5}), book)


def test_money():
    assert percent_of(1005, 10) == 101
    assert show(1205) == "12.05"


def test_same_item_is_merged():
    cart = Cart()
    cart.add("pen", 200)
    cart.add("pen", 200, 2)
    assert len(cart.lines) == 1 and cart.subtotal == 600


def test_order_with_coupon():
    shop, cart = make(), Cart()
    cart.add("pen", 500, 2)
    cart.add("book", 1000)
    invoice = shop.place(cart, NOON, " ten ")
    assert invoice.total == 1800
    assert [line.discount for line in invoice.lines] == [100, 100]
    assert shop.stock.available("pen") == 8


def test_coupon_rules():
    shop, cart = make(), Cart()
    cart.add("pen", 500)
    with pytest.raises(CouponError):
        shop.place(cart, NOON, "TEN")
    with pytest.raises(CouponError):
        shop.place(cart, NOON, "NOPE")


def test_out_of_stock():
    shop, cart = make(), Cart()
    cart.add("book", 1000, 6)
    with pytest.raises(OutOfStock):
        shop.place(cart, NOON)
