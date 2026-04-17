"""
WorldCommander — 6-continent strategic intelligence map.
Provides market intelligence, timezone windows, and asset priorities per continent.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List

# ─── Continental Intel Profiles ───────────────────────────────────────────────

@dataclass
class ContinentProfile:
    name: str
    focus: List[str]
    currencies: List[str]
    key_markets: List[str]
    market_hours_utc: str
    prime_sectors: List[str]
    risk_level: str        # LOW / MEDIUM / HIGH / EXTREME
    regulatory_notes: str
    top_opportunities: List[str]


CONTINENTAL_MAP: Dict[str, ContinentProfile] = {
    "NORTH_AMERICA": ContinentProfile(
        name="North America",
        focus=["Tech", "Finance", "E-commerce", "AI/ML", "Energy"],
        currencies=["USD", "CAD", "MXN"],
        key_markets=["NYSE", "NASDAQ", "TSX", "CME"],
        market_hours_utc="13:30–20:00",
        prime_sectors=["SaaS", "Semiconductors", "Defense", "Biotech"],
        risk_level="MEDIUM",
        regulatory_notes="SEC oversight, FINRA rules, Dodd-Frank compliance required.",
        top_opportunities=[
            "AI infrastructure plays (NVDA supply chain)",
            "Short-term options on earnings volatility",
            "SaaS ARR-growth momentum stocks",
            "Energy transition infrastructure",
        ],
    ),
    "EUROPE": ContinentProfile(
        name="Europe",
        focus=["FinTech", "SaaS", "Crypto", "Green Energy", "Luxury"],
        currencies=["EUR", "GBP", "CHF", "SEK"],
        key_markets=["LSE", "Euronext", "XETRA", "SIX"],
        market_hours_utc="07:00–15:30",
        prime_sectors=["Luxury Goods", "Industrials", "Banking", "Renewables"],
        risk_level="MEDIUM",
        regulatory_notes="MiFID II, GDPR, ESMA oversight. Crypto: MiCA framework active.",
        top_opportunities=[
            "DAX momentum plays post-ECB",
            "EUR/USD carry trade windows",
            "Green bond issuance arbitrage",
            "UK mid-cap post-Brexit recovery",
        ],
    ),
    "ASIA_PACIFIC": ContinentProfile(
        name="Asia Pacific",
        focus=["Manufacturing", "Tech Hardware", "Crypto", "E-commerce", "Gaming"],
        currencies=["JPY", "CNY", "KRW", "AUD", "SGD", "HKD"],
        key_markets=["TSE", "SSE", "SZSE", "HSI", "ASX", "SGX", "KRX"],
        market_hours_utc="00:00–08:00",
        prime_sectors=["Semiconductors", "EVs", "Mobile Gaming", "Logistics"],
        risk_level="HIGH",
        regulatory_notes="PBOC interventions, capital controls in CN, FSA Japan oversight.",
        top_opportunities=[
            "Taiwan Strait risk premium plays",
            "South Korean chip export waves",
            "Australia resources & lithium",
            "Singapore DeFi corridor",
        ],
    ),
    "MIDDLE_EAST": ContinentProfile(
        name="Middle East & North Africa",
        focus=["Oil & Gas", "Sovereign Wealth", "Real Estate", "Crypto", "AI"],
        currencies=["SAR", "AED", "QAR", "ILS"],
        key_markets=["Tadawul", "ADX", "DFM", "TASE"],
        market_hours_utc="06:00–13:00",
        prime_sectors=["Energy", "Construction", "Fintech", "Defence"],
        risk_level="HIGH",
        regulatory_notes="Vision 2030 incentives in KSA. UAE free zones. Geopolitical premium.",
        top_opportunities=[
            "Saudi Aramco derivatives on oil spike",
            "UAE real estate tokenization",
            "Defense contractor procurement cycles",
            "Crypto OTC desks (AED corridor)",
        ],
    ),
    "AFRICA": ContinentProfile(
        name="Africa",
        focus=["Mobile Money", "Agriculture", "Mining", "Telecom", "Crypto"],
        currencies=["ZAR", "NGN", "KES", "EGP", "GHS"],
        key_markets=["JSE", "NGX", "NSE-KE", "EGX"],
        market_hours_utc="07:00–15:00",
        prime_sectors=["Fintech", "Agritech", "Critical Minerals", "Telco"],
        risk_level="EXTREME",
        regulatory_notes="Currency devaluation risk high. Mobile money regulations vary by country.",
        top_opportunities=[
            "Critical minerals (cobalt, lithium, manganese) futures",
            "Mobile money platform equity stakes",
            "JSE gold/platinum miners on USD strength",
            "Agritech B2B SaaS (highest CAGR globally)",
        ],
    ),
    "SOUTH_AMERICA": ContinentProfile(
        name="South America",
        focus=["Commodities", "Fintech", "Agriculture", "Energy", "Crypto"],
        currencies=["BRL", "ARS", "CLP", "COP", "PEN"],
        key_markets=["B3", "BVC", "BVL", "SSE-Santiago"],
        market_hours_utc="13:00–20:00",
        prime_sectors=["Agribusiness", "Copper/Lithium", "Fintech", "E-commerce"],
        risk_level="HIGH",
        regulatory_notes="Argentina FX controls extreme. Brazil high interest carry. Chile stable.",
        top_opportunities=[
            "Brazilian real carry trade windows",
            "Chilean copper futures on EV demand",
            "Brazil agri-exports spike on weather events",
            "Nubank-style neobank expansion plays",
        ],
    ),
}

# ─── Commander Functions ──────────────────────────────────────────────────────

def get_continent_profile(continent: str) -> ContinentProfile | None:
    return CONTINENTAL_MAP.get(continent.upper().replace(" ", "_"))


def get_active_markets() -> List[str]:
    """Returns list of currently active continent keys based on UTC hour."""
    import datetime
    utc_hour = datetime.datetime.utcnow().hour
    active = []
    windows = {
        "ASIA_PACIFIC": (0, 8),
        "MIDDLE_EAST": (6, 13),
        "EUROPE": (7, 15),
        "AFRICA": (7, 15),
        "NORTH_AMERICA": (13, 20),
        "SOUTH_AMERICA": (13, 20),
    }
    for continent, (start, end) in windows.items():
        if start <= utc_hour < end:
            active.append(continent)
    return active or ["GLOBAL"]


def get_priority_continent() -> str:
    """Returns highest-priority active continent."""
    active = get_active_markets()
    priority_order = [
        "NORTH_AMERICA", "ASIA_PACIFIC", "EUROPE",
        "MIDDLE_EAST", "SOUTH_AMERICA", "AFRICA",
    ]
    for c in priority_order:
        if c in active:
            return c
    return "NORTH_AMERICA"


def build_deployment_briefing(continent: str) -> str:
    profile = get_continent_profile(continent)
    if not profile:
        return f"No profile found for {continent}"
    return (
        f"=== HERMES DEPLOYMENT BRIEFING: {profile.name.upper()} ===\n"
        f"Focus: {', '.join(profile.focus)}\n"
        f"Markets: {', '.join(profile.key_markets)} | Hours (UTC): {profile.market_hours_utc}\n"
        f"Currencies: {', '.join(profile.currencies)}\n"
        f"Risk Level: {profile.risk_level}\n"
        f"Prime Sectors: {', '.join(profile.prime_sectors)}\n"
        f"Top Opportunities:\n"
        + "\n".join(f"  • {op}" for op in profile.top_opportunities)
        + f"\nRegulatory: {profile.regulatory_notes}"
    )
