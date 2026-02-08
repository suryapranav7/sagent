"""
Hospital Scheduling System - Contracts Package
"""
from .enums import (
    Intent, Specialty, AppointmentState, RoomType,
    FailureCategory, FailureCode
)
from .schemas import (
    UserRequest, IntentResponse, IntentEntities,
    TimeWindow, NormalizedTime,
    SchedulingRequest, SchedulingConstraints,
    AppointmentSlot, SchedulerSuccess, SchedulerFailure,
    FailureResponse, ChatResponse,
    RescheduleRequest, CancelRequest
)

__all__ = [
    # Enums
    "Intent", "Specialty", "AppointmentState", "RoomType",
    "FailureCategory", "FailureCode",
    # Schemas
    "UserRequest", "IntentResponse", "IntentEntities",
    "TimeWindow", "NormalizedTime",
    "SchedulingRequest", "SchedulingConstraints",
    "AppointmentSlot", "SchedulerSuccess", "SchedulerFailure",
    "FailureResponse", "ChatResponse",
    "RescheduleRequest", "CancelRequest"
]
