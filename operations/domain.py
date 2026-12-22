"""Precise quantities and prices for practice transactions."""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

def scaled(raw, scale, label, max_value=1000000):
    try:
        v=Decimal(str(raw))
        if not v.is_finite() or v<0 or v>max_value:raise ValueError()
        result=v*scale
        if result!=result.to_integral_value():raise ValueError()
        return int(result)
    except (InvalidOperation,ValueError,TypeError) as exc:
        raise ValueError(f"{label} is invalid or has too many decimal places.") from exc

def quantity(raw,uom):
    q=scaled(raw,1000,"Quantity")
    if q<=0:raise ValueError("Quantity must be greater than zero.")
    if uom=="PCS" and q%1000:raise ValueError("Piece items require whole quantities.")
    return q

def price(raw):
    p=scaled(raw,100,"Unit price")
    if p<=0:raise ValueError("Unit price must be greater than zero.")
    return p

def line_amount(unit_price,qty):
    return int((Decimal(unit_price)*Decimal(qty)/1000).to_integral_value(rounding=ROUND_HALF_UP))

def clean_text(raw,label,maximum=100):
    s=str(raw).strip()
    if not 1<=len(s)<=maximum or any(ord(c)<32 for c in s):
        raise ValueError(f"{label} must contain 1–{maximum} printable characters.")
    return s
