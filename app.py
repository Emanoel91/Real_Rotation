import json
from pathlib import Path
from urllib.parse import quote

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import config
import metrics

DATA = Path(__file__).parent / "data"
# Fixed color per sector, so filters never repaint a series
COLORS = dict(zip(config.SECTORS, ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23"]))
SURFACE, INK, MUTED, GRID = "#191919", "#efefef", "#9c9c9c", "#303030"

st.set_page_config(page_title="Rotation Radar · Solana", page_icon="🧭", layout="wide")
st.markdown("""<style>
.block-container{padding-top:2rem}
.card{background:#191919;border:1px solid #303030;border-top:4px solid var(--c);
      border-radius:10px;padding:14px;margin-bottom:10px;min-height:165px}
.card .s{color:#9c9c9c;font-size:.85rem}.card .v{font-weight:700;margin:4px 0}
.card .n{font-size:1.7rem;font-weight:700}
</style>""", unsafe_allow_html=True)


@st.cache_data
def load(stamp: str):
    return pd.read_csv(DATA / "tokens.csv"), pd.read_csv(DATA / "history.csv")


def style(fig, height=380, **layout):
    fig.update_layout(height=height, paper_bgcolor=SURFACE, plot_bgcolor=SURFACE,
                      font=dict(color=INK), margin=dict(l=10, r=10, t=40, b=10),
                      legend=dict(orientation="h", y=-0.18), **layout)
    fig.update_xaxes(gridcolor=GRID, zerolinecolor="#474747")
    fig.update_yaxes(gridcolor=GRID, zerolinecolor="#474747")
    return fig


def chart(fig):
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


st.title("🧭 Rotation Radar")
st.caption("Is money really rotating between Solana sectors, or is it one token and thin liquidity?")

if not (DATA / "meta.json").exists():
    st.warning("No data yet. Run `python fetch_data.py` first.")
    st.stop()
stamp = json.loads((DATA / "meta.json").read_text())["updated_at"]
tokens, hist = load(stamp)

with st.sidebar:
    st.header("Settings")
    window = st.radio("Window (days)", [7, 30], horizontal=True)
    with st.expander("Verdict thresholds"):
        t = {
            "rs_band": st.slider("Neutral band vs SOL (%)", 0, 10, int(config.RS_BAND * 100)) / 100,
            "min_breadth": st.slider("Min. breadth (%)", 0, 100, int(config.MIN_BREADTH * 100)) / 100,
            "max_top_share": st.slider("Max. top-token share of gains (%)", 0, 100,
                                       int(config.MAX_TOP_SHARE * 100)) / 100,
            "min_liq_ratio": st.slider("Min. liquidity / market cap (%)", 0.0, 10.0,
                                       config.MIN_LIQ_RATIO * 100, 0.5) / 100,
        }
    st.caption(f"Snapshot: {stamp}")

summary, tok, idx, cap_share, vol_share = metrics.analyse(tokens, hist, window, config.BENCHMARK, t)
sol_ret = idx["SOL"].iloc[-1] / idx["SOL"].iloc[0] - 1

k = st.columns(4)
k[0].metric(f"SOL, {window}d", f"{sol_ret:+.1%}")
k[1].metric("Strongest sector", summary.index[0], f"{summary.rs.iloc[0]:+.1%} vs SOL")
k[2].metric("Real rotations", int((summary.verdict == "Real rotation").sum()), help="Sectors passing every check")
k[3].metric("Solana tokens tracked", tok["symbol"].nunique())

cols = st.columns(3)
for n, (name, r) in enumerate(summary.iterrows()):
    icon, color, meaning = metrics.VERDICTS[r.verdict]
    cols[n % 3].markdown(
        f'<div class="card" style="--c:{color}"><div class="s">{name}</div>'
        f'<div class="v">{icon} {r.verdict}</div><div class="n">{r.rs:+.1%} <span class="s">vs SOL</span></div>'
        f'<div class="s">{meaning}</div></div>', unsafe_allow_html=True)

t_map, t_flow, t_sector, t_brief, t_method = st.tabs(
    ["Rotation map", "Trends", "Sector deep dive", "Brief", "Methodology"])

with t_map:
    fig = go.Figure()
    for name, r in summary.iterrows():
        fig.add_trace(go.Scatter(
            x=[r.rs], y=[r.momentum], mode="markers+text", text=[name], textposition="top center",
            name=name, marker=dict(size=18, color=COLORS[name], line=dict(width=2, color=SURFACE)),
            hovertemplate=f"<b>{name}</b><br>vs SOL %{{x:+.1%}}<br>momentum %{{y:+.1%}}<extra></extra>"))
    xm = max(summary.rs.abs().max() * 1.3, 0.02)
    ym = max(summary.momentum.abs().max() * 1.3, 0.02)
    for label, x, y in [("LEADING", 1, 1), ("WEAKENING", 1, -1), ("LAGGING", -1, -1), ("IMPROVING", -1, 1)]:
        fig.add_annotation(x=x * xm * .82, y=y * ym * .92, text=label, showarrow=False, font=dict(color=MUTED))
    fig.add_hline(y=0, line_color="#474747")
    fig.add_vline(x=0, line_color="#474747")
    fig.update_xaxes(range=[-xm, xm], tickformat="+.0%", title=f"Relative strength vs SOL ({window}d)")
    fig.update_yaxes(range=[-ym, ym], tickformat="+.0%", title="Momentum (change from previous window)")
    chart(style(fig, 520, showlegend=False))

with t_flow:
    fig = go.Figure()
    for c in idx.columns:
        fig.add_trace(go.Scatter(x=idx.index, y=idx[c], name=c, mode="lines",
                                 line=dict(width=2, color=COLORS.get(c, INK), dash="dot" if c == "SOL" else "solid")))
    chart(style(fig, title="Price index, start of window = 100", hovermode="x unified"))
    for col, (title, df) in zip(st.columns(2), [("Share of tracked market cap", cap_share),
                                               ("Share of tracked volume", vol_share)]):
        fig = go.Figure()
        for c in df.columns:
            fig.add_trace(go.Scatter(x=df.index, y=df[c], name=c, stackgroup="one",
                                     line=dict(width=1, color=SURFACE), fillcolor=COLORS[c]))
        fig.update_yaxes(tickformat=".0%", range=[0, 1])
        with col:
            chart(style(fig, title=title, hovermode="x unified"))

with t_sector:
    name = st.selectbox("Sector", summary.index)
    r = summary.loc[name]
    icon, _, meaning = metrics.VERDICTS[r.verdict]
    st.subheader(f"{icon} {name}: {r.verdict}")
    st.write(meaning)
    checks = [
        ("Beats SOL", f"{r.rs:+.1%}", r.rs > t["rs_band"]),
        ("Breadth", f"{r.breadth:.0%}", r.breadth >= t["min_breadth"]),
        ("Top-token share", f"{r.top_share:.0%}", r.top_share <= t["max_top_share"]),
        ("Volume share", f"{r.vol_share_delta * 100:+.1f} pp", r.vol_share_delta > 0),
        ("Liquidity / cap", f"{r.liq_ratio:.1%}", r.liq_ratio >= t["min_liq_ratio"]),
    ]
    for col, (label, value, ok) in zip(st.columns(5), checks):
        col.metric(f"{'✅' if ok else '❌'} {label}", value)
    sub = tok[tok.sector == name].sort_values("contribution")
    if sub.empty:
        st.info("No token has a full history for this window.")
    else:
        fig = go.Figure(go.Bar(
            x=sub.contribution, y=sub.symbol, orientation="h",
            marker_color=["#338ced" if v >= 0 else "#eb6263" for v in sub.contribution],
            hovertemplate="%{y}: %{x:+.2%}<extra></extra>"))
        fig.update_xaxes(tickformat="+.1%")
        chart(style(fig, max(300, 32 * len(sub)), title="Who moved the sector (weighted contribution)"))
        st.dataframe(
            sub.sort_values("weight", ascending=False).drop(columns="sector").assign(
                **{c: lambda d, c=c: d[c] * 100 for c in ["return", "vs_sol", "weight", "contribution"]}),
            hide_index=True, use_container_width=True,
            column_config={
                **{c: st.column_config.NumberColumn(format="%.1f%%")
                   for c in ["return", "vs_sol", "weight", "contribution"]},
                **{c: st.column_config.NumberColumn(format="$%d") for c in ["liquidity_usd", "dex_volume_24h"]},
            })

with t_brief:
    text = metrics.brief(summary, window, stamp[:10])
    st.code(text, language=None, wrap_lines=True)
    a, b = st.columns(2)
    a.download_button("Download brief", text, f"rotation_brief_{stamp[:10]}.txt")
    lead = summary.iloc[0]
    post = (f"Solana sector rotation ({window}d): {summary.index[0]} {lead.rs:+.1%} vs SOL. "
            f"Verdict: {lead.verdict}. Data: CoinGecko @coingecko_api @superteam")
    b.link_button("Share on X", "https://twitter.com/intent/tweet?text=" + quote(post))

with t_method:
    st.markdown(f"""
**Universe.** Tokens in each CoinGecko category that have a Solana mint, are deployed on at most
{config.MAX_PLATFORMS} chains and have at least ${config.MIN_LIQUIDITY_USD:,} of Solana DEX liquidity.
Top {config.TOKENS_PER_SECTOR} by market cap. Stablecoins, wrapped and liquid-staking tokens are excluded.

**Price index.** Cap-weighted daily returns using the previous day's market cap, so new supply does not count as inflow.

**Signals.** Relative strength vs SOL; momentum (change in relative strength); breadth (tokens beating SOL);
top-token share of weighted gains; change in volume share; Solana DEX liquidity divided by market cap.

**Limits.** The basket is today's membership applied to past prices (survivorship bias). A token can sit in several
sectors. Market cap and volume are global, not Solana-only. Liquidity is a current snapshot.
Price moves are not measured money flows, and verdict thresholds are heuristics.
""")

st.divider()
st.caption("Data provided by [CoinGecko](https://www.coingecko.com/en/api) · Not financial advice")
