"""Rotation signals. Pure pandas, no I/O, no UI."""
import numpy as np
import pandas as pd

VERDICTS = {  # verdict -> (icon, color, plain-language meaning)
    "Real rotation": ("✅", "#0aac23", "Beats SOL broadly, with rising volume share and usable liquidity."),
    "Narrow pump": ("⚠️", "#f18a59", "Outperformance rests on one token or a small minority."),
    "Thin liquidity": ("💧", "#fbb315", "Price is up, but Solana DEX depth is shallow for its size."),
    "Unconfirmed": ("❔", "#9c9c9c", "Price is up, but the sector did not gain volume share."),
    "Neutral": ("➖", "#9c9c9c", "Moving roughly in line with SOL."),
    "Capital outflow": ("🔻", "#dc3c3d", "Underperforming SOL."),
}


def pivot(hist: pd.DataFrame, col: str) -> pd.DataFrame:
    p = hist.drop_duplicates(["date", "id"], keep="last").pivot(index="date", columns="id", values=col)
    p.index = pd.to_datetime(p.index)
    return p.sort_index()


def sector_index(price: pd.DataFrame, mcap: pd.DataFrame) -> pd.Series:
    """Chain-linked, cap-weighted price index. Supply changes do not move it."""
    ret = price.ffill(limit=3).pct_change(fill_method=None)
    w = mcap.ffill(limit=3).shift(1).where(ret.notna())
    r = (ret * w).sum(axis=1) / w.sum(axis=1).replace(0, np.nan)
    return (1 + r.fillna(0)).cumprod() * 100


def classify(rs, breadth, top_share, vol_delta, liq_ratio, t) -> str:
    if rs < -t["rs_band"]:
        return "Capital outflow"
    if rs <= t["rs_band"]:
        return "Neutral"
    if breadth < t["min_breadth"] or top_share > t["max_top_share"]:
        return "Narrow pump"
    if liq_ratio < t["min_liq_ratio"]:
        return "Thin liquidity"
    if vol_delta <= 0:
        return "Unconfirmed"
    return "Real rotation"


def analyse(tokens: pd.DataFrame, hist: pd.DataFrame, window: int, benchmark: str, t: dict):
    """Returns (summary per sector, token rows, index series, share of mcap, share of volume)."""
    price, mcap, volume = (pivot(hist, c) for c in ("price", "mcap", "volume"))
    mcap = mcap.where(mcap > 0)
    if len(price) < 2 * window + 1:
        raise ValueError(f"Need {2 * window + 1} days of history, got {len(price)}")
    now, start, prev = price.index[-1], price.index[-1 - window], price.index[-1 - 2 * window]
    bench = price[benchmark].ffill()
    bench_ret = bench[now] / bench[start] - 1
    bench_prev = bench[start] / bench[prev] - 1

    idx, caps, vols, rows, token_rows = {}, {}, {}, [], []
    filled = price.ffill(limit=3)
    for sector, grp in tokens.groupby("sector", sort=False):
        ids = [i for i in grp["id"] if i in price]
        idx[sector] = sector_index(price[ids], mcap[ids])
        caps[sector] = mcap[ids].ffill(limit=3).sum(axis=1)
        vols[sector] = volume[ids].sum(axis=1)

        ret = filled.loc[now, ids] / filled.loc[start, ids] - 1
        weight = mcap[ids].ffill(limit=3).loc[start]
        valid = ret.notna() & weight.notna()  # tokens listed for the whole window
        ret, weight = ret[valid], weight[valid] / weight[valid].sum()
        contrib = ret * weight
        gains = contrib.clip(lower=0)
        for coin in ret.index:
            info = grp[grp["id"] == coin].iloc[0]
            token_rows.append({
                "sector": sector, "symbol": info["symbol"], "name": info["name"],
                "return": ret[coin], "vs_sol": (1 + ret[coin]) / (1 + bench_ret) - 1,
                "weight": weight[coin], "contribution": contrib[coin],
                "liquidity_usd": info["liquidity_usd"], "dex_volume_24h": info["dex_volume_24h"],
            })

        s = idx[sector]
        s_ret, s_prev = s[now] / s[start] - 1, s[start] / s[prev] - 1
        rs = (1 + s_ret) / (1 + bench_ret) - 1
        latest_cap = mcap[ids].ffill(limit=3).loc[now].sum()
        rows.append({
            "sector": sector, "return": s_ret, "rs": rs,
            "momentum": rs - ((1 + s_prev) / (1 + bench_prev) - 1),
            "breadth": float((ret > bench_ret).mean()) if len(ret) else 0.0,
            "top_share": float(gains.max() / gains.sum()) if gains.sum() > 0 else 0.0,
            "liq_ratio": grp["liquidity_usd"].sum() / latest_cap if latest_cap else 0.0,
            "liquidity_usd": grp["liquidity_usd"].sum(), "tokens": len(ids),
        })

    caps, vols = pd.DataFrame(caps), pd.DataFrame(vols)
    cap_share = caps.div(caps.sum(axis=1), axis=0)
    vol_share = vols.div(vols.sum(axis=1), axis=0)
    summary = pd.DataFrame(rows).set_index("sector")
    summary["cap_share_delta"] = cap_share.loc[now] - cap_share.loc[start]
    summary["vol_share_delta"] = (vol_share.iloc[-window:].mean()
                                  - vol_share.iloc[-2 * window:-window].mean())
    summary["verdict"] = [classify(r.rs, r.breadth, r.top_share, r.vol_share_delta, r.liq_ratio, t)
                          for r in summary.itertuples()]
    idx = pd.DataFrame(idx)
    idx["SOL"] = bench / bench.loc[start] * 100
    for c in idx.columns.drop("SOL"):
        idx[c] = idx[c] / idx.loc[start, c] * 100
    return (summary.sort_values("rs", ascending=False), pd.DataFrame(token_rows),
            idx.loc[start:], cap_share, vol_share)


def brief(summary: pd.DataFrame, window: int, date: str) -> str:
    lines = [f"Solana Sector Rotation: {window}-day brief ({date})", ""]
    lead, lag = summary.iloc[0], summary.iloc[-1]
    lines.append(f"Strongest: {lead.name} ({lead.rs:+.1%} vs SOL). Weakest: {lag.name} ({lag.rs:+.1%}).")
    for name, r in summary.iterrows():
        lines.append(f"- {name}: {r.verdict}. {r.rs:+.1%} vs SOL, {r.breadth:.0%} of tokens beat SOL, "
                     f"volume share {r.vol_share_delta * 100:+.1f} pp.")
    lines += ["", "Data provided by CoinGecko. Not financial advice."]
    return "\n".join(lines)
