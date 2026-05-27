import time
from typing import Any

import requests

from app.config import Settings


class RedditApiError(RuntimeError):
    pass


class RedditClient:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._access_token: str | None = None
        self._token_expires_at = 0.0
        self._last_call_at = 0.0

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._get_access_token()}",
            "User-Agent": self.settings.reddit_user_agent,
        }

    def _get_access_token(self) -> str:
        if self._access_token and time.time() < self._token_expires_at - 60:
            return self._access_token

        if not self.settings.reddit_is_configured:
            raise RedditApiError("Missing REDDIT_CLIENT_ID or REDDIT_CLIENT_SECRET.")

        response = requests.post(
            "https://www.reddit.com/api/v1/access_token",
            auth=(self.settings.reddit_client_id, self.settings.reddit_client_secret),
            data={"grant_type": "client_credentials"},
            headers={"User-Agent": self.settings.reddit_user_agent},
            timeout=self.settings.request_timeout_seconds,
        )
        if response.status_code >= 400:
            raise RedditApiError(f"Reddit token request failed: {response.status_code} {response.text}")

        payload = response.json()
        self._access_token = payload["access_token"]
        self._token_expires_at = time.time() + int(payload.get("expires_in", 3600))
        return self._access_token

    def _get(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        elapsed = time.time() - self._last_call_at
        wait_for = self.settings.min_seconds_between_reddit_calls - elapsed
        if wait_for > 0:
            time.sleep(wait_for)

        response = requests.get(
            f"https://oauth.reddit.com{path}",
            headers=self._headers(),
            params=params,
            timeout=self.settings.request_timeout_seconds,
        )
        self._last_call_at = time.time()

        if response.status_code == 429:
            raise RedditApiError("Reddit rate limit reached. Increase MIN_SECONDS_BETWEEN_REDDIT_CALLS.")
        if response.status_code >= 400:
            raise RedditApiError(f"Reddit API request failed: {response.status_code} {response.text}")
        return response.json()

    def search_posts(
        self,
        subreddit: str,
        query: str,
        limit: int = 25,
        time_filter: str = "week",
    ) -> list[dict[str, Any]]:
        payload = self._get(
            f"/r/{subreddit}/search",
            {
                "q": query,
                "restrict_sr": "1",
                "sort": "new",
                "t": time_filter,
                "limit": min(limit, 100),
                "raw_json": "1",
            },
        )
        return [child["data"] for child in payload.get("data", {}).get("children", [])]

    def newest_posts(self, subreddit: str, limit: int = 25) -> list[dict[str, Any]]:
        payload = self._get(
            f"/r/{subreddit}/new",
            {
                "limit": min(limit, 100),
                "raw_json": "1",
            },
        )
        return [child["data"] for child in payload.get("data", {}).get("children", [])]
