"""Small CoinGecko client with auth detection, throttling and retries."""
import os
import time
import tomllib
from pathlib import Path

import requests

PLANS = {
    "pro": ("https://pro-api.coingecko.com/api/v3", "x-cg-pro-api-key", 0.15),
    "demo": ("https://api.coingecko.com/api/v3", "x-cg-demo-api-key", 2.2),
}


def load_key() -> str:
    key = os.getenv("COINGECKO_API_KEY")
    secrets = Path(__file__).parent / ".streamlit" / "secrets.toml"
    if not key and secrets.exists():
        key = tomllib.loads(secrets.read_text()).get("COINGECKO_API_KEY")
    if not key:
        raise SystemExit("No API key. Set COINGECKO_API_KEY or .streamlit/secrets.toml")
    return key.strip()


class CoinGecko:
    def __init__(self, key: str):
        self.session = requests.Session()
        for plan, (base, header, pause) in PLANS.items():
            r = self.session.get(f"{base}/ping", headers={header: key}, timeout=30)
            if r.ok:
                self.plan, self.base, self.pause = plan, base, pause
                self.session.headers[header] = key
                return
        raise SystemExit(f"API key rejected (HTTP {r.status_code}).")

    def get(self, path: str, **params):
        for attempt in range(5):
            time.sleep(self.pause)
            r = self.session.get(self.base + path, params=params, timeout=30)
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(5 * (attempt + 1))
                continue
            r.raise_for_status()
            return r.json()
        r.raise_for_status()
