"""
Hospital Scheduling System - API Routes

FastAPI endpoints for the scheduling system.
"""
import logging
from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from src.contracts.schemas import (
    UserRequest, ChatResponse, SchedulingRequest, SchedulingConstraints,
    RescheduleRequest, CancelRequest, SchedulerSuccess, SchedulerFailure
)
from src.contracts.enums import Intent
from src.database.models import get_db
from src.database.repository import HospitalRepository
from src.intent import IntentInterpreter, IntentValidator
from src.time_normalizer import TimeNormalizer, TimeNormalizationError
from src.scheduler import Scheduler, RescheduleHandler, CancelHandler
from src.response import ResponseGenerator
from src.errors import create_failure_response
from src.contracts.enums import FailureCode

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
async def chat(
    request: UserRequest,
    db: Session = Depends(get_db)
):
    """
    Main natural language chat endpoint.
    
    Flow:
    1. Parse intent from text (LLM)
    2. Validate intent
    3. Normalize time
    4. Schedule appointment (solver)
    5. Generate response
    """
    logger.info(f"[{request.request_id}] Received: {request.text}")
    
    response_gen = ResponseGenerator()
    
    try:
        # Step 1: Parse intent
        interpreter = IntentInterpreter()
        intent = interpreter.interpret(request)
        
        logger.info(f"[{request.request_id}] Intent: {intent.intent.value}, confidence: {intent.confidence}")
        
        # Step 2: Validate intent
        validator = IntentValidator()
        
        if validator.should_request_clarification(intent):
            question = validator.generate_clarification_question(intent)
            return ChatResponse(
                request_id=request.request_id,
                success=False,
                message=question,
                needs_clarification=True,
                clarification_question=question
            )
        
        # Step 3: Handle by intent type
        if intent.intent == Intent.BOOK_APPOINTMENT:
            return await _handle_booking(request, intent, db, response_gen)
        
        elif intent.intent == Intent.CHECK_AVAILABILITY:
            return await _handle_availability_check(request, intent, db, response_gen)
        
        elif intent.intent == Intent.CANCEL_APPOINTMENT:
            return await _handle_cancel(request, intent, db)
        
        elif intent.intent == Intent.RESCHEDULE_APPOINTMENT:
            return await _handle_reschedule(request, intent, db, response_gen)
        
        else:
            return ChatResponse(
                request_id=request.request_id,
                success=False,
                message="I'm not sure how to help with that request."
            )
    
    except Exception as e:
        logger.error(f"[{request.request_id}] Error: {str(e)}")
        failure = create_failure_response(
            request.request_id,
            FailureCode.INTERNAL_EXCEPTION,
            str(e)
        )
        return ChatResponse(
            request_id=request.request_id,
            success=False,
            message=failure.user_message
        )


async def _handle_booking(request, intent, db, response_gen):
    """Handle booking intent."""
    # Normalize time
    normalizer = TimeNormalizer()
    
    try:
        normalized = normalizer.normalize(
            intent.entities.date_expression or "tomorrow",
            intent.entities.time_expression or "morning"
        )
    except TimeNormalizationError as e:
        return ChatResponse(
            request_id=request.request_id,
            success=False,
            message=e.message
        )
    
    # Build scheduling request
    scheduling_request = SchedulingRequest(
        request_id=request.request_id,
        constraints=SchedulingConstraints(
            specialty=intent.entities.specialty,
            preferred_doctor_id=None,
            date=normalized.date,
            time_window=normalized.time_window
        ),
        dry_run=request.dry_run
    )
    
    # Schedule
    scheduler = Scheduler(db)
    result = scheduler.schedule(scheduling_request, user_id=request.user_id)
    
    logger.info(f"[{request.request_id}] Scheduler result: {result.status if hasattr(result, 'status') else 'SUCCESS'}")
    
    if isinstance(result, SchedulerSuccess):
        return response_gen.format_success(result)
    else:
        return response_gen.format_failure(result)


