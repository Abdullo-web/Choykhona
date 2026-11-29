"""Долг и «с какого числа» — одинаково для поставщиков и гостей.
Оплаты гасят сначала самые старые долги; дата первого непогашенного — это «долг с»."""
from datetime import date


def debt_with_since(parts: list[tuple[date, int]], paid_total: int) -> tuple[int, date | None]:
    """parts — (дата, сумма долга) от старых к новым. Возвращает (долг, с какого числа)."""
    debt = sum(amount for _, amount in parts) - paid_total
    if debt <= 0:
        return debt, None
    left = paid_total
    for day, amount in parts:
        if amount <= 0:
            continue
        if left >= amount:
            left -= amount
            continue
        return debt, day
    return debt, None
