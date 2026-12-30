from shop.cart import Cart


def test_copies_are_independent_both_ways():
    cart = Cart()
    cart.add("pen", 200)
    saved = cart.copy()
    cart.add("pen", 200, 2)
    assert (saved.subtotal, cart.subtotal) == (200, 600)
    saved.add("pen", 200)
    saved.add("ink", 50)
    saved.remove("pen")
    assert (saved.subtotal, cart.subtotal) == (50, 600)