async def _handle_availability_check(request, intent, db, response_gen):
    """Handle availability check intent - dry run mode."""
    # Same as booking but always dry_run
    normalizer = TimeNormalizer()
    
    try:
        normalized = normalizer.normalize(
            intent.entities.date_expression or "tomorrow",
            intent.entities.time_expression or "morning"
        )
    except TimeNormalizationError as e:
        return ChatResponse(
            request_id=request.request_id,
            success=False,
            message=e.message
        )
    
    scheduling_request = SchedulingRequest(
        request_id=request.request_id,
        constraints=SchedulingConstraints(
            specialty=intent.entities.specialty,
            preferred_doctor_id=None,
            date=normalized.date,
            time_window=normalized.time_window
        ),
        dry_run=True  # Always dry run for availability check
    )
    
    scheduler = Scheduler(db)
    result = scheduler.schedule(scheduling_request)
    
    if isinstance(result, SchedulerSuccess):
        appt = result.appointment
        start = appt.start_time.strftime("%I:%M %p")
        date_str = appt.start_time.strftime("%A, %B %d")
        
        return ChatResponse(
            request_id=request.request_id,
            success=True,
            message=(
                f"Yes! {appt.doctor_name} is available on {date_str} at {start}.\n\n"
                f"Would you like to book this slot?"
            ),
            appointment=appt
        )
    else:
        return response_gen.format_failure(result)


async def _handle_cancel(request, intent, db):
    """Handle cancellation intent."""
    appointment_id = intent.entities.appointment_id
    
    if not appointment_id:
        return ChatResponse(
            request_id=request.request_id,
            success=False,
            message="Which appointment would you like to cancel? Please provide the appointment ID.",
            needs_clarification=True,
            clarification_question="Which appointment would you like to cancel?"
        )
    
    handler = CancelHandler(db)
    result = handler.cancel(appointment_id, request.request_id)
    
    if isinstance(result, dict):
        return ChatResponse(
            request_id=request.request_id,
            success=True,
            message=result["message"]
        )
    else:
        return ChatResponse(
            request_id=request.request_id,
            success=False,
            message=result.explanation
        )


async def _handle_reschedule(request, intent, db, response_gen):
    """Handle reschedule intent."""
    appointment_id = intent.entities.appointment_id
    
    if not appointment_id:
        return ChatResponse(
            request_id=request.request_id,
            success=False,
            message="Which appointment would you like to reschedule? Please provide the appointment ID.",
            needs_clarification=True,
            clarification_question="Which appointment would you like to reschedule?"
        )
    
    reschedule_request = RescheduleRequest(
        request_id=request.request_id,
        appointment_id=appointment_id,
        new_date_expression=intent.entities.date_expression,
        new_time_expression=intent.entities.time_expression,
        dry_run=request.dry_run
    )
    
    handler = RescheduleHandler(db)
    result = handler.reschedule(reschedule_request)
    
    if isinstance(result, SchedulerSuccess):
        return response_gen.format_success(result)
    else:
        return response_gen.format_failure(result)


# =============================================================================
# Admin Endpoints
# =============================================================================

