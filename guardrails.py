import random
import datetime
import streamlit as st
from econ_engine import evaluate_payment

GEL_PER_USDC = 2.585
SOL_AVG_FEE_USDC = 0.0025
SOL_FINALITY_MS = 150

PRESET_SCENARIOS = [
    {
        "label": "Normal Gas Bill",
        "tag": "92 GEL • Whitelisted",
        "merchant": "Tbilisi Energy (Gas)",
        "category": "Utilities",
        "amount": 92.0,
        "whitelisted": 1,
    },
    {
        "label": "Spiked Gas Anomaly",
        "tag": "245 GEL • z-Score Alert",
        "merchant": "Tbilisi Energy (Gas)",
        "category": "Utilities",
        "amount": 245.0,
        "whitelisted": 1,
    },
    {
        "label": "Urgent Unknown IBAN",
        "tag": "1,400 GEL • Scam Hold",
        "merchant": "Unknown_Payee_GE89TB_Urgent",
        "category": "P2P Urgent Transfer",
        "amount": 1400.0,
        "whitelisted": 0,
    },
    {
        "label": "Magti Fiber & Mobile",
        "tag": "55 GEL • Recurring",
        "merchant": "MagtiCom (Fiber & Mobile)",
        "category": "Utilities",
        "amount": 55.0,
        "whitelisted": 1,
    },
    {
        "label": "Over-Budget Retail",
        "tag": "950 GEL • Liquidity Check",
        "merchant": "Zara / Retail Mall",
        "category": "Discretionary",
        "amount": 950.0,
        "whitelisted": 1,
    },
    {
        "label": "Fake Telmico SMS Link",
        "tag": "180 GEL • Phishing Domain",
        "merchant": "Telmico-Verify-Pay.ge",
        "category": "Utilities",
        "amount": 180.0,
        "whitelisted": 0,
    },
]

RANDOM_TEMPLATES = [
    ("Telmico (Electricity)", "Utilities", (45.0, 78.0), 1),
    ("Telmico (Electricity Spike)", "Utilities", (210.0, 340.0), 1),
    ("GWP (Water Supply)", "Utilities", (12.0, 26.0), 1),
    ("Carrefour Tbilisi", "Groceries", (35.0, 115.0), 1),
    ("Wolt / Glovo Delivery", "Dining", (22.0, 68.0), 1),
    ("Apple Store / Electronics", "Discretionary", (850.0, 1900.0), 1),
    ("BOG-Security-Refund.ge", "P2P Urgent Transfer", (350.0, 1600.0), 0),
    ("Unknown_Crypto_Bridge_GE22", "P2P Urgent Transfer", (500.0, 2200.0), 0),
    ("Tbilisi-Parking-Fine-Pay.com", "Utilities", (50.0, 190.0), 0),
]


def estimate_solana_settlement(amount_gel: float, gel_per_usdc: float = GEL_PER_USDC) -> dict:
    principal_usdc = round(amount_gel / gel_per_usdc, 4)
    total_usdc = round(principal_usdc + SOL_AVG_FEE_USDC, 4)
    fiat_fee_gel = 2.0 if amount_gel < 500 else 15.0
    sol_fee_gel = round(SOL_AVG_FEE_USDC * gel_per_usdc, 4)
    savings_gel = round(max(0.0, fiat_fee_gel - sol_fee_gel), 2)
    return {
        "principal_usdc": principal_usdc,
        "network_fee_usdc": SOL_AVG_FEE_USDC,
        "total_usdc": total_usdc,
        "fx_rate": gel_per_usdc,
        "finality_ms": SOL_FINALITY_MS,
        "fee_savings_gel": savings_gel,
    }


def generate_random_tx() -> dict:
    merchant, category, (low, high), wl = random.choice(RANDOM_TEMPLATES)
    return {
        "merchant": merchant,
        "category": category,
        "amount": round(random.uniform(low, high), 2),
        "whitelisted": wl,
    }


