"""Public, read-only acquisition with explicit immutable follow-ups."""

import asyncio
import json
import logging
import os
import sqlite3
import time
from collections import deque
from contextlib import suppress
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

import cache_manager as cache
import contribution_drafter
import draft_review
import pipeline
import provider
from http_limits import RequestBoundary
from ingestor import Problem, parse_url
from telemetry import stage, stream_error

app = FastAPI(title="Groundwork")
app.add_middleware(RequestBoundary)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv(
        "GROUNDWORK_ORIGINS", "http://localhost:3001,http://127.0.0.1:3001"
    ).split(","),
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
    expose_headers=["X-Request-ID"],
)
logger = logging.getLogger("groundwork")
Identifier = Annotated[str, Field(pattern=r"^[a-f0-9]{48}$")]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Analyze(Input):
    repo_url: str | None = None
    issue_number: int | None = Field(default=None, ge=1, lt=10**10)
    revision: str | None = Field(default=None, pattern=r"^[a-f0-9]{40}$")
    arm: Literal["hybrid", "graph", "lexical", "keyword"] = "hybrid"
    analysis_id: Identifier | None = None

    @model_validator(mode="after")
    def validate_target(self):
        if self.analysis_id:
            if self.model_fields_set != {"analysis_id"}:
                raise ValueError("Refresh takes only analysis_id.")
        else:
            _, number = parse_url(self.repo_url or "")
            if number and self.issue_number and number != self.issue_number:
                raise ValueError("Conflicting issue numbers.")
        return self


class Snapshot(Input):
    analysis_id: Identifier


class Question(Snapshot):
    question: str = Field(min_length=1, max_length=1000, pattern=r"\S")


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError):
    return JSONResponse(
        {"detail": "Check the GitHub URL, issue number, full SHA or analysis ID."}, 422
    )


@app.exception_handler(sqlite3.Error)
async def storage_error(_: Request, exc: sqlite3.Error):
    logger.error("storage_unavailable error_class=%s", type(exc).__name__)
    return JSONResponse({"detail": "Storage unavailable. Retry later."}, 503)


@app.exception_handler(Problem)
async def known_error(_: Request, exc: Problem):
    return JSONResponse({"detail": str(exc)}, exc.code)


_recent: deque[tuple[float, str]] = deque(maxlen=512)


async def budget(request: Request):
    now = time.monotonic()
    while _recent and _recent[0][0] < now - 60:
        _recent.popleft()
    host = request.client.host if request.client else "local"
    if len(_recent) >= 120 or sum(h == host for _, h in _recent) >= 20:
        raise Problem("Request limit reached. Retry in one minute.", 429)
    _recent.append((now, host))


@app.get("/api/health")
def health():
    return {"status": "ok", "provider": provider.enabled(), "execution": False}


@app.get("/api/ready")
def ready():
    try:
        with cache.connection() as db:
            db.execute("PRAGMA busy_timeout=250")
            # Exercise the write path without touching any rows.
            db.execute("UPDATE snapshots SET hit=hit WHERE 0")
            db.execute("UPDATE drafts SET diff=diff WHERE 0")
            db.rollback()
    except (sqlite3.Error, OSError):
        return JSONResponse({"status": "unavailable"}, 503)
    return {"status": "ready"}


@app.get("/api/key-status")
def capability():
    return {"provider": provider.enabled(), "accepts_keys": False}


def event(**data) -> str:
    return "data: " + json.dumps(data, separators=(",", ":")) + "\n\n"


async def stream(
    repo: str, number: int | None, revision: str | None, arm: str, refresh: bool
):
    messages = asyncio.Queue()

    async def run():
        try:
            result = await pipeline.analyze(
                repo, number, revision, arm, messages.put_nowait, refresh=refresh
            )
            return event(type="result", data=result)
        except Problem as exc:
            stream_error(exc.code)
            return event(type="error", message=str(exc), code=exc.code)
        except TimeoutError:
            stream_error(504)
            return event(
                type="error",
                message="Analysis timed out. Retry the analysis.",
                code=504,
            )
        except (
            ValueError,
            OSError,
            RuntimeError,
            TypeError,
            KeyError,
            AttributeError,
            sqlite3.Error,
        ) as exc:
            stream_error(500)
            logger.error("analysis_failed error_class=%s", type(exc).__name__)
            return event(
                type="error",
                message="Could not complete analysis. Retry later.",
                code=500,
            )
        finally:
            messages.put_nowait(None)

    task = asyncio.create_task(run())
    try:
        while True:
            try:
                message = await asyncio.wait_for(messages.get(), timeout=5)
            except TimeoutError:
                yield ": keep-alive\n\n"
                continue
            if message is None:
                break
            yield event(type="progress", message=message)
        yield await task
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


