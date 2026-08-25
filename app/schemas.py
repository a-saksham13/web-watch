from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from .enums import DataType, Operator


class MonitorCreate(BaseModel):
    url: str

    selector: str = Field(
        min_length=1,
        max_length=500
    )

    data_type: DataType

    operator: Operator

    expected_value: str | None = None

    interval_minutes: int = Field(
        gt=0,
        le=1440
    )

    email: EmailStr


class MonitorUpdate(BaseModel):
    url: str | None = None

    selector: str | None = Field(
        default=None,
        min_length=1,
        max_length=500
    )

    data_type: DataType | None = None

    operator: Operator | None = None

    expected_value: str | None = None

    interval_minutes: int | None = Field(
        default=None,
        gt=0,
        le=1440
    )

    email: EmailStr | None = None

    active: bool | None = None


class MonitorResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    url: str
    selector: str
    data_type: DataType
    operator: Operator
    expected_value: str | None
    interval_minutes: int
    email: EmailStr
    active: bool
    last_value: str | None
    last_condition_triggered: bool
    last_checked_at: datetime | None
    created_at: datetime


class ObservationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    monitor_id: int
    value: str
    checked_at: datetime
    success: bool
    error: str | None