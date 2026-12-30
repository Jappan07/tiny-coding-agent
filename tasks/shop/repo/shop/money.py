"""All amounts are whole cents, so nothing is lost to floating point."""


def percent_of(cents, percent):
    """Round half up, the way the invoices do."""
    return (cents * percent + 50) // 100


def split(total, weights):
    """Divide total by weight. The parts always add up to exactly total."""
    whole = sum(weights)
    if whole == 0:
        return [0] * len(weights)
    parts = [total * w // whole for w in weights]
    # Give the cents lost to rounding down to the parts that lost the most.
    order = sorted(range(len(weights)), key=lambda i: -(total * weights[i] % whole))
    for i in order[:total - sum(parts)]:
        parts[i] += 1
    return parts


def show(cents):
    return f"{cents // 100}.{cents % 100:02d}"
