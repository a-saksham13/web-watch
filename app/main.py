from contextlib import asynccontextmanager
import logging
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, status, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from .database import Base, engine, get_db
from .evaluator import validate_rule
from .models import Monitor
from .runner import run_monitor
from .schemas import (
    MonitorCreate,
    MonitorResponse,
    MonitorUpdate,
    ObservationResponse,
)
from .scheduler import start_scheduler


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)


Base.metadata.create_all(bind=engine)


@asynccontextmanager
async def lifespan(app: FastAPI):
    scheduler = start_scheduler()

    yield

    scheduler.shutdown()


app = FastAPI(
    title="WebWatch",
    description="General-purpose web monitoring platform",
    version="0.1.0",
    lifespan=lifespan,
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(
    request: Request,
    exc: Exception,
):
    logging.getLogger(__name__).exception(
        "Unhandled API exception | method=%s | path=%s",
        request.method,
        request.url.path,
    )

    return JSONResponse(
        status_code=500,
        content={
            "detail": "An internal server error occurred."
        },
    )


# Path to the frontend directory.
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


# Serve CSS and JavaScript files.
app.mount(
    "/static",
    StaticFiles(directory=FRONTEND_DIR),
    name="static",
)


@app.get("/", include_in_schema=False)
def frontend():
    return FileResponse(
        FRONTEND_DIR / "index.html"
    )


@app.post(
    "/monitors",
    response_model=MonitorResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_monitor(
    monitor: MonitorCreate,
    db: Session = Depends(get_db),
):
    try:
        validate_rule(
            data_type=monitor.data_type,
            operator=monitor.operator,
        )

    except ValueError as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


    new_monitor = Monitor(
        url=monitor.url,
        selector=monitor.selector,
        data_type=monitor.data_type.value,
        operator=monitor.operator.value,
        expected_value=monitor.expected_value,
        interval_minutes=monitor.interval_minutes,
        email=monitor.email,
    )

    db.add(new_monitor)

    db.commit()

    db.refresh(new_monitor)

    return new_monitor


@app.get(
    "/monitors",
    response_model=list[MonitorResponse],
)
def get_monitors(
    db: Session = Depends(get_db),
):
    return db.query(Monitor).all()


@app.get(
    "/monitors/{monitor_id}",
    response_model=MonitorResponse,
)
def get_monitor(
    monitor_id: int,
    db: Session = Depends(get_db),
):
    monitor = db.get(
        Monitor,
        monitor_id
    )

    if monitor is None:

        raise HTTPException(
            status_code=404,
            detail="Monitor not found",
        )

    return monitor


@app.patch(
    "/monitors/{monitor_id}",
    response_model=MonitorResponse,
)
def update_monitor(
    monitor_id: int,
    updates: MonitorUpdate,
    db: Session = Depends(get_db),
):
    monitor = db.get(
        Monitor,
        monitor_id
    )

    if monitor is None:

        raise HTTPException(
            status_code=404,
            detail="Monitor not found",
        )


    final_data_type = (
        updates.data_type.value
        if updates.data_type is not None
        else monitor.data_type
    )


    final_operator = (
        updates.operator.value
        if updates.operator is not None
        else monitor.operator
    )


    try:

        validate_rule(
            data_type=final_data_type,
            operator=final_operator,
        )

    except ValueError as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


    # Track whether the monitoring rule itself changed.
    rule_changed = (
        updates.url is not None
        or updates.selector is not None
        or updates.data_type is not None
        or updates.operator is not None
        or "expected_value" in updates.model_fields_set
    )


    if updates.url is not None:
        monitor.url = updates.url


    if updates.selector is not None:
        monitor.selector = updates.selector


    if updates.data_type is not None:
        monitor.data_type = (
            updates.data_type.value
        )


    if updates.operator is not None:
        monitor.operator = (
            updates.operator.value
        )


    if "expected_value" in updates.model_fields_set:
        monitor.expected_value = (
            updates.expected_value
        )


    if updates.interval_minutes is not None:
        monitor.interval_minutes = (
            updates.interval_minutes
        )


    if updates.email is not None:
        monitor.email = updates.email


    if updates.active is not None:
        monitor.active = updates.active


    # A changed rule is a new monitoring condition.
    # The next successful check should be allowed to
    # trigger a fresh notification.
    if rule_changed:
        monitor.last_condition_triggered = False


    db.commit()

    db.refresh(monitor)

    return monitor


@app.delete(
    "/monitors/{monitor_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_monitor(
    monitor_id: int,
    db: Session = Depends(get_db),
):
    monitor = db.get(
        Monitor,
        monitor_id
    )

    if monitor is None:

        raise HTTPException(
            status_code=404,
            detail="Monitor not found",
        )

    db.delete(monitor)

    db.commit()


@app.post(
    "/monitors/{monitor_id}/run",
)
def run_monitor_now(
    monitor_id: int,
    db: Session = Depends(get_db),
):
    monitor = db.get(
        Monitor,
        monitor_id
    )

    if monitor is None:

        raise HTTPException(
            status_code=404,
            detail="Monitor not found",
        )

    return run_monitor(
        monitor=monitor,
        db=db,
    )


@app.get(
    "/monitors/{monitor_id}/observations",
    response_model=list[ObservationResponse],
)
def get_observations(
    monitor_id: int,
    db: Session = Depends(get_db),
):
    monitor = db.get(
        Monitor,
        monitor_id
    )

    if monitor is None:

        raise HTTPException(
            status_code=404,
            detail="Monitor not found",
        )

    return monitor.observations