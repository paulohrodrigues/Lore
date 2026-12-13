"""Per-invocation limits. Callers supply their existing default in seconds."""

from contextvars import ContextVar

wait_seconds: ContextVar[int] = ContextVar("wait_seconds")
