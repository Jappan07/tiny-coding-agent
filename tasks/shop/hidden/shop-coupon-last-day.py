from datetime import date, datetime, timedelta, timezone

import pytest

from shop.coupons import Coupon, CouponBook, CouponError


@pytest.mark.parametrize("offset", [5.5, -5, 0, 13])
def test_last_day_is_the_shops_own_day(offset):
    book = CouponBook([Coupon("X", 10, date(2026, 6, 30))], utc_offset_hours=offset)
    midnight = datetime(2026, 7, 1, tzinfo=timezone(timedelta(hours=offset)))
    for before in (timedelta(seconds=1), timedelta(hours=23), timedelta(days=9)):
        assert book.find("X", 0, (midnight - before).astimezone(timezone.utc)).percent == 10
    for after in (timedelta(0), timedelta(hours=3)):
        with pytest.raises(CouponError):
            book.find("X", 0, (midnight + after).astimezone(timezone.utc))
