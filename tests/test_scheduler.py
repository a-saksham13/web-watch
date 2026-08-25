from datetime import datetime, timedelta, timezone

from app.models import Monitor
from app.scheduler import is_monitor_due


def test_monitor_without_previous_check_is_due():
    monitor = Monitor(
        interval_minutes=30
    )

    now = datetime.now(timezone.utc)

    assert is_monitor_due(
        monitor,
        now
    ) is True


def test_monitor_is_not_due_before_interval():
    now = datetime.now(timezone.utc)

    monitor = Monitor(
        interval_minutes=30,
        last_checked_at=now - timedelta(minutes=10)
    )

    assert is_monitor_due(
        monitor,
        now
    ) is False


def test_monitor_is_due_after_interval():
    now = datetime.now(timezone.utc)

    monitor = Monitor(
        interval_minutes=30,
        last_checked_at=now - timedelta(minutes=31)
    )

    assert is_monitor_due(
        monitor,
        now
    ) is True


def test_monitor_is_due_exactly_at_interval():
    now = datetime.now(timezone.utc)

    monitor = Monitor(
        interval_minutes=30,
        last_checked_at=now - timedelta(minutes=30)
    )

    assert is_monitor_due(
        monitor,
        now
    ) is True


def test_scheduler_continues_when_monitor_fails(
    mocker,
    db_session,
):
    from app.scheduler import check_due_monitors

    from app.models import Monitor

    monitor = Monitor(
        url="https://example.com",
        selector="h1",
        data_type="text",
        operator="contains",
        expected_value="Example",
        interval_minutes=1,
        email="test@example.com",
    )

    db_session.add(monitor)
    db_session.commit()