import logging
import threading
import time
from collections import defaultdict
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from playwright.sync_api import (
    Error as PlaywrightError,
    TimeoutError as PlaywrightTimeoutError,
    sync_playwright,
)


logger = logging.getLogger(__name__)


DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    )
}


REQUEST_TIMEOUT_SECONDS = 15
PLAYWRIGHT_TIMEOUT_MS = 20_000

# Number of times to retry a failed request.
# MAX_RETRIES=3 means up to 4 total attempts.
MAX_RETRIES = 3

# Initial exponential backoff delay.
BACKOFF_BASE_SECONDS = 1.0

# Minimum time between requests to the same domain.
DOMAIN_RATE_LIMIT_SECONDS = 1.0

# HTTP statuses that are usually transient.
RETRYABLE_STATUS_CODES = {
    429,
    500,
    502,
    503,
    504,
}


class ScraperError(Exception):
    """Base exception for scraper failures."""


class FetchError(ScraperError):
    """Raised when a webpage cannot be fetched."""


class ExtractionError(ScraperError):
    """Raised when the requested content cannot be extracted."""


class DomainRateLimiter:
    """
    Simple in-process per-domain rate limiter.

    Each domain gets its own last-request timestamp.
    """

    def __init__(self, min_interval: float):
        self.min_interval = min_interval
        self._last_request = defaultdict(float)
        self._lock = threading.Lock()

    def wait(self, url: str) -> None:
        """
        Wait until another request to this domain is allowed.
        """

        parsed = urlparse(url)
        domain = parsed.netloc.lower()

        with self._lock:
            now = time.monotonic()

            elapsed = (
                now - self._last_request[domain]
            )

            remaining = (
                self.min_interval - elapsed
            )

            if remaining > 0:
                time.sleep(remaining)

            self._last_request[domain] = (
                time.monotonic()
            )


rate_limiter = DomainRateLimiter(
    min_interval=DOMAIN_RATE_LIMIT_SECONDS
)


def validate_url(url: str) -> None:
    parsed = urlparse(url)

    if parsed.scheme not in {"http", "https"}:
        raise ValueError(
            "URL must use HTTP or HTTPS"
        )

    if not parsed.netloc:
        raise ValueError(
            "Invalid URL"
        )


def _get_retry_delay(
    attempt: int,
    response: requests.Response | None = None
) -> float:
    """
    Calculate retry delay.

    Prefer Retry-After for HTTP 429 when available.
    Otherwise use exponential backoff:
        1s, 2s, 4s, ...
    """

    if (
        response is not None
        and response.status_code == 429
    ):
        retry_after = response.headers.get(
            "Retry-After"
        )

        if retry_after is not None:
            try:
                return max(
                    float(retry_after),
                    0.0
                )
            except ValueError:
                pass

    return (
        BACKOFF_BASE_SECONDS
        * (2 ** (attempt - 1))
    )


def _should_retry_status(
    status_code: int
) -> bool:
    return status_code in RETRYABLE_STATUS_CODES


def fetch_page(url: str) -> str:
    """
    Fetch a webpage using HTTP requests with:
    - per-domain rate limiting
    - retries
    - exponential backoff
    """

    validate_url(url)

    last_error = None

    for attempt in range(1, MAX_RETRIES + 2):

        rate_limiter.wait(url)

        try:
            response = requests.get(
                url,
                headers=DEFAULT_HEADERS,
                timeout=REQUEST_TIMEOUT_SECONDS
            )

            if response.ok:
                return response.text

            if _should_retry_status(
                response.status_code
            ):

                if attempt > MAX_RETRIES:
                    raise FetchError(
                        f"HTTP error after "
                        f"{MAX_RETRIES} retries: "
                        f"{response.status_code}"
                    )

                delay = _get_retry_delay(
                    attempt=attempt,
                    response=response
                )

                logger.warning(
                    "Retryable HTTP status %s for %s. "
                    "Attempt %s/%s. Retrying in %.1fs.",
                    response.status_code,
                    url,
                    attempt,
                    MAX_RETRIES + 1,
                    delay,
                )

                time.sleep(delay)

                continue

            # Non-retryable HTTP error.
            raise FetchError(
                f"HTTP error: {response.status_code}"
            )

        except requests.exceptions.Timeout as exc:
            last_error = exc

            if attempt > MAX_RETRIES:
                raise FetchError(
                    "Request timed out after "
                    f"{MAX_RETRIES} retries"
                ) from exc

            delay = _get_retry_delay(
                attempt=attempt
            )

            logger.warning(
                "Request timeout for %s. "
                "Attempt %s/%s. "
                "Retrying in %.1fs.",
                url,
                attempt,
                MAX_RETRIES + 1,
                delay,
            )

            time.sleep(delay)

        except requests.exceptions.ConnectionError as exc:
            last_error = exc

            if attempt > MAX_RETRIES:
                raise FetchError(
                    "Connection failed after "
                    f"{MAX_RETRIES} retries"
                ) from exc

            delay = _get_retry_delay(
                attempt=attempt
            )

            logger.warning(
                "Connection failure for %s. "
                "Attempt %s/%s. "
                "Retrying in %.1fs.",
                url,
                attempt,
                MAX_RETRIES + 1,
                delay,
            )

            time.sleep(delay)

        except requests.exceptions.RequestException as exc:
            raise FetchError(
                f"Request failed: {exc}"
            ) from exc

    raise FetchError(
        f"Request failed: {last_error}"
    )


