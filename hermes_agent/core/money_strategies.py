"""
MoneyStrategies — Core revenue generation modules.
Lead generation · Trading signals · Content factory · Arbitrage scanner
All tools are legitimate business intelligence operations.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class Lead:
    name: str
    company: str
    niche: str
    email: str = ""
    linkedin: str = ""
    score: int = 0
    continent: str = "GLOBAL"
    ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


@dataclass
class TradingSignal:
    symbol: str
    direction: str        # BUY / SELL / HOLD
    confidence: float
    price: float
    entry: float
    stop_loss: float
    take_profit: float
    rsi: float
    ema_cross: str        # BULLISH / BEARISH / NEUTRAL
    source: str = "Hermes-TA"
    ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


@dataclass
class ContentPiece:
    topic: str
    format: str
    body: str
    cta: str
    platform: str
    estimated_reach: int = 0
    ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


# ─── Lead Generation ─────────────────────────────────────────────────────────

class LeadEngine:
    """B2B lead discovery and scoring pipeline."""

    HIGH_VALUE_NICHES = [
        "SaaS founders", "eCommerce brands", "real estate agencies",
        "digital marketing agencies", "fintech startups", "healthcare tech",
        "logistics companies", "recruiting firms", "law firms",
        "accounting practices", "insurance brokers",
    ]

    CONTINENT_TARGETS = {
        "NORTH_AMERICA": ["SaaS", "eCommerce", "fintech", "real estate"],
        "EUROPE": ["SaaS", "fintech", "sustainability tech", "logistics"],
        "ASIA_PACIFIC": ["manufacturing", "eCommerce", "mobile gaming", "logistics"],
        "MIDDLE_EAST": ["real estate", "construction", "oil & gas services", "fintech"],
        "AFRICA": ["mobile money", "agritech", "telecom", "logistics"],
        "SOUTH_AMERICA": ["agribusiness", "fintech", "eCommerce", "mining"],
    }

    def get_target_niches(self, continent: str) -> list[str]:
        return self.CONTINENT_TARGETS.get(continent, self.HIGH_VALUE_NICHES[:4])

    def score_lead(self, lead: Lead) -> int:
        score = 50
        if lead.email:
            score += 20
        if lead.linkedin:
            score += 15
        if lead.niche in ["SaaS founders", "fintech startups"]:
            score += 15
        return min(100, score)

    def build_outreach_sequence(self, lead: Lead, product: str) -> list[str]:
        """Generate a 3-email cold outreach sequence for a lead."""
        sequences = [
            f"Subject: Quick question about {lead.company}'s growth\n"
            f"Hi {lead.name.split()[0]},\n\n"
            f"I noticed {lead.company} is scaling in the {lead.niche} space. "
            f"We help similar companies achieve [result] in [timeframe].\n\n"
            f"Worth a 15-min call? [Calendly link]\n\nBest,\nHermes Team",

            f"Subject: Re: {lead.company} + {product}\n"
            f"Following up — did you get a chance to see my last message?\n\n"
            f"Here's a quick case study: [Link]\n\n"
            f"Open to a quick chat this week?",

            f"Subject: Last one from me\n"
            f"Hi {lead.name.split()[0]}, I'll keep this brief.\n\n"
            f"If growing {lead.company} is a priority, I'd love to show you "
            f"exactly how we can help. If not, no worries at all.\n\n"
            f"Just reply 'not now' and I won't follow up.",
        ]
        return sequences


# ─── Trading Signal Engine ────────────────────────────────────────────────────

class SignalEngine:
    """Technical analysis signal generator with risk management."""

    WATCHLIST = {
        "NORTH_AMERICA": ["SPY", "QQQ", "AAPL", "NVDA", "MSFT", "TSLA", "BTC-USD"],
        "EUROPE": ["EWG", "EWU", "FEZ", "EURL", "BTC-USD", "ETH-USD"],
        "ASIA_PACIFIC": ["EWT", "EWJ", "KWEB", "FXI", "BTC-USD"],
        "MIDDLE_EAST": ["KSA", "UAE", "GLD", "OIL"],
        "AFRICA": ["EZA", "GLD", "OIL", "BTC-USD"],
        "SOUTH_AMERICA": ["EWZ", "ECH", "BTC-USD", "SLV"],
        "GLOBAL": ["SPY", "BTC-USD", "GLD", "DX-Y.NYB"],
    }

    def get_watchlist(self, continent: str) -> list[str]:
        return self.WATCHLIST.get(continent, self.WATCHLIST["GLOBAL"])

    def compute_signal(self, symbol: str, df: Any) -> TradingSignal | None:
        """Compute signal from OHLCV dataframe (yfinance format)."""
        try:
            close = df["Close"].squeeze()
            if len(close) < 21:
                return None

            ema9 = float(close.ewm(span=9).mean().iloc[-1])
            ema21 = float(close.ewm(span=21).mean().iloc[-1])
            price = float(close.iloc[-1])
            atr = float((df["High"] - df["Low"]).rolling(14).mean().iloc[-1])

            delta = close.diff()
            gain = delta.clip(lower=0).rolling(14).mean()
            loss = (-delta.clip(upper=0)).rolling(14).mean()
            rsi = float((100 - (100 / (1 + gain / loss.replace(0, float("nan"))))).iloc[-1])

            if ema9 > ema21 and rsi < 70:
                direction, conf = "BUY", min(92.0, 55 + (70 - rsi) * 0.5)
                cross = "BULLISH"
            elif ema9 < ema21 and rsi > 30:
                direction, conf = "SELL", min(92.0, 55 + (rsi - 30) * 0.5)
                cross = "BEARISH"
            else:
                direction, conf, cross = "HOLD", 52.0, "NEUTRAL"

            return TradingSignal(
                symbol=symbol,
                direction=direction,
                confidence=conf,
                price=price,
                entry=price,
                stop_loss=round(price - atr * 1.5, 4) if direction == "BUY" else round(price + atr * 1.5, 4),
                take_profit=round(price + atr * 3.0, 4) if direction == "BUY" else round(price - atr * 3.0, 4),
                rsi=rsi,
                ema_cross=cross,
            )
        except Exception as exc:
            logger.error("Signal compute error [%s]: %s", symbol, exc)
            return None

    def scan_watchlist(self, continent: str) -> list[TradingSignal]:
        """Scan the continent watchlist and return all signals."""
        try:
            import yfinance as yf
            signals = []
            symbols = self.get_watchlist(continent)
            for sym in symbols:
                df = yf.download(sym, period="30d", interval="1d", progress=False)
                if df.empty:
                    continue
                sig = self.compute_signal(sym, df)
                if sig:
                    signals.append(sig)
            return sorted(signals, key=lambda s: s.confidence, reverse=True)
        except Exception as exc:
            logger.error("Watchlist scan error: %s", exc)
            return []


# ─── Content Factory ─────────────────────────────────────────────────────────

class ContentFactory:
    """High-converting content generation for multiple platforms."""

    FORMATS = {
        "linkedin_post": {
            "instructions": "Write a viral LinkedIn post: strong hook (first line = scroll-stopper), 3-5 value points, end with a question CTA. 150-200 words.",
            "max_chars": 3000,
        },
        "cold_email": {
            "instructions": "Write a high open-rate cold email. Subject line + 3 paragraph body. Pain → solution → social proof → CTA. Under 120 words.",
            "max_chars": 500,
        },
        "twitter_thread": {
            "instructions": "Write a 5-tweet thread. Tweet 1 = bold claim, tweets 2-4 = value/evidence, tweet 5 = CTA + follow. Each tweet under 280 chars.",
            "max_chars": 1500,
        },
        "ad_copy": {
            "instructions": "Write Facebook/Google ad: Headline (30 chars) + Primary text (125 chars) + Description (30 chars). Make it curiosity-driven.",
            "max_chars": 300,
        },
        "seo_outline": {
            "instructions": "Create an SEO-optimized article outline: title, meta description, H2/H3 sections with key points. Target top 10 Google ranking.",
            "max_chars": 1000,
        },
    }

    def generate(self, llm: Any, topic: str, format: str = "linkedin_post") -> ContentPiece:
        from langchain_core.messages import HumanMessage
        spec = self.FORMATS.get(format, self.FORMATS["linkedin_post"])
        prompt = f"{spec['instructions']}\nTopic: {topic}"
        try:
            response = llm.invoke([HumanMessage(content=prompt)])
            body = response.content[:spec["max_chars"]]
            cta = self._extract_cta(body)
            return ContentPiece(
                topic=topic,
                format=format,
                body=body,
                cta=cta,
                platform=self._platform_from_format(format),
                estimated_reach=self._estimate_reach(format),
            )
        except Exception as exc:
            logger.error("Content generation error: %s", exc)
            return ContentPiece(topic=topic, format=format, body="", cta="", platform="")

    def _extract_cta(self, text: str) -> str:
        for line in reversed(text.split("\n")):
            if any(kw in line.lower() for kw in ["click", "book", "dm", "comment", "follow", "link", "call", "get"]):
                return line.strip()[:100]
        return "Reach out to learn more."

    def _platform_from_format(self, format: str) -> str:
        mapping = {
            "linkedin_post": "LinkedIn",
            "cold_email": "Email",
            "twitter_thread": "Twitter/X",
            "ad_copy": "Meta/Google Ads",
            "seo_outline": "Blog/SEO",
        }
        return mapping.get(format, "Multi-platform")

    def _estimate_reach(self, format: str) -> int:
        reach = {
            "linkedin_post": 2500,
            "cold_email": 100,
            "twitter_thread": 1500,
            "ad_copy": 10000,
            "seo_outline": 5000,
        }
        return reach.get(format, 1000)


# ─── Arbitrage Scanner ────────────────────────────────────────────────────────

class ArbitrageScanner:
    """Scans for price discrepancies and arbitrage windows."""

    CRYPTO_PAIRS = ["BTC-USD", "ETH-USD", "SOL-USD", "BNB-USD"]

    def scan_crypto_spread(self) -> list[dict]:
        """Compare crypto prices and identify potential spread opportunities."""
        try:
            import yfinance as yf
            opportunities = []
            for pair in self.CRYPTO_PAIRS:
                ticker = yf.Ticker(pair)
                hist = ticker.history(period="1d", interval="5m")
                if hist.empty or len(hist) < 10:
                    continue
                high = float(hist["High"].max())
                low = float(hist["Low"].min())
                spread_pct = ((high - low) / low) * 100
                if spread_pct > 0.5:
                    opportunities.append({
                        "pair": pair,
                        "high": round(high, 4),
                        "low": round(low, 4),
                        "spread_pct": round(spread_pct, 2),
                        "opportunity": "INTRADAY_SWING" if spread_pct > 2 else "SCALP",
                    })
            return sorted(opportunities, key=lambda x: x["spread_pct"], reverse=True)
        except Exception as exc:
            logger.error("Arbitrage scan error: %s", exc)
            return []

    def affiliate_opportunity_scan(self, niche: str) -> dict:
        """Identify high-commission affiliate programs for a niche."""
        # Curated high-commission affiliate programs by niche
        programs = {
            "SaaS": [
                {"name": "HubSpot", "commission": "30% recurring", "cookie": "90 days"},
                {"name": "Shopify", "commission": "$150 per sale", "cookie": "30 days"},
                {"name": "ClickFunnels", "commission": "40% recurring", "cookie": "30 days"},
            ],
            "fintech": [
                {"name": "Coinbase", "commission": "$10 per referral", "cookie": "30 days"},
                {"name": "Robinhood", "commission": "free stock referral", "cookie": "N/A"},
            ],
            "real estate": [
                {"name": "Buildium", "commission": "25% recurring", "cookie": "45 days"},
                {"name": "Cozy", "commission": "$25 per landlord", "cookie": "30 days"},
            ],
        }
        matched = []
        for key, progs in programs.items():
            if key.lower() in niche.lower():
                matched.extend(progs)
        return {
            "niche": niche,
            "programs": matched or [{"name": "Amazon Associates", "commission": "up to 10%", "cookie": "24 hours"}],
            "best_pick": matched[0] if matched else None,
        }