@app.post("/api/analyze", dependencies=[Depends(budget)])
async def analyze(req: Analyze):
    if req.analysis_id:
        ctx = (await asyncio.to_thread(cache.get, req.analysis_id))["context"]
        repo, _ = parse_url(ctx["repo_url"])
        number = ctx["issue"]["number"] if ctx["issue"] else None
        revision, arm = ctx["revision"], ctx["arm"]
    else:
        repo, number = parse_url(req.repo_url)
        number, revision, arm = number or req.issue_number, req.revision, req.arm
    return StreamingResponse(
        stream(repo, number, revision, arm, bool(req.analysis_id)),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


@app.get("/api/analysis/{analysis_id}")
def saved(analysis_id: Identifier):
    return pipeline.view(cache.get(analysis_id))


@app.get("/api/analysis/{analysis_id}/report")
def download_report(analysis_id: Identifier):
    return Response(
        pipeline.report(cache.get(analysis_id)),
        media_type="text/markdown",
        headers={"Content-Disposition": 'attachment; filename="groundwork-review.md"'},
    )


@app.post("/api/qa", dependencies=[Depends(budget)])
async def qa(req: Question):
    async with pipeline.slots:
        data = await asyncio.to_thread(cache.get, req.analysis_id)
        if data["context"]["parser"] != pipeline.VERSION:
            raise Problem(cache.EXPIRED, 410)
        return await asyncio.to_thread(pipeline.answer, data, req.question)


@app.post("/api/draft", dependencies=[Depends(budget)])
async def draft(req: Snapshot, request: Request):
    try:
        async with asyncio.timeout(75), pipeline.slots:
            worker = asyncio.create_task(propose(req))
            try:
                while not worker.done():
                    if await request.is_disconnected():
                        raise Problem("Client disconnected. Draft cancelled.", 499)
                    await asyncio.wait({worker}, timeout=0.15)
                return worker.result()
            finally:
                if not worker.done():
                    worker.cancel()
                    with suppress(asyncio.CancelledError):
                        await worker
    except TimeoutError:
        raise Problem("Draft deadline exceeded. Retry later.", 504) from None


async def propose(req: Snapshot):
    data = await asyncio.to_thread(cache.get, req.analysis_id)
    ctx = data["context"]
    if not ctx["issue"]:
        raise Problem("Select a GitHub issue before drafting.")
    if ctx["model"] != provider.configuration() or ctx["parser"] != pipeline.VERSION:
        raise Problem("Configuration changed. Refresh the analysis first.", 409)
    if not provider.enabled():
        raise Problem("No model configured. Source analysis remains available.", 503)
    with stage("draft", target=ctx["sha"]):
        try:
            result = await contribution_drafter.draft(
                data["sources"], data["view"]["files"], ctx["issue"], ctx["sha"]
            )
        except ValueError:
            raise Problem(
                "No editable Python implementation in the cited windows."
            ) from None
        if provider.SOLVER == "structured":
            with stage("checks.review", "patching", target=ctx["sha"]) as span:
                await asyncio.to_thread(draft_review.review, result)
                span.set_attribute("outcome", result["attempts"][-1]["reason"])
        key = (
            await asyncio.to_thread(cache.store_patch, req.analysis_id, result["diff"])
            if result["diff"]
            else ""
        )
        return dict(result, draft_id=key, sha=ctx["sha"])


@app.get("/api/analysis/{analysis_id}/draft/{draft_id}")
def download_patch(analysis_id: Identifier, draft_id: Identifier):
    return Response(
        cache.patch(analysis_id, draft_id),
        media_type="text/plain",
        headers={"Content-Disposition": 'attachment; filename="untested-draft.patch"'},
    )
