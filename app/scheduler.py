import logging
from datetime import datetime, timedelta, timezone

from apscheduler.schedulers.background import BackgroundScheduler

from .database import SessionLocal
from .models import Monitor
from .runner import run_monitor


logger = logging.getLogger(__name__)


SCHEDULER_POLL_INTERVAL_SECONDS = 60


def is_monitor_due(
    monitor: Monitor,
    now: datetime
) -> bool:
    """
    Return True when a monitor should be checked.

    A monitor is due when:
    - it has never been checked, or
    - its configured interval has elapsed since the last check.
    """

    if monitor.last_checked_at is None:
        return True

    last_checked = monitor.last_checked_at

    if last_checked.tzinfo is None:
        last_checked = last_checked.replace(
            tzinfo=timezone.utc
        )

    next_check_time = (
        last_checked
        + timedelta(minutes=monitor.interval_minutes)
    )

    return now >= next_check_time


def check_due_monitors() -> None:
    """
    Find all active monitors that are due and run them.

    A failure in one monitor must never prevent other monitors
    from being checked.
    """

    db = SessionLocal()

    try:
        monitors = (
            db.query(Monitor)
            .filter(Monitor.active.is_(True))
            .all()
        )

        now = datetime.now(timezone.utc)

        for monitor in monitors:

            if not is_monitor_due(
                monitor,
                now
            ):
                continue

            logger.info(
                "Scheduled monitor execution started | "
                "monitor_id=%s | url=%s",
                monitor.id,
                monitor.url,
            )

            try:
                result = run_monitor(
                    monitor=monitor,
                    db=db,
                )

                if result.success:

                    logger.info(
                        "Scheduled monitor execution completed | "
                        "monitor_id=%s | "
                        "triggered=%s | "
                        "notification_sent=%s",
                        result.monitor_id,
                        result.triggered,
                        result.notification_sent,
                    )

                else:

                    logger.warning(
                        "Scheduled monitor execution failed | "
                        "monitor_id=%s | "
                        "error=%s",
                        result.monitor_id,
                        result.error,
                    )

            except Exception:

                # This is the final isolation boundary:
                # an unexpected error in one monitor must not
                # terminate the scheduler.
                logger.exception(
                    "Unexpected scheduled monitor failure | "
                    "monitor_id=%s | url=%s",
                    monitor.id,
                    monitor.url,
                )

    except Exception:

        # Protect the scheduler itself from unexpected database
        # or scheduler-loop failures.
        logger.exception(
            "Unexpected scheduler cycle failure"
        )

    finally:
        db.close()


def start_scheduler() -> BackgroundScheduler:
    """
    Create and start the WebWatch scheduler.
    """

    scheduler = BackgroundScheduler()

    scheduler.add_job(
        check_due_monitors,
        trigger="interval",
        seconds=SCHEDULER_POLL_INTERVAL_SECONDS,
        id="check_due_monitors",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )

    scheduler.start()

    logger.info(
        "WebWatch scheduler started | "
        "poll_interval_seconds=%s",
        SCHEDULER_POLL_INTERVAL_SECONDS,
    )

    return scheduler