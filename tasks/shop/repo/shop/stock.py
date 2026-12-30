class OutOfStock(Exception):
    def __init__(self, sku):
        super().__init__(f"not enough stock of {sku}")
        self.sku = sku


class Stock:
    def __init__(self, counts):
        self.counts = dict(counts)

    def available(self, sku):
        return self.counts.get(sku, 0)

    def take(self, sku, quantity):
        if self.available(sku) < quantity:
            raise OutOfStock(sku)
        self.counts[sku] -= quantity

    def put_back(self, sku, quantity):
        self.counts[sku] = self.available(sku) + quantity
