"""Offline calculation for one assembly variant and one normalized currency."""
import json
import sys
from decimal import Decimal as D, ROUND_CEILING
from pathlib import Path


def integer(x, minimum=0):
    if type(x) is not int or x < minimum:
        raise ValueError(f"invalid count: {x}")
    return x


def number(x):
    if type(x) not in (int, str, D):
        raise ValueError("decimal required")
    v = D(x)
    if not v.is_finite() or v < 0:
        raise ValueError("invalid amount")
    return v


def calculate(data):
    if not data["currency"].strip() or not data["parts"]:
        raise ValueError("currency and parts required")
    output = []
    for n in data["batches"]:
        integer(n, 1)
        seen = set()
        rows = []
        known = D(0)
        for part in data["parts"]:
            key = part["id"].strip()
            if not key or key in seen:
                raise ValueError("merge identical purchase lines first")
            seen.add(key)
            use = n * integer(part["qty"], 1)
            loss = (use * number(part["loss"])).to_integral_value(rounding=ROUND_CEILING)
            have = integer(part["on_hand"])
            net = max(0, use + int(loss) - have)
            pack = integer(part["multiple"], 1)
            minimum = integer(part["moq"], 1)
            buy = ((max(net, minimum) + pack - 1) // pack) * pack if net else 0
            tiers = {}
            for threshold, price in part["tiers"]:
                integer(threshold, 1)
                if threshold in tiers or number(price) <= 0:
                    raise ValueError("ambiguous or nonpositive price")
                tiers[threshold] = number(price)
            if tiers and not (part.get("source") and part.get("at")):
                raise ValueError("price source and time required")
            unit = tiers.get(max((t for t in tiers if t <= buy), default=None))
            stock = part["stock"]
            if stock is not None:
                integer(stock)
            supply = ("ON_HAND" if not buy else "UNKNOWN" if stock is None
                      else "SHORT" if stock < buy else "AVAILABLE")
            cash = D(0) if not buy else None if unit is None else buy * unit
            if cash is not None:
                known += cash
            stock_use = min(use, have)
            value = part.get("inventory_unit")
            if value is not None:
                value = number(value)
                if not value or not part.get("inventory_basis"):
                    raise ValueError("positive inventory valuation and basis required")
            consumption = None
            if (not stock_use or value is not None) and (stock_use == use or unit is not None):
                consumption = stock_use*(value or D(0))+(use-stock_use)*(unit or D(0))
            rows.append(dict(id=key, use=use, loss=int(loss), purchase=buy,
                             remaining_if_filled=have+buy-use-int(loss), unit=unit,
                             consumption=consumption, stock_use=stock_use,
                             cash=cash, supply=supply))
        missing = [r["id"] for r in rows if r["cash"] is None]
        gaps = [r["id"] for r in rows if r["supply"] in ("SHORT", "UNKNOWN")]
        unvalued = [r["id"] for r in rows if r["consumption"] is None]
        output.append(dict(boards=n, unvalued=unvalued,
                           consumption_total=None if unvalued else sum(r["consumption"] for r in rows), lines=rows, unpriced=missing, supply_gaps=gaps,
                           known_subtotal=known if len(missing)<len(rows) else None,
                           parts_cash=None if missing or gaps else known))
    if not output:
        raise ValueError("no batches")
    return dict(currency=data["currency"], scenarios=output)


if __name__ == "__main__":
    src = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig"), parse_float=D)
    print(json.dumps(calculate(src), default=str, indent=2))
