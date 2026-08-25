import requests

from app.scraper import (
    FetchError,
    fetch_page,
    scrape_element,
)


def test_fetch_page_succeeds(
    mocker
):
    mock_response = mocker.Mock()

    mock_response.ok = True
    mock_response.text = "<h1>Hello</h1>"

    mock_get = mocker.patch(
        "app.scraper.requests.get",
        return_value=mock_response
    )

    mocker.patch(
        "app.scraper.rate_limiter.wait"
    )

    result = fetch_page(
        "https://example.com"
    )

    assert result == "<h1>Hello</h1>"
    mock_get.assert_called_once()


def test_fetch_page_retries_on_timeout(
    mocker
):
    mocker.patch(
        "app.scraper.rate_limiter.wait"
    )

    mocker.patch(
        "app.scraper.time.sleep"
    )

    mock_get = mocker.patch(
        "app.scraper.requests.get",
        side_effect=[
            requests.exceptions.Timeout(),
            requests.exceptions.Timeout(),
            mocker.Mock(
                ok=True,
                text="<h1>Success</h1>"
            ),
        ]
    )

    result = fetch_page(
        "https://example.com"
    )

    assert result == "<h1>Success</h1>"
    assert mock_get.call_count == 3


def test_fetch_page_retries_on_server_error(
    mocker
):
    mocker.patch(
        "app.scraper.rate_limiter.wait"
    )

    mocker.patch(
        "app.scraper.time.sleep"
    )

    retry_response = mocker.Mock()

    retry_response.ok = False
    retry_response.status_code = 503
    retry_response.headers = {}

    success_response = mocker.Mock()

    success_response.ok = True
    success_response.text = "<h1>Recovered</h1>"

    mock_get = mocker.patch(
        "app.scraper.requests.get",
        side_effect=[
            retry_response,
            success_response,
        ]
    )

    result = fetch_page(
        "https://example.com"
    )

    assert result == "<h1>Recovered</h1>"
    assert mock_get.call_count == 2


def test_fetch_page_does_not_retry_404(
    mocker
):
    mocker.patch(
        "app.scraper.rate_limiter.wait"
    )

    mocker.patch(
        "app.scraper.time.sleep"
    )

    response = mocker.Mock()

    response.ok = False
    response.status_code = 404

    mock_get = mocker.patch(
        "app.scraper.requests.get",
        return_value=response
    )

    try:
        fetch_page(
            "https://example.com/not-found"
        )

        assert False, "Expected FetchError"

    except FetchError as exc:
        assert "404" in str(exc)

    assert mock_get.call_count == 1


def test_fetch_page_uses_retry_after_for_429(
    mocker
):
    mocker.patch(
        "app.scraper.rate_limiter.wait"
    )

    mock_sleep = mocker.patch(
        "app.scraper.time.sleep"
    )

    response_429 = mocker.Mock()

    response_429.ok = False
    response_429.status_code = 429
    response_429.headers = {
        "Retry-After": "7"
    }

    response_success = mocker.Mock()

    response_success.ok = True
    response_success.text = "success"

    mocker.patch(
        "app.scraper.requests.get",
        side_effect=[
            response_429,
            response_success,
        ]
    )

    result = fetch_page(
        "https://example.com"
    )

    assert result == "success"

    mock_sleep.assert_any_call(7.0)


def test_scrape_uses_static_html_first(
    mocker
):
    mocker.patch(
        "app.scraper.fetch_page",
        return_value="<h1>Hello</h1>"
    )

    mock_playwright = mocker.patch(
        "app.scraper.extract_with_playwright"
    )

    result = scrape_element(
        url="https://example.com",
        selector="h1"
    )

    assert result == "Hello"

    mock_playwright.assert_not_called()


def test_rate_limiter_waits_between_same_domain_requests(
    mocker
):
    from app.scraper import DomainRateLimiter

    limiter = DomainRateLimiter(
        min_interval=1.0
    )

    mocker.patch(
        "app.scraper.time.monotonic",
        side_effect=[
            100.0,
            100.0,
            100.2,
            100.2,
        ]
    )

    mock_sleep = mocker.patch(
        "app.scraper.time.sleep"
    )

    limiter.wait(
        "https://example.com/page1"
    )

    limiter.wait(
        "https://example.com/page2"
    )

    mock_sleep.assert_called_once()


def test_rate_limiter_is_per_domain(
    mocker
):
    from app.scraper import DomainRateLimiter

    limiter = DomainRateLimiter(
        min_interval=1.0
    )

    mocker.patch(
        "app.scraper.time.monotonic",
        side_effect=[
            100.0,
            100.0,
            100.2,
            100.2,
        ]
    )

    mock_sleep = mocker.patch(
        "app.scraper.time.sleep"
    )

    limiter.wait(
        "https://example.com"
    )

    limiter.wait(
        "https://another.com"
    )

    mock_sleep.assert_not_called()