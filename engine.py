"""
ROI ENGINE  -  industry-agnostic core
=====================================
Is file mein KAHIN bhi "chatbot", "insurance" ya "hospital" ka naam nahi hai.
Engine sirf config padhta hai aur uske rules har transaction par lagata hai.

Har transaction ke liye 4 steps:
    1. classify()        -> outcome kya hua (success / wrong / looped / errored / no_answer)
    2. attribute_cost()  -> infra cost + labour cost
    3. outcome_value()   -> us outcome ki value/penalty (config se)
    4. roi               -> value - total cost

Phir aggregate() se journey / channel / team / time period ke hisaab se jodte hain.
"""

import operator
from pathlib import Path

import pandas as pd
import yaml

STANDARD_OUTCOMES = ["success", "wrong", "looped", "errored", "no_answer"]

# Config mein jo "op" likhte hain, uska Python operator
OPS = {
    "==": operator.eq,
    "!=": operator.ne,
    ">": operator.gt,
    ">=": operator.ge,
    "<": operator.lt,
    "<=": operator.le,
    "in": lambda a, b: a in b,
    "not_in": lambda a, b: a not in b,
}


# ----------------------------------------------------------------------
# CONFIG LOAD + VALIDATE
# ----------------------------------------------------------------------
class ConfigError(Exception):
    pass


def load_config(path):
    """YAML file padho aur check karo ki usme koi galti to nahi."""
    with open(path) as f:
        config = yaml.safe_load(f)
    validate_config(config)
    return config


def validate_config(config):
    """Galat config ko engine tak pahunchne se pehle hi rok do."""
    for key in ["industry", "version", "outcome_values", "classification", "cost_drivers"]:
        if key not in config:
            raise ConfigError(f"Config mein '{key}' missing hai")

    known = set(config["outcome_values"])
    rules = config["classification"].get("rules", [])
    default = config["classification"].get("default")
    if default not in known:
        raise ConfigError(f"Default outcome '{default}' ki value outcome_values mein nahi hai")

    for i, rule in enumerate(rules, 1):
        if rule.get("outcome") not in known:
            raise ConfigError(f"Rule {i}: outcome '{rule.get('outcome')}' outcome_values mein nahi hai")
        for cond in rule.get("when", []):
            if cond.get("op") not in OPS:
                raise ConfigError(f"Rule {i}: operator '{cond.get('op')}' supported nahi hai")

    for ttype, spec in (config.get("transaction_types") or {}).items():
        for outcome in (spec or {}).get("outcome_values", {}):
            if outcome not in known:
                raise ConfigError(f"transaction_type '{ttype}': unknown outcome '{outcome}'")
    return True


def required_fields(config):
    """Is config ko data mein kaun kaun se columns chahiye."""
    fields = {"transaction_id", "timestamp"}
    for rule in config["classification"].get("rules", []):
        for cond in rule.get("when", []):
            fields.add(cond["field"])
    for group in config["cost_drivers"].values():
        for driver in group:
            fields.add(driver["field"])
    return fields


# ----------------------------------------------------------------------
# STEP 1: CLASSIFY
# ----------------------------------------------------------------------
def check_condition(txn, cond):
    """Ek condition check karo, jaise: status_code >= 500"""
    actual = txn[cond["field"]]
    return OPS[cond["op"]](actual, cond["value"])


def classify(txn, config):
    """Rules upar se neeche. Pehla rule jiski SAB conditions true hon, wahi outcome."""
    for rule in config["classification"].get("rules", []):
        if all(check_condition(txn, c) for c in rule["when"]):
            return rule["outcome"], rule.get("reason", "")
    return config["classification"]["default"], "no failure rule matched"


# ----------------------------------------------------------------------
# STEP 2: COST ATTRIBUTION
# ----------------------------------------------------------------------
def attribute_cost(txn, config):
    """Har driver ka cost = data ka value x rate. Infra aur labour alag-alag."""
    costs = {}
    for category in ["infra", "labour"]:
        total = 0.0
        for driver in config["cost_drivers"].get(category, []):
            total += float(txn.get(driver["field"], 0) or 0) * driver["rate"]
        costs[category] = total
    return costs["infra"], costs["labour"]


