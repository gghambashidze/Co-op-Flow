import statistics
from load_user import get_person

GEL_TO_USD = 0.37

def evaluate_payment(user_id: str, merchant: str, category: str, amount_gel: float, whitelisted: int = 1) -> dict:
    """
    ISET Economic & Governance Engine:
    1. Law & Econ / Game Theory: Whitelist & Principal-Agent Cap Check
    2. Econometrics: Seasonal Utility Baseline & Z-Score Anomaly Detection
    3. Microeconomics & Corp Finance: Budget Constraint & Remaining Liquidity
    """
    person = get_person(user_id)
    profile = person["profile"]
    txs = person["transactions"]
    income = float(profile["monthly_income_gel"])

    # --- 1. LAW & ECONOMICS / SCAM GUARDRAIL ---
    if whitelisted == 0:
        return {
            "user_id": user_id,
            "decision": "ESCROW_HOLD",
            "reason_code": "NON_WHITELISTED_PAYEE",
            "amount_gel": amount_gel,
            "amount_usdc": round(amount_gel * GEL_TO_USD, 2),
            "explanation_en": f"Blocked instant payment of {amount_gel} GEL to unverified payee '{merchant}'. Placed in 24h Solana Escrow to prevent social-engineering fraud.",
            "explanation_ka": f"დაბლოკილია {amount_gel} ლარის მყისიერი გადარიცხვა უცნობ მიმღებთან ('{merchant}'). თანხა განთავსდა 24-საათიან Solana ესქროუზე თაღლითობის პრევენციისთვის."
        }

    # --- 2. ECONOMETRICS: HISTORICAL BASELINE & Z-SCORE ---
    past_merchant_txs = [t["amount_gel"] for t in txs if t["merchant"] == merchant and t["month"] != "2026-12"]
    
    if len(past_merchant_txs) >= 2:
        mean_amt = statistics.mean(past_merchant_txs)
        std_amt = max(statistics.stdev(past_merchant_txs), 5.0)
        # Winter heating adjustment for Gas (December is ~2.45x summer/autumn average)
        seasonal_multiplier = 2.45 if "Gas" in merchant else 1.05
        expected_amt = mean_amt * seasonal_multiplier
        z_score = (amount_gel - expected_amt) / std_amt
    else:
        expected_amt = amount_gel
        z_score = 0.0

    # --- 3. MICROECONOMICS & CORP FINANCE: BUDGET & LIQUIDITY IMPACT ---
    dec_spent = sum(t["amount_gel"] for t in txs if t["month"] == "2026-12" and t["is_anomaly_or_scam"] == 0)
    remaining_budget = round(income - dec_spent, 2)
    budget_share_pct = round((amount_gel / max(remaining_budget, 1.0)) * 100, 1)

    if z_score > 2.5 or amount_gel > expected_amt * 1.65:
        return {
            "user_id": user_id,
            "decision": "BLOCKED",
            "reason_code": "ECONOMETRIC_BILL_SPIKE",
            "z_score": round(z_score, 2),
            "expected_gel": round(expected_amt, 2),
            "amount_gel": amount_gel,
            "amount_usdc": round(amount_gel * GEL_TO_USD, 2),
            "explanation_en": f"Abnormal bill spike detected for {merchant}: {amount_gel} GEL vs. seasonal expected {round(expected_amt, 2)} GEL (Z={round(z_score, 2)}). Consumes {budget_share_pct}% of remaining monthly liquidity.",
            "explanation_ka": f"დაფიქსირდა ანომალიური ზრდა ({merchant}): {amount_gel} ₾ მოსალოდნელი {round(expected_amt, 2)} ₾-ის ნაცვლად. ეს შეჭამს დარჩენილი თვიური ბიუჯეტის {budget_share_pct}%-ს."
        }

    if amount_gel > remaining_budget:
        return {
            "user_id": user_id,
            "decision": "BLOCKED",
            "reason_code": "BUDGET_CONSTRAINT_VIOLATION",
            "amount_gel": amount_gel,
            "amount_usdc": round(amount_gel * GEL_TO_USD, 2),
            "explanation_en": f"Payment of {amount_gel} GEL exceeds remaining monthly liquidity ({remaining_budget} GEL).",
            "explanation_ka": f"{amount_gel} ₾ გადახდა აღემატება თვის დარჩენილ ლიკვიდობას ({remaining_budget} ₾)."
        }

    return {
        "user_id": user_id,
        "decision": "APPROVED",
        "reason_code": "WITHIN_OPTIMAL_BOUNDS",
        "z_score": round(z_score, 2),
        "expected_gel": round(expected_amt, 2),
        "amount_gel": amount_gel,
        "amount_usdc": round(amount_gel * GEL_TO_USD, 2),
        "remaining_after_gel": round(remaining_budget - amount_gel, 2),
        "explanation_en": f"Approved {merchant} bill ({amount_gel} GEL / {round(amount_gel * GEL_TO_USD, 2)} USDC). Within seasonal utility bounds; {round(remaining_budget - amount_gel, 2)} GEL liquidity remaining.",
        "explanation_ka": f"დადასტურდა {merchant}-ის გადახდა ({amount_gel} ₾). ჯდება სეზონურ ნორმაში; დარჩენილი ლიკვიდობა: {round(remaining_budget - amount_gel, 2)} ₾."
    }

if __name__ == "__main__":
    print("--- TEST 1: Normal Winter Gas Bill ---")
    print(evaluate_payment("USR_00042", "Tbilisi Energy (Gas)", "Utilities", 92.0, whitelisted=1))

    print("\n--- TEST 2: Anomalous Gas Bill Spike ---")
    print(evaluate_payment("USR_00042", "Tbilisi Energy (Gas)", "Utilities", 245.0, whitelisted=1))

    print("\n--- TEST 3: Social-Engineering Scam Transfer ---")
    print(evaluate_payment("USR_00042", "Unknown_Payee_GE89TB_Urgent", "P2P Urgent Transfer", 1400.0, whitelisted=0))