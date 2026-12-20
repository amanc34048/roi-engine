"""
DASHBOARD  (Streamlit)
======================
Chalao:  streamlit run app.py

Yeh file sirf DIKHATI hai. Saara hisaab engine.py karta hai.
Tabs:
  1. Overview      -> total ROI, outcome breakdown, journey/channel/team/time ke hisaab se ROI
  2. Transactions  -> har transaction ka ROI, aur ek transaction ka step-by-step breakdown
  3. Config editor -> YAML badlo, preview dekho, naye version ki tarah save karo (code change nahi!)
  4. Compare       -> same data par do config versions ka farak
"""
from pathlib import Path

import engine
import pandas as pd
import plotly.express as px
import streamlit as st
import yaml

st.set_page_config(page_title="Transaction ROI Engine", layout="wide")

OUTCOME_COLORS = {"success": "#2e9d5b", "wrong": "#d9822b", "looped": "#c0392b",
                  "errored": "#7f8c8d", "no_answer": "#8e6bbf"}


@st.cache_data
def load_data(path):
    return pd.read_csv(path)


def run(config, data_path):
    return engine.evaluate_all(load_data(data_path), config)


def money(x):
    return f"-${abs(x):,.0f}" if x < 0 else f"${x:,.0f}"


# ------------------------------------------------------------------ SIDEBAR
st.sidebar.title("ROI Engine")
config_files = engine.list_configs()
labels = {Path(p).stem: p for p in config_files}
chosen = st.sidebar.selectbox("Config (industry + version)", list(labels), index=0)
config_path = labels[chosen]
config = engine.load_config(config_path)
data_path = f"data/{config['industry']}.csv"

st.sidebar.markdown(f"**Industry:** {config['industry']}  \n**Version:** v{config['version']}  \n"
                    f"**Data:** `{data_path}`")
st.sidebar.caption(config.get("description", ""))

results = run(config, data_path)

# ------------------------------------------------------------------ HEADER
st.title("Per-transaction ROI")
st.caption(f"{len(results):,} transactions evaluated with **{config['industry']}_v{config['version']}**  ·  "
           "ROI = outcome value − (infra cost + labour cost)")

tab1, tab2, tab3, tab4 = st.tabs(["Overview", "Transactions", "Config editor", "Compare versions"])

# ------------------------------------------------------------------ TAB 1: OVERVIEW
with tab1:
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Transactions", f"{len(results):,}")
    c2.metric("Infra cost", money(results.infra_cost.sum()))
    c3.metric("Labour cost", money(results.labour_cost.sum()))
    c4.metric("Outcome value", money(results.outcome_value.sum()))
    c5.metric("Net ROI", money(results.roi.sum()), f"{results.roi.mean():+.2f} per txn")

    left, right = st.columns(2)
    by_outcome = results.groupby("outcome").agg(count=("transaction_id", "count"),
                                                 net_roi=("roi", "sum")).reset_index()
    left.plotly_chart(px.bar(by_outcome, x="outcome", y="count", color="outcome",
                             color_discrete_map=OUTCOME_COLORS, title="How many of each outcome"),
                      width="stretch")
    right.plotly_chart(px.bar(by_outcome, x="outcome", y="net_roi", color="outcome",
                              color_discrete_map=OUTCOME_COLORS, title="Net ROI by outcome ($)"),
                       width="stretch")

    st.subheader("Aggregate ROI")
    a, b = st.columns([1, 1])
    dim = a.radio("Group by", ["journey", "channel", "team", "transaction_type", "time"], horizontal=True)
    period = b.radio("Time period", ["day", "week", "month"], index=1, horizontal=True,
                     disabled=(dim != "time"))
    agg = engine.aggregate(results, dim, period)

    if dim == "time":
        fig = px.line(agg, x="time", y="net_roi", markers=True, title=f"Net ROI per {period}")
    else:
        agg = agg.sort_values("net_roi")
        fig = px.bar(agg, x="net_roi", y=dim, orientation="h", color="net_roi",
                     color_continuous_scale=["#c0392b", "#f4f4f4", "#2e9d5b"],
                     color_continuous_midpoint=0, title=f"Net ROI by {dim}")
    st.plotly_chart(fig, width="stretch")
    st.dataframe(agg, width="stretch", hide_index=True)

    if dim != "time":
        mix = results.groupby([dim, "outcome"]).size().reset_index(name="count")
        st.plotly_chart(px.bar(mix, x=dim, y="count", color="outcome", color_discrete_map=OUTCOME_COLORS,
                               title=f"Outcome mix by {dim}", barmode="stack"),
                        width="stretch")

