"""Округление денег: обычное, 0,5 → вверх (не «банковское»)."""
from decimal import ROUND_HALF_UP, Decimal


def round_dirams(value: Decimal) -> int:
    """Количество × цену в дирамах → целые дирамы."""
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))
