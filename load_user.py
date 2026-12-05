import csv

def get_person(user_id: str, users_file="users.csv", tx_file="transactions.csv") -> dict:
    """Fetch a single person's profile and all their transactions by user_id."""
    profile = None
    with open(users_file, mode="r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["user_id"] == user_id:
                profile = row
                break

    if not profile:
        raise ValueError(f"User '{user_id}' not found.")

    history = []
    with open(tx_file, mode="r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["user_id"] == user_id:
                row["amount_gel"] = float(row["amount_gel"])
                row["is_anomaly_or_scam"] = int(row["is_anomaly_or_scam"])
                history.append(row)

    return {"profile": profile, "transactions": history}

if __name__ == "__main__":
    person = get_person("USR_00042")
    print("Consumer Profile:", person["profile"])
    print(f"Total Transactions: {len(person['transactions'])}")
    print("Sample December Transactions:")
    for tx in person["transactions"][-5:]:
        print(" ", tx)