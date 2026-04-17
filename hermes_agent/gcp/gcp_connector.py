"""
GCP Connector — Vertex AI, Cloud Run, BigQuery integration.
Connects Hermes to Google Cloud for storage, model inference fallback, and deployment.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any

logger = logging.getLogger(__name__)


class GCPConnector:
    def __init__(self, project_id: str, region: str = "us-central1") -> None:
        self.project_id = project_id
        self.region = region
        self._bq_client = None
        self._run_client = None
        self._initialized = False

    def init(self) -> None:
        """Lazy-initialize GCP clients (avoids import errors when GCP not configured)."""
        try:
            from google.cloud import bigquery
            from google.cloud.run_v2 import ServicesClient
            import google.cloud.aiplatform as aiplatform

            aiplatform.init(project=self.project_id, location=self.region)
            self._bq_client = bigquery.Client(project=self.project_id)
            self._run_client = ServicesClient()
            self._initialized = True
            logger.info("GCP initialized: project=%s region=%s", self.project_id, self.region)
        except ImportError:
            logger.warning("GCP SDK not installed. Run: pip install google-cloud-aiplatform google-cloud-bigquery google-cloud-run")
        except Exception as exc:
            logger.error("GCP init failed: %s", exc)

    # ── BigQuery — Swarm Memory ───────────────────────────────────────────────

    def log_swarm_cycle(
        self,
        cycle: int,
        profit: float,
        continent: str,
        intel: str,
        messages: list[str],
    ) -> None:
        """Persist swarm cycle data to BigQuery for long-term memory."""
        if not self._initialized or not self._bq_client:
            logger.debug("GCP not initialized; skipping BigQuery log.")
            return

        table_id = f"{self.project_id}.hermes.swarm_cycles"
        row = {
            "cycle": cycle,
            "profit": profit,
            "continent": continent,
            "intel_summary": intel[:2000],
            "message_count": len(messages),
            "timestamp": datetime.utcnow().isoformat(),
        }
        errors = self._bq_client.insert_rows_json(table_id, [row])
        if errors:
            logger.error("BigQuery insert errors: %s", errors)
        else:
            logger.debug("Logged cycle %d to BigQuery.", cycle)

    def create_swarm_table(self) -> None:
        """Create the BigQuery dataset and table if they don't exist."""
        if not self._initialized or not self._bq_client:
            return
        from google.cloud import bigquery

        dataset_id = f"{self.project_id}.hermes"
        try:
            self._bq_client.create_dataset(dataset_id, exists_ok=True)
        except Exception as exc:
            logger.error("Dataset create error: %s", exc)
            return

        schema = [
            bigquery.SchemaField("cycle", "INTEGER"),
            bigquery.SchemaField("profit", "FLOAT"),
            bigquery.SchemaField("continent", "STRING"),
            bigquery.SchemaField("intel_summary", "STRING"),
            bigquery.SchemaField("message_count", "INTEGER"),
            bigquery.SchemaField("timestamp", "TIMESTAMP"),
        ]
        table_ref = self._bq_client.dataset("hermes").table("swarm_cycles")
        table = bigquery.Table(table_ref, schema=schema)
        self._bq_client.create_table(table, exists_ok=True)
        logger.info("BigQuery table hermes.swarm_cycles ready.")

    # ── Vertex AI — Fallback Inference ────────────────────────────────────────

    def vertex_generate(self, prompt: str, model: str = "gemini-1.5-flash") -> str:
        """Fallback inference via Vertex AI when Ollama is unavailable."""
        if not self._initialized:
            return "GCP not initialized."
        try:
            from vertexai.generative_models import GenerativeModel
            vertex_model = GenerativeModel(model)
            response = vertex_model.generate_content(prompt)
            return response.text
        except Exception as exc:
            logger.error("Vertex AI error: %s", exc)
            return f"Vertex AI error: {exc}"

    # ── Cloud Run — Deploy Hermes ─────────────────────────────────────────────

    def deploy_to_cloud_run(
        self,
        image_url: str,
        service_name: str = "hermes-agent",
        env_vars: dict[str, str] | None = None,
    ) -> str:
        """Deploy Hermes Docker image to Cloud Run."""
        if not self._initialized or not self._run_client:
            return "GCP not initialized."
        try:
            from google.cloud.run_v2 import Service, Container, ResourceRequirements
            from google.protobuf import field_mask_pb2

            parent = f"projects/{self.project_id}/locations/{self.region}"
            envs = [{"name": k, "value": v} for k, v in (env_vars or {}).items()]

            service = Service(
                template={
                    "containers": [
                        {
                            "image": image_url,
                            "env": envs,
                            "resources": {
                                "limits": {"memory": "8Gi", "cpu": "4"},
                            },
                        }
                    ],
                    "timeout": "3600s",
                }
            )
            operation = self._run_client.create_service(
                parent=parent, service=service, service_id=service_name
            )
            result = operation.result(timeout=300)
            url = result.uri
            logger.info("Deployed to Cloud Run: %s", url)
            return url
        except Exception as exc:
            logger.error("Cloud Run deploy error: %s", exc)
            return f"Error: {exc}"

    # ── Health Check ──────────────────────────────────────────────────────────

    def health_check(self) -> dict[str, Any]:
        return {
            "initialized": self._initialized,
            "project_id": self.project_id,
            "region": self.region,
            "bigquery": self._bq_client is not None,
            "cloud_run": self._run_client is not None,
        }
