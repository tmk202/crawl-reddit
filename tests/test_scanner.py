from app.scanner import normalize_post, scan_reddit, score_intent, ScanRequest


def test_score_intent_detects_buying_signal() -> None:
    score, matched = score_intent(
        "Looking for a website developer?",
        "I have a budget and need this done this week.",
    )

    assert score >= 5
    assert "looking for" in matched
    assert "developer" in matched
    assert "website" in matched


def test_normalize_post_builds_reddit_permalink() -> None:
    lead = normalize_post(
        {
            "name": "t3_abc",
            "subreddit": "forhire",
            "author": "buyer",
            "title": "Need help with SEO?",
            "selftext": "Budget available.",
            "permalink": "/r/forhire/comments/abc/test/",
            "created_utc": 1710000000,
            "score": 3,
        },
        "need help seo",
    )

    assert lead["reddit_id"] == "t3_abc"
    assert lead["permalink"] == "https://www.reddit.com/r/forhire/comments/abc/test/"
    assert lead["intent_score"] >= 3


class FakeRedditClient:
    def search_posts(self, subreddit: str, query: str, limit: int, time_filter: str):
        return [
            {
                "name": "t3_abc",
                "subreddit": subreddit,
                "author": "buyer",
                "title": "Hiring a freelancer for landing page",
                "selftext": "Paid project.",
                "permalink": "/r/forhire/comments/abc/test/",
                "created_utc": 1710000000,
                "score": 1,
            },
            {
                "name": "t3_abc",
                "subreddit": subreddit,
                "author": "buyer",
                "title": "Hiring a freelancer for landing page",
                "selftext": "Paid project.",
                "permalink": "/r/forhire/comments/abc/test/",
                "created_utc": 1710000000,
                "score": 1,
            },
        ]


def test_scan_reddit_filters_duplicates() -> None:
    leads = scan_reddit(
        FakeRedditClient(),
        ScanRequest(subreddits=["forhire"], queries=["hiring"], min_intent_score=1),
    )

    assert len(leads) == 1
    assert leads[0]["reddit_id"] == "t3_abc"