# ------------------------------------------------------------------ TAB 2: TRANSACTIONS
with tab2:
    pick = st.multiselect("Filter by outcome", list(OUTCOME_COLORS), default=list(OUTCOME_COLORS))
    view = results[results.outcome.isin(pick)]
    cols = ["transaction_id", "timestamp", "transaction_type", "journey", "channel", "team",
            "outcome", "reason", "infra_cost", "labour_cost", "total_cost", "outcome_value", "roi", "config_id"]
    st.dataframe(view[cols], width="stretch", hide_index=True, height=350)

    st.subheader("Explain one transaction")
    tid = st.selectbox("Transaction", view.transaction_id.head(300))
    if tid:
        txn = results[results.transaction_id == tid].iloc[0]
        x, y = st.columns(2)
        raw_cols = [c for c in load_data(data_path).columns]
        x.markdown("**Raw data (input)**")
        x.json({c: (str(txn[c]) if not isinstance(txn[c], (int, float)) else txn[c]) for c in raw_cols})
        y.markdown("**Engine ka hisaab**")
        lines = [f"1. **Outcome:** `{txn.outcome}`  ({txn.reason})"]
        lines.append("2. **Cost:**")
        for cat in ["infra", "labour"]:
            for d in config["cost_drivers"].get(cat, []):
                val = float(txn[d["field"]])
                lines.append(f"    - {cat} · {d['name']}: {val:g} × ${d['rate']} = ${val * d['rate']:.4f}")
        lines.append(f"    - **total cost = ${txn.total_cost:.2f}**")
        lines.append(f"3. **Outcome value** for `{txn.transaction_type}` / `{txn.outcome}`: ${txn.outcome_value:.2f}")
        lines.append(f"4. **ROI = {txn.outcome_value:.2f} − {txn.total_cost:.2f} = ${txn.roi:.2f}**")
        y.markdown("\n".join(lines))

# ------------------------------------------------------------------ TAB 3: CONFIG EDITOR
with tab3:
    st.markdown("Values ya rules badlo → **Preview** → pasand aaye to **Save as new version**. "
                "Engine ka code nahi badalta.")
    raw = Path(config_path).read_text()
    edited = st.text_area("YAML", raw, height=480, key=f"editor_{chosen}")
    p1, p2 = st.columns(2)

    def parse(text):
        cfg = yaml.safe_load(text)
        engine.validate_config(cfg)
        return cfg

    if p1.button("Preview impact"):
        try:
            new_cfg = parse(edited)
            new_res = run(new_cfg, data_path)
            st.success(f"Net ROI: {money(results.roi.sum())}  →  {money(new_res.roi.sum())}")
            cmp = pd.DataFrame({"current": results.groupby("outcome").roi.sum(),
                                "edited": new_res.groupby("outcome").roi.sum()}).fillna(0).round(2)
            st.dataframe(cmp, width="stretch")
        except (yaml.YAMLError, OSError) as e:
            st.error(f"Config error: {e}")

    if p2.button("Save as new version"):
        try:
            new_cfg = parse(edited)
            existing = [engine.load_config(p)["version"] for p in config_files
                        if engine.load_config(p)["industry"] == new_cfg["industry"]]
            new_cfg["version"] = max(existing) + 1
            out = Path("configs") / f"{new_cfg['industry']}_v{new_cfg['version']}.yaml"
            body = edited.replace(f"version: {yaml.safe_load(edited)['version']}", f"version: {new_cfg['version']}", 1)
            out.write_text(body)
            st.success(f"Saved {out}. Sidebar se select karo.")
        except (yaml.YAMLError, OSError) as e:
            st.error(f"Config error: {e}")

# ------------------------------------------------------------------ TAB 4: COMPARE
with tab4:
    same = [k for k, p in labels.items() if engine.load_config(p)["industry"] == config["industry"]]
    if len(same) < 2:
        st.info("Is industry ka abhi ek hi version hai. Config editor se naya version banao.")
    else:
        a, b = st.columns(2)
        va = a.selectbox("Version A", same, index=0)
        vb = b.selectbox("Version B", same, index=len(same) - 1)
        ra = run(engine.load_config(labels[va]), data_path)
        rb = run(engine.load_config(labels[vb]), data_path)
        m1, m2, m3 = st.columns(3)
        m1.metric(va, money(ra.roi.sum()))
        m2.metric(vb, money(rb.roi.sum()), money(rb.roi.sum() - ra.roi.sum()))
        changed = (ra.outcome != rb.outcome).sum()
        m3.metric("Transactions re-classified", f"{changed:,}")
        dim2 = st.radio("Compare by", ["outcome", "channel", "team", "journey"], horizontal=True)
        comp = pd.concat([ra.groupby(dim2).roi.sum().rename(va), rb.groupby(dim2).roi.sum().rename(vb)],
                         axis=1).reset_index().melt(id_vars=dim2, var_name="version", value_name="net_roi")
        st.plotly_chart(px.bar(comp, x=dim2, y="net_roi", color="version", barmode="group",
                               title="Same data, different config"), width="stretch")
