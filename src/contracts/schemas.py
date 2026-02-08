"""
Hospital Scheduling System - Pydantic Schemas

All contracts are defined here. request_id is MANDATORY in every contract.
"""
from datetime import datetime, date, time
from typing import Optional
from uuid import UUID, uuid4
from pydantic import BaseModel, Field

from .enums import (
    Intent, Specialty, AppointmentState, RoomType,
    FailureCategory, FailureCode
)


# =============================================================================
# User Request (Input from Patient)
# =============================================================================

class UserRequest(BaseModel):
    """Raw input from patient chat."""
    request_id: UUID = Field(default_factory=uuid4)
    user_id: str
    text: str
    locale: str = "en-IN"
    timezone: str = "Asia/Kolkata"
    dry_run: bool = False  # If true, don't write to DB


# =============================================================================
# Intent Interpreter Contracts
# =============================================================================

class IntentEntities(BaseModel):
    """Extracted entities from user text."""
    specialty: Optional[Specialty] = None
    preferred_doctor_name: Optional[str] = None
    date_expression: Optional[str] = None
    time_expression: Optional[str] = None
    appointment_id: Optional[str] = None  # For cancel/reschedule


class IntentResponse(BaseModel):
    """LLM intent parsing output - strict schema."""
    request_id: UUID
    intent: Intent
    entities: IntentEntities
    confidence: float = Field(ge=0.0, le=1.0)
    needs_clarification: bool = False
    clarification_question: Optional[str] = None


# =============================================================================
# Time Normalizer Contracts
# =============================================================================

class TimeWindow(BaseModel):
    """Normalized time window."""
    start: time
    end: time


class NormalizedTime(BaseModel):
    """Output from time normalizer."""
    date: date
    time_window: TimeWindow


# =============================================================================
# Scheduling Contracts
# =============================================================================

class SchedulingConstraints(BaseModel):
    """Constraints for the scheduler."""
    specialty: Specialty
    preferred_doctor_id: Optional[str] = None
    date: date
    time_window: TimeWindow


class SchedulingRequest(BaseModel):
    """Input to the scheduling engine."""
    request_id: UUID
    appointment_type: str = "CONSULTATION"
    constraints: SchedulingConstraints
    dry_run: bool = False


class AppointmentSlot(BaseModel):
    """A scheduled appointment slot."""
    doctor_id: str
    doctor_name: str
    room_id: str
    start_time: datetime
    end_time: datetime


class SchedulerSuccess(BaseModel):
    """Successful scheduling result."""
    request_id: UUID
    status: str = "SUCCESS"
    appointment: AppointmentSlot


class SchedulerFailure(BaseModel):
    """Failed scheduling result."""
    request_id: UUID
    status: str = "FAILED"
    failure_reason: FailureCode
    explanation: str


# =============================================================================
# Failure Response (Universal)
# =============================================================================

class FailureResponse(BaseModel):
    """Canonical failure object for all layers."""
    request_id: UUID
    category: FailureCategory
    code: FailureCode
    retryable: bool
    user_message: str
    internal_message: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.now)


# =============================================================================
# API Response Contracts
# =============================================================================

class ChatResponse(BaseModel):
    """Response to user chat request."""
    request_id: UUID
    success: bool
    message: str
    appointment: Optional[AppointmentSlot] = None
    needs_clarification: bool = False
    clarification_question: Optional[str] = None


# =============================================================================
# Rescheduling Contracts
# =============================================================================

class RescheduleRequest(BaseModel):
    """Request to reschedule an appointment."""
    request_id: UUID = Field(default_factory=uuid4)
    appointment_id: str
    new_date_expression: Optional[str] = None
    new_time_expression: Optional[str] = None
    dry_run: bool = False


class CancelRequest(BaseModel):
    """Request to cancel an appointment."""
    request_id: UUID = Field(default_factory=uuid4)
    appointment_id: str


# =============================================================================
# Doctor Management Contracts
# =============================================================================

class DoctorCreate(BaseModel):
    """Create a new doctor."""
    name: str
    specialty: Specialty

class DoctorUpdate(BaseModel):
    """Update doctor info."""
    name: Optional[str] = None
    specialty: Optional[Specialty] = None

class DoctorResponse(BaseModel):
    """Doctor response for API."""
    id: str
    name: str
    specialty: str

class AvailabilityCreate(BaseModel):
    """Add availability window for a doctor."""
    date: date
    start_time: time
    end_time: time

class AvailabilityResponse(BaseModel):
    """Availability window response."""
    id: str
    doctor_id: str
    date: date
    start_time: time
    end_time: time
