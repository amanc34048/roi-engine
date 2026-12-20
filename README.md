# Transaction ROI Engine

Har transaction ka ROI nikaalne wala, industry-agnostic framework.
**ROI = outcome value − (infra cost + labour cost)**

---

## 1. Kaise chalayein (5 minute)

```bash
cd roi-engine
pip install -r requirements.txt
python generate_data.py          # data/ folder mein sample CSV banenge
streamlit run app.py             # browser mein dashboard khulega (localhost:8501)
```

Command line se bhi chala sakte ho:
```bash
python engine.py configs/chatbot_v1.yaml data/chatbot.csv
```

---

## 2. Files kya karti hain

| File | Kaam |
|---|---|
| `configs/*.yaml` | Har industry ka "rate card": outcomes, values/penalties, classification rules, cost drivers. **Versioned** (`chatbot_v1`, `chatbot_v2`) |
| `engine.py` | Core logic. Isme kisi industry ka naam nahi hai. Config padhta hai aur har transaction par lagata hai |
| `generate_data.py` | Teen industries ka fake data (chatbot 3000, insurance 2000, hospital 2000 transactions) |
| `app.py` | Streamlit dashboard, sirf dikhane ke liye. Hisaab engine karta hai |

---

## 3. Andar kya ho raha hai (flow)

```
 data CSV (ek row = ek transaction)
        │
        ▼
 ┌─────────────── engine.evaluate_transaction() ───────────────┐
 │ 1. classify()       config ke rules upar se neeche check     │
 │                     pehla match = outcome, warna "success"   │
 │ 2. attribute_cost() har driver: column value × rate          │
 │                     infra aur labour alag                    │
 │ 3. outcome_value()  transaction_type ka override, warna      │
 │                     default value                            │
 │ 4. roi = value − total cost,  + config_id (audit trail)      │
 └──────────────────────────────────────────────────────────────┘
        │
        ▼
 engine.aggregate(by = journey | channel | team | transaction_type | time)
        │
        ▼
 dashboard
```

**Example (chatbot_v1):** voice par `return_request`, repeat_count = 4, agent ne 6 min lagaye, 3000 tokens use hue.
- Rule 3 match: repeat_count >= 3 → **looped**
- Cost: 3000 × 0.00001 + api_calls 3 × 0.002 + 6 min × 0.50 = 0.03 + 0.006 + 3.00 = **$3.04**
- return_request ke liye looped ka override nahi hai → default **−$10**
- **ROI = −10 − 3.04 = −$13.04**

Dashboard ke "Transactions" tab mein kisi bhi transaction ka yahi breakdown dikhta hai.

---

## 4. "Industry-agnostic" kaise hai

- Teeno industries ke data columns **alag** hain (`tokens`, `pages_ocr`, `patient_contacts`...)
- Engine ko sirf itna pata hai ki config mein `field`, `op`, `value` aur `rate` hote hain
- Nayi industry (jaise supply chain) jodne ke liye bas ek nayi `supply_chain_v1.yaml` aur us format ka data chahiye. **Python code mein koi change nahi**
- `validate_config()` galat config ko pehle hi pakad leta hai (unknown outcome, galat operator), aur `evaluate_all()` batata hai agar data mein koi zaroori column missing ho

## 5. Versioning kyun

- Har result mein `config_id` (jaise `chatbot_v2`) save hota hai, isliye kal penalty badle to purane reports ka hisaab saaf rehta hai
- Dashboard ke Config editor se edit karke **"Save as new version"** dabao, to nayi file `vN+1` ban jaati hai. Purani file kabhi overwrite nahi hoti
- "Compare versions" tab same data par do versions ka farak dikhata hai (net ROI aur kitne transactions re-classify hue)

---

## 6. Data mein dikhne wali insights (demo mein bolna)

- **Chatbot:** web_chat fayde mein hai (+$648), voice nuksaan mein (−$1,035), kyunki voice par loops ~3 guna hain. Bot-only transactions positive hain, human handoff wale negative.
- **Chatbot v1 → v2:** loop penalty −10 se −15 aur agent rate badhne se net ROI −$588 se −$5,390 ho gaya. Business assumption badalne ka asar turant dikhta hai.
- **Insurance:** auto_processing sabse profitable hai (+$43 per claim). adjusters_team_b ka ROI −$32 per claim hai, kyunki uske decisions review mein palat jaate hain (wrong = −$250 se −$600).
- **Hospital:** patient_app fayde mein hai, phone_ivr sabse bada nuksaan (−$3,062), kyunki patients ko baar baar call karna padta hai.

---

## 7. 5-minute recording script

| Time | Kya dikhana hai |
|---|---|
| 0:00–0:30 | Problem: cost team level par track hota hai, transaction level par nahi |
| 0:30–1:15 | Architecture: config, engine, aggregate, dashboard (section 3 ka diagram). `chatbot_v1.yaml` khol ke dikhao |
| 1:15–2:15 | Overview tab: KPIs, outcome chart, group by channel aur team, time by week |
| 2:15–2:45 | Transactions tab: ek looped transaction chuno aur step-by-step hisaab dikhao |
| 2:45–3:30 | Sidebar se `insurance_v1` aur phir `hospital_v1` chuno. "Same engine, code change nahi, sirf config" |
| 3:30–4:20 | Config editor: looped penalty badlo → Preview → Save as new version → Compare tab |
| 4:20–5:00 | Aage kya: ML/LLM classifier, real cost data (cloud billing, HR rates), streaming, database |

---

## 8. Limitations aur aage kya (interview mein poochenge)

- **Classifier rule-based hai.** Production mein ise hybrid banaunga: rules + ML/LLM (jaise chatbot ke "wrong" answer ko detect karna jab user feedback na de). Engine mein classifier ko plug-in jaisa badla ja sakta hai
- **Cost rates config mein hardcoded hain.** Real system mein yeh cloud billing (AWS/GCP cost per service) aur HR data (team ka hourly rate) se aayenge. Shared cost (jaise server ka fixed kharcha) ko volume ke hisaab se transactions mein baanta ja sakta hai
- **Batch processing hai.** Scale par Kafka/stream se har transaction aate hi evaluate karo, aur results data warehouse mein rakho (BigQuery/Snowflake), jahan aggregation SQL se ho
- **Outcome values estimate hain.** Business team ke saath milke set karni hongi (jaise ek lost customer ka lifetime value)
- **Delayed outcomes:** insurance claim 3 mahine baad overturn ho sakta hai. Iske liye transaction ko dobara evaluate karna aur ROI update karna padega
