from dataclasses import dataclass, replace


@dataclass
class Line:
    sku: str
    price: int  # cents each
    quantity: int

    @property
    def total(self):
        return self.price * self.quantity


class Cart:
    def __init__(self, lines=()):
        self.lines = list(lines)

    def add(self, sku, price, quantity=1):
        if quantity < 1:
            raise ValueError("quantity must be at least 1")
        for line in self.lines:
            if line.sku == sku and line.price == price:
                line.quantity += quantity
                return
        self.lines.append(Line(sku, price, quantity))

    def remove(self, sku):
        self.lines = [line for line in self.lines if line.sku != sku]

    def copy(self):
        """An independent cart, used for saved carts and quotes."""
        return Cart(replace(line) for line in self.lines)

    @property
    def subtotal(self):
        return sum(line.total for line in self.lines)
