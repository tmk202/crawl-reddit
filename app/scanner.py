import re
from dataclasses import dataclass
from typing import Any

from app.reddit_client import RedditClient


DEFAULT_INTENT_KEYWORDS = [
    "looking for",
    "need someone",
    "need help",
    "can someone",
    "recommend",
    "recommendation",
    "hire",
    "hiring",
    "freelancer",
    "agency",
    "service",
    "consultant",
    "developer",
    "designer",
    "seo",
    "marketing",
    "website",
    "landing page",
    "build me",
    "where can i find",
    "anyone know",
]

NEGATIVE_KEYWORDS = [
    "not looking",
    "no longer need",
    "solved",
    "update:",
    "showcase",
]


@dataclass(frozen=True)
class ScanRequest:
    subreddits: list[str]
    queries: list[str]
    limit_per_query: int = 25
    time_filter: str = "week"
    min_intent_score: int = 2
    intent_keywords: list[str] | None = None


def score_intent(title: str, body: str, keywords: list[str] | None = None) -> tuple[int, list[str]]:
    haystack = f"{title}\n{body}".lower()
    active_keywords = keywords or DEFAULT_INTENT_KEYWORDS
    matched = [keyword for keyword in active_keywords if keyword.lower() in haystack]

    score = len(matched)
    if re.search(r"\b(pay|paid|budget|quote|pricing|cost|invoice|contract)\b", haystack):
        score += 2
    if re.search(r"\b(urgent|asap|today|this week|deadline)\b", haystack):
        score += 1
    if "?" in title:
        score += 1
    if any(keyword in haystack for keyword in NEGATIVE_KEYWORDS):
        score -= 2

    return max(score, 0), matched


def normalize_post(post: dict[str, Any], source_query: str, keywords: list[str] | None = None) -> dict[str, Any]:
    title = post.get("title") or ""
    body = post.get("selftext") or ""
    intent_score, matched_keywords = score_intent(title, body, keywords)
    permalink = post.get("permalink") or ""

    return {
        "reddit_id": post["name"],
        "subreddit": post.get("subreddit") or "",
        "author": post.get("author"),
        "title": title,
        "body": body[:4000],
        "url": post.get("url") or f"https://www.reddit.com{permalink}",
        "permalink": f"https://www.reddit.com{permalink}",
        "created_utc": int(post.get("created_utc") or 0),
        "score": int(post.get("score") or 0),
        "intent_score": intent_score,
        "matched_keywords": matched_keywords,
        "source_query": source_query,
    }


def scan_reddit(client: RedditClient, request: ScanRequest) -> list[dict[str, Any]]:
    seen: set[str] = set()
    leads: list[dict[str, Any]] = []

    for subreddit in request.subreddits:
        for query in request.queries:
            posts = client.search_posts(
                subreddit=subreddit.strip().removeprefix("r/"),
                query=query,
                limit=request.limit_per_query,
                time_filter=request.time_filter,
            )
            for post in posts:
                reddit_id = post.get("name")
                if not reddit_id or reddit_id in seen:
                    continue
                seen.add(reddit_id)
                lead = normalize_post(post, query, request.intent_keywords)
                if lead["intent_score"] >= request.min_intent_score:
                    leads.append(lead)

    return sorted(leads, key=lambda item: item["intent_score"], reverse=True)
