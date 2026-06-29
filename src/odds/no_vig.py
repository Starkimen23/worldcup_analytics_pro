"""No-vig conversion methods for 1X2 markets."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from src.odds.implied_probabilities import implied_probabilities


@dataclass(frozen=True)
class NoVigResult:
    """No-vig probabilities plus audit metadata."""

    probabilities: tuple[float, float, float]
    method: str
    overround: float
    converged: bool = True
    fallback_used: bool = False
    warning: str | None = None
    parameter: float | None = None


def multiplicative_no_vig(odds: Sequence[float]) -> NoVigResult:
    """Remove vig proportionally: p_i = raw_i / sum(raw)."""
    raw = implied_probabilities(odds)
    total = sum(raw)
    if total <= 0:
        raise ValueError("Raw implied probabilities sum to zero.")
    return NoVigResult(
        probabilities=_normalize(raw),
        method="multiplicative",
        overround=float(total),
    )


def shin_no_vig(odds: Sequence[float], *, tolerance: float = 1e-12) -> NoVigResult:
    """Remove vig with a Shin-style insider trading adjustment.

    Uses the standard three-way Shin transformation and solves z in [0, 1).
    If the numerical solve fails, returns explicit multiplicative fallback
    metadata instead of hiding the issue.
    """
    raw = implied_probabilities(odds)
    total = sum(raw)
    if total <= 1.0 + tolerance:
        return NoVigResult(
            probabilities=_normalize(raw),
            method="shin",
            overround=float(total),
            parameter=0.0,
        )

    def transformed(z_value: float) -> tuple[float, float, float]:
        denominator = 2.0 * (1.0 - z_value)
        if denominator <= 0:
            raise ValueError("Invalid Shin denominator.")
        values = []
        for probability in raw:
            inside = z_value * z_value + 4.0 * (1.0 - z_value) * (
                probability * probability / total
            )
            values.append((math.sqrt(max(inside, 0.0)) - z_value) / denominator)
        return tuple(values)  # type: ignore[return-value]

    low = 0.0
    high = 1.0 - 1e-10
    try:
        low_sum = sum(transformed(low))
        high_sum = sum(transformed(high))
        if not (low_sum >= 1.0 and high_sum <= 1.0):
            raise ValueError(
                f"Shin root is not bracketed: low_sum={low_sum}, high_sum={high_sum}"
            )
        for _ in range(120):
            mid = (low + high) / 2.0
            values = transformed(mid)
            current = sum(values)
            if abs(current - 1.0) <= tolerance:
                return NoVigResult(
                    probabilities=_normalize(values),
                    method="shin",
                    overround=float(total),
                    parameter=mid,
                )
            if current > 1.0:
                low = mid
            else:
                high = mid
        values = transformed((low + high) / 2.0)
        return NoVigResult(
            probabilities=_normalize(values),
            method="shin",
            overround=float(total),
            parameter=(low + high) / 2.0,
            converged=abs(sum(values) - 1.0) <= 1e-8,
        )
    except (ValueError, OverflowError, ZeroDivisionError) as error:
        fallback = multiplicative_no_vig(odds)
        return NoVigResult(
            probabilities=fallback.probabilities,
            method="shin",
            overround=float(total),
            converged=False,
            fallback_used=True,
            warning=f"shin_no_vig_fallback_to_multiplicative: {error}",
        )


def power_no_vig(odds: Sequence[float], *, tolerance: float = 1e-12) -> NoVigResult:
    """Remove vig by finding k such that sum(raw_i ** k) == 1."""
    raw = implied_probabilities(odds)
    total = sum(raw)
    if total <= 0:
        raise ValueError("Raw implied probabilities sum to zero.")

    low = 0.01
    high = 10.0

    def powered(exponent: float) -> tuple[float, float, float]:
        return tuple(probability**exponent for probability in raw)  # type: ignore[return-value]

    for _ in range(120):
        mid = (low + high) / 2.0
        current = sum(powered(mid))
        if abs(current - 1.0) <= tolerance:
            values = powered(mid)
            return NoVigResult(
                probabilities=_normalize(values),
                method="power",
                overround=float(total),
                parameter=mid,
            )
        if current > 1.0:
            low = mid
        else:
            high = mid
    exponent = (low + high) / 2.0
    values = powered(exponent)
    return NoVigResult(
        probabilities=_normalize(values),
        method="power",
        overround=float(total),
        parameter=exponent,
        converged=abs(sum(values) - 1.0) <= 1e-8,
    )


def no_vig_probabilities(odds: Sequence[float], method: str) -> NoVigResult:
    """Dispatch no-vig conversion by method name."""
    normalized = method.strip().casefold()
    if normalized in {"mult", "multiplicative", "proportional"}:
        return multiplicative_no_vig(odds)
    if normalized == "shin":
        return shin_no_vig(odds)
    if normalized == "power":
        return power_no_vig(odds)
    raise ValueError(f"Unsupported no-vig method: {method}")


def _normalize(values: Sequence[float]) -> tuple[float, float, float]:
    cleaned = tuple(max(float(value), 0.0) for value in values)
    total = sum(cleaned)
    if total <= 0:
        raise ValueError("Cannot normalize zero probability vector.")
    return tuple(value / total for value in cleaned)  # type: ignore[return-value]
