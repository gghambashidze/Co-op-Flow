import csv
import streamlit as st
from load_user import get_person
from forecaster import forecast_next_month
from tbc_client import get_live_tbc_rates
from copilot_chat import generate_copilot_reply
from guardrails import (
    PRESET_SCENARIOS,
    generate_random_tx,
    run_and_log_guardrail,
    render_decision_card,
)

# --- PAGE CONFIG ---
st.set_page_config(
    page_title="Co-op Flow | Autonomous Payment & Treasury Copilot",
    layout="wide",
    initial_sidebar_state="expanded",
)

# --- HEADER ---
st.title("Co-op Flow")
st.caption(
    "Autonomous Utility & Payment Guardrails • Applied Economics + TBC Bank API + Solana Devnet USDC"
)


@st.cache_data
def load_all_users() -> list[dict]:
    with open("users.csv", mode="r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


all_users = load_all_users()
user_labels = {
    f"{u['user_id']} — {u['full_name']} ({u['district']}, {u['monthly_income_gel']} GEL)": u["user_id"]
    for u in all_users
}

# --- SIDEBAR: CONSUMER, MACRO & TBC FX CONTROLS ---
st.sidebar.header("Consumer & Macro Controls")

selected_label = st.sidebar.selectbox(
    "Search Consumer (ID, Name, or District)",
    list(user_labels.keys()),
    index=41,
)
user_id = user_labels[selected_label]

# Reset stale state when switching consumers
if st.session_state.get("active_user_id") != user_id:
    st.session_state.active_user_id = user_id
    st.session_state.pop("latest_result", None)
    st.session_state.chat_messages = []

savings_goal = st.sidebar.slider("Monthly Savings Goal (%)", 0, 30, 10)
income_shock = st.sidebar.slider("Simulate Income Shock (%)", -40, 20, 0)

st.sidebar.divider()
st.sidebar.subheader("TBC Bank FX & Settlement Rail")

tbc_rates = get_live_tbc_rates()
fx_rate = st.sidebar.number_input(
    f"USD/GEL Rate ({tbc_rates['source']})",
    min_value=2.00,
    max_value=3.50,
    value=float(tbc_rates["commercial_usd_gel"]),
    step=0.005,
)
st.sidebar.caption(f"NBG Official Reference: {tbc_rates['official_usd_gel']} GEL")

if tbc_rates["live"]:
    st.sidebar.success(f"TBC API Connected • 1 USDC = {fx_rate} GEL")
else:
    st.sidebar.info(f"Using Reference Rate • 1 USDC = {fx_rate} GEL")

# --- LOAD PROFILE & ECONOMIC FORECAST ---
person = get_person(user_id)
profile = person["profile"]
plan = forecast_next_month(
    user_id,
    income_shock_pct=income_shock,
    savings_goal_pct=savings_goal,
)

income_usdc = round(plan["forecasted_income_gel"] / fx_rate, 2)
utils_usdc = round(plan["total_utilities_gel"] / fx_rate, 2)
pool_usdc = round(plan["discretionary_pool_gel"] / fx_rate, 2)

# --- TOP KPI METRICS (DUAL GEL + SOLANA USDC) ---
k1, k2, k3, k4 = st.columns(4)
k1.metric("Consumer", profile["full_name"], f"{profile['district']} • {user_id}")
k2.metric(
    "Forecasted Income",
    f"{plan['forecasted_income_gel']} GEL",
    f"≈ {income_usdc} USDC ({income_shock:+d}% shock)" if income_shock else f"≈ {income_usdc} USDC",
)
k3.metric(
    "Subsistence Utilities",
    f"{plan['total_utilities_gel']} GEL",
    f"≈ {utils_usdc} USDC protected",
)
k4.metric(
    "Safe Discretionary Pool",
    f"{plan['discretionary_pool_gel']} GEL",
    f"≈ {pool_usdc} USDC ({savings_goal}% saved)",
)

st.divider()

# --- MAIN TABBED WORKSPACE ---
tab_chat, tab_guardrails, tab_forecast, tab_history = st.tabs(
    [
        "AI Copilot Chat",
        "Payment Guardrails & USDC Estimator",
        "Next-Month Economic Forecast",
        f"Transaction History ({len(person['transactions'])})",
    ]
)

# === TAB 1: AI COPILOT CHAT ===
with tab_chat:
    st.subheader(f"Co-op Flow Treasury Copilot — {profile['full_name']}")
    st.caption("Ask budget questions, split Co-op bills, or instruct the agent to execute or verify payments.")

    q1, q2, q3, q4 = st.columns(4)
    quick_prompt = None
    if q1.button("Can I afford a 350 GEL trip?", use_container_width=True):
        quick_prompt = "Can I afford a 350 GEL weekend trip?"
    if q2.button("Pay 92 GEL gas bill", use_container_width=True):
        quick_prompt = "Pay 92 GEL gas bill"
    if q3.button("Split 300 GEL bill 3 ways", use_container_width=True):
        quick_prompt = "Split 300 GEL utility bill between 3 people"
    if q4.button("Send 1200 GEL urgent link", use_container_width=True):
        quick_prompt = "Send 1200 GEL urgent transfer to unknown account"

    if "chat_messages" not in st.session_state or not st.session_state.chat_messages:
        welcome, _ = generate_copilot_reply("help", user_id, profile, plan, person["transactions"], fx_rate)
        st.session_state.chat_messages = [{"role": "assistant", "content": welcome}]

    for msg in st.session_state.chat_messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    user_input = st.chat_input("Ask Co-op Flow (e.g., 'Pay 250 GEL gas bill' or 'Can I afford 500 GEL?')")
    active_prompt = quick_prompt or user_input

    if active_prompt:
        st.session_state.chat_messages.append({"role": "user", "content": active_prompt})
        reply, guardrail_outcome = generate_copilot_reply(
            active_prompt, user_id, profile, plan, person["transactions"], fx_rate
        )
        st.session_state.chat_messages.append({"role": "assistant", "content": reply})
        if guardrail_outcome:
            st.session_state.latest_result = guardrail_outcome
        st.rerun()

# === TAB 2: GUARDRAILS & SOLANA USDC SETTLEMENT ===
with tab_guardrails:
    st.subheader("1. Preset Stress Scenarios")
    cols = st.columns(3)
    for idx, sc in enumerate(PRESET_SCENARIOS):
        with cols[idx % 3]:
            with st.container(border=True):
                st.markdown(f"**{sc['label']}**")
                st.caption(f"{sc['tag']} • ≈ {round(sc['amount'] / fx_rate, 2)} USDC")
                if st.button("Run Check", key=f"preset_{idx}", use_container_width=True):
                    res = run_and_log_guardrail(
                        user_id,
                        sc["merchant"],
                        sc["category"],
                        sc["amount"],
                        sc["whitelisted"],
                        fx_rate,
                    )
                    st.session_state.latest_result = (res, sc)

    st.subheader("2. Live Randomized Incoming Payment")
    if st.button("Simulate Random Incoming Transaction", type="primary", use_container_width=True):
        rnd = generate_random_tx()
        res = run_and_log_guardrail(
            user_id,
            rnd["merchant"],
            rnd["category"],
            rnd["amount"],
            rnd["whitelisted"],
            fx_rate,
        )
        st.session_state.latest_result = (res, rnd)

    with st.expander("3. Custom Payment & Co-op Group Split Builder", expanded=True):
        with st.form("custom_tx_form"):
            f1, f2, f3, f4, f5 = st.columns([2, 1.5, 1.2, 1, 1])
            c_merchant = f1.text_input("Merchant / Payee", value="Tbilisi Energy (Shared Apartment)")
            c_category = f2.selectbox(
                "Category", ["Utilities", "Groceries", "Dining", "Discretionary", "P2P Urgent Transfer"]
            )
            c_amount = f3.number_input("Total Bill (GEL)", min_value=1.0, max_value=10000.0, value=240.0, step=10.0)
            c_members = f4.number_input("Co-op Split (People)", min_value=1, max_value=10, value=3, step=1)
            c_wl = f5.selectbox("Verified Payee?", ["Yes", "No"])
            if st.form_submit_button("Evaluate Custom / Co-op Payment", use_container_width=True):
                wl_flag = 1 if c_wl == "Yes" else 0
                custom_meta = {
                    "merchant": c_merchant,
                    "category": c_category,
                    "amount": c_amount,
                    "whitelisted": wl_flag,
                }
                res = run_and_log_guardrail(
                    user_id, c_merchant, c_category, c_amount, wl_flag, fx_rate, coop_members=int(c_members)
                )
                st.session_state.latest_result = (res, custom_meta)

    if "latest_result" in st.session_state:
        st.markdown("### Evaluation & Solana USDC Settlement Breakdown")
        res, tx_meta = st.session_state.latest_result
        render_decision_card(res, tx_meta)

    if st.session_state.get("audit_log"):
        log_head, log_clear = st.columns([4, 1])
        with log_head:
            st.markdown("### Session Guardrail Audit Log")
        with log_clear:
            if st.button("Clear Log", use_container_width=True):
                st.session_state.audit_log = []
                st.rerun()
        st.dataframe(st.session_state.audit_log, use_container_width=True, hide_index=True)

# === TAB 3: REVEALED-PREFERENCE ECONOMIC FORECAST ===
with tab_forecast:
    st.subheader("Monthly Income Allocation (Stone-Geary Optimization)")
    saved_gel = round(plan["forecasted_income_gel"] * (savings_goal / 100.0), 2)
    alloc_chart = {
        "Subsistence Utilities (GEL)": [plan["total_utilities_gel"]],
        "Protected Savings Floor (GEL)": [saved_gel],
        "Safe Discretionary Pool (GEL)": [plan["discretionary_pool_gel"]],
    }
    st.bar_chart(alloc_chart, horizontal=True)

    left, right = st.columns(2)
    with left:
        st.subheader("Scheduled Utility Bills (Subsistence)")
        st.dataframe(plan["utility_plan"], use_container_width=True, hide_index=True)
    with right:
        st.subheader("Revealed-Preference Shopping Plan")
        st.dataframe(plan["shopping_plan"], use_container_width=True, hide_index=True)

# === TAB 4: HISTORICAL TRANSACTION LEDGER ===
with tab_history:
    st.subheader(f"6-Month Receipt Ledger — {profile['full_name']}")
    st.dataframe(person["transactions"], use_container_width=True, hide_index=True)