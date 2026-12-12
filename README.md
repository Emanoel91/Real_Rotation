# Rotation Radar

Is capital really rotating between Solana sectors (AI, DePIN, RWA, Payments, DeFi, Meme),
or is it a single-token pump on thin liquidity?

## Setup (Python 3.12)
```bash
pip install -r requirements.txt
cp .streamlit/secrets.toml.example .streamlit/secrets.toml   # add your CoinGecko key
python fetch_data.py
streamlit run app.py
```

## Deploy
1. Run `fetch_data.py` once and commit `data/`.
2. Push to a public GitHub repo and create an app on Streamlit Community Cloud (Python 3.12, `app.py`).
3. Add `COINGECKO_API_KEY` under GitHub Settings > Secrets > Actions; the workflow refreshes data every 6 hours.

The deployed app reads the saved snapshot and needs no key.

## How Coingecko API is used
- `/coins/markets?category=` for sector membership
- `/coins/list?include_platform=true` to find Solana mints
- `/coins/{id}/market_chart` for price, market cap and volume history
- `/onchain/networks/solana/tokens/multi/{addresses}` for DEX liquidity and volume

## How Solana is used
Each basket is limited to tokens with a Solana mint, filtered and judged with onchain Solana DEX liquidity,
and benchmarked against SOL.

## Method and limits
See the Methodology tab. Verdict thresholds are heuristics and adjustable in the sidebar.

## Screenshots
_Add 2-4 screenshots of your running app here._

Data provided by [CoinGecko](https://www.coingecko.com/en/api).