def extract_element(
    html: str,
    selector: str,
    allow_missing: bool = False
) -> str | None:
    """
    Extract text from the first element matching
    the supplied CSS selector.
    """

    try:
        soup = BeautifulSoup(
            html,
            "html.parser"
        )

        element = soup.select_one(selector)

    except Exception as exc:
        raise ExtractionError(
            f"Failed to parse HTML: {exc}"
        ) from exc

    if element is None:

        if allow_missing:
            return None

        raise ExtractionError(
            f"No element found for selector: {selector}"
        )

    return element.get_text(
        " ",
        strip=True
    )


def _launch_browser_page(playwright):
    """
    Create a Chromium browser and page with our
    configured user agent.
    """

    browser = playwright.chromium.launch(
        headless=True
    )

    page = browser.new_page(
        user_agent=DEFAULT_HEADERS["User-Agent"]
    )

    return browser, page


def extract_with_playwright(
    url: str,
    selector: str,
    allow_missing: bool = False
) -> str | None:
    """
    Render a webpage with Playwright and extract
    the requested element.

    Playwright requests also respect the per-domain
    rate limiter and retry transient failures.
    """

    validate_url(url)

    last_error = None

    for attempt in range(1, MAX_RETRIES + 2):

        rate_limiter.wait(url)

        browser = None

        try:
            with sync_playwright() as playwright:

                browser, page = _launch_browser_page(
                    playwright
                )

                response = page.goto(
                    url,
                    wait_until="domcontentloaded",
                    timeout=PLAYWRIGHT_TIMEOUT_MS
                )

                if (
                    response is not None
                    and _should_retry_status(
                        response.status
                    )
                ):

                    if attempt > MAX_RETRIES:
                        raise FetchError(
                            "Playwright received "
                            f"HTTP {response.status} "
                            f"after {MAX_RETRIES} retries"
                        )

                    delay = _get_retry_delay(
                        attempt=attempt
                    )

                    logger.warning(
                        "Playwright received retryable "
                        "HTTP status %s for %s. "
                        "Attempt %s/%s. "
                        "Retrying in %.1fs.",
                        response.status,
                        url,
                        attempt,
                        MAX_RETRIES + 1,
                        delay,
                    )

                    browser.close()
                    time.sleep(delay)
                    continue

                element = page.locator(
                    selector
                ).first

                try:
                    element.wait_for(
                        state="attached",
                        timeout=5000
                    )

                    value = element.inner_text()

                except PlaywrightTimeoutError:

                    if allow_missing:
                        browser.close()
                        return None

                    raise ExtractionError(
                        "No element found after "
                        "Playwright rendering: "
                        f"{selector}"
                    )

                browser.close()

                return value.strip()

        except PlaywrightTimeoutError as exc:
            last_error = exc

            if attempt > MAX_RETRIES:
                raise FetchError(
                    "Playwright request timed out "
                    f"after {MAX_RETRIES} retries"
                ) from exc

            delay = _get_retry_delay(
                attempt=attempt
            )

            logger.warning(
                "Playwright timeout for %s. "
                "Attempt %s/%s. "
                "Retrying in %.1fs.",
                url,
                attempt,
                MAX_RETRIES + 1,
                delay,
            )

            if browser is not None:
                browser.close()

            time.sleep(delay)

        except ExtractionError:
            if browser is not None:
                browser.close()

            raise

        except PlaywrightError as exc:
            last_error = exc

            if attempt > MAX_RETRIES:
                raise FetchError(
                    "Playwright request failed "
                    f"after {MAX_RETRIES} retries: "
                    f"{exc}"
                ) from exc

            delay = _get_retry_delay(
                attempt=attempt
            )

            logger.warning(
                "Playwright failure for %s. "
                "Attempt %s/%s. "
                "Retrying in %.1fs.",
                url,
                attempt,
                MAX_RETRIES + 1,
                delay,
            )

            if browser is not None:
                browser.close()

            time.sleep(delay)

        except FetchError:
            if browser is not None:
                browser.close()

            raise

    raise FetchError(
        f"Playwright request failed: {last_error}"
    )


def scrape_element(
    url: str,
    selector: str,
    allow_missing: bool = False
) -> str | None:
    """
    Extract an element using the cheapest available strategy.

    Strategy:
        1. Try normal HTTP requests.
        2. Extract from static HTML.
        3. If the selector isn't found, fall back
           to Playwright.
        4. If HTTP fetching itself fails, also try
           Playwright.
    """

    try:
        html = fetch_page(url)

    except FetchError as exc:
        logger.info(
            "Falling back to Playwright | url=%s | reason=%s",
            url,
            exc,
        )

        return extract_with_playwright(
            url=url,
            selector=selector,
            allow_missing=allow_missing
        )

    try:
        return extract_element(
            html=html,
            selector=selector,
            allow_missing=allow_missing
        )

    except ExtractionError as exc:

        if "No element found" not in str(exc):
            raise

        logger.info(
            "Falling back to Playwright | url=%s | selector=%s",
            url,
            selector,
        )

        return extract_with_playwright(
            url=url,
            selector=selector,
            allow_missing=allow_missing
        )