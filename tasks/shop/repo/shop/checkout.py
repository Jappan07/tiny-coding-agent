from dataclasses import dataclass

from .coupons import discount
from .money import split
from .stock import OutOfStock


@dataclass(frozen=True)
class InvoiceLine:
    sku: str
    quantity: int
    full: int
    discount: int

    @property
    def due(self):
        return self.full - self.discount


@dataclass(frozen=True)
class Invoice:
    lines: tuple
    total: int


class Checkout:
    def __init__(self, stock, coupons):
        self.stock, self.coupons = stock, coupons

    def _reserve(self, cart):
        taken = []
        try:
            for line in cart.lines:
                self.stock.take(line.sku, line.quantity)
                taken.append(line)
        except OutOfStock:
            for line in taken:
                self.stock.put_back(line.sku, line.quantity)
            raise

    def place(self, cart, now, code=None):
        if not cart.lines:
            raise ValueError("the cart is empty")
        off = 0
        if code:
            off = discount(self.coupons.find(code, cart.subtotal, now), cart.subtotal)
        self._reserve(cart)
        shares = split(off, [line.total for line in cart.lines])
        lines = tuple(InvoiceLine(line.sku, line.quantity, line.total, share)
                      for line, share in zip(cart.lines, shares))
        return Invoice(lines, cart.subtotal - off)
