"""
Hospital Scheduling System - Rescheduling Logic

SAFE mode rescheduling: cancel + re-book pattern.
NO auto-shifting of other patients.
"""
from typing import Union, Optional
from uuid import UUID

from sqlalchemy.orm import Session

from src.contracts.schemas import (
    SchedulingRequest, SchedulingConstraints, SchedulerSuccess, SchedulerFailure,
    RescheduleRequest, TimeWindow
)
from src.contracts.enums import FailureCode, AppointmentState
from src.database.repository import HospitalRepository
from src.time_normalizer import TimeNormalizer, TimeNormalizationError
from .scheduler import Scheduler


class RescheduleHandler:
    """
    Handles appointment rescheduling in SAFE mode.
    
    SAFE mode means:
    - Original appointment is soft-cancelled
    - New slot is searched
    - If success: create new appointment, mark old as RESCHEDULED
    - If failure: restore old appointment
    - NO other patients are affected
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.repo = HospitalRepository(db)
        self.scheduler = Scheduler(db)
    
    def reschedule(
        self,
        request: RescheduleRequest
    ) -> Union[SchedulerSuccess, SchedulerFailure]:
        """
        Reschedule an existing appointment.
        
        Args:
            request: Reschedule request with appointment ID and new constraints
            
        Returns:
            SchedulerSuccess with new slot, or SchedulerFailure
        """
        # Fetch existing appointment
        appointment = self.repo.get_appointment_by_id(request.appointment_id)
        
        if not appointment:
            return SchedulerFailure(
                request_id=request.request_id,
                failure_reason=FailureCode.ORIGINAL_APPOINTMENT_NOT_FOUND,
                explanation=f"Appointment {request.appointment_id} not found."
            )
        
        if appointment.state != AppointmentState.CONFIRMED:
            return SchedulerFailure(
                request_id=request.request_id,
                failure_reason=FailureCode.APPOINTMENT_NOT_RESCHEDULABLE,
                explanation=f"Appointment is in state {appointment.state.value} and cannot be rescheduled."
            )
        
        # Mark as reschedule requested
        self.repo.update_appointment_state(
            appointment.id,
            AppointmentState.RESCHEDULE_REQUESTED
        )
        
        try:
            # Normalize new time
            normalizer = TimeNormalizer()
            
            date_expr = request.new_date_expression
            time_expr = request.new_time_expression
            
            if not date_expr:
                date_expr = "tomorrow"  # Default
            if not time_expr:
                time_expr = "morning"  # Default
            
            normalized = normalizer.normalize(date_expr, time_expr)
            
            # Build scheduling request
            # Preserve specialty from original appointment
            doctor = self.repo.get_doctor_by_id(appointment.doctor_id)
            
            scheduling_request = SchedulingRequest(
                request_id=request.request_id,
                constraints=SchedulingConstraints(
                    specialty=doctor.specialty,
                    preferred_doctor_id=doctor.id,
                    date=normalized.date,
                    time_window=normalized.time_window
                ),
                dry_run=request.dry_run
            )
            
            # Run scheduler
            result = self.scheduler.schedule(
                scheduling_request,
                user_id=appointment.patient_id
            )
            
            if isinstance(result, SchedulerSuccess):
                # Mark old appointment as rescheduled
                self.repo.update_appointment_state(
                    appointment.id,
                    AppointmentState.RESCHEDULED
                )
                return result
            else:
                # Restore old appointment
                self.repo.update_appointment_state(
                    appointment.id,
                    AppointmentState.CONFIRMED
                )
                return SchedulerFailure(
                    request_id=request.request_id,
                    failure_reason=FailureCode.RESCHEDULE_NO_FEASIBLE_SLOT,
                    explanation=f"Could not find a new slot. Original appointment preserved. {result.explanation}"
                )
        
        except TimeNormalizationError as e:
            # Restore and return error
            self.repo.update_appointment_state(
                appointment.id,
                AppointmentState.CONFIRMED
            )
            return SchedulerFailure(
                request_id=request.request_id,
                failure_reason=e.code,
                explanation=e.message
            )
        
        except Exception as e:
            # Restore on any error
            self.repo.update_appointment_state(
                appointment.id,
                AppointmentState.CONFIRMED
            )
            return SchedulerFailure(
                request_id=request.request_id,
                failure_reason=FailureCode.INTERNAL_EXCEPTION,
                explanation=f"Rescheduling failed: {str(e)}"
            )


class CancelHandler:
    """
    Handles appointment cancellation.
    Simple: mark as cancelled, free resources.
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.repo = HospitalRepository(db)
    
    def cancel(self, appointment_id: str, request_id: UUID) -> Union[dict, SchedulerFailure]:
        """
        Cancel an appointment.
        
        Args:
            appointment_id: Appointment to cancel
            request_id: Request ID for tracing
            
        Returns:
            Success dict or SchedulerFailure
        """
        appointment = self.repo.get_appointment_by_id(appointment_id)
        
        if not appointment:
            return SchedulerFailure(
                request_id=request_id,
                failure_reason=FailureCode.ORIGINAL_APPOINTMENT_NOT_FOUND,
                explanation=f"Appointment {appointment_id} not found."
            )
        
        if appointment.state == AppointmentState.CANCELLED:
            return SchedulerFailure(
                request_id=request_id,
                failure_reason=FailureCode.APPOINTMENT_NOT_RESCHEDULABLE,
                explanation="Appointment is already cancelled."
            )
        
        # Cancel
        self.repo.update_appointment_state(
            appointment_id,
            AppointmentState.CANCELLED
        )
        
        return {
            "status": "CANCELLED",
            "appointment_id": appointment_id,
            "message": "Appointment has been cancelled successfully."
        }
