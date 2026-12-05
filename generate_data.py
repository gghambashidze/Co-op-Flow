import csv
import random
from datetime import date, timedelta

random.seed(42)

NUM_USERS = 2000  # Generates 2,000 realistic consumers (~140,000+ transactions). Change to 10000 anytime.
MONTHS = [
    ("2026-07", 2026, 7),
    ("2026-08", 2026, 8),
    ("2026-09", 2026, 9),
    ("2026-10", 2026, 10),
    ("2026-11", 2026, 11),
    ("2026-12", 2026, 12),
]

FIRST_NAMES = ["Giorgi", "Nino", "Davit", "Mariam", "Luka", "Ana", "Nikoloz", "Tamar", "Sandro", "Elene", "Irakli", "Salome"]
LAST_NAMES = ["Beridze", "Kapanadze", "Gelashvili", "Maisuradze", "Giorgadze", "Tsiklauri", "Lomidze", "Nozadze", "Kvaratskhelia", "Chkhaidze"]
DISTRICTS = ["Saburtalo", "Vake", "Gldani", "Isani", "Didube", "Mtatsminda", "Nadzaladevi", "Samgori"]

# 2026 Tbilisi Utility Tariffs (GNERC / Telmico / Tbilisi Energy / GWP / Tbilservice)
GAS_TARIFF_PER_M3 = 0.5397
WATER_TARIFF_PER_M3 = 0.50
CLEANING_PER_PERSON = 2.50  # Max 10 GEL per household

def calc_telmico_electricity(kwh: float) -> float:
    """2026 Tbilisi Telmico tiered electricity pricing (whole-month tier applies)."""
    if kwh <= 101:
        rate = 0.20041
    elif kwh <= 301:
        rate = 0.24053
    else:
        rate = 0.28537
    return round(kwh * rate, 2)

# Seasonal gas heating multipliers (Tbilisi winter heating vs. summer hot water/cooking)
GAS_SEASONAL_M3_MULTIPLIER = {
    7: 0.25,
    8: 0.22,
    9: 0.30,
    10: 0.65,
    11: 1.15,
    12: 1.50,
}

# Summer AC electricity bump in July/August
ELEC_SEASONAL_MULTIPLIER = {
    7: 1.22,
    8: 1.25,
    9: 0.95,
    10: 0.95,
    11: 1.05,
    12: 1.12,
}

