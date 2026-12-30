from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from .money import percent_of


@dataclass(frozen=True)
class Coupon:
    code: str
    percent: int
    last_day: date  # still valid on this day, in the shop's own time zone
    minimum: int = 0


class CouponError(Exception):
    pass


class CouponBook:
    def __init__(self, coupons, utc_offset_hours=0):
        self.coupons = {c.code.upper(): c for c in coupons}
        self.zone = timezone(timedelta(hours=utc_offset_hours))

    def find(self, code, subtotal, now: datetime):
        """now must carry a time zone; servers pass UTC."""
        coupon = self.coupons.get(code.strip().upper())
        if coupon is None:
            raise CouponError("unknown code")
        if now.astimezone(self.zone).date() > coupon.last_day:
            raise CouponError("expired")
        if subtotal < coupon.minimum:
            raise CouponError("order is too small for this code")
        return coupon


def discount(coupon, subtotal):
    return percent_of(subtotal, coupon.percent)
