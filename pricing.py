"""Price one normalized chat completion from the Unbound retail catalog."""

from decimal import Decimal

from hermes_sdk.models import UsageCost


def _natural(value) -> int:
    if isinstance(value, str) and value.isascii() and value.isdecimal():
        value = int(value)
    if type(value) is not int or value < 0:
        raise ValueError("Invalid meter value")
    return value


def _rates(pricing):
    if "rates" not in pricing:
        # The public REST reference also permits decimal USD per million.
        # This is a display estimate. Prefer the exact rate sheet when present.
        for field, meter in (("input", "input_tokens"), ("output", "output_tokens"),
                             ("cached_input", "cached_input_tokens")):
            value = pricing.get(field)
            if value is not None:
                if not isinstance(value, str) or not value.replace(".", "", 1).isdecimal():
                    raise ValueError("Invalid USD price")
                numerator, denominator = Decimal(value).as_integer_ratio()
                yield meter, (numerator * 1000, denominator)
        return
    for rate in pricing["rates"]:
        if rate.get("when"):
            raise ValueError("Conditional price")
        yield rate["meter"], (_natural(rate["price_nano"]), _natural(rate["per"]))


def _quote(pricing: dict, usage) -> int:
    if pricing["currency"] != "USD" or pricing["unit"] != "per_1m_tokens":
        raise ValueError("Unsupported pricing unit")
    rates = {}
    for meter, terms in _rates(pricing):
        if meter in rates or not terms[1]:
            raise ValueError("Ambiguous rate")
        rates[meter] = terms

    # Hermes has already split cached reads from input. Completion tokens still
    # include reasoning. Unbound rounds each meter up before applying the minimum.
    quantities = {
        "input_tokens": usage.input_tokens,
        "cached_input_tokens": usage.cache_read_tokens,
        "output_tokens": usage.output_tokens - usage.reasoning_tokens,
        "reasoning_tokens": usage.reasoning_tokens,
    }
    if usage.cache_write_tokens or not any(quantities.values()):
        raise ValueError("Incomplete usage")
    fallback = {"cached_input_tokens": "input_tokens", "reasoning_tokens": "output_tokens"}
    total = 0
    for meter, count in quantities.items():
        if not _natural(count):
            continue
        price, per = rates[meter if meter in rates else fallback[meter]]
        total += (count * price + per - 1) // per
    return max(total, _natural(pricing.get("minimum_nano", 0)))


def usage_cost(usage, get_pricing) -> UsageCost:
    raw = getattr(usage, "raw_usage", None) or getattr(usage, "reported", {})
    try:
        if "unbound_charge_nano" in raw:
            nano = _natural(raw["unbound_charge_nano"])
            estimated = raw.get("unbound_usage_estimated") is True
        else:
            nano = _quote(get_pricing() or {}, usage)
            estimated = True
        usd = nano / 1_000_000_000
    except (KeyError, TypeError, ValueError, AttributeError, ArithmeticError):
        # A None return would let Hermes use a different vendor's price for this ID.
        return {"amount_usd": None, "status": "unknown", "label": "n/a"}
    return {
        "amount_usd": usd,
        "status": "estimated" if estimated else "actual",
        "label": ("~" if estimated else "") + f"${usd:.9f}".rstrip("0").rstrip("."),
    }
