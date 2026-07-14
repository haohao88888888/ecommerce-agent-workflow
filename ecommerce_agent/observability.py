from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

from .db import dumps, utc_now


@dataclass
class ObservabilitySettings:
    provider: str = "off"
    langfuse_public_key: str | None = None
    langfuse_secret_key: str | None = None
    langfuse_host: str | None = None
    opik_api_key: str | None = None
    opik_workspace: str | None = None

    @classmethod
    def from_env(cls) -> "ObservabilitySettings":
        return cls(
            provider=os.getenv("ECOM_AGENT_OBSERVABILITY", "off"),
            langfuse_public_key=os.getenv("LANGFUSE_PUBLIC_KEY"),
            langfuse_secret_key=os.getenv("LANGFUSE_SECRET_KEY"),
            langfuse_host=os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com"),
            opik_api_key=os.getenv("OPIK_API_KEY"),
            opik_workspace=os.getenv("OPIK_WORKSPACE"),
        )

    @property
    def enabled(self) -> bool:
        return self.provider not in {"", "off", "none", "disabled"}


class ObservabilitySink:
    def __init__(self, settings: ObservabilitySettings | None = None):
        self.settings = settings or ObservabilitySettings.from_env()

    def emit_trace(
        self,
        conn: Any,
        run_id: str,
        node: str,
        event_name: str,
        payload: dict[str, Any],
    ) -> None:
        if not self.settings.enabled:
            return
        output = {
            "provider": self.settings.provider,
            "node": node,
            "event_name": event_name,
            "payload": payload,
            "external_status": self._external_status(),
        }
        conn.execute(
            """
            insert into events
            (run_id, node, tool_name, status, input_json, output_json, error, latency_ms, created_at)
            values (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                "observability",
                event_name,
                "succeeded",
                dumps({"node": node}),
                dumps(output),
                None,
                0,
                utc_now(),
            ),
        )
        conn.commit()

    def _external_status(self) -> str:
        if self.settings.provider == "langfuse":
            if self.settings.langfuse_public_key and self.settings.langfuse_secret_key:
                return "configured"
            return "missing_langfuse_keys"
        if self.settings.provider == "opik":
            if self.settings.opik_api_key:
                return "configured"
            return "missing_opik_key"
        if self.settings.provider == "local":
            return "local_only"
        return "unsupported_provider"
