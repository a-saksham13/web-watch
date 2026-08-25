from dataclasses import dataclass
from datetime import datetime, timezone
import logging
import time

from sqlalchemy.orm import Session

from .enums import Operator
from .evaluator import process_value
from .models import Monitor, Observation
from .notifier import NotificationError, send_email
from .scraper import (
    ExtractionError,
    FetchError,
    scrape_element,
)


logger = logging.getLogger(__name__)


@dataclass
class MonitorRunResult:
    monitor_id: int
    success: bool
    triggered: bool
    notification_sent: bool
    value: str | None
    previous_value: str | None
    error: str | None


def build_notification(
    monitor: Monitor,
    current_value: str,
    previous_value: str | None
) -> tuple[str, str]:
    """
    Build the subject and body for a monitor alert.
    """

    if monitor.operator == Operator.CHANGED.value:
        subject = "WebWatch: monitored content changed"

        body = (
            "A monitored webpage has changed.\n\n"
            f"URL: {monitor.url}\n"
            f"Selector: {monitor.selector}\n\n"
            f"Previous value: {previous_value}\n"
            f"Current value: {current_value}\n"
        )

    elif monitor.operator == Operator.EXISTS.value:
        subject = "WebWatch: monitored element found"

        body = (
            "A monitored element has appeared on a webpage.\n\n"
            f"URL: {monitor.url}\n"
            f"Selector: {monitor.selector}\n\n"
            "The selected element now exists."
        )

    else:
        subject = "WebWatch: condition triggered"

        body = (
            "A monitoring condition has been triggered.\n\n"
            f"URL: {monitor.url}\n"
            f"Selector: {monitor.selector}\n"
            f"Condition: {monitor.operator}\n"
            f"Expected value: {monitor.expected_value}\n"
            f"Current value: {current_value}\n"
        )

    return subject, body


