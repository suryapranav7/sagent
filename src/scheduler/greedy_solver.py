"""
Hospital Scheduling System - Greedy CSP Solver

Fast, explainable greedy constraint satisfaction solver.
Complexity: O(D × R × S) where D=doctors, R=rooms, S=slots
"""
from datetime import datetime, date, time, timedelta
from typing import List, Optional, Tuple, Union

from config import SLOT_SIZE_MINUTES
from src.contracts.schemas import (
    SchedulingRequest, SchedulerSuccess, SchedulerFailure, AppointmentSlot
)
from src.contracts.enums import FailureCode


class GreedySolver:
    """
    Greedy CSP solver for appointment scheduling.
    
    Algorithm:
    1. Filter doctors by specialty
    2. For each valid doctor, room, and time slot:
       - Check if all constraints are satisfied
       - Return first feasible solution
    3. If no solution found, return failure with reason
    """
    
    def __init__(
        self,
        doctors: List[dict],
        rooms: List[dict],
        policy: dict,
        existing_appointments: dict
    ):
        """
        Initialize solver with resources.
        
        Args:
            doctors: List of doctor dicts with id, name, specialty, availability
            rooms: List of room dicts with id, availability
            policy: Dict with duration_minutes, buffer_before_minutes, buffer_after_minutes
            existing_appointments: Dict mapping (doctor_id, room_id) to unavailable intervals
        """
        self.doctors = doctors
        self.rooms = rooms
        self.policy = policy
        self.existing_appointments = existing_appointments
        
        self.duration = policy.get("duration_minutes", 30)
        self.buffer_before = policy.get("buffer_before_minutes", 5)
        self.buffer_after = policy.get("buffer_after_minutes", 10)
    
    def solve(self, request: SchedulingRequest) -> Union[SchedulerSuccess, SchedulerFailure]:
        """
        Find a feasible appointment slot.
        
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
                explanation=f"No {constraints.specialty.value.lower()} doctors found in the system."
            )
        
        # If preferred doctor specified, prioritize them
        if constraints.preferred_doctor_id:
            valid_doctors = sorted(
                valid_doctors,
                key=lambda d: d["id"] != constraints.preferred_doctor_id
            )
        
        # Generate time slots within the requested window
        slots = self._generate_slots(constraints.time_window)
        
        if not slots:
            return SchedulerFailure(
                request_id=request.request_id,
                failure_reason=FailureCode.DURATION_EXCEEDS_WINDOW,
                explanation="The appointment duration exceeds the requested time window."
            )
        
        # Main search loop
        for doctor in valid_doctors:
            for room in self.rooms:
                for start_minutes in slots:
                    end_minutes = start_minutes + self.duration
                    buffered_start = start_minutes - self.buffer_before
                    buffered_end = end_minutes + self.buffer_after
                    
                    # Check doctor availability
                    if not self._is_resource_available(
                        doctor["id"], "doctor", constraints.date,
                        doctor.get("availability", []),
                        buffered_start, buffered_end
                    ):
                        continue
                    
                    # Check room availability
                    if not self._is_resource_available(
                        room["id"], "room", constraints.date,
                        room.get("availability", []),
                        buffered_start, buffered_end
                    ):
                        continue
                    
                    # Check no overlaps with existing appointments
                    if self._has_conflict(doctor["id"], room["id"], buffered_start, buffered_end):
                        continue
                    
                    # ✅ All constraints satisfied!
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
                            doctor_id=doctor["id"],
                            doctor_name=doctor["name"],
                            room_id=room["id"],
                            start_time=start_time,
                            end_time=end_time
                        )
                    )
        
        # No feasible solution found
        return SchedulerFailure(
            request_id=request.request_id,
            failure_reason=FailureCode.NO_FEASIBLE_SOLUTION,
            explanation=f"No available slots for {constraints.specialty.value.lower()} in the requested time window."
        )
    
    def _generate_slots(self, time_window) -> List[int]:
        """
        Generate time slots within a window.
        
        Args:
            time_window: TimeWindow with start and end times
            
        Returns:
            List of start times in minutes from midnight
        """
        start_minutes = time_window.start.hour * 60 + time_window.start.minute
        end_minutes = time_window.end.hour * 60 + time_window.end.minute
        
        slots = []
        current = start_minutes
        
        while current + self.duration <= end_minutes:
            slots.append(current)
            current += SLOT_SIZE_MINUTES
        
        return slots
    
    def _is_resource_available(
        self,
        resource_id: str,
        resource_type: str,
        target_date: date,
        availability_windows: List[dict],
        start_minutes: int,
        end_minutes: int
    ) -> bool:
        """
        Check if a resource is available during the given time.
        
        Args:
            resource_id: Doctor or room ID
            resource_type: "doctor" or "room"
            target_date: The appointment date
            availability_windows: List of availability windows
            start_minutes: Start time in minutes from midnight
            end_minutes: End time in minutes from midnight
            
        Returns:
            True if resource is available
        """
        for window in availability_windows:
            # Check date matches
            window_date = window.get("date")
            if window_date and window_date != target_date:
                continue
            
            # Check time window
            window_start = window.get("start_time")
            window_end = window.get("end_time")
            
            if window_start and window_end:
                # Convert to minutes
                if isinstance(window_start, time):
                    ws = window_start.hour * 60 + window_start.minute
                    we = window_end.hour * 60 + window_end.minute
                else:
                    ws = int(window_start.split(":")[0]) * 60 + int(window_start.split(":")[1])
                    we = int(window_end.split(":")[0]) * 60 + int(window_end.split(":")[1])
                
                if ws <= start_minutes and end_minutes <= we:
                    return True
        
        return False
    
    def _has_conflict(
        self,
        doctor_id: str,
        room_id: str,
        start_minutes: int,
        end_minutes: int
    ) -> bool:
        """
        Check if the time slot conflicts with existing appointments.
        
        Args:
            doctor_id: Doctor ID
            room_id: Room ID
            start_minutes: Buffered start time in minutes
            end_minutes: Buffered end time in minutes
            
        Returns:
            True if there's a conflict
        """
        # Check doctor conflicts
        doctor_intervals = self.existing_appointments.get(("doctor", doctor_id), [])
        for blocked_start, blocked_end in doctor_intervals:
            if self._intervals_overlap(start_minutes, end_minutes, blocked_start, blocked_end):
                return True
        
        # Check room conflicts
        room_intervals = self.existing_appointments.get(("room", room_id), [])
        for blocked_start, blocked_end in room_intervals:
            if self._intervals_overlap(start_minutes, end_minutes, blocked_start, blocked_end):
                return True
        
        return False
    
    def _intervals_overlap(
        self,
        a_start: int, a_end: int,
        b_start: int, b_end: int
    ) -> bool:
        """Check if two intervals overlap."""
        return not (a_end <= b_start or b_end <= a_start)
