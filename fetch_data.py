"""Builds Solana sector baskets and saves a data snapshot to data/."""
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

import config
from coingecko import CoinGecko, load_key

DATA = Path(__file__).parent / "data"


def markets(cg, category):
    return cg.get("/coins/markets", vs_currency="usd", category=category,
                  order="market_cap_desc", per_page=250, page=1)


def onchain(cg, addresses):
    """Current Solana DEX liquidity and 24h volume per mint address."""
    out = {}
    for i in range(0, len(addresses), 30):
        chunk = ",".join(addresses[i:i + 30])
        res = cg.get(f"/onchain/networks/solana/tokens/multi/{chunk}")
        for item in res.get("data", []):
            a = item["attributes"]
            out[a["address"]] = (
                float(a.get("total_reserve_in_usd") or 0),
                float((a.get("volume_usd") or {}).get("h24") or 0),
            )
    return out


def history(cg, coin_id):
    res = cg.get(f"/coins/{coin_id}/market_chart", vs_currency="usd",
                 days=config.HISTORY_DAYS, interval="daily")
    frames = []
    for key, col in [("prices", "price"), ("market_caps", "mcap"), ("total_volumes", "volume")]:
        s = pd.DataFrame(res[key], columns=["ts", col])
        s["date"] = pd.to_datetime(s.pop("ts"), unit="ms", utc=True).dt.strftime("%Y-%m-%d")
        frames.append(s.groupby("date")[col].last())
    df = pd.concat(frames, axis=1).reset_index()
    df["id"] = coin_id
    return df


def main():
    cg = CoinGecko(load_key())
    print(f"Connected ({cg.plan} plan)")

    platforms = {c["id"]: c.get("platforms") or {}
                 for c in cg.get("/coins/list", include_platform="true")}
    excluded = {config.BENCHMARK}
    for cat in config.EXCLUDE_CATEGORIES:
        excluded |= {c["id"] for c in markets(cg, cat)}

    candidates = []
    for sector, cat in config.SECTORS.items():
        for c in markets(cg, cat):
            p = {k: v for k, v in platforms.get(c["id"], {}).items() if k and v}
            if (c["id"] in excluded or "solana" not in p
                    or len(p) > config.MAX_PLATFORMS or not c.get("market_cap")):
                continue
            candidates.append({"sector": sector, "id": c["id"], "name": c["name"],
                               "symbol": c["symbol"].upper(), "address": p["solana"]})
    if not candidates:
        raise SystemExit("No Solana tokens found. Check the category ids in config.py")

    chain = onchain(cg, sorted({c["address"] for c in candidates}))
    tokens, hist, cache = [], [], {}
    for sector in config.SECTORS:
        kept = 0
        for c in (x for x in candidates if x["sector"] == sector):
            liq, vol = chain.get(c["address"], (0, 0))
            if kept >= config.TOKENS_PER_SECTOR or liq < config.MIN_LIQUIDITY_USD:
                continue
            if c["id"] not in cache:
                try:
                    cache[c["id"]] = history(cg, c["id"])
                except requests.HTTPError as e:
                    print(f"  skip {c['id']}: HTTP {e.response.status_code}")
                    continue
                hist.append(cache[c["id"]])
            tokens.append({**c, "liquidity_usd": liq, "dex_volume_24h": vol})
            kept += 1
        print(f"  {sector}: {kept} tokens")
    if not tokens:
        raise SystemExit("No token passed the liquidity filter.")
    hist.append(history(cg, config.BENCHMARK))

    DATA.mkdir(exist_ok=True)
    pd.DataFrame(tokens).to_csv(DATA / "tokens.csv", index=False)
    pd.concat(hist).to_csv(DATA / "history.csv", index=False)
    meta = {"updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")}
    (DATA / "meta.json").write_text(json.dumps(meta))
    print("Saved to data/")


if __name__ == "__main__":
    main()
