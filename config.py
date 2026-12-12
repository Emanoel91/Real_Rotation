"""All tunable settings live here."""
SECTORS = {  # label -> CoinGecko category id
    "AI": "artificial-intelligence",
    "DePIN": "depin",
    "RWA": "real-world-assets-rwa",
    "Payments": "payment-solutions",
    "DeFi": "decentralized-finance-defi",
    "Meme": "meme-token",
}
# Categories whose members are never part of a sector basket
EXCLUDE_CATEGORIES = ["stablecoins", "wrapped-tokens", "liquid-staking-tokens"]
BENCHMARK = "solana"
TOKENS_PER_SECTOR = 12
MAX_PLATFORMS = 3        # drops widely bridged assets that are not really Solana projects
MIN_LIQUIDITY_USD = 50_000  # minimum Solana DEX liquidity to enter a basket
HISTORY_DAYS = 90

# Default verdict thresholds (adjustable in the app sidebar)
RS_BAND = 0.02           # +/- relative strength treated as neutral
MIN_BREADTH = 0.40       # share of tokens that must beat SOL
MAX_TOP_SHARE = 0.50     # max share of gains from a single token
MIN_LIQ_RATIO = 0.02     # Solana DEX liquidity / basket market cap
