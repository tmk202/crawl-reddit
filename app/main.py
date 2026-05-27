from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from app.auth import require_api_key
from app.config import Settings, get_settings
from app.db import LeadStore
from app.logging_config import configure_logging
from app.reddit_client import RedditApiError, RedditClient
from app.scanner import DEFAULT_INTENT_KEYWORDS, ScanRequest, scan_reddit
from app.tasks import ScanScheduler


configure_logging()


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    scheduler = ScanScheduler(settings)
    scheduler.start()
    try:
        yield
    finally:
        scheduler.stop()


app = FastAPI(
    title="Reddit Lead Scanner",
    version="0.2.0",
    description="Find public Reddit posts that look like buying intent or service demand.",
    lifespan=lifespan,
)


class ScanPayload(BaseModel):
    subreddits: list[str] = Field(..., min_length=1, examples=[["forhire", "smallbusiness", "Entrepreneur"]])
    queries: list[str] = Field(
        default_factory=lambda: [
            '"looking for" "website"',
            '"need help" marketing',
            '"hiring" freelancer',
        ],
    )
    limit_per_query: int = Field(default=25, ge=1, le=100)
    time_filter: Literal["hour", "day", "week", "month", "year", "all"] = "week"
    min_intent_score: int = Field(default=2, ge=0, le=20)
    intent_keywords: list[str] | None = None


class ScanResponse(BaseModel):
    scanned_subreddits: list[str]
    queries: list[str]
    found: int
    saved_new: int
    leads: list[dict]


class LeadUpdatePayload(BaseModel):
    status: Literal["new", "reviewing", "contacted", "qualified", "won", "lost", "ignored"]
    notes: str | None = Field(default=None, max_length=2000)
    mark_contacted_now: bool = False


def get_store(settings: Settings = Depends(get_settings)) -> LeadStore:
    return LeadStore(settings.database_path)


def get_reddit_client(settings: Settings = Depends(get_settings)) -> RedditClient:
    return RedditClient(settings)


@app.get("/health")
def health(settings: Settings = Depends(get_settings), store: LeadStore = Depends(get_store)) -> dict:
    return {
        "ok": True,
        "reddit_configured": settings.reddit_is_configured,
        "auth_configured": settings.auth_is_configured,
        "environment": settings.environment,
        "scheduled_scan_enabled": settings.scheduled_scan_enabled,
        "database_path": str(settings.database_path),
        "stats": store.stats(),
    }


@app.get("/keywords", dependencies=[Depends(require_api_key)])
def keywords() -> dict:
    return {"intent_keywords": DEFAULT_INTENT_KEYWORDS}


@app.post("/scan", response_model=ScanResponse)
def scan(
    payload: ScanPayload,
    _: None = Depends(require_api_key),
    client: RedditClient = Depends(get_reddit_client),
    store: LeadStore = Depends(get_store),
) -> dict:
    try:
        leads = scan_reddit(
            client,
            ScanRequest(
                subreddits=payload.subreddits,
                queries=payload.queries,
                limit_per_query=payload.limit_per_query,
                time_filter=payload.time_filter,
                min_intent_score=payload.min_intent_score,
                intent_keywords=payload.intent_keywords,
            ),
        )
    except RedditApiError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    saved_new = store.upsert_leads(leads)
    return {
        "scanned_subreddits": payload.subreddits,
        "queries": payload.queries,
        "found": len(leads),
        "saved_new": saved_new,
        "leads": leads,
    }


@app.get("/leads")
def list_leads(
    limit: int = Query(default=50, ge=1, le=500),
    min_intent_score: int = Query(default=1, ge=0, le=20),
    subreddit: str | None = None,
    status: Literal["new", "reviewing", "contacted", "qualified", "won", "lost", "ignored"] | None = None,
    _: None = Depends(require_api_key),
    store: LeadStore = Depends(get_store),
) -> dict:
    return {
        "leads": store.list_leads(
            limit=limit,
            min_intent_score=min_intent_score,
            subreddit=subreddit,
            status=status,
        )
    }


@app.patch("/leads/{lead_id}", dependencies=[Depends(require_api_key)])
def update_lead(lead_id: int, payload: LeadUpdatePayload, store: LeadStore = Depends(get_store)) -> dict:
    last_contacted_at = None
    if payload.mark_contacted_now:
        last_contacted_at = datetime.now(timezone.utc).isoformat()

    lead = store.update_lead_status(
        lead_id=lead_id,
        status=payload.status,
        notes=payload.notes,
        last_contacted_at=last_contacted_at,
    )
    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found.")
    return {"lead": lead}


@app.get("/stats", dependencies=[Depends(require_api_key)])
def stats(store: LeadStore = Depends(get_store)) -> dict:
    return store.stats()
