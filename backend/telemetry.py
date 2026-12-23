"""OTel spans with a local rotating JSONL export. No automatic exception recording."""

import json
import logging
import os
import re
import subprocess
from contextlib import contextmanager
from contextvars import ContextVar
from logging.handlers import RotatingFileHandler
from pathlib import Path
from uuid import uuid4

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    SimpleSpanProcessor,
    SpanExporter,
    SpanExportResult,
)
from opentelemetry.trace import StatusCode


class LocalExporter(SpanExporter):
    def __init__(self, path: str):
        self.handler = RotatingFileHandler(
            path, maxBytes=4 * 1024**2, backupCount=2, encoding="utf8"
        )

    def export(self, spans):
        for span in spans:
            row = dict(
                stage=span.name,
                trace=f"{span.context.trace_id:032x}",
                span=f"{span.context.span_id:016x}",
                parent=f"{span.parent.span_id:016x}" if span.parent else None,
                ms=round((span.end_time - span.start_time) / 1e6, 3),
                **dict(span.attributes),
            )
            self.handler.handle(
                logging.LogRecord(
                    "groundwork", logging.INFO, "", 0, json.dumps(row), (), None
                )
            )
        return SpanExportResult.SUCCESS

    def shutdown(self):
        self.handler.close()


def revision() -> str:
    try:
        value = (
            os.getenv("GROUNDWORK_AGENT_SHA")
            or subprocess.check_output(
                ["git", "rev-parse", "HEAD"],
                cwd=Path(__file__).parent,
                text=True,
                stderr=subprocess.DEVNULL,
                timeout=1,
            ).strip()
        )
        if re.fullmatch("[0-9a-f]{40}", value):
            return value
    except (OSError, subprocess.SubprocessError):
        pass
    return "unknown"


_provider = TracerProvider()
if path := os.getenv("GROUNDWORK_TRACE"):
    _provider.add_span_processor(SimpleSpanProcessor(LocalExporter(path)))
_tracer = _provider.get_tracer("groundwork")
_agent = revision()
_scope = ContextVar("scope", default=None)


@contextmanager
def stage(
    name: str, *dependencies: str, target: str | None = None, task: str | None = None
):
    scoped = _scope.get() or {
        "run_id": uuid4().hex,
        "agent_sha": _agent,
        "task_id": task or uuid4().hex,
    }
    if target:
        scoped = dict(scoped, target_sha=target)
    token = _scope.set(scoped)
    try:
        with _tracer.start_as_current_span(
            name, record_exception=False, set_status_on_exception=False
        ) as span:
            span.set_attributes(
                dict(scoped, dependencies=list(dependencies), retries=0, outcome="ok")
            )
            try:
                yield span
            except BaseException:
                span.set_attribute("outcome", "error")
                span.set_status(StatusCode.ERROR)
                raise
    finally:
        _scope.reset(token)
