"""
Hermes Permanent Memory — Supabase (structured) + Pinecone (semantic) + Qdrant (fallback)
Provides cross-session, cross-continent persistent swarm intelligence.
"""
from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger(__name__)


class HermesMemory:
    """Hybrid memory: Supabase for structured data, Pinecone/Qdrant for semantic search."""

    def __init__(
        self,
        supabase_url: str,
        supabase_key: str,
        pinecone_api_key: str,
        pinecone_index: str,
        qdrant_url: str = "",
        qdrant_key: str = "",
        ollama_base_url: str = "http://localhost:11434",
        embed_model: str = "nomic-embed-text",
    ) -> None:
        self._supabase_url = supabase_url
        self._supabase_key = supabase_key
        self._pinecone_api_key = pinecone_api_key
        self._pinecone_index_name = pinecone_index
        self._qdrant_url = qdrant_url
        self._qdrant_key = qdrant_key
        self._ollama_url = ollama_base_url
        self._embed_model = embed_model

        self._supabase = None
        self._pinecone_index = None
        self._qdrant = None
        self._use_qdrant = False

    def init(self) -> None:
        """Connect to all memory backends."""
        self._init_supabase()
        self._init_vector()

    # ── Supabase ──────────────────────────────────────────────────────────────

    def _init_supabase(self) -> None:
        if not self._supabase_url or not self._supabase_key:
            logger.warning("Supabase credentials missing — structured memory disabled.")
            return
        try:
            from supabase import create_client
            self._supabase = create_client(self._supabase_url, self._supabase_key)
            logger.info("Supabase connected.")
        except Exception as exc:
            logger.error("Supabase init failed: %s", exc)

    # ── Vector DB ─────────────────────────────────────────────────────────────

    def _init_vector(self) -> None:
        # Try Pinecone first
        if self._pinecone_api_key:
            try:
                from pinecone import Pinecone
                pc = Pinecone(api_key=self._pinecone_api_key)
                self._pinecone_index = pc.Index(self._pinecone_index_name)
                logger.info("Pinecone connected: %s", self._pinecone_index_name)
                return
            except Exception as exc:
                logger.warning("Pinecone failed (%s), trying Qdrant...", exc)

        # Fallback: Qdrant
        if self._qdrant_url:
            try:
                from qdrant_client import QdrantClient
                kwargs: dict[str, Any] = {"url": self._qdrant_url}
                if self._qdrant_key:
                    kwargs["api_key"] = self._qdrant_key
                self._qdrant = QdrantClient(**kwargs)
                self._use_qdrant = True
                self._ensure_qdrant_collection()
                logger.info("Qdrant connected: %s", self._qdrant_url)
            except Exception as exc:
                logger.error("Qdrant init failed: %s", exc)

    def _ensure_qdrant_collection(self) -> None:
        try:
            from qdrant_client.models import Distance, VectorParams
            self._qdrant.recreate_collection(
                collection_name="hermes_memory",
                vectors_config=VectorParams(size=768, distance=Distance.COSINE),
                on_disk_payload=True,
            )
        except Exception:
            pass  # Collection may already exist

    # ── Embedding ─────────────────────────────────────────────────────────────

    def _embed(self, text: str) -> list[float]:
        try:
            import requests
            resp = requests.post(
                f"{self._ollama_url}/api/embeddings",
                json={"model": self._embed_model, "prompt": text[:2000]},
                timeout=30,
            )
            return resp.json().get("embedding", [])
        except Exception as exc:
            logger.error("Embedding error: %s", exc)
            return []

    # ── Public API ────────────────────────────────────────────────────────────

    def store_cycle(
        self,
        cycle: int,
        profit: float,
        continent: str,
        intel: str,
        signals: list[str],
        leads: list[str],
    ) -> None:
        """Persist a completed swarm cycle to both Supabase and vector DB."""
        ts = datetime.now(timezone.utc).isoformat()
        record = {
            "cycle": cycle,
            "profit": profit,
            "continent": continent,
            "intel_summary": intel[:2000],
            "signals_count": len(signals),
            "leads_count": len(leads),
            "timestamp": ts,
        }

        # Supabase
        if self._supabase:
            try:
                self._supabase.table("swarm_cycles").insert(record).execute()
            except Exception as exc:
                logger.error("Supabase insert error: %s", exc)

        # Vector store
        doc_id = hashlib.md5(f"{cycle}-{ts}".encode()).hexdigest()
        self._upsert_vector(doc_id, intel, record)

    def store_intel(self, key: str, value: str, tags: list[str] | None = None) -> None:
        """Store a named insight to long-term memory."""
        doc_id = hashlib.md5(key.encode()).hexdigest()
        meta = {"key": key, "tags": tags or [], "ts": datetime.now(timezone.utc).isoformat()}
        self._upsert_vector(doc_id, value, meta)

        if self._supabase:
            try:
                self._supabase.table("intel").upsert({
                    "id": doc_id, "key": key, "value": value[:2000],
                    "tags": tags or [], "timestamp": meta["ts"],
                }).execute()
            except Exception as exc:
                logger.error("Supabase intel upsert: %s", exc)

    def recall(self, query: str, k: int = 5) -> list[str]:
        """Semantic search across swarm memory."""
        embedding = self._embed(query)
        if not embedding:
            return []

        results = []
        try:
            if self._pinecone_index:
                resp = self._pinecone_index.query(
                    vector=embedding, top_k=k, include_metadata=True
                )
                for match in resp.get("matches", []):
                    meta = match.get("metadata", {})
                    results.append(meta.get("text", str(meta))[:300])

            elif self._qdrant:
                from qdrant_client.models import ScoredPoint
                hits = self._qdrant.search(
                    collection_name="hermes_memory",
                    query_vector=embedding,
                    limit=k,
                )
                for hit in hits:
                    results.append(str(hit.payload)[:300])
        except Exception as exc:
            logger.error("Recall error: %s", exc)

        return results

    def get_profit_history(self, limit: int = 50) -> list[dict]:
        """Fetch recent profit history from Supabase."""
        if not self._supabase:
            return []
        try:
            resp = (
                self._supabase.table("swarm_cycles")
                .select("cycle,profit,continent,timestamp")
                .order("timestamp", desc=True)
                .limit(limit)
                .execute()
            )
            return resp.data or []
        except Exception as exc:
            logger.error("Profit history error: %s", exc)
            return []

    def get_top_signals(self, limit: int = 20) -> list[dict]:
        """Fetch most recent trading signals from Supabase."""
        if not self._supabase:
            return []
        try:
            resp = (
                self._supabase.table("signals")
                .select("*")
                .order("timestamp", desc=True)
                .limit(limit)
                .execute()
            )
            return resp.data or []
        except Exception as exc:
            logger.error("Signals fetch error: %s", exc)
            return []

    # ── Private ───────────────────────────────────────────────────────────────

    def _upsert_vector(self, doc_id: str, text: str, metadata: dict) -> None:
        embedding = self._embed(text)
        if not embedding:
            return
        metadata["text"] = text[:500]

        try:
            if self._pinecone_index:
                self._pinecone_index.upsert(
                    vectors=[{"id": doc_id, "values": embedding, "metadata": metadata}]
                )
            elif self._qdrant:
                from qdrant_client.models import PointStruct
                self._qdrant.upsert(
                    collection_name="hermes_memory",
                    points=[PointStruct(id=doc_id, vector=embedding, payload=metadata)],
                )
        except Exception as exc:
            logger.error("Vector upsert error: %s", exc)

    def health_check(self) -> dict:
        return {
            "supabase": self._supabase is not None,
            "pinecone": self._pinecone_index is not None,
            "qdrant": self._qdrant is not None,
            "embed_model": self._embed_model,
        }
