"""
Hospital Scheduling System - Unified Scheduler

Coordinates CP-SAT and greedy solvers with timeout fallback.
"""
from datetime import date
from typing import Union, Optional
from uuid import UUID

from sqlalchemy.orm import Session

from config import (
    DEFAULT_APPOINTMENT_DURATION, DEFAULT_BUFFER_BEFORE, DEFAULT_BUFFER_AFTER
)
from src.contracts.schemas import (
    SchedulingRequest, SchedulerSuccess, SchedulerFailure, AppointmentSlot
)
from src.contracts.enums import FailureCode, Specialty, RoomType
from src.database.repository import HospitalRepository
from .cpsat_solver import CPSatSolver
from .greedy_solver import GreedySolver


class Scheduler:
    """
    Unified scheduler that coordinates solvers and database.
    
    Strategy:
    1. Load resources from database
    2. Compute unavailability intervals (with buffers)
    3. Try CP-SAT solver
    4. If timeout, fallback to greedy
    5. Return result
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.repo = HospitalRepository(db)
    
    def schedule(
        self,
        request: SchedulingRequest,
        user_id: Optional[str] = None
    ) -> Union[SchedulerSuccess, SchedulerFailure]:
        """
        Schedule an appointment.
        
        Args:
            request: Scheduling request with constraints
            user_id: Optional user/patient ID for booking
            
        Returns:
            SchedulerSuccess with appointment slot, or SchedulerFailure
        """
        constraints = request.constraints
        
        # Get policy
        policy_obj = self.repo.get_appointment_policy(request.appointment_type)
        if policy_obj:
            policy = {
                "duration_minutes": policy_obj.duration_minutes,
                "buffer_before_minutes": policy_obj.buffer_before_minutes,
                "buffer_after_minutes": policy_obj.buffer_after_minutes
            }
        else:
            policy = {
                "duration_minutes": DEFAULT_APPOINTMENT_DURATION,
                "buffer_before_minutes": DEFAULT_BUFFER_BEFORE,
                "buffer_after_minutes": DEFAULT_BUFFER_AFTER
            }
        
        # Load doctors
        doctors_obj = self.repo.get_doctors_by_specialty(constraints.specialty)
        if not doctors_obj:
            return SchedulerFailure(
                request_id=request.request_id,
                failure_reason=FailureCode.NO_DOCTOR_AVAILABLE,
                explanation=f"No {constraints.specialty.value.lower()} doctors available."
            )
        
        doctors = []
        for d in doctors_obj:
            avail = self.repo.get_doctor_availability(d.id, constraints.date)
            doctors.append({
                "id": d.id,
                "name": d.name,
                "specialty": d.specialty.value,
                "availability": [
                    {
                        "date": a.date,
                        "start_time": a.start_time,
                        "end_time": a.end_time
                    }
                    for a in avail
                ]
            })
        
        # Load rooms
        rooms_obj = self.repo.get_all_rooms()
        rooms = []
        for r in rooms_obj:
            avail = self.repo.get_room_availability(r.id, constraints.date)
            rooms.append({
                "id": r.id,
                "availability": [
                    {
                        "date": a.date,
                        "start_time": a.start_time,
                        "end_time": a.end_time
                    }
                    for a in avail
                ]
            })
        
        if not rooms:
            return SchedulerFailure(
                request_id=request.request_id,
                failure_reason=FailureCode.NO_ROOM_AVAILABLE,
                explanation="No rooms available."
            )
        
        # Compute unavailability intervals (buffers included)
        unavailable = {}
        
        for doctor in doctors:
            intervals = self.repo.get_doctor_unavailable_intervals(
                doctor["id"],
                constraints.date,
                policy["buffer_before_minutes"],
                policy["buffer_after_minutes"]
            )
            unavailable[("doctor", doctor["id"])] = intervals
        
        for room in rooms:
            intervals = self.repo.get_room_unavailable_intervals(
                room["id"],
                constraints.date,
                policy["buffer_before_minutes"],
                policy["buffer_after_minutes"]
            )
            unavailable[("room", room["id"])] = intervals
        
        # Try CP-SAT first
        cpsat = CPSatSolver(doctors, rooms, policy, unavailable)
        result = cpsat.solve(request)
        
        # If timeout, fallback to greedy
        if isinstance(result, SchedulerFailure) and result.failure_reason == FailureCode.SOLVER_TIMEOUT:
            greedy = GreedySolver(doctors, rooms, policy, unavailable)
            result = greedy.solve(request)
        
        # If success and not dry run, create appointment
        if isinstance(result, SchedulerSuccess) and not request.dry_run and user_id:
            self.repo.create_appointment(
                request_id=str(request.request_id),
                patient_id=user_id,
                doctor_id=result.appointment.doctor_id,
                room_id=result.appointment.room_id,
                start_time=result.appointment.start_time,
                end_time=result.appointment.end_time
            )
        
        return result
