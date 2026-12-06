"""Thin, polite client for the YouTube Data API v3.

Features required by the assignment / methodology:
* API key from the environment only; it is stripped from every log line and
  from the request metadata saved next to raw responses.
* At least `REQUEST_DELAY_SECONDS` between requests (throttling).
* Retries with exponential backoff for network errors, HTTP 429 and 5xx.
* Quota accounting (estimated units per endpoint) with a hard stop before the
  daily limit, and a dedicated exception when Google reports quotaExceeded.
* Every successful response is saved untouched as raw JSON.
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Iterator

import requests

from src.utils import get_logger, run_id as make_run_id, save_raw_json, utc_now_iso
from config import settings

log = get_logger("youtube_client")


class MissingAPIKeyError(RuntimeError):
    pass


class QuotaExceededError(RuntimeError):
    """Raised when Google reports the quota is used up, or our budget is reached."""


class YouTubeAPIError(RuntimeError):
    pass


class YouTubeClient:
    def __init__(self, api_key: str | None = None, raw_dir: Path | None = None,
                 run_id: str | None = None, quota_budget: int | None = None,
                 delay: float | None = None, session: requests.Session | None = None):
        self.api_key = (api_key if api_key is not None else settings.YOUTUBE_API_KEY).strip()
        if not self.api_key:
            raise MissingAPIKeyError(
                "YOUTUBE_API_KEY is not set. Copy .env.example to .env and add your key "
                "(see README, section 'API key').")
        self.run_id = run_id or make_run_id()
        self.raw_dir = Path(raw_dir or settings.RAW_YOUTUBE_DIR)
        self.quota_budget = quota_budget if quota_budget is not None else (
            settings.DAILY_QUOTA_UNITS - settings.QUOTA_SAFETY_MARGIN)
        self.delay = settings.REQUEST_DELAY_SECONDS if delay is None else delay
        self.session = session or requests.Session()
        self.session.headers.update({"User-Agent": settings.USER_AGENT,
                                     "Accept": "application/json"})
        self.quota_used = 0
        self.request_count = 0
        self._last_request = 0.0

    # ------------------------------------------------------------------
    def _throttle(self) -> None:
        wait = self.delay - (time.monotonic() - self._last_request)
        if wait > 0:
            time.sleep(wait)
        self._last_request = time.monotonic()

    @staticmethod
    def _error_reason(response: requests.Response) -> str:
        try:
            errors = response.json().get("error", {}).get("errors", [])
            return errors[0].get("reason", "") if errors else ""
        except ValueError:
            return ""

    def get(self, endpoint: str, params: dict[str, Any], save_as: str | None = None) -> dict:
        """GET one page from `endpoint` and return the parsed JSON."""
        cost = settings.QUOTA_COST.get(endpoint, 1)
        if self.quota_used + cost > self.quota_budget:
            raise QuotaExceededError(
                f"Local quota budget reached ({self.quota_used}/{self.quota_budget} units).")

        url = f"{settings.YOUTUBE_API_BASE}/{endpoint}"
        public_params = dict(params)                    # what we log / save (no key)
        query = {**params, "key": self.api_key}

        for attempt in range(1, settings.MAX_RETRIES + 1):
            self._throttle()
            try:
                response = self.session.get(url, params=query,
                                            timeout=settings.REQUEST_TIMEOUT_SECONDS)
            except requests.RequestException as exc:
                log.warning("Network error on %s (attempt %d/%d): %s", endpoint, attempt,
                            settings.MAX_RETRIES, type(exc).__name__)
                self._sleep_backoff(attempt)
                continue

            self.request_count += 1
            if response.status_code == 200:
                self.quota_used += cost
                payload = response.json()
                if save_as:
                    save_raw_json(
                        {"_request": {"endpoint": endpoint, "params": public_params,
                                      "requested_at": utc_now_iso(), "run_id": self.run_id},
                         "response": payload},
                        self.raw_dir / endpoint / self.run_id, save_as)
                return payload

            reason = self._error_reason(response)
            if response.status_code == 403 and reason in {"quotaExceeded", "dailyLimitExceeded"}:
                raise QuotaExceededError(f"YouTube reported '{reason}'. Resume tomorrow.")
            if response.status_code in (429, 500, 502, 503, 504):
                log.warning("HTTP %s (%s) on %s, attempt %d/%d", response.status_code, reason,
                            endpoint, attempt, settings.MAX_RETRIES)
                self._sleep_backoff(attempt)
                continue
            # Non-retryable (400 bad request, 403 forbidden, 404 not found ...)
            self.quota_used += cost
            raise YouTubeAPIError(f"HTTP {response.status_code} ({reason}) on {endpoint} "
                                  f"with params {public_params}")

        raise YouTubeAPIError(f"Giving up on {endpoint} after {settings.MAX_RETRIES} attempts")

    @staticmethod
    def _sleep_backoff(attempt: int) -> None:
        time.sleep(settings.BACKOFF_BASE_SECONDS ** attempt)

    # ------------------------------------------------------------------
    def paginate(self, endpoint: str, params: dict[str, Any], save_prefix: str,
                 max_pages: int | None = None) -> Iterator[dict]:
        """Yield successive pages, following nextPageToken."""
        page_token = None
        page = 0
        while True:
            page_params = dict(params)
            if page_token:
                page_params["pageToken"] = page_token
            payload = self.get(endpoint, page_params, save_as=f"{save_prefix}_p{page:03d}")
            yield payload
            page += 1
            page_token = payload.get("nextPageToken")
            if not page_token or (max_pages is not None and page >= max_pages):
                break
