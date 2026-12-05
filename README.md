# Co-op Flow
**Autonomous Utility & Payment Guardrails • Applied Economics + TBC Bank API + Solana Devnet USDC**

Built for the **GAIA National AI Hackathon 2026** and **Superteam Solana Track**.

## Core Architecture
1. **Counterparty & Phishing Escrow (`whitelisted == 0`):** Freezes unverified recipients and lookalike utility links in a 24-hour Solana PDA escrow vault pending 2FA confirmation.
2. **Econometric Bill Anomaly Filter ($z$-Score):** Evaluates incoming utility bills against each household's 6-month historical baseline and winter heating seasonality ($z > 2.5$ blocks faulty meter/billing spikes).
3. **Stone-Geary Liquidity & Co-op Split Engine:** Protects subsistence utility obligations and monthly savings floors first across individual or shared Co-op group expenses, settling approved payments in SPL-USDC on Solana Devnet.
4. **TBC Bank FX Integration & AI Treasury Copilot:** Fetches live USD/GEL rates from TBC Bank's API and provides a bilingual (English/Georgian) conversational copilot.

## Quickstart
```bash
pip install -r requirements.txt
export TBC_API_KEY="your_tbc_developer_api_key"
streamlit run app.py