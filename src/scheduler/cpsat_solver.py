"""
Hospital Scheduling System - CP-SAT Solver

OR-Tools CP-SAT constraint programming solver.
Used as primary solver with greedy fallback on timeout.
"""
from datetime import datetime, date, time
from typing import List, Dict, Union, Optional

from ortools.sat.python import cp_model

from config import SLOT_SIZE_MINUTES, CP_SAT_TIMEOUT_SECONDS
from src.contracts.schemas import (
    SchedulingRequest, SchedulerSuccess, SchedulerFailure, AppointmentSlot
)
from src.contracts.enums import FailureCode


class CPSatSolver:
    """
    CP-SAT constraint programming solver for appointment scheduling.
    
    Decision variables:
    - x_d[d]: Binary - doctor d is selected
    - x_r[r]: Binary - room r is selected  
    - s: Integer - start slot index
    
    Constraints:
    - Exactly one doctor and room selected
    - Slot within user time window
    - Doctor and room available at selected time
    - No overlap with existing appointments (via unavailability)
    
    Objective:
    - Minimize start time (earliest slot)
    """
    
    def __init__(
        self,
        doctors: List[dict],
        rooms: List[dict],
        policy: dict,
        unavailable_intervals: Dict
    ):
        """
        Initialize solver with resources.
        
        Args:
            doctors: List of doctor dicts with id, name, specialty, availability
            rooms: List of room dicts with id, availability
            policy: Dict with duration_minutes, buffer_before_minutes, buffer_after_minutes
            unavailable_intervals: Dict mapping (type, id) to list of (start, end) intervals
        """
        self.doctors = doctors
        self.rooms = rooms
        self.policy = policy
        self.unavailable_intervals = unavailable_intervals
        
        self.duration = policy.get("duration_minutes", 30)
        self.buffer_before = policy.get("buffer_before_minutes", 5)
        self.buffer_after = policy.get("buffer_after_minutes", 10)
        self.total_duration = self.buffer_before + self.duration + self.buffer_after
    
    def solve(self, request: SchedulingRequest) -> Union[SchedulerSuccess, SchedulerFailure]:
        """
        Find optimal appointment slot using CP-SAT.
        
        Args:
            request: Scheduling request with constraints
            
        Returns:
            SchedulerSuccess with slot, or SchedulerFailure with reason
        """
        constraints = request.constraints
        
        # Filter doctors by specialty
        valid_doctors = [
            d for d in self.doctors 
            if d["specialty"] == constraints.specialty.value
        ]
        
        if not valid_doctors:
            return SchedulerFailure(
                request_id=request.request_id,
                failure_reason=FailureCode.NO_DOCTOR_AVAILABLE,
                explanation=f"No {constraints.specialty.value.lower()} doctors found."
            )
        
        if not self.rooms:
            return SchedulerFailure(
                request_id=request.request_id,
                failure_reason=FailureCode.NO_ROOM_AVAILABLE,
                explanation="No rooms available in the system."
            )
        
        # Calculate slot bounds
        window_start = constraints.time_window.start.hour * 60 + constraints.time_window.start.minute
        window_end = constraints.time_window.end.hour * 60 + constraints.time_window.end.minute
        
        min_slot = window_start // SLOT_SIZE_MINUTES
        max_slot = (window_end - self.duration) // SLOT_SIZE_MINUTES
        
        if min_slot > max_slot:
            return SchedulerFailure(
                request_id=request.request_id,
                failure_reason=FailureCode.DURATION_EXCEEDS_WINDOW,
                explanation="Appointment duration exceeds the requested time window."
            )
        
        # Build CP-SAT model
        model = cp_model.CpModel()
        
        # Decision variables
        x_d = {d["id"]: model.NewBoolVar(f"doctor_{d['id']}") for d in valid_doctors}
        x_r = {r["id"]: model.NewBoolVar(f"room_{r['id']}") for r in self.rooms}
        s = model.NewIntVar(min_slot, max_slot, "start_slot")
        
        # Constraint: Exactly one doctor selected
        model.Add(sum(x_d.values()) == 1)
        
        # Constraint: Exactly one room selected
        model.Add(sum(x_r.values()) == 1)
        
        # Constraint: Start time within user window
        model.Add(s * SLOT_SIZE_MINUTES >= window_start)
        model.Add(s * SLOT_SIZE_MINUTES + self.duration <= window_end)
        
        # Constraint: Doctor availability (via unavailability intervals)
        for doctor in valid_doctors:
            doctor_id = doctor["id"]
            intervals = self.unavailable_intervals.get(("doctor", doctor_id), [])
            
            for blocked_start, blocked_end in intervals:
                # If doctor selected, appointment must not overlap blocked interval
                # Either: appointment ends before blocked starts, or starts after blocked ends
                slot_start = s * SLOT_SIZE_MINUTES - self.buffer_before
                slot_end = s * SLOT_SIZE_MINUTES + self.duration + self.buffer_after
                
                # Create indicator for overlap
                overlaps = model.NewBoolVar(f"overlap_doc_{doctor_id}_{blocked_start}")
                
                # Overlap if: NOT (slot_end <= blocked_start OR slot_start >= blocked_end)
                # We enforce: if selected AND overlaps -> infeasible
                no_overlap_before = model.NewBoolVar(f"no_overlap_before_{doctor_id}_{blocked_start}")
                no_overlap_after = model.NewBoolVar(f"no_overlap_after_{doctor_id}_{blocked_start}")
                
                model.Add(s * SLOT_SIZE_MINUTES + self.duration + self.buffer_after <= blocked_start).OnlyEnforceIf(no_overlap_before)
                model.Add(s * SLOT_SIZE_MINUTES - self.buffer_before >= blocked_end).OnlyEnforceIf(no_overlap_after)
                
                # If doctor selected, at least one no_overlap must be true
                model.AddBoolOr([no_overlap_before, no_overlap_after, x_d[doctor_id].Not()])
        
        # Constraint: Room availability
        for room in self.rooms:
            room_id = room["id"]
            intervals = self.unavailable_intervals.get(("room", room_id), [])
            
            for blocked_start, blocked_end in intervals:
                no_overlap_before = model.NewBoolVar(f"no_overlap_before_room_{room_id}_{blocked_start}")
                no_overlap_after = model.NewBoolVar(f"no_overlap_after_room_{room_id}_{blocked_start}")
                
                model.Add(s * SLOT_SIZE_MINUTES + self.duration + self.buffer_after <= blocked_start).OnlyEnforceIf(no_overlap_before)
                model.Add(s * SLOT_SIZE_MINUTES - self.buffer_before >= blocked_end).OnlyEnforceIf(no_overlap_after)
                
                model.AddBoolOr([no_overlap_before, no_overlap_after, x_r[room_id].Not()])
        
        # Objective: Minimize start time (earliest slot)
        model.Minimize(s)
        
        # Solve with timeout
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = CP_SAT_TIMEOUT_SECONDS
        
        status = solver.Solve(model)
        
        if status in [cp_model.OPTIMAL, cp_model.FEASIBLE]:
            # Extract solution
            selected_doctor = None
            for doctor in valid_doctors:
                if solver.Value(x_d[doctor["id"]]) == 1:
                    selected_doctor = doctor
                    break
            
            selected_room = None
            for room in self.rooms:
                if solver.Value(x_r[room["id"]]) == 1:
                    selected_room = room
                    break
            
            start_slot = solver.Value(s)
            start_minutes = start_slot * SLOT_SIZE_MINUTES
            end_minutes = start_minutes + self.duration
            
            start_time = datetime.combine(
                constraints.date,
                time(start_minutes // 60, start_minutes % 60)
            )
            end_time = datetime.combine(
                constraints.date,
                time(end_minutes // 60, end_minutes % 60)
            )
            
            return SchedulerSuccess(
                request_id=request.request_id,
                appointment=AppointmentSlot(
                    doctor_id=selected_doctor["id"],
                    doctor_name=selected_doctor["name"],
                    room_id=selected_room["id"],
                    start_time=start_time,
                    end_time=end_time
                )
            )
        
        else:
            # Infeasible or timeout
            if status == cp_model.INFEASIBLE:
                return SchedulerFailure(
                    request_id=request.request_id,
                    failure_reason=FailureCode.NO_FEASIBLE_SOLUTION,
                    explanation=f"No available slots for {constraints.specialty.value.lower()} in the requested window."
                )
            else:
                # Timeout - will trigger greedy fallback
                return SchedulerFailure(
                    request_id=request.request_id,
                    failure_reason=FailureCode.SOLVER_TIMEOUT,
                    explanation="Solver timed out. Trying alternative method."
                )
