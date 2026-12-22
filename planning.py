"""Shared classification, illustrative pilot assumptions and rupee arithmetic."""
import re
from pydantic import BaseModel, ConfigDict, Field

SECTORS = ("Auto", "Software", "Food", "Hardware", "Retail", "Education",
           "Agriculture", "Healthcare", "Services")


def sector(idea, selected="Auto"):
    if selected in SECTORS[1:]:
        return selected
    def matches(pattern):
        return re.search(r"\b(?:" + pattern + r")\b", idea, re.I)
    if matches(r"hardware|sensors?|devices?|manufactur\w*|robots?|robotics|electronics|equipment"):
        return "Hardware"
    if matches(r"software|saas|erp|crm|scheduling|staff shifts?|payroll|inventory management"):
        return "Software"
    if matches(r"meals?|lunch\w*|tiffins?|food|kitchens?|restaurants?|baker\w*|home.cooked|catering|snacks?"):
        return "Food"
    if matches(r"agri\w*|farmer\w*|crop\w*|farming|irrigation"):
        return "Agriculture"
    if matches(r"coaching|education|tutor\w*|courses?|teaching|edtech|learning"):
        return "Education"
    if matches(r"retail|grocer\w*|shops?|kirana|ecommerce|marketplace|stores?"):
        return "Retail"
    if matches(r"clinics?|health\w*|patients?|dental|hospitals?"):
        return "Healthcare"
    return "Software" if matches(r"apps?|digital|websites?") else "Services"


def allocation(amount, idea, stage, selected="Auto"):
    kind = sector(idea, selected)
    if kind == "Hardware":
        name, weights = "Physical prototype", [45, 10, 20, 10, 15]
    elif kind in ("Food", "Retail"):
        name, weights = "Local operations", [20, 20, 35, 10, 15]
    else:
        name, weights = "Product validation", [40, 20, 15, 10, 15]
    # Shift part of the product budget to acquisition as the pilot matures.
    shift = {"Idea": 0, "Prototype": 5, "Launched": 10}[stage]
    weights[0] -= shift
    weights[1] += shift
    items = ["Product & prototyping", "Customer acquisition", "Operations & delivery",
             "Administration & compliance", "Contingency"]
    parts = [amount*w//100 for w in weights]
    parts[-1] += amount - sum(parts)
    return {"profile": name, "sector": kind, "items": dict(zip(items, parts))}


class Assumptions(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)
    unit: str = Field(min_length=1, max_length=45)
    price: int = Field(ge=1, le=10**8)
    variable: int = Field(ge=0, le=10**8)
    fixed: int = Field(ge=0, le=10**9)
    setup: int = Field(ge=0, le=10**9)
    units: int = Field(ge=1, le=10**6)
    retention: int = Field(ge=1, le=100)


def defaults(data):
    kind = sector(data["idea"], data.get("industry"))
    unit, price = {"Food": ("meal", 150), "Hardware": ("device", 2500),
                   "Education": ("session", 500), "Retail": ("order", 400),
                   "Software": ("account-month", 500)}.get(kind, ("paid unit", 500))
    budget = data["budget"]
    return Assumptions(unit=data.get("unit") or unit, price=data.get("price") or price,
                       variable=(data.get("price") or price)*6//10,
                       fixed=budget//10, setup=budget//5,
                       units=data.get("units") or min(100, max(1, budget//(price*6))),
                       retention=60)


def targets(a):
    return [a.units, a.units*2, a.units*3]


def milestones(a):
    first, second, third = targets(a)
    return {
        "revenue": f"Test ₹{a.price:,} per {a.unit}. Record payments and reasons for declining.",
        "test": f"At ₹{a.price:,} per {a.unit}, compare paid conversion, delivery time and repeat use against the current alternative.",
        "month1": f"Interview prospective buyers and try to sell {first} units. Record the first group of paying customers.",
        "month2": f"Target {second} units through referrals. Track acquisition cost and repeat purchases from the first group.",
        "month3": f"Target {third} units. Expand only if at least {a.retention}% of month-one buyers return and contribution per unit is positive.",
    }


def forecasts(budget, a):
    """Cash accounting, immediate collection, no financing, tax or credit terms."""
    margin = a.price - a.variable
    scenarios = {}
    for name, percent in (("Conservative", 75), ("Base", 100), ("Upside", 125)):
        cash = budget - a.setup
        rows = []
        for month, goal in enumerate(targets(a), 1):
            units = goal * percent // 100
            revenue = units * a.price
            costs = a.fixed + units * a.variable
            cash += revenue - costs
            rows.append(dict(month=month, units=units, revenue=revenue, expenses=costs,
                             profit=revenue-costs, cash=cash))
        burn = -rows[-1]["profit"]
        deficit = max(0, a.setup-budget, *(-r["cash"] for r in rows))
        scenarios[name] = dict(rows=rows, deficit=deficit,
            runway=round(max(0, cash)/burn, 1) if burn > 0 else None,
            net=cash-budget, spend=sum(r["expenses"] for r in rows)+a.setup)
    return dict(margin=margin, breakeven=(a.fixed+margin-1)//margin if margin > 0 else None,
                scenarios=scenarios)


def assessment(plan, finance):
    brief, sources = plan["input"], plan["sources"]
    base = finance["scenarios"]["Base"]
    checks = [
        ("Target customer", bool(brief.get("customer")), "Specify a paying customer in the brief."),
        ("Resources", bool(brief.get("team")), "Record the available team and tools."),
        ("Evidence", any(r["category"] == "Your research" for r in sources),
         "Include relevant interviews or buyer research."),
        ("Benchmark", any(r["category"] == "Competitors" for r in sources),
         "Identify a named alternative with a source."),
        ("Contribution", finance["margin"] > 0, "Test a price above variable cost."),
        ("Cash coverage", base["deficit"] == 0, "Close the projected funding gap."),
        ("Operating result", base["rows"][-1]["profit"] >= 0, "Check the month-three break-even volume."),
    ]
    return {"score": round(100*sum(ok for _, ok, _ in checks)/len(checks)),
            "checks": [dict(label=k, met=ok, action=hint) for k, ok, hint in checks]}


def enrich(plan):
    """Compute derived values at read time. Older snapshots remain unchanged on disk."""
    if not plan or not {"budget","sources","input"} <= plan.keys():
        return plan
    a = Assumptions(**plan["assumptions"]) if plan.get("assumptions") else defaults(plan["input"])
    plan["illustrative"] = "assumptions" not in plan
    plan["assumptions"] = a.model_dump()
    plan["finance"] = forecasts(plan["input"]["budget"], a)
    plan["assessment"] = assessment(plan, plan["finance"])
    return plan