@router.get("/doctors")
async def list_doctors(
    specialty: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """List all doctors, optionally filtered by specialty."""
    repo = HospitalRepository(db)
    
    if specialty:
        from src.contracts.enums import Specialty
        try:
            spec = Specialty(specialty.upper())
            doctors = repo.get_doctors_by_specialty(spec)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid specialty: {specialty}")
    else:
        from src.database.models import Doctor
        doctors = db.query(Doctor).all()
    
    return [
        {
            "id": d.id,
            "name": d.name,
            "specialty": d.specialty.value
        }
        for d in doctors
    ]


@router.get("/rooms")
async def list_rooms(db: Session = Depends(get_db)):
    """List all rooms."""
    repo = HospitalRepository(db)
    rooms = repo.get_all_rooms()
    
    return [
        {
            "id": r.id,
            "name": r.name,
            "type": r.room_type.value
        }
        for r in rooms
    ]


@router.post("/appointments/cancel")
async def cancel_appointment(
    request: CancelRequest,
    db: Session = Depends(get_db)
):
    """Cancel an appointment directly."""
    handler = CancelHandler(db)
    result = handler.cancel(request.appointment_id, request.request_id)
    
    if isinstance(result, dict):
        return result
    else:
        raise HTTPException(status_code=400, detail=result.explanation)


@router.post("/appointments/reschedule")
async def reschedule_appointment(
    request: RescheduleRequest,
    db: Session = Depends(get_db)
):
    """Reschedule an appointment directly."""
    handler = RescheduleHandler(db)
    result = handler.reschedule(request)
    
    if isinstance(result, SchedulerSuccess):
        return {
            "status": "SUCCESS",
            "appointment": {
                "doctor_id": result.appointment.doctor_id,
                "doctor_name": result.appointment.doctor_name,
                "room_id": result.appointment.room_id,
                "start_time": result.appointment.start_time.isoformat(),
                "end_time": result.appointment.end_time.isoformat()
            }
        }
    else:
        raise HTTPException(status_code=400, detail=result.explanation)


# =============================================================================
# Doctor Management Endpoints
# =============================================================================

@router.post("/doctors")
async def create_doctor(
    name: str,
    specialty: str,
    db: Session = Depends(get_db)
):
    """Create a new doctor."""
    from src.contracts.enums import Specialty
    
    try:
        spec = Specialty(specialty.upper())
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid specialty: {specialty}")
    
    repo = HospitalRepository(db)
    doctor = repo.create_doctor(name, spec)
    
    return {
        "id": doctor.id,
        "name": doctor.name,
        "specialty": doctor.specialty.value
    }


@router.put("/doctors/{doctor_id}")
async def update_doctor(
    doctor_id: str,
    name: Optional[str] = None,
    specialty: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Update a doctor's info."""
    from src.contracts.enums import Specialty
    
    repo = HospitalRepository(db)
    
    spec = None
    if specialty:
        try:
            spec = Specialty(specialty.upper())
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid specialty: {specialty}")
    
    doctor = repo.update_doctor(doctor_id, name, spec)
    
    if not doctor:
        raise HTTPException(status_code=404, detail="Doctor not found")
    
    return {
        "id": doctor.id,
        "name": doctor.name,
        "specialty": doctor.specialty.value
    }


@router.delete("/doctors/{doctor_id}")
async def delete_doctor(
    doctor_id: str,
    db: Session = Depends(get_db)
):
    """Delete a doctor."""
    repo = HospitalRepository(db)
    deleted = repo.delete_doctor(doctor_id)
    
    if not deleted:
        raise HTTPException(status_code=404, detail="Doctor not found")
    
    return {"status": "deleted", "doctor_id": doctor_id}


@router.get("/doctors/{doctor_id}/appointments")
async def get_doctor_appointments(
    doctor_id: str,
    date: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Get all appointments for a doctor on a specific date."""
    from datetime import datetime, date as date_obj
    
    repo = HospitalRepository(db)
    
    doctor = repo.get_doctor_by_id(doctor_id)
    if not doctor:
        raise HTTPException(status_code=404, detail="Doctor not found")
    
    target_date = date_obj.today()
    if date:
        try:
            target_date = datetime.strptime(date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD")
    
    appointments = repo.get_appointments_for_doctor(doctor_id, target_date)
    
    return [
        {
            "id": a.id,
            "patient_id": a.patient_id,
            "doctor_id": a.doctor_id,
            "room_id": a.room_id,
            "start_time": a.start_time.isoformat(),
            "end_time": a.end_time.isoformat(),
            "state": a.state.value
        }
        for a in appointments
    ]


@router.get("/doctors/{doctor_id}/availability")
async def get_doctor_availability(
    doctor_id: str,
    db: Session = Depends(get_db)
):
    """Get all availability windows for a doctor."""
    repo = HospitalRepository(db)
    
    doctor = repo.get_doctor_by_id(doctor_id)
    if not doctor:
        raise HTTPException(status_code=404, detail="Doctor not found")
    
    availability = repo.get_all_doctor_availability(doctor_id)
    
    return [
        {
            "id": a.id,
            "doctor_id": a.doctor_id,
            "date": a.date.isoformat(),
            "start_time": a.start_time.isoformat(),
            "end_time": a.end_time.isoformat()
        }
        for a in availability
    ]


@router.post("/doctors/{doctor_id}/availability")
async def add_doctor_availability(
    doctor_id: str,
    date: str,
    start_time: str,
    end_time: str,
    db: Session = Depends(get_db)
):
    """Add availability window for a doctor."""
    from datetime import datetime
    
    repo = HospitalRepository(db)
    
    doctor = repo.get_doctor_by_id(doctor_id)
    if not doctor:
        raise HTTPException(status_code=404, detail="Doctor not found")
    
    try:
        target_date = datetime.strptime(date, "%Y-%m-%d").date()
        start = datetime.strptime(start_time, "%H:%M").time()
        end = datetime.strptime(end_time, "%H:%M").time()
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Invalid date/time format: {e}")
    
    availability = repo.add_doctor_availability(doctor_id, target_date, start, end)
    
    return {
        "id": availability.id,
        "doctor_id": availability.doctor_id,
        "date": availability.date.isoformat(),
        "start_time": availability.start_time.isoformat(),
        "end_time": availability.end_time.isoformat()
    }


@router.delete("/doctors/{doctor_id}/availability/{availability_id}")
async def delete_doctor_availability(
    doctor_id: str,
    availability_id: str,
    db: Session = Depends(get_db)
):
    """Delete an availability window."""
    repo = HospitalRepository(db)
    
    deleted = repo.delete_availability(availability_id)
    
    if not deleted:
        raise HTTPException(status_code=404, detail="Availability not found")
    
    return {"status": "deleted", "availability_id": availability_id}