def run_monitor(
    monitor: Monitor,
    db: Session
) -> MonitorRunResult:
    """
    Execute one monitoring cycle for a monitor.

    Steps:
        1. Fetch webpage.
        2. Extract target content.
        3. Evaluate configured rule.
        4. Store observation.
        5. Send notification if necessary.
        6. Update monitor state.

    Expected scraper, parsing, and notification failures are
    converted into structured results.

    Unexpected programming/database errors are re-raised so that
    the scheduler can log the full traceback.
    """

    start_time = time.perf_counter()

    logger.info(
        "Monitor run started | monitor_id=%s | url=%s",
        monitor.id,
        monitor.url,
    )

    checked_at = datetime.now(timezone.utc)
    previous_value = monitor.last_value

    try:
        allow_missing = (
            monitor.operator == Operator.EXISTS.value
        )

        raw_value = scrape_element(
            url=monitor.url,
            selector=monitor.selector,
            allow_missing=allow_missing,
        )

        current_value, triggered = process_value(
            raw_value=raw_value,
            data_type=monitor.data_type,
            operator=monitor.operator,
            expected_value=monitor.expected_value,
            previous_value=previous_value,
        )

        stored_value = str(current_value)

        notification_sent = False

        # `changed` should notify every time the value changes.
        if monitor.operator == Operator.CHANGED.value:
            should_notify = triggered

        # Other operators should notify only when the condition
        # transitions from false -> true.
        else:
            should_notify = (
                triggered
                and not monitor.last_condition_triggered
            )

        if should_notify:
            subject, body = build_notification(
                monitor=monitor,
                current_value=stored_value,
                previous_value=previous_value,
            )

            try:
                send_email(
                    recipient=monitor.email,
                    subject=subject,
                    body=body,
                )

                notification_sent = True

            except NotificationError as exc:
                notification_error = str(exc)

                logger.warning(
                    "Notification failed | "
                    "monitor_id=%s | "
                    "error=%s",
                    monitor.id,
                    notification_error,
                )

                observation = Observation(
                    monitor_id=monitor.id,
                    value=stored_value,
                    checked_at=checked_at,
                    success=True,
                    error=notification_error,
                )

                db.add(observation)

                monitor.last_value = stored_value
                monitor.last_checked_at = checked_at

                # Keep the previous condition state so the next
                # monitor run can retry the notification.
                db.commit()

                duration_ms = (
                    time.perf_counter() - start_time
                ) * 1000

                logger.info(
                    "Monitor run completed with notification "
                    "failure | "
                    "monitor_id=%s | "
                    "triggered=%s | "
                    "notification_sent=%s | "
                    "duration_ms=%.0f",
                    monitor.id,
                    triggered,
                    False,
                    duration_ms,
                )

                return MonitorRunResult(
                    monitor_id=monitor.id,
                    success=True,
                    triggered=triggered,
                    notification_sent=False,
                    value=stored_value,
                    previous_value=previous_value,
                    error=notification_error,
                )

        observation = Observation(
            monitor_id=monitor.id,
            value=stored_value,
            checked_at=checked_at,
            success=True,
            error=None,
        )

        db.add(observation)

        monitor.last_value = stored_value
        monitor.last_checked_at = checked_at

        # For `changed`, we don't use this state to suppress
        # notifications.
        if monitor.operator != Operator.CHANGED.value:
            monitor.last_condition_triggered = triggered
        else:
            monitor.last_condition_triggered = False

        db.commit()

        duration_ms = (
            time.perf_counter() - start_time
        ) * 1000

        logger.info(
            "Monitor run completed | "
            "monitor_id=%s | "
            "triggered=%s | "
            "notification_sent=%s | "
            "duration_ms=%.0f",
            monitor.id,
            triggered,
            notification_sent,
            duration_ms,
        )

        return MonitorRunResult(
            monitor_id=monitor.id,
            success=True,
            triggered=triggered,
            notification_sent=notification_sent,
            value=stored_value,
            previous_value=previous_value,
            error=None,
        )

    except FetchError as exc:
        error_message = str(exc)

        logger.warning(
            "Monitor scrape failed | "
            "monitor_id=%s | "
            "error_type=fetch | "
            "error=%s",
            monitor.id,
            error_message,
        )

        observation = Observation(
            monitor_id=monitor.id,
            value="",
            checked_at=checked_at,
            success=False,
            error=error_message,
        )

        db.add(observation)

        # A failed check should not change the previous condition
        # state. We only update when this monitor was actually checked.
        monitor.last_checked_at = checked_at

        db.commit()

        duration_ms = (
            time.perf_counter() - start_time
        ) * 1000

        logger.info(
            "Monitor run completed with fetch failure | "
            "monitor_id=%s | "
            "duration_ms=%.0f",
            monitor.id,
            duration_ms,
        )

        return MonitorRunResult(
            monitor_id=monitor.id,
            success=False,
            triggered=False,
            notification_sent=False,
            value=None,
            previous_value=previous_value,
            error=error_message,
        )

    except ExtractionError as exc:
        error_message = str(exc)

        logger.warning(
            "Monitor scrape failed | "
            "monitor_id=%s | "
            "error_type=extraction | "
            "error=%s",
            monitor.id,
            error_message,
        )

        observation = Observation(
            monitor_id=monitor.id,
            value="",
            checked_at=checked_at,
            success=False,
            error=error_message,
        )

        db.add(observation)

        monitor.last_checked_at = checked_at

        db.commit()

        duration_ms = (
            time.perf_counter() - start_time
        ) * 1000

        logger.info(
            "Monitor run completed with extraction failure | "
            "monitor_id=%s | "
            "duration_ms=%.0f",
            monitor.id,
            duration_ms,
        )

        return MonitorRunResult(
            monitor_id=monitor.id,
            success=False,
            triggered=False,
            notification_sent=False,
            value=None,
            previous_value=previous_value,
            error=error_message,
        )

    except ValueError as exc:
        error_message = str(exc)

        logger.warning(
            "Monitor processing failed | "
            "monitor_id=%s | "
            "error_type=validation_or_parsing | "
            "error=%s",
            monitor.id,
            error_message,
        )

        observation = Observation(
            monitor_id=monitor.id,
            value="",
            checked_at=checked_at,
            success=False,
            error=error_message,
        )

        db.add(observation)

        monitor.last_checked_at = checked_at

        db.commit()

        duration_ms = (
            time.perf_counter() - start_time
        ) * 1000

        logger.info(
            "Monitor run completed with processing failure | "
            "monitor_id=%s | "
            "duration_ms=%.0f",
            monitor.id,
            duration_ms,
        )

        return MonitorRunResult(
            monitor_id=monitor.id,
            success=False,
            triggered=False,
            notification_sent=False,
            value=None,
            previous_value=previous_value,
            error=error_message,
        )

    except Exception:
        # Unexpected errors should not be silently swallowed.
        # Roll back the current transaction and let the scheduler
        # log the full traceback.
        db.rollback()

        duration_ms = (
            time.perf_counter() - start_time
        ) * 1000

        logger.error(
            "Unexpected monitor failure | "
            "monitor_id=%s | "
            "duration_ms=%.0f",
            monitor.id,
            duration_ms,
        )

        raise