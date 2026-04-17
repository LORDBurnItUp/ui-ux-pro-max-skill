"""
Firebase Real-Time Dashboard Sync
Pushes swarm state, profit, signals, and intel feed to Firebase RTDB.
The HTML dashboard reads from these paths live.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger(__name__)

_firebase_initialized = False


class FirebaseDashboard:
    def __init__(
        self,
        service_account_path: str,
        database_url: str,
    ) -> None:
        self._sa_path = service_account_path
        self._db_url = database_url
        self._db = None
        self._ref = None

    def init(self) -> bool:
        global _firebase_initialized
        if not self._db_url or not self._sa_path:
            logger.warning("Firebase credentials missing — dashboard sync disabled.")
            return False
        try:
            import firebase_admin
            from firebase_admin import credentials, db

            if not _firebase_initialized:
                cred = credentials.Certificate(self._sa_path)
                firebase_admin.initialize_app(cred, {"databaseURL": self._db_url})
                _firebase_initialized = True

            self._db = db
            self._ref = db.reference("hermes")
            logger.info("Firebase connected: %s", self._db_url)
            return True
        except Exception as exc:
            logger.error("Firebase init failed: %s", exc)
            return False

    # ── Sync methods ──────────────────────────────────────────────────────────

    def sync_swarm_state(
        self,
        cycle: int,
        profit: float,
        continent: str,
        agents_active: list[str],
        intel: str,
    ) -> None:
        if not self._ref:
            return
        try:
            self._ref.child("status").set({
                "cycle": cycle,
                "profit": round(profit, 2),
                "continent": continent,
                "agents_active": agents_active,
                "intel_preview": intel[:300] if intel else "",
                "last_updated": datetime.now(timezone.utc).isoformat(),
                "uptime_since": _boot_time(),
            })
        except Exception as exc:
            logger.error("Firebase sync_swarm_state error: %s", exc)

    def push_intel(self, source: str, content: str) -> None:
        if not self._ref:
            return
        try:
            self._ref.child("intel_feed").push({
                "source": source,
                "content": content[:500],
                "ts": datetime.now(timezone.utc).isoformat(),
            })
        except Exception as exc:
            logger.error("Firebase push_intel error: %s", exc)

    def push_signal(self, symbol: str, direction: str, confidence: float, price: float) -> None:
        if not self._ref:
            return
        try:
            self._ref.child("signals").push({
                "symbol": symbol,
                "direction": direction,
                "confidence": round(confidence, 1),
                "price": round(price, 4),
                "ts": datetime.now(timezone.utc).isoformat(),
            })
        except Exception as exc:
            logger.error("Firebase push_signal error: %s", exc)

    def push_lead(self, name: str, company: str, niche: str, score: int) -> None:
        if not self._ref:
            return
        try:
            self._ref.child("leads").push({
                "name": name,
                "company": company,
                "niche": niche,
                "score": score,
                "ts": datetime.now(timezone.utc).isoformat(),
            })
        except Exception as exc:
            logger.error("Firebase push_lead error: %s", exc)

    def update_profit_chart(self, cycle: int, profit: float) -> None:
        if not self._ref:
            return
        try:
            self._ref.child("profit_history").child(str(cycle)).set({
                "profit": round(profit, 2),
                "ts": datetime.now(timezone.utc).isoformat(),
            })
        except Exception as exc:
            logger.error("Firebase profit_chart error: %s", exc)

    def set_agent_status(self, agent_name: str, status: str, last_action: str = "") -> None:
        if not self._ref:
            return
        try:
            self._ref.child("agents").child(agent_name.lower()).set({
                "status": status,          # active / idle / error
                "last_action": last_action[:200],
                "ts": datetime.now(timezone.utc).isoformat(),
            })
        except Exception as exc:
            logger.error("Firebase set_agent_status error: %s", exc)

    def health_check(self) -> dict:
        return {
            "connected": self._ref is not None,
            "database_url": self._db_url,
        }


# ── Helpers ───────────────────────────────────────────────────────────────────

_boot_ts: str | None = None

def _boot_time() -> str:
    global _boot_ts
    if not _boot_ts:
        _boot_ts = datetime.now(timezone.utc).isoformat()
    return _boot_ts
