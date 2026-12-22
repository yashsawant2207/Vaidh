"""Thread-safe application state and client/version-scoped cache."""

from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from backend.config import VALID_CLIENTS, VALID_REPLY_VERSIONS


@dataclass
class AppState:
    active_client: str = "matter-a"
    active_reply_version: str = "v1"
    simulate_model_failure: bool = False
    _lock: threading.RLock = field(default_factory=threading.RLock, repr=False)
    _cache: dict[tuple[Any, ...], Any] = field(default_factory=dict, repr=False)
    _audit: deque[dict[str, Any]] = field(default_factory=lambda: deque(maxlen=150), repr=False)
    _audit_seq: int = field(default=0, repr=False)

    def _append_audit_unlocked(
        self,
        event_type: str,
        status: str,
        summary: str,
        *,
        client: str | None = None,
        resource: str | None = None,
        detail: str | None = None,
    ) -> dict[str, Any]:
        self._audit_seq += 1
        entry = {
            "id": self._audit_seq,
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
            "event_type": event_type,
            "status": status,  # allowed | blocked | warning | info
            "client": client or self.active_client,
            "reply_version": self.active_reply_version,
            "resource": resource,
            "summary": summary,
            "detail": detail,
        }
        self._audit.appendleft(entry)
        return entry

    def record_audit(
        self,
        event_type: str,
        status: str,
        summary: str,
        *,
        client: str | None = None,
        resource: str | None = None,
        detail: str | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            return self._append_audit_unlocked(
                event_type, status, summary, client=client, resource=resource, detail=detail
            )

    def get_audit_log(self, limit: int = 100) -> dict[str, Any]:
        with self._lock:
            # Strict client isolation: only expose active client's own events
            scoped = [e for e in self._audit if e.get("client") == self.active_client]
            events = scoped[: max(1, min(limit, 150))]
            allowed = sum(1 for e in scoped if e["status"] == "allowed")
            blocked = sum(1 for e in scoped if e["status"] == "blocked")
            warnings = sum(1 for e in scoped if e["status"] == "warning")
            return {
                "active_client": self.active_client,
                "active_reply_version": self.active_reply_version,
                "cache_entries": len(self._cache),
                "total_recorded": len(scoped),
                "allowed_count": allowed,
                "blocked_count": blocked,
                "warning_count": warnings,
                "events": events,
            }

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "active_client": self.active_client,
                "active_reply_version": self.active_reply_version,
                "simulate_model_failure": self.simulate_model_failure,
                "cache_entries": len(self._cache),
            }

    def update(
        self,
        *,
        active_client: str | None = None,
        active_reply_version: str | None = None,
        simulate_model_failure: bool | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            prev_client = self.active_client
            prev_ver = self.active_reply_version
            prev_fail = self.simulate_model_failure
            if active_client is not None:
                if active_client not in VALID_CLIENTS:
                    raise ValueError(f"Invalid client: {active_client}")
                self.active_client = active_client
            if active_reply_version is not None:
                if active_reply_version not in VALID_REPLY_VERSIONS:
                    raise ValueError(f"Invalid reply version: {active_reply_version}")
                self.active_reply_version = active_reply_version
            if simulate_model_failure is not None:
                self.simulate_model_failure = bool(simulate_model_failure)

            if self.active_client != prev_client:
                self._append_audit_unlocked(
                    "client_switch",
                    "info",
                    f"Switched active workspace from {prev_client} to {self.active_client}",
                    resource=self.active_client,
                    detail="Client-scoped cache keys isolate results across workspaces.",
                )
            if self.active_reply_version != prev_ver:
                self._append_audit_unlocked(
                    "version_switch",
                    "info",
                    f"Switched active Client A reply copy from {prev_ver} to {self.active_reply_version}",
                    resource="matter-a-response",
                    detail="Earlier citation links stay pinned to their original version.",
                )
            if self.simulate_model_failure != prev_fail:
                self._append_audit_unlocked(
                    "failure_sim",
                    "warning" if self.simulate_model_failure else "info",
                    f"Reranker failure simulation turned {'ON' if self.simulate_model_failure else 'OFF'}",
                    resource="task3_rerank",
                )
            return self.snapshot()

    def make_cache_key(self, namespace: str, *parts: Any) -> tuple[Any, ...]:
        """Every cached entry is strictly keyed by active_client and reply version
        so Client B can never receive cached outputs produced for Client A, and v2
        never reuses stale v1 comparison/claim outputs."""
        with self._lock:
            return (
                namespace,
                self.active_client,
                self.active_reply_version,
                *parts,
            )

    def cache_get(self, key: tuple[Any, ...]) -> Any | None:
        with self._lock:
            return self._cache.get(key)

    def cache_set(self, key: tuple[Any, ...], value: Any) -> None:
        with self._lock:
            self._cache[key] = value

    def clear_cache(self) -> int:
        with self._lock:
            n = len(self._cache)
            self._cache.clear()
            return n

    def reset_demo(self) -> dict[str, Any]:
        with self._lock:
            cleared = len(self._cache)
            self.active_client = "matter-a"
            self.active_reply_version = "v1"
            self.simulate_model_failure = False
            self._cache.clear()
            self._append_audit_unlocked(
                "system_reset",
                "info",
                f"Workspace reset to matter-a / v1; cleared {cleared} cached entries",
                resource="state_cache",
            )
            return self.snapshot()


STATE = AppState()
