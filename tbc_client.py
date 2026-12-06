import os
import requests
import streamlit as st

TBC_BASE = "https://api.tbcbank.ge"


@st.cache_data(ttl=60)
def get_live_tbc_rates(fallback_usd_gel: float = 2.585) -> dict:
    """
    Fetches live USD -> GEL commercial & NBG official rates from TBC Bank API.
    Reads TBC_API_KEY from your terminal environment.
    """
    api_key = os.getenv("TBC_API_KEY", "").strip()
    if not api_key:
        return {
            "commercial_usd_gel": fallback_usd_gel,
            "official_usd_gel": fallback_usd_gel,
            "source": "Fallback Reference (TBC_API_KEY not set)",
            "live": False,
        }

    headers = {"apikey": api_key, "Accept": "application/json"}
    try:
        comm_resp = requests.get(
            f"{TBC_BASE}/v1/exchange-rates/commercial",
            params={"currency": "USD"},
            headers=headers,
            timeout=4,
        )
        comm_resp.raise_for_status()
        comm = comm_resp.json()

        off_resp = requests.get(
            f"{TBC_BASE}/v1/exchange-rates/nbg",
            params={"currency": "USD"},
            headers=headers,
            timeout=4,
        )
        off_rate = fallback_usd_gel
        if off_resp.ok:
            off = off_resp.json()
            off_rate = float(off.get("rate") or off.get("value") or fallback_usd_gel)

        comm_rate = float(
            comm.get("commercialRate")
            or comm.get("sell")
            or comm.get("value")
            or fallback_usd_gel
        )
        return {
            "commercial_usd_gel": round(comm_rate, 4),
            "official_usd_gel": round(off_rate, 4),
            "source": "TBC Bank Live Commercial API",
            "live": True,
        }
    except Exception as e:
        return {
            "commercial_usd_gel": fallback_usd_gel,
            "official_usd_gel": fallback_usd_gel,
            "source": f"Cached Reference ({type(e).__name__})",
            "live": False,
        }