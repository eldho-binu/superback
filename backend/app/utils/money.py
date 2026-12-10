from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

MONEY_QUANT = Decimal("0.01")
QTY_QUANT = Decimal("0.001")


def to_decimal(value, default=None) -> Decimal:
    """Convert numeric or string input to Decimal safely."""
    if value is None or value == "":
        if default is not None:
            return Decimal(str(default))
        raise ValueError("Value is required.")
    try:
        return Decimal(str(value).strip())
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"Invalid number: {value}") from exc


def round_money(value) -> Decimal:
    """Round a monetary value to 2 decimal places using standard half-up rounding."""
    return to_decimal(value).quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)


def round_qty(value) -> Decimal:
    """Round a quantity value to 3 decimal places."""
    return to_decimal(value).quantize(QTY_QUANT, rounding=ROUND_HALF_UP)


def money_to_float(value) -> float:
    """Serialize a Decimal monetary amount cleanly for JSON responses."""
    if value is None:
        return 0.0
    return float(round_money(value))


def qty_to_number(value):
    """Serialize quantity as int when whole, else float."""
    if value is None:
        return 0
    dec = round_qty(value)
    if dec == dec.to_integral_value():
        return int(dec)
    return float(dec.normalize())