def generate_dataset(users_file="users.csv", tx_file="transactions.csv"):
    users = []
    transactions = []
    tx_counter = 1

    for i in range(1, NUM_USERS + 1):
        user_id = f"USR_{i:05d}"
        full_name = f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}"
        district = random.choice(DISTRICTS)
        household_size = random.choices([1, 2, 3, 4, 5], weights=[0.18, 0.25, 0.27, 0.20, 0.10])[0]

        # Realistic 2026 Tbilisi net monthly household income (log-normal distribution, median ~2,350 GEL)
        monthly_income = round(min(max(random.lognormvariate(7.78, 0.48), 950.0), 12000.0), 2)
        payday = random.choice([1, 5, 10, 15, 25])  # Typical salary deposit days in Georgia

        # Engel's Law: lower-income households spend a higher share on food & utilities
        income_factor = min(max((monthly_income - 1000) / 7000, 0.0), 1.0)
        grocery_share = round(0.36 - 0.16 * income_factor + random.uniform(-0.03, 0.03), 3)
        dining_share = round(0.05 + 0.11 * income_factor + random.uniform(-0.02, 0.03), 3)
        transport_share = round(random.uniform(0.04, 0.09), 3)
        shopping_share = round(0.04 + 0.10 * income_factor + random.uniform(-0.02, 0.03), 3)

        # Baseline utility usage per household
        base_winter_gas_m3 = (85 + household_size * 28) * random.uniform(0.85, 1.20)
        base_elec_kwh = (110 + household_size * 42) * random.uniform(0.85, 1.20)
        base_water_m3 = (3.5 + household_size * 2.8) * random.uniform(0.90, 1.15)
        internet_plan = random.choice([35.0, 45.0, 55.0, 75.0])  # Magti / Silknet

        # Behavioral archetype
        behavior_type = random.choices(
            ["rational_planner", "payday_impulsive", "bill_procrastinator"],
            weights=[0.50, 0.35, 0.15]
        )[0]

        users.append({
            "user_id": user_id,
            "full_name": full_name,
            "district": district,
            "household_size": household_size,
            "monthly_income_gel": monthly_income,
            "payday_of_month": payday,
            "behavior_type": behavior_type,
            "true_grocery_share": grocery_share,
            "true_dining_share": dining_share,
        })

        for month_str, year, month_num in MONTHS:
            # --- 1. SUBSISTENCE UTILITIES (Monthly Bills) ---
            gas_m3 = base_winter_gas_m3 * GAS_SEASONAL_M3_MULTIPLIER[month_num] * random.uniform(0.92, 1.08)
            gas_gel = round(gas_m3 * GAS_TARIFF_PER_M3, 2)

            elec_kwh = base_elec_kwh * ELEC_SEASONAL_MULTIPLIER[month_num] * random.uniform(0.90, 1.10)
            elec_gel = calc_telmico_electricity(elec_kwh)

            water_m3 = base_water_m3 * random.uniform(0.92, 1.08)
            water_gel = round(water_m3 * WATER_TARIFF_PER_M3, 2)

            cleaning_gel = round(min(household_size * CLEANING_PER_PERSON, 10.0), 2)

            # Inject realistic anomaly in December for ~6% of consumers (meter leak / billing spike)
            gas_anomaly = 0
            if month_num == 12 and random.random() < 0.06:
                gas_gel = round(gas_gel * random.uniform(2.1, 2.9), 2)
                gas_anomaly = 1

            bill_day = random.randint(12, 22) if behavior_type != "bill_procrastinator" else random.randint(24, 28)

            utilities = [
                ("Utilities", "Tbilisi Energy (Gas)", gas_gel, f"{year}-{month_num:02d}-{bill_day:02d}", 1, gas_anomaly),
                ("Utilities", "Telmico (Electricity)", elec_gel, f"{year}-{month_num:02d}-{bill_day:02d}", 1, 0),
                ("Utilities", "GWP (Water)", water_gel, f"{year}-{month_num:02d}-{bill_day:02d}", 1, 0),
                ("Utilities", "Tbilservice (Cleaning)", cleaning_gel, f"{year}-{month_num:02d}-{bill_day:02d}", 1, 0),
                ("Utilities", "MagtiCom (Internet)", internet_plan, f"{year}-{month_num:02d}-{min(payday + 2, 28):02d}", 1, 0),
            ]

            for cat, merchant, amt, tx_date, wl, flag in utilities:
                transactions.append({
                    "tx_id": f"TX_{tx_counter:07d}",
                    "user_id": user_id,
                    "date": tx_date,
                    "month": month_str,
                    "category": cat,
                    "merchant": merchant,
                    "amount_gel": amt,
                    "is_recurring_bill": 1,
                    "whitelisted_payee": wl,
                    "is_anomaly_or_scam": flag,
                })
                tx_counter += 1

            # --- 2. GROCERIES (4 Weekly Trips per Month, heavier right after payday) ---
            monthly_grocery_budget = monthly_income * grocery_share * random.uniform(0.92, 1.08)
            grocery_merchants = ["Carrefour Georgia", "Agrohub", "Nikora", "Spar Georgia", "Ori Nabiji"]
            weekly_weights = [0.34, 0.26, 0.22, 0.18] if behavior_type == "payday_impulsive" else [0.27, 0.25, 0.24, 0.24]

            for week_idx, w in enumerate(weekly_weights):
                day = ((payday + week_idx * 7 - 1) % 28) + 1
                amt = round(monthly_grocery_budget * w * random.uniform(0.90, 1.10), 2)
                transactions.append({
                    "tx_id": f"TX_{tx_counter:07d}",
                    "user_id": user_id,
                    "date": f"{year}-{month_num:02d}-{day:02d}",
                    "month": month_str,
                    "category": "Groceries",
                    "merchant": random.choice(grocery_merchants),
                    "amount_gel": amt,
                    "is_recurring_bill": 0,
                    "whitelisted_payee": 1,
                    "is_anomaly_or_scam": 0,
                })
                tx_counter += 1

            # --- 3. DINING, DELIVERY & TRANSPORT ---
            dining_total = monthly_income * dining_share * random.uniform(0.85, 1.20)
            for _ in range(random.randint(2, 4)):
                day = random.randint(1, 28)
                amt = round((dining_total / 3) * random.uniform(0.75, 1.30), 2)
                transactions.append({
                    "tx_id": f"TX_{tx_counter:07d}",
                    "user_id": user_id,
                    "date": f"{year}-{month_num:02d}-{day:02d}",
                    "month": month_str,
                    "category": "Dining & Delivery",
                    "merchant": random.choice(["Wolt Georgia", "Glovo", "Local Cafe / Bakery"]),
                    "amount_gel": amt,
                    "is_recurring_bill": 0,
                    "whitelisted_payee": 1,
                    "is_anomaly_or_scam": 0,
                })
                tx_counter += 1

            transport_amt = round(monthly_income * transport_share * random.uniform(0.85, 1.15), 2)
            transactions.append({
                "tx_id": f"TX_{tx_counter:07d}",
                "user_id": user_id,
                "date": f"{year}-{month_num:02d}-{random.randint(1, 28):02d}",
                "month": month_str,
                "category": "Transport",
                "merchant": random.choice(["Tbilisi Transport Card", "Bolt Georgia", "Wissol / Gulf Fuel"]),
                "amount_gel": transport_amt,
                "is_recurring_bill": 0,
                "whitelisted_payee": 1,
                "is_anomaly_or_scam": 0,
            })
            tx_counter += 1

            # --- 4. DISCRETIONARY SHOPPING & DECEMBER SCAM/IMPULSE TEST CASES ---
            if random.random() < 0.75:
                shop_amt = round(monthly_income * shopping_share * random.uniform(0.7, 1.4), 2)
                transactions.append({
                    "tx_id": f"TX_{tx_counter:07d}",
                    "user_id": user_id,
                    "date": f"{year}-{month_num:02d}-{random.randint(1, 28):02d}",
                    "month": month_str,
                    "category": "Shopping & Pharmacy",
                    "merchant": random.choice(["PSP Pharmacy", "Aversi", "Zoommer", "Zara / City Mall"]),
                    "amount_gel": shop_amt,
                    "is_recurring_bill": 0,
                    "whitelisted_payee": 1,
                    "is_anomaly_or_scam": 0,
                })
                tx_counter += 1

            # Inject a social-engineering scam transfer attempt in December for ~4% of users
            if month_num == 12 and random.random() < 0.04:
                scam_amt = round(monthly_income * random.uniform(0.45, 0.85), 2)
                transactions.append({
                    "tx_id": f"TX_{tx_counter:07d}",
                    "user_id": user_id,
                    "date": f"{year}-12-{random.randint(1, 5):02d}",
                    "month": month_str,
                    "category": "P2P Urgent Transfer",
                    "merchant": "Unknown_Payee_GE89TB_Urgent",
                    "amount_gel": scam_amt,
                    "is_recurring_bill": 0,
                    "whitelisted_payee": 0,
                    "is_anomaly_or_scam": 1,
                })
                tx_counter += 1

    with open(users_file, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=users[0].keys())
        writer.writeheader()
        writer.writerows(users)

    with open(tx_file, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=transactions[0].keys())
        writer.writeheader()
        writer.writerows(transactions)

    print(f"Done! Created {len(users)} users in '{users_file}' and {len(transactions)} transactions in '{tx_file}'.")

if __name__ == "__main__":
    generate_dataset()