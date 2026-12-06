import math
import statistics
from load_user import get_person

GEL_PER_USDC = 2.585
SAVINGS_FLOOR_PCT = 0.10


def _to_usdc(amount_gel: float) -> float:
    return round(amount_gel / GEL_PER_USDC, 2)


def evaluate_payment(
    user_id: str,
    merchant: str,
    category: str,
    amount_gel: float,
    whitelisted: int = 1,
) -> dict:
    """
    Co-op Flow Economic & Governance Engine:
    1. Law & Econ / Principal-Agent: Whitelist & Escrow Verification
    2. Econometrics: Seasonality-Scaled Mean & Heteroskedastic Z-Score
    3. Microeconomics (Stone-Geary): Subsistence Priority & Savings Floor
    """
    amount_gel = round(float(amount_gel), 2)
    if amount_gel <= 0:
        return {
            "user_id": user_id,
            "decision": "BLOCKED",
            "reason_code": "INVALID_AMOUNT",
            "amount_gel": amount_gel,
            "amount_usdc": 0.0,
            "explanation_en": "Transaction amount must be strictly positive.",
            "explanation_ka": "გადახდის თანხა უნდა იყოს დადებითი.",
        }

    person = get_person(user_id)
    profile = person["profile"]
    txs = person["transactions"]
    income = float(profile["monthly_income_gel"])

    # --- 1. LAW & ECONOMICS: PRINCIPAL-AGENT SCAM GUARDRAIL ---
    if int(whitelisted) == 0:
        return {
            "user_id": user_id,
            "decision": "ESCROW HOLD",
            "reason_code": "NON_WHITELISTED_PAYEE",
            "amount_gel": amount_gel,
            "amount_usdc": _to_usdc(amount_gel),
            "explanation_en": (
                f"Blocked instant payment of {amount_gel} GEL to unverified payee '{merchant}'. "
                "Placed in 24h Solana PDA Escrow pending 2FA confirmation."
            ),
            "explanation_ka": (
                f"დაბლოკილია {amount_gel} ლარის მყისიერი გადარიცხვა უცნობ მიმღებთან ('{merchant}'). "
                "თანხა განთავსდა 24-საათიან Solana ესქროუზე 2FA დადასტურებამდე."
            ),
        }

    # --- 2. ECONOMETRICS: SEASONALITY-SCALED BASELINE & Z-SCORE ---
    past_merchant_txs = [
        float(t["amount_gel"])
        for t in txs
        if t["merchant"] == merchant
        and t["month"] != "2026-12"
        and int(t.get("is_anomaly_or_scam", 0)) == 0
    ]

    if len(past_merchant_txs) >= 2:
        # Use median-blended mean to dampen historical outliers
        mean_amt = statistics.mean(past_merchant_txs)
        median_amt = statistics.median(past_merchant_txs)
        robust_base = 0.6 * mean_amt + 0.4 * median_amt

        # Winter heating seasonality (December Tbilisi gas ~2.45x off-peak)
        seasonal_multiplier = 2.45 if "Gas" in merchant else (1.15 if "Electricity" in merchant else 1.05)
        expected_amt = robust_base * seasonal_multiplier

        # Proper variance scaling: SD(gamma * X) = gamma * SD(X)
        raw_std = statistics.stdev(past_merchant_txs)
        scaled_std = raw_std * seasonal_multiplier
        # Floor at 12% CV or 5 GEL to prevent division-by-near-zero on fixed bills
        effective_std = max(scaled_std, 0.12 * expected_amt, 5.0)
        z_score = (amount_gel - expected_amt) / effective_std
    else:
        expected_amt = amount_gel
        z_score = 0.0

    # --- 3. MICROECONOMICS: STONE-GEARY LIQUIDITY & SAVINGS FLOOR ---
    dec_spent = sum(
        float(t["amount_gel"])
        for t in txs
        if t["month"] == "2026-12" and int(t.get("is_anomaly_or_scam", 0)) == 0
    )
    remaining_budget = round(max(0.0, income - dec_spent), 2)
    savings_floor = round(income * SAVINGS_FLOOR_PCT, 2)
    safe_discretionary = round(max(0.0, remaining_budget - savings_floor), 2)

    is_utility = category.lower() == "utilities"
    applicable_limit = remaining_budget if is_utility else safe_discretionary
    budget_share_pct = round((amount_gel / max(applicable_limit, 1.0)) * 100, 1)

    # Anomaly Gate: Z > 2.5 (p < 0.0062 one-tailed) OR > 65% above seasonal expectation
    if z_score > 2.5 or (len(past_merchant_txs) >= 2 and amount_gel > expected_amt * 1.65):
        return {
            "user_id": user_id,
            "decision": "BLOCKED",
            "reason_code": "ECONOMETRIC_BILL_SPIKE",
            "z_score": round(z_score, 2),
            "expected_gel": round(expected_amt, 2),
            "amount_gel": amount_gel,
            "amount_usdc": _to_usdc(amount_gel),
            "explanation_en": (
                f"Abnormal bill spike detected for {merchant}: {amount_gel} GEL vs. "
                f"seasonal expected {round(expected_amt, 2)} GEL (Z = {round(z_score, 2)}). "
                f"Would consume {budget_share_pct}% of available monthly liquidity."
            ),
            "explanation_ka": (
                f"დაფიქსირდა ანომალიური ზრდა ({merchant}): {amount_gel} ₾ მოსალოდნელი "
                f"{round(expected_amt, 2)} ₾-ის ნაცვლად (Z = {round(z_score, 2)}). "
                f"ეს შეჭამს ხელმისაწვდომი თვიური ბიუჯეტის {budget_share_pct}%-ს."
            ),
        }

    # Budget Constraint Gate (Stone-Geary)
    if amount_gel > applicable_limit:
        limit_label_en = "remaining monthly liquidity" if is_utility else f"safe discretionary pool (protecting {savings_floor} GEL savings floor)"
        limit_label_ka = "თვის დარჩენილ ლიკვიდობას" if is_utility else f"უსაფრთხო თავისუფალ ბიუჯეტს ({savings_floor} ₾ დანაზოგის გათვალისწინებით)"
        return {
            "user_id": user_id,
            "decision": "BLOCKED",
            "reason_code": "BUDGET_CONSTRAINT_VIOLATION",
            "z_score": round(z_score, 2),
            "expected_gel": round(expected_amt, 2),
            "amount_gel": amount_gel,
            "amount_usdc": _to_usdc(amount_gel),
            "explanation_en": f"Payment of {amount_gel} GEL exceeds {limit_label_en} ({applicable_limit} GEL).",
            "explanation_ka": f"{amount_gel} ₾ გადახდა აღემატება {limit_label_ka} ({applicable_limit} ₾).",
        }

    # Approved
    remaining_after = round(remaining_budget - amount_gel, 2)
    return {
        "user_id": user_id,
        "decision": "APPROVED",
        "reason_code": "WITHIN_OPTIMAL_BOUNDS",
        "z_score": round(z_score, 2),
        "expected_gel": round(expected_amt, 2),
        "amount_gel": amount_gel,
        "amount_usdc": _to_usdc(amount_gel),
        "remaining_after_gel": remaining_after,
        "explanation_en": (
            f"Approved {merchant} ({amount_gel} GEL / {_to_usdc(amount_gel)} USDC). "
            f"Within seasonal bounds (Z = {round(z_score, 2)}); {remaining_after} GEL total liquidity remaining."
        ),
        "explanation_ka": (
            f"დადასტურდა {merchant}-ის გადახდა ({amount_gel} ₾). "
            f"ჯდება სეზონურ ნორმაში (Z = {round(z_score, 2)}); დარჩენილი ლიკვიდობა: {remaining_after} ₾."
        ),
    }


if __name__ == "__main__":
    print("--- TEST 1: Normal Winter Gas Bill ---")
    print(evaluate_payment("USR_00042", "Tbilisi Energy (Gas)", "Utilities", 92.0, whitelisted=1))

    print("\n--- TEST 2: Anomalous Gas Bill Spike ---")
    print(evaluate_payment("USR_00042", "Tbilisi Energy (Gas)", "Utilities", 245.0, whitelisted=1))

    print("\n--- TEST 3: Social-Engineering Scam Transfer ---")
    print(evaluate_payment("USR_00042", "Unknown_Payee_GE89TB_Urgent", "P2P Urgent Transfer", 1400.0, whitelisted=0))