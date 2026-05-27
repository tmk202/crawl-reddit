from app.db import LeadStore


def test_store_upserts_and_lists_leads(tmp_path) -> None:
    store = LeadStore(tmp_path / "leads.sqlite3")
    lead = {
        "reddit_id": "t3_abc",
        "subreddit": "forhire",
        "author": "buyer",
        "title": "Looking for a developer",
        "body": "Budget available",
        "url": "https://reddit.com/example",
        "permalink": "https://reddit.com/example",
        "created_utc": 1710000000,
        "score": 2,
        "intent_score": 4,
        "matched_keywords": ["looking for", "developer"],
        "source_query": "looking for developer",
    }

    assert store.upsert_leads([lead]) == 1
    assert store.upsert_leads([lead]) == 0

    leads = store.list_leads(min_intent_score=2)
    assert len(leads) == 1
    assert leads[0]["reddit_id"] == "t3_abc"
    assert store.stats()["total_leads"] == 1

    updated = store.update_lead_status(leads[0]["id"], status="contacted", notes="Manual reply sent")
    assert updated is not None
    assert updated["status"] == "contacted"
    assert updated["notes"] == "Manual reply sent"
    assert len(store.list_leads(status="contacted")) == 1
