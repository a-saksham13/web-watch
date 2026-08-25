import logging

from app.enums import Operator
from app.models import Monitor
from app.notifier import NotificationError
from app.runner import run_monitor
from app.scraper import (
    ExtractionError,
    FetchError,
)


def create_monitor(
    db_session,
    *,
    data_type="text",
    operator="contains",
    expected_value="Example",
):
    monitor = Monitor(
        url="https://example.com",
        selector="h1",
        data_type=data_type,
        operator=operator,
        expected_value=expected_value,
        interval_minutes=30,
        email="test@example.com",
    )

    db_session.add(monitor)
    db_session.commit()
    db_session.refresh(monitor)

    return monitor


def test_run_monitor_success(
    db_session,
    mocker,
):
    monitor = create_monitor(
        db_session
    )

    mocker.patch(
        "app.runner.scrape_element",
        return_value="Example Domain",
    )

    mock_send_email = mocker.patch(
        "app.runner.send_email"
    )

    result = run_monitor(
        monitor,
        db_session,
    )

    assert result.success is True
    assert result.triggered is True
    assert result.notification_sent is True
    assert result.value == "Example Domain"
    assert result.previous_value is None
    assert result.error is None

    mock_send_email.assert_called_once()

    assert monitor.last_value == "Example Domain"
    assert monitor.last_condition_triggered is True
    assert monitor.last_checked_at is not None

    assert len(monitor.observations) == 1

    observation = monitor.observations[0]

    assert observation.success is True
    assert observation.value == "Example Domain"
    assert observation.error is None


def test_condition_only_notifies_once(
    db_session,
    mocker,
):
    monitor = create_monitor(
        db_session
    )

    mocker.patch(
        "app.runner.scrape_element",
        return_value="Example Domain",
    )

    mock_send_email = mocker.patch(
        "app.runner.send_email"
    )

    first_result = run_monitor(
        monitor,
        db_session,
    )

    second_result = run_monitor(
        monitor,
        db_session,
    )

    assert first_result.triggered is True
    assert first_result.notification_sent is True

    assert second_result.triggered is True
    assert second_result.notification_sent is False

    assert mock_send_email.call_count == 1


def test_condition_can_trigger_again_after_reset(
    db_session,
    mocker,
):
    monitor = create_monitor(
        db_session
    )

    mock_scrape = mocker.patch(
        "app.runner.scrape_element",
        side_effect=[
            "Example Domain",
            "Other Domain",
            "Example Domain",
        ],
    )

    mock_send_email = mocker.patch(
        "app.runner.send_email"
    )

    first_result = run_monitor(
        monitor,
        db_session,
    )

    second_result = run_monitor(
        monitor,
        db_session,
    )

    third_result = run_monitor(
        monitor,
        db_session,
    )

    assert first_result.notification_sent is True

    assert second_result.triggered is False
    assert second_result.notification_sent is False

    assert third_result.triggered is True
    assert third_result.notification_sent is True

    assert mock_scrape.call_count == 3
    assert mock_send_email.call_count == 2


def test_changed_operator(
    db_session,
    mocker,
):
    monitor = create_monitor(
        db_session,
        operator=Operator.CHANGED.value,
        expected_value=None,
    )

    mocker.patch(
        "app.runner.scrape_element",
        side_effect=[
            "Version A",
            "Version A",
            "Version B",
        ],
    )

    mock_send_email = mocker.patch(
        "app.runner.send_email"
    )

    first_result = run_monitor(
        monitor,
        db_session,
    )

    second_result = run_monitor(
        monitor,
        db_session,
    )

    third_result = run_monitor(
        monitor,
        db_session,
    )

    assert first_result.triggered is False
    assert first_result.notification_sent is False

    assert second_result.triggered is False
    assert second_result.notification_sent is False

    assert third_result.triggered is True
    assert third_result.notification_sent is True

    assert mock_send_email.call_count == 1


def test_exists_operator_when_element_present(
    db_session,
    mocker,
):
    monitor = create_monitor(
        db_session,
        operator=Operator.EXISTS.value,
        expected_value=None,
    )

    mocker.patch(
        "app.runner.scrape_element",
        return_value="Found element",
    )

    mock_send_email = mocker.patch(
        "app.runner.send_email"
    )

    result = run_monitor(
        monitor,
        db_session,
    )

    assert result.success is True
    assert result.triggered is True
    assert result.notification_sent is True
    assert result.value == "True"

    mock_send_email.assert_called_once()