def run_and_log_guardrail(
    user_id: str,
    merchant: str,
    category: str,
    amount: float,
    whitelisted: int,
    gel_per_usdc: float = GEL_PER_USDC,
    coop_members: int = 1,
) -> dict:
    per_person_gel = round(amount / max(1, coop_members), 2)

    # Evaluate the TOTAL bill for anomaly detection (so co-op splits cannot
    # evade the econometric z-score guard). If the total is only blocked by the
    # budget constraint (the user cannot cover the whole bill), re-evaluate the
    # user's per-person share instead, since only the share hits their wallet.
    res = evaluate_payment(user_id, merchant, category, amount, whitelisted=whitelisted)
    if res.get("reason_code") == "BUDGET_CONSTRAINT_VIOLATION" and coop_members > 1:
        res = evaluate_payment(user_id, merchant, category, per_person_gel, whitelisted=whitelisted)

    sol_est = estimate_solana_settlement(per_person_gel, gel_per_usdc)
    res["solana_est"] = sol_est
    res["coop_members"] = coop_members
    res["total_bill_gel"] = amount
    res["user_share_gel"] = per_person_gel

    entry = {
        "Time": datetime.datetime.now().strftime("%H:%M:%S"),
        "Merchant": merchant,
        "Split": f"1/{coop_members} Co-op" if coop_members > 1 else "Solo",
        "Your Share (GEL)": f"{per_person_gel:.2f}",
        "Est. USDC": f"{sol_est['principal_usdc']:.2f} USDC",
        "Decision": res["decision"],
        "Rule Triggered": res["reason_code"],
    }
    if "audit_log" not in st.session_state:
        st.session_state.audit_log = []
    st.session_state.audit_log.insert(0, entry)
    return res


def render_decision_card(res: dict, tx_meta: dict):
    share_gel = res.get("user_share_gel", tx_meta["amount"])
    coop_members = res.get("coop_members", 1)
    sol_est = res.get("solana_est") or estimate_solana_settlement(share_gel)

    with st.container(border=True):
        top_left, top_right = st.columns([3, 1])
        with top_left:
            split_note = (
                f" • **Co-op Split: 1/{coop_members} of {res['total_bill_gel']:.2f} GEL**"
                if coop_members > 1
                else ""
            )
            st.markdown(f"#### {tx_meta['merchant']}")
            st.caption(
                f"Category: **{tx_meta['category']}** • Your Share: **{share_gel:.2f} GEL**{split_note} • "
                f"Counterparty: **{'Verified' if tx_meta['whitelisted'] else 'UNVERIFIED'}**"
            )
        with top_right:
            decision = res["decision"]
            if decision == "APPROVED":
                st.success(f"**{decision}**")
            elif decision == "ESCROW_HOLD":
                st.warning(f"**{decision}**")
            else:
                st.error(f"**{decision}**")

        s1, s2, s3, s4 = st.columns(4)
        s1.metric("Solana USDC Share", f"{sol_est['principal_usdc']:.2f} USDC", f"1 USDC = {sol_est['fx_rate']} GEL")
        s2.metric("Network Gas Fee", f"${sol_est['network_fee_usdc']:.4f}", f"Saves ~{sol_est['fee_savings_gel']} GEL vs bank")
        s3.metric("Total Debit", f"{sol_est['total_usdc']:.4f} USDC", "SPL-USDC")
        s4.metric("Target Finality", f"~{sol_est['finality_ms']} ms", "Solana Devnet")

        st.markdown(f"**Rule Code:** `{res['reason_code']}`")
        st.markdown(f"**EN:** {res['explanation_en']}")
        st.markdown(f"**KA:** {res['explanation_ka']}")

        if res["decision"] == "APPROVED":
            st.code("Solana Devnet TX: https://explorer.solana.com/tx/YOUR_TX_SIGNATURE_HERE?cluster=devnet")

        elif res["decision"] == "ESCROW_HOLD":
            st.info(
                f"Solana PDA Escrow Vault: **{sol_est['principal_usdc']:.2f} USDC** frozen pending 2FA confirmation."
            )
            c_ok, c_cancel = st.columns(2)
            if c_ok.button("Verify 2FA & Release Escrow to Solana", key="release_escrow", use_container_width=True):
                res["decision"] = "APPROVED"
                res["reason_code"] = "2FA_VERIFIED_OVERRIDE"
                res["explanation_en"] = "User verified recipient via 2FA. Escrow released to Solana USDC settlement."
                res["explanation_ka"] = "მომხმარებელმა დაადასტურა გადახდა 2FA-ით. თანხა გადაირიცხა Solana USDC-ით."
                st.rerun()
            if c_cancel.button("Reject & Blacklist Counterparty", key="reject_escrow", use_container_width=True):
                res["decision"] = "BLOCKED"
                res["reason_code"] = "USER_REJECTED_SCAM"
                res["explanation_en"] = "Escrow cancelled by user. Counterparty permanently added to blocklist."
                res["explanation_ka"] = "გადახდა გაუქმდა მომხმარებლის მიერ. მიმღები დაემატა შავ სიას."
                st.rerun()