import re
from guardrails import run_and_log_guardrail


def generate_copilot_reply(
    prompt: str,
    user_id: str,
    profile: dict,
    plan: dict,
    transactions: list[dict],
    fx_rate: float,
) -> tuple[str, dict | None]:
    """
    Context-aware Economic & Payment Copilot.
    Parses natural-language budget questions and payment commands against
    the user's live Stone-Geary forecast and econ_engine guardrails.
    Returns (markdown_reply, optional_guardrail_result_tuple).
    """
    text = prompt.strip()
    lower = text.lower()
    name = profile["full_name"]
    income = plan["forecasted_income_gel"]
    utils = plan["total_utilities_gel"]
    pool = plan["discretionary_pool_gel"]
    pool_usdc = round(pool / fx_rate, 2)

    # Extract bill amount FIRST: number followed by currency.
    amt_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:gel|lari|₾)", lower)
    amount = float(amt_match.group(1)) if amt_match else None

    # Extract co-op split count from patterns with explicit unit words.
    # (e.g., "split 3 ways", "between 4 people", "among 2 members")
    split_match = re.search(
        r"(?:split|between|among|divide)\s*(\d+)\s*(?:ways?|people|persons|members?)",
        lower,
    )
    coop_members = int(split_match.group(1)) if split_match else 1

    # Fallback: if no amount from currency pattern but we have a pay keyword,
    # grab any remaining number as amount.
    if amount is None and any(k in lower for k in ["pay", "send", "transfer", "split", "bill", "buy", "purchase", "გადახდა", "გადარიცხვა"]):
        amt_match = re.search(r"(\d+(?:\.\d+)?)", lower)
        amount = float(amt_match.group(1)) if amt_match else None

    # 1. PAYMENT / TRANSFER / SPLIT EXECUTION INTENT
    pay_keywords = ["pay", "send", "transfer", "split", "bill", "buy", "purchase", "გადახდა", "გადარიცხვა"]
    if amount and any(k in lower for k in pay_keywords):
        if "gas" in lower or "tbilisi energy" in lower:
            merchant, category, wl = "Tbilisi Energy (Gas)", "Utilities", 1
        elif "electric" in lower or "telmico" in lower:
            merchant, category, wl = "Telmico (Electricity)", "Utilities", 1
        elif "water" in lower or "gwp" in lower:
            merchant, category, wl = "GWP (Water Supply)", "Utilities", 1
        elif "magti" in lower or "internet" in lower or "fiber" in lower:
            merchant, category, wl = "MagtiCom (Fiber & Mobile)", "Utilities", 1
        elif "unknown" in lower or "urgent" in lower or "link" in lower or "crypto" in lower:
            merchant, category, wl = "Unknown_Payee_GE89TB_Urgent", "P2P Urgent Transfer", 0
        else:
            merchant, category, wl = "Custom Merchant / Retail", "Discretionary", 1

        res = run_and_log_guardrail(
            user_id=user_id,
            merchant=merchant,
            category=category,
            amount=amount,
            whitelisted=wl,
            gel_per_usdc=fx_rate,
            coop_members=coop_members,
        )
        tx_meta = {
            "merchant": merchant,
            "category": category,
            "amount": amount,
            "whitelisted": wl,
        }
        share = res.get("user_share_gel", amount)
        usdc = res["solana_est"]["principal_usdc"]
        split_txt = f" (your 1/{coop_members} Co-op share of {amount:.2f} GEL)" if coop_members > 1 else ""

        reply = (
            f"### Guardrail Decision: **{res['decision']}** (`{res['reason_code']}`)\n"
            f"- **Payee:** {merchant} ({'Verified' if wl else 'UNVERIFIED'})\n"
            f"- **Amount Evaluated:** **{share:.2f} GEL**{split_txt} ≈ **{usdc:.2f} USDC** on Solana Devnet\n"
            f"- **Analysis:** {res['explanation_en']}\n"
            f"- **ქართულად:** {res['explanation_ka']}"
        )
        return reply, (res, tx_meta)

    # 2. AFFORDABILITY / "CAN I AFFORD X?" INTENT
    if amount and any(k in lower for k in ["afford", "can i", "budget", "spend", "trip", "შემიძლია"]):
        per_person = round(amount / coop_members, 2)
        remaining = round(pool - per_person, 2)
        usdc_cost = round(per_person / fx_rate, 2)
        if remaining >= 0:
            return (
                f"**Yes — {name} can safely afford {per_person:.2f} GEL ({usdc_cost} USDC).**\n\n"
                f"- **Safe Discretionary Pool:** {pool:.2f} GEL ({pool_usdc} USDC)\n"
                f"- **Remaining Buffer After Purchase:** **{remaining:.2f} GEL**\n"
                f"- **Protected Floors:** Your **{utils:.2f} GEL** subsistence utility bills and savings goal remain 100% untouched.",
                None,
            )
        else:
            shortfall = abs(remaining)
            return (
                f"**Not recommended — this exceeds {name}'s safe budget by {shortfall:.2f} GEL.**\n\n"
                f"- **Safe Discretionary Pool:** {pool:.2f} GEL ({pool_usdc} USDC)\n"
                f"- **Requested Spend:** {per_person:.2f} GEL ({usdc_cost} USDC)\n"
                f"- **Economic Rule:** Spending this would violate your Stone-Geary subsistence utility reserve ({utils:.2f} GEL) or monthly savings floor. Consider splitting it across a Co-op group or deferring to next month.",
                None,
            )

    # 3. UTILITY / BILL HISTORY SUMMARY
    if any(k in lower for k in ["utility", "utilities", "gas", "bill", "history", "spending", "კომუნალური"]):
        util_lines = "\n".join(
            f"- **{u.get('merchant', u.get('category', 'Utility'))}:** ~{u.get('expected_gel', u.get('amount_gel', 0))} GEL"
            for u in plan["utility_plan"]
        )
        return (
            f"### {name}'s Subsistence Utility Schedule ({profile['district']})\n"
            f"Total protected monthly utility reserve: **{utils:.2f} GEL** (≈ **{round(utils / fx_rate, 2)} USDC**).\n\n"
            f"{util_lines}\n\n"
            f"Any incoming bill exceeding **2.5 standard deviations** above your 6-month baseline (with winter heating seasonality) is automatically blocked.",
            None,
        )

    # 4. SOLANA / USDC / FX EXPLANATION
    if any(k in lower for k in ["solana", "usdc", "fx", "rate", "tbc", "fee", "gas"]):
        return (
            f"### Treasury & Settlement Rail Status\n"
            f"- **Active USD/GEL Rate:** **1 USDC = {fx_rate} GEL**\n"
            f"- **Discretionary Liquidity:** **{pool:.2f} GEL** ≈ **{pool_usdc} USDC**\n"
            f"- **Solana Network Advantage:** ~150 ms finality and **$0.0025** network fee (saving ~2–15 GEL per transaction compared to standard bank/SWIFT transfers).",
            None,
        )

    # DEFAULT OVERVIEW & PROMPT SUGGESTIONS
    return (
        f"Hello **{name}** ({profile['district']})! Here is your live treasury snapshot:\n"
        f"- **Forecasted Income:** {income:.2f} GEL (≈ {round(income / fx_rate, 2)} USDC)\n"
        f"- **Protected Utilities:** {utils:.2f} GEL\n"
        f"- **Safe Discretionary Pool:** **{pool:.2f} GEL** (≈ **{pool_usdc} USDC**)\n\n"
        f"**Try asking me:**\n"
        f"- *\"Can I afford a 350 GEL weekend trip?\"*\n"
        f"- *\"Pay 92 GEL gas bill\"* or *\"Pay 260 GEL gas bill\"*\n"
        f"- *\"Split 300 GEL bill between 3 people\"*\n"
        f"- *\"Send 1200 GEL urgent transfer to unknown account\"*",
        None,
    )