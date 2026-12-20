"""
SAMPLE DATA GENERATOR
=====================
Asli company ka data hamare paas nahi hai, isliye realistic fake data banate hain.
Har industry ke columns alag hain, taaki dikhe ki engine kisi bhi data par chalta hai.

Kuch patterns jaan-bujh kar daale hain, taaki dashboard par insight dikhe:
  - chatbot: voice channel par loops zyada hain
  - insurance: adjusters_team_b mein galat decisions zyada hain
  - hospital: phone_ivr par patient ko baar baar call karna padta hai

Chalao:  python generate_data.py
"""

import random
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

random.seed(42)
START = datetime(2026, 11, 2)
DAYS = 42  # 6 hafte ka data


def pick_failure(probs):
    """probs = {'errored': 0.03, ...}. Ek outcome scenario random chuno."""
    r, acc = random.random(), 0.0
    for name, p in probs.items():
        acc += p
        if r < acc:
            return name
    return "success"


def timestamp():
    return START + timedelta(days=random.randrange(DAYS), minutes=random.randrange(24 * 60))


# ---------------------------------------------------------------- CHATBOT
def chatbot_rows(n=3000):
    types = {"add_to_cart": "checkout", "order_status": "post_purchase",
             "return_request": "post_purchase", "product_question": "browse"}
    channel_risk = {
        "web_chat": {"errored": 0.03, "no_answer": 0.03, "looped": 0.05, "wrong": 0.08},
        "whatsapp": {"errored": 0.03, "no_answer": 0.05, "looped": 0.07, "wrong": 0.09},
        "voice":    {"errored": 0.05, "no_answer": 0.06, "looped": 0.16, "wrong": 0.10},
    }
    rows = []
    for i in range(n):
        ttype = random.choice(list(types))
        channel = random.choices(list(channel_risk), weights=[5, 3, 2])[0]
        team = random.choices(["bot_only", "tier1_support", "tier2_support"], weights=[6, 3, 1])[0]
        scenario = pick_failure(channel_risk[channel])
        repeat = random.choice([0, 0, 0, 1, 2]) if scenario != "looped" else random.randint(3, 6)
        human = team != "bot_only"
        rows.append({
            "transaction_id": f"CB-{i:05d}",
            "timestamp": timestamp(),
            "transaction_type": ttype,
            "journey": types[ttype],
            "channel": channel,
            "team": team,
            "tokens": random.randint(400, 2500) * (1 + repeat),
            "api_calls": random.randint(1, 6),
            "agent_minutes": round(random.uniform(1, 5) * (1.5 if scenario != "success" else 1), 1) if human else 0,
            "status_code": 500 if scenario == "errored" else 200,
            "response_length": 0 if scenario == "no_answer" else random.randint(40, 600),
            "repeat_count": repeat,
            "user_feedback": "negative" if scenario == "wrong" else random.choice(["positive", "none", "none"]),
        })
    return rows


# ---------------------------------------------------------------- INSURANCE
def insurance_rows(n=2000):
    types = ["claim_intake", "document_verification", "claim_settlement", "fraud_check"]
    team_risk = {
        "auto_processing":  {"errored": 0.06, "no_answer": 0.03, "looped": 0.05, "wrong": 0.04},
        "adjusters_team_a": {"errored": 0.02, "no_answer": 0.04, "looped": 0.06, "wrong": 0.04},
        "adjusters_team_b": {"errored": 0.02, "no_answer": 0.06, "looped": 0.10, "wrong": 0.12},
    }
    rows = []
    for i in range(n):
        team = random.choices(list(team_risk), weights=[4, 3, 3])[0]
        scenario = pick_failure(team_risk[team])
        rework = random.randint(2, 4) if scenario == "looped" else random.choice([0, 0, 1])
        manual = team != "auto_processing"
        rows.append({
            "transaction_id": f"INS-{i:05d}",
            "timestamp": timestamp(),
            "transaction_type": random.choice(types),
            "journey": random.choice(["motor_claim", "health_claim", "property_claim"]),
            "channel": random.choices(["portal", "call_center", "branch_agent"], weights=[5, 3, 2])[0],
            "team": team,
            "pages_ocr": random.randint(2, 30),
            "system_calls": random.randint(5, 40) * (1 + rework),
            "adjuster_minutes": round(random.uniform(10, 45) * (1 + rework * 0.6), 1) if manual else round(random.uniform(0, 3), 1),
            "system_error": 1 if scenario == "errored" else 0,
            "decision": "none" if scenario == "no_answer" else random.choice(["approved", "approved", "rejected"]),
            "rework_count": rework,
            "overturned_on_review": 1 if scenario == "wrong" else 0,
        })
    return rows


# ---------------------------------------------------------------- HOSPITAL
def hospital_rows(n=2000):
    types = ["appointment_booking", "patient_registration", "insurance_preauth", "billing"]
    channel_risk = {
        "front_desk":  {"errored": 0.02, "no_answer": 0.03, "looped": 0.04, "wrong": 0.06},
        "patient_app": {"errored": 0.05, "no_answer": 0.05, "looped": 0.05, "wrong": 0.04},
        "phone_ivr":   {"errored": 0.04, "no_answer": 0.08, "looped": 0.15, "wrong": 0.06},
    }
    rows = []
    for i in range(n):
        channel = random.choices(list(channel_risk), weights=[4, 3, 3])[0]
        scenario = pick_failure(channel_risk[channel])
        contacts = random.randint(3, 5) if scenario == "looped" else random.choice([1, 1, 2])
        rows.append({
            "transaction_id": f"HSP-{i:05d}",
            "timestamp": timestamp(),
            "transaction_type": random.choice(types),
            "journey": random.choice(["outpatient", "inpatient", "emergency"]),
            "channel": channel,
            "team": random.choice(["front_office", "billing_dept", "tpa_desk"]),
            "staff_minutes": round(random.uniform(3, 20) * contacts * (0.3 if channel == "patient_app" else 1), 1),
            "system_calls": random.randint(2, 15),
            "sms_sent": random.randint(0, 3),
            "status_code": 503 if scenario == "errored" else 200,
            "task_completed": 0 if scenario == "no_answer" else 1,
            "patient_contacts": contacts,
            "correction_needed": 1 if scenario == "wrong" else 0,
        })
    return rows


if __name__ == "__main__":
    Path("data").mkdir(exist_ok=True)
    for name, fn in [("chatbot", chatbot_rows), ("insurance", insurance_rows), ("hospital", hospital_rows)]:
        df = pd.DataFrame(fn()).sort_values("timestamp")
        df.to_csv(f"data/{name}.csv", index=False)
        print(f"data/{name}.csv  ->  {len(df)} transactions, columns: {list(df.columns)}")