# ----------------------------------------------------------------------
# STEP 3: OUTCOME VALUE
# ----------------------------------------------------------------------
def outcome_value(txn, outcome, config):
    """Pehle transaction_type ka override dekho, nahi mila to default value."""
    ttype = txn.get("transaction_type")
    overrides = ((config.get("transaction_types") or {}).get(ttype) or {}).get("outcome_values", {})
    if outcome in overrides:
        return overrides[outcome]
    return config["outcome_values"][outcome]


# ----------------------------------------------------------------------
# STEP 4: EK TRANSACTION KA POORA EVALUATION
# ----------------------------------------------------------------------
def evaluate_transaction(txn, config):
    outcome, reason = classify(txn, config)
    infra, labour = attribute_cost(txn, config)
    value = outcome_value(txn, outcome, config)
    total_cost = infra + labour
    return {
        "outcome": outcome,
        "reason": reason,
        "infra_cost": round(infra, 4),
        "labour_cost": round(labour, 4),
        "total_cost": round(total_cost, 4),
        "outcome_value": value,
        "roi": round(value - total_cost, 4),
        # Audit trail: yeh result kis config version se nikla
        "config_id": f"{config['industry']}_v{config['version']}",
    }


def evaluate_all(df, config):
    """Data ke HAR transaction par evaluate_transaction chalao."""
    missing = required_fields(config) - set(df.columns)
    if missing:
        raise ConfigError(f"Data mein yeh columns nahi hain jo config ko chahiye: {sorted(missing)}")
    results = [evaluate_transaction(row, config) for row in df.to_dict("records")]
    out = pd.concat([df.reset_index(drop=True), pd.DataFrame(results)], axis=1)
    out["timestamp"] = pd.to_datetime(out["timestamp"])
    return out


# ----------------------------------------------------------------------
# AGGREGATION: journey / channel / team / time period
# ----------------------------------------------------------------------
PERIODS = {"day": "D", "week": "W", "month": "M"}


def aggregate(results, by, period="day"):
    df = results.copy()
    if by == "time":
        df["time"] = df["timestamp"].dt.to_period(PERIODS[period]).dt.start_time.dt.date
    g = df.groupby(by).agg(
        transactions=("transaction_id", "count"),
        infra_cost=("infra_cost", "sum"),
        labour_cost=("labour_cost", "sum"),
        total_cost=("total_cost", "sum"),
        total_value=("outcome_value", "sum"),
        net_roi=("roi", "sum"),
        success_rate=("outcome", lambda s: (s == "success").mean()),
    )
    g["roi_per_txn"] = g["net_roi"] / g["transactions"]
    # ROI % = har $1 kharche par kitna wapas aaya
    g["roi_pct"] = g["net_roi"] / g["total_cost"].where(g["total_cost"] > 0) * 100
    return g.reset_index().round(2)


def list_configs(folder="configs"):
    return sorted(str(p) for p in Path(folder).glob("*.yaml"))


# ----------------------------------------------------------------------
# Command line se bhi chala sakte ho:
#   python engine.py configs/chatbot_v1.yaml data/chatbot.csv
# ----------------------------------------------------------------------
if __name__ == "__main__":
    import sys

    cfg_path, data_path = sys.argv[1], sys.argv[2]
    cfg = load_config(cfg_path)
    res = evaluate_all(pd.read_csv(data_path), cfg)
    out_path = f"output/results_{cfg['industry']}_v{cfg['version']}.csv"
    Path("output").mkdir(exist_ok=True)
    res.to_csv(out_path, index=False)
    print(f"{len(res)} transactions evaluated with {res['config_id'][0]}  ->  {out_path}\n")
    print(res["outcome"].value_counts().to_string(), "\n")
    for dim in ["channel", "team"]:
        print(aggregate(res, dim)[[dim, "transactions", "total_cost", "net_roi", "roi_per_txn"]].to_string(index=False), "\n")