def test_exists_operator_when_element_missing(
    db_session,
    mocker,
):
    monitor = create_monitor(
        db_session,
        operator=Operator.EXISTS.value,
        expected_value=None,
    )

    mocker.patch(
        "app.runner.scrape_element",
        return_value=None,
    )

    mock_send_email = mocker.patch(
        "app.runner.send_email"
    )

    result = run_monitor(
        monitor,
        db_session,
    )

    assert result.success is True
    assert result.triggered is False
    assert result.notification_sent is False
    assert result.value == "False"

    mock_send_email.assert_not_called()


def test_fetch_failure_is_recorded(
    db_session,
    mocker,
    caplog,
):
    monitor = create_monitor(
        db_session
    )

    mocker.patch(
        "app.runner.scrape_element",
        side_effect=FetchError(
            "Request timed out"
        ),
    )

    with caplog.at_level(
        logging.WARNING,
        logger="app.runner",
    ):
        result = run_monitor(
            monitor,
            db_session,
        )

    assert result.success is False
    assert result.triggered is False
    assert result.notification_sent is False
    assert result.value is None
    assert result.error == "Request timed out"

    assert len(monitor.observations) == 1

    observation = monitor.observations[0]

    assert observation.success is False
    assert observation.error == "Request timed out"

    assert "error_type=fetch" in caplog.text
    assert "Request timed out" in caplog.text


def test_extraction_failure_is_recorded(
    db_session,
    mocker,
    caplog,
):
    monitor = create_monitor(
        db_session
    )

    mocker.patch(
        "app.runner.scrape_element",
        side_effect=ExtractionError(
            "No element found"
        ),
    )

    with caplog.at_level(
        logging.WARNING,
        logger="app.runner",
    ):
        result = run_monitor(
            monitor,
            db_session,
        )

    assert result.success is False
    assert result.error == "No element found"

    observation = monitor.observations[0]

    assert observation.success is False
    assert observation.error == "No element found"

    assert "error_type=extraction" in caplog.text


def test_notification_failure_is_recorded_and_retryable(
    db_session,
    mocker,
    caplog,
):
    monitor = create_monitor(
        db_session
    )

    mocker.patch(
        "app.runner.scrape_element",
        return_value="Example Domain",
    )

    mocker.patch(
        "app.runner.send_email",
        side_effect=NotificationError(
            "SMTP server unavailable"
        ),
    )

    with caplog.at_level(
        logging.WARNING,
        logger="app.runner",
    ):
        result = run_monitor(
            monitor,
            db_session,
        )

    assert result.success is True
    assert result.triggered is True
    assert result.notification_sent is False
    assert result.error == "SMTP server unavailable"

    observation = monitor.observations[0]

    assert observation.success is True
    assert observation.error == "SMTP server unavailable"

    # Because the alert wasn't successfully sent, the condition
    # should remain eligible for another notification attempt.
    assert monitor.last_condition_triggered is False

    assert "Notification failed" in caplog.text


def test_unexpected_exception_is_reraised(
    db_session,
    mocker,
    caplog,
):
    monitor = create_monitor(
        db_session
    )

    mocker.patch(
        "app.runner.scrape_element",
        side_effect=RuntimeError(
            "Unexpected bug"
        ),
    )

    with caplog.at_level(
        logging.ERROR,
        logger="app.runner",
    ):

        try:
            run_monitor(
                monitor,
                db_session,
            )

            assert False, (
                "Expected RuntimeError to be re-raised"
            )

        except RuntimeError as exc:
            assert str(exc) == "Unexpected bug"

    assert (
        "Unexpected monitor failure"
        in caplog.text
    )


def test_run_logs_duration(
    db_session,
    mocker,
    caplog,
):
    monitor = create_monitor(
        db_session
    )

    mocker.patch(
        "app.runner.scrape_element",
        return_value="Example Domain",
    )

    mocker.patch(
        "app.runner.send_email"
    )

    with caplog.at_level(
        logging.INFO,
        logger="app.runner",
    ):
        result = run_monitor(
            monitor,
            db_session,
        )

    assert result.success is True

    assert (
        "Monitor run started"
        in caplog.text
    )

    assert (
        "Monitor run completed"
        in caplog.text
    )

    assert "duration_ms=" in caplog.text