import statistics
from collections import Counter, defaultdict
from load_user import get_person

GEL_TO_USD = 0.37

def forecast_next_month(user_id: str, income_shock_pct: float = 0.0, savings_goal_pct: float = 0.0) -> dict:
    """
    Forecasts next month's consumer behavior from historical revealed preferences:
    - WHAT they will buy (subsistence utilities + optimal category allocations)
    - WHERE they will buy it (most preferred merchant per category)
    - HOW MUCH they can spend (constrained by income, utilities, and savings goal)
    """
    person = get_person(user_id)
    profile = person["profile"]
    txs = person["transactions"]

    base_income = float(profile["monthly_income_gel"])
    forecasted_income = round(base_income * (1 + income_shock_pct / 100.0), 2)
    target_savings = round(forecasted_income * (savings_goal_pct / 100.0), 2)
    spendable_budget = round(forecasted_income - target_savings, 2)

    clean_txs = [t for t in txs if t["is_anomaly_or_scam"] == 0]

    # 1. SUBSISTENCE UTILITIES (Non-negotiable bills: gamma_i)
    utility_txs = [t for t in clean_txs if t["category"] == "Utilities"]
    utility_by_merchant = defaultdict(list)
    for t in utility_txs:
        utility_by_merchant[t["merchant"]].append(t["amount_gel"])

    forecasted_bills = []
    total_utilities_gel = 0.0
    for merchant, amounts in utility_by_merchant.items():
        avg_bill = statistics.mean(amounts)
        if "Gas" in merchant:
            avg_bill *= 1.45
        est_gel = round(avg_bill, 2)
        total_utilities_gel += est_gel
        forecasted_bills.append({
            "what": "Utility Bill",
            "where": merchant,
            "forecast_gel": est_gel,
            "forecast_usdc": round(est_gel * GEL_TO_USD, 2),
            "type": "Subsistence (Auto-Pay Eligible)"
        })

    # 2. REMAINING DISCRETIONARY BUDGET (Income - Savings - Utilities)
    discretionary_pool = round(max(spendable_budget - total_utilities_gel, 0.0), 2)

    # 3. REVEALED PREFERENCE SHARES (beta_i) & PREFERRED MERCHANTS ("WHERE")
    disc_txs = [t for t in clean_txs if t["category"] != "Utilities"]
    cat_totals = defaultdict(float)
    cat_merchants = defaultdict(Counter)

    for t in disc_txs:
        cat_totals[t["category"]] += t["amount_gel"]
        cat_merchants[t["category"]][t["merchant"]] += 1

    total_hist_disc = sum(cat_totals.values()) or 1.0

    forecasted_shopping = []
    for category, hist_sum in cat_totals.items():
        beta_share = hist_sum / total_hist_disc
        allocated_gel = round(discretionary_pool * beta_share, 2)
        top_merchant = cat_merchants[category].most_common(1)[0][0]
        
        forecasted_shopping.append({
            "what": category,
            "where": top_merchant,
            "budget_share_pct": round(beta_share * 100, 1),
            "forecast_gel": allocated_gel,
            "forecast_usdc": round(allocated_gel * GEL_TO_USD, 2),
            "type": "Discretionary Cap"
        })

    return {
        "user_id": user_id,
        "full_name": profile["full_name"],
        "district": profile["district"],
        "behavior_type": profile["behavior_type"],
        "forecasted_income_gel": forecasted_income,
        "target_savings_gel": target_savings,
        "total_utilities_gel": round(total_utilities_gel, 2),
        "discretionary_pool_gel": discretionary_pool,
        "discretionary_pool_usdc": round(discretionary_pool * GEL_TO_USD, 2),
        "shopping_plan": forecasted_shopping,
        "utility_plan": forecasted_bills
    }

if __name__ == "__main__":
    plan = forecast_next_month("USR_00042", income_shock_pct=0.0, savings_goal_pct=10.0)
    print(f"=== NEXT MONTH FORECAST FOR {plan['full_name']} ({plan['district']}) ===")
    print(f"Income: {plan['forecasted_income_gel']} GEL | Savings Target: {plan['target_savings_gel']} GEL")
    print(f"Must-Pay Utilities: {plan['total_utilities_gel']} GEL | Remaining to Spend: {plan['discretionary_pool_gel']} GEL ({plan['discretionary_pool_usdc']} USDC)\n")
    for item in plan["shopping_plan"]:
        print(f" - {item['what']} @ {item['where']}: {item['forecast_gel']} GEL ({item['budget_share_pct']}% share)")