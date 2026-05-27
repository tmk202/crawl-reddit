import logging
import threading
import time

from app.config import Settings
from app.db import LeadStore
from app.reddit_client import RedditApiError, RedditClient
from app.scanner import ScanRequest, scan_reddit


logger = logging.getLogger(__name__)


class ScanScheduler:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if not self.settings.scheduled_scan_enabled:
            logger.info("Scheduled scan disabled")
            return
        if not self.settings.reddit_is_configured:
            logger.warning("Scheduled scan enabled but Reddit credentials are missing")
            return
        if not self.settings.scheduled_scan_subreddits or not self.settings.scheduled_scan_queries:
            logger.warning("Scheduled scan enabled but targets or queries are empty")
            return

        self._thread = threading.Thread(target=self._run_loop, name="scan-scheduler", daemon=True)
        self._thread.start()
        logger.info("Scheduled scan started")

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=5)

    def _run_loop(self) -> None:
        interval_seconds = max(self.settings.scheduled_scan_interval_minutes, 1) * 60
        while not self._stop_event.is_set():
            self.run_once()
            self._stop_event.wait(interval_seconds)

    def run_once(self) -> None:
        logger.info("Scheduled scan running")
        store = LeadStore(self.settings.database_path)
        client = RedditClient(self.settings)
        request = ScanRequest(
            subreddits=self.settings.scheduled_scan_subreddits,
            queries=self.settings.scheduled_scan_queries,
            limit_per_query=self.settings.scheduled_scan_limit_per_query,
            time_filter=self.settings.scheduled_scan_time_filter,
            min_intent_score=self.settings.scheduled_scan_min_intent_score,
        )

        try:
            leads = scan_reddit(client, request)
            saved_new = store.upsert_leads(leads)
        except RedditApiError:
            logger.exception("Scheduled scan failed because Reddit API returned an error")
            return
        except Exception:
            logger.exception("Scheduled scan failed unexpectedly")
            return

        logger.info("Scheduled scan completed found=%s saved_new=%s", len(leads), saved_new)
