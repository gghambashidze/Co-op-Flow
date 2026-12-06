
# Co-op Flow

**Autonomous Utility & Payment Guardrails • Applied Economics + TBC Bank API + Solana Devnet USDC**

Built for the **GAIA National AI Hackathon 2026** (Agentic Payments & Banking) and the **Superteam Georgia Solana Track**.

---

## Overview

**Co-op Flow** is an agentic personal treasury and payment protection system designed for households and shared living groups ("Co-ops") in Tbilisi, Georgia. Rather than blindly executing transfers, every outgoing payment passes through a three-layer economic and cryptographic guardrail engine before settling in **SPL-USDC on Solana Devnet**.

### Core Architecture

1. **Counterparty & Phishing Escrow (`whitelisted == 0`)**
   * **Law & Economics / Principal-Agent Guardrail:** Intercepts unverified recipients, unknown IBANs, and lookalike utility phishing domains (e.g., `Telmico-Verify-Pay.ge`, `BOG-Security-Refund.ge`).
   * Places suspicious transfers into a **24-hour Solana PDA Escrow Vault** (`ESCROW_HOLD`) pending explicit 2FA confirmation or permanent counterparty blacklisting.
2. **Econometric Bill Anomaly Filter ($z$-Score)**
   * **Heteroskedastic Seasonality Model:** Evaluates incoming utility bills against each household's 6-month historical baseline using a median-blended mean ($0.6 \cdot \mu + 0.4 \cdot \text{median}$) and variance-scaled standard deviation ($\text{SD}(\gamma X) = \gamma \cdot \text{SD}(X)$).
   * Accounts for Tbilisi winter heating curves (`2.45x` multiplier for December gas, `1.15x` for electricity) and blocks faulty meter readings or billing spikes when $z > 2.5$ or the charge exceeds $1.65\times$ seasonal expectations.
3. **Stone-Geary Liquidity & Co-op Split Engine**
   * **Subsistence & Savings Protection:** Enforces a configurable monthly savings floor (default `10%`) and prioritizes non-negotiable utility reserves ($\gamma_i$) before allocating remaining liquidity to a safe discretionary pool ($\beta_i$).
   * **Anti-Evasion Group Splits:** Evaluates the *total* bill against the econometric $z$-score filter first (preventing roommates from splitting an anomalous bill to bypass spike alerts), then evaluates each member's individual $1/N$ share against their personal liquidity cap.
   * **Solana Devnet Settlement:** Estimates SPL-USDC principal, `~$0.0025` network gas fees, `~150 ms` finality, and fiat bank transfer fee savings.
4. **TBC Bank FX Integration & Bilingual Treasury Copilot**
   * Fetches live USD/GEL commercial and National Bank of Georgia (NBG) official reference rates via the **TBC Bank Open API** (with automatic fallback caching).
   * Includes a context-aware conversational copilot supporting natural-language queries and payment instructions in **English and Georgian (ქართული)**.

---

## Project Structure

```text
co-op-flow/
├── app.py              # Main Streamlit dashboard (4-tab workspace & macro controls)
├── copilot_chat.py     # Bilingual (EN/KA) intent parser & conversational treasury agent
├── econ_engine.py      # Three-gate economic, econometric & escrow evaluation engine
├── forecaster.py       # Stone-Geary & revealed-preference next-month budget forecaster
├── guardrails.py       # Co-op split orchestration, Solana USDC estimator & UI cards
├── tbc_client.py       # TBC Bank commercial & NBG FX rate API client with TTL caching
├── load_user.py        # CSV loader for consumer profiles and 6-month ledger history
├── generate_data.py    # Synthetic dataset generator (2026 Tbilisi tariffs & Engel curves)
├── requirements.txt    # Python dependencies
└── .gitignore          # Excludes virtual environments, .env secrets, and bytecode

```

---

## Quickstart

### 1. Clone & Install Dependencies

```bash
git clone [https://github.com/](https://github.com/)<your-username>/<your-repo-name>.git
cd <your-repo-name>

python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

pip install -r requirements.txt

```

### 2. Generate Synthetic Consumer Dataset

Generate the baseline `users.csv` (2,000 Tbilisi consumers across 8 districts) and `transactions.csv` (~140,000+ 6-month historical receipts modeled on 2026 GNERC/Telmico/Tbilisi Energy/GWP tariffs):

```bash
python generate_data.py

```

### 3. Configure Environment Variables (Optional)

To fetch live USD/GEL commercial exchange rates from TBC Bank's Open API, set your developer API key (if omitted, the app automatically uses the fallback reference rate `1 USDC = 2.585 GEL`):

```bash
export TBC_API_KEY="your_tbc_developer_api_key"

```

### 4. Launch the Application

```bash
streamlit run app.py

```

---

## Testing the Economic Engine Standalone

You can run unit checks directly against the economic guardrail engine or budget forecaster from the terminal:

```bash
# Test normal winter gas bill, anomalous spike (z > 2.5), and scam transfer hold
python econ_engine.py

# Test Stone-Geary utility & revealed-preference shopping forecast for a sample user
python forecaster.py

```

---

## Demo Scenarios in the Dashboard

* **AI Copilot Chat:** Try prompts like `"Can I afford a 350 GEL weekend trip?"`, `"Pay 92 GEL gas bill"`, `"Split 300 GEL utility bill between 3 people"`, or `"Send 1200 GEL urgent transfer to unknown account"`.
* **Preset Stress Scenarios:** One-click evaluations for normal utility bills, winter meter spikes (`245 GEL`), phishing SMS links (`Telmico-Verify-Pay.ge`), and over-budget discretionary purchases.
* **Interactive Escrow Resolution:** When a payment triggers `ESCROW_HOLD`, test releasing funds via 2FA override (`2FA_VERIFIED_OVERRIDE`) or permanently blocking the counterparty (`USER_REJECTED_SCAM`).
* **Macro Stress-Testing:** Adjust the sidebar **Income Shock (`-40%` to `+20%`)** and **Monthly Savings Goal (`0%` to `30%`)** sliders to watch Stone-Geary discretionary liquidity dynamically recalculate.

---

## Tech Stack

* **Frontend & State Management:** Python, Streamlit
* **Econometrics & Optimization:** Custom Stone-Geary utility modeling, heteroskedastic $z$-score anomaly detection, revealed-preference forecasting (`statistics`, `csv`)
* **Banking & FX Data:** TBC Bank Open API (`/v1/exchange-rates/commercial`, `/v1/exchange-rates/nbg`)
* **Web3 Settlement Layer:** Solana Devnet SPL-USDC estimation & PDA Escrow architecture

```

---

If you'd like to swap in your actual GitHub username/repo URL, add screenshots, or adjust any section (such as adding team member credits or license details), just let me know!

```
