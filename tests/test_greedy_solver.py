"""
Tests for Greedy Solver

Tests the greedy CSP solver with various constraint scenarios.
"""
import pytest
from datetime import date, time
from uuid import uuid4

from src.scheduler.greedy_solver import GreedySolver
from src.contracts.schemas import (
    SchedulingRequest, SchedulingConstraints, TimeWindow,
    SchedulerSuccess, SchedulerFailure
)
from src.contracts.enums import Specialty, FailureCode


class TestGreedySolver:
    """Tests for the GreedySolver class."""
    
    @pytest.fixture
    def sample_doctors(self):
        """Sample doctors for testing."""
        return [
            {
                "id": "D101",
                "name": "Dr. Rao",
                "specialty": "CARDIOLOGY",
                "availability": [
                    {"date": date(2026, 2, 9), "start_time": time(9, 0), "end_time": time(13, 0)}
                ]
            },
            {
                "id": "D102",
                "name": "Dr. Sharma",
                "specialty": "CARDIOLOGY",
                "availability": [
                    {"date": date(2026, 2, 9), "start_time": time(9, 0), "end_time": time(13, 0)}
                ]
            }
        ]
    
    @pytest.fixture
    def sample_rooms(self):
        """Sample rooms for testing."""
        return [
            {
                "id": "R01",
                "availability": [
                    {"date": date(2026, 2, 9), "start_time": time(8, 0), "end_time": time(21, 0)}
                ]
            }
        ]
    
    @pytest.fixture
    def sample_policy(self):
        """Sample appointment policy."""
        return {
            "duration_minutes": 30,
            "buffer_before_minutes": 5,
            "buffer_after_minutes": 10
        }
    
    # =========================================================================
    # Success Cases
    # =========================================================================
    
    def test_successful_scheduling(self, sample_doctors, sample_rooms, sample_policy):
        """Test successful appointment scheduling."""
        solver = GreedySolver(
            doctors=sample_doctors,
            rooms=sample_rooms,
            policy=sample_policy,
            existing_appointments={}
        )
        
        request = SchedulingRequest(
            request_id=uuid4(),
            constraints=SchedulingConstraints(
                specialty=Specialty.CARDIOLOGY,
                date=date(2026, 2, 9),
                time_window=TimeWindow(start=time(9, 0), end=time(12, 0))
            )
        )
        
        result = solver.solve(request)
        
        assert isinstance(result, SchedulerSuccess)
        assert result.appointment.doctor_id in ["D101", "D102"]
        assert result.appointment.room_id == "R01"
    
    def test_first_available_slot(self, sample_doctors, sample_rooms, sample_policy):
        """Test that solver returns earliest available slot.
        
        Note: With buffer_before=5, the first slot is at 9:05 to ensure
        there's 5 mins buffer before the appointment start.
        """
        solver = GreedySolver(
            doctors=sample_doctors,
            rooms=sample_rooms,
            policy=sample_policy,
            existing_appointments={}
        )
        
        request = SchedulingRequest(
            request_id=uuid4(),
            constraints=SchedulingConstraints(
                specialty=Specialty.CARDIOLOGY,
                date=date(2026, 2, 9),
                time_window=TimeWindow(start=time(9, 0), end=time(12, 0))
            )
        )
        
        result = solver.solve(request)
        
        assert isinstance(result, SchedulerSuccess)
        assert result.appointment.start_time.hour == 9
        # First slot at 9:05 due to buffer_before_minutes=5
        assert result.appointment.start_time.minute == 5
    
    # =========================================================================
    # Failure Cases
    # =========================================================================
    
    def test_no_doctor_available(self, sample_rooms, sample_policy):
        """Test failure when no doctors of specialty exist."""
        doctors = [
            {
                "id": "D103",
                "name": "Dr. Patel",
                "specialty": "DERMATOLOGY",  # Wrong specialty
                "availability": []
            }
        ]
        
        solver = GreedySolver(
            doctors=doctors,
            rooms=sample_rooms,
            policy=sample_policy,
            existing_appointments={}
        )
        
        request = SchedulingRequest(
            request_id=uuid4(),
            constraints=SchedulingConstraints(
                specialty=Specialty.CARDIOLOGY,  # Requesting cardiology
                date=date(2026, 2, 9),
                time_window=TimeWindow(start=time(9, 0), end=time(12, 0))
            )
        )
        
        result = solver.solve(request)
        
        assert isinstance(result, SchedulerFailure)
        assert result.failure_reason == FailureCode.NO_DOCTOR_AVAILABLE
    
    def test_conflict_with_existing_appointment(self, sample_doctors, sample_rooms, sample_policy):
        """Test failure when all slots conflict with existing appointments."""
        # Block all morning slots for doctor and room
        existing = {
            ("doctor", "D101"): [(540 - 5, 720 + 10)],  # 9:00-12:00 blocked
            ("doctor", "D102"): [(540 - 5, 720 + 10)],
            ("room", "R01"): [(540 - 5, 720 + 10)]
        }
        
        solver = GreedySolver(
            doctors=sample_doctors,
            rooms=sample_rooms,
            policy=sample_policy,
            existing_appointments=existing
        )
        
        request = SchedulingRequest(
            request_id=uuid4(),
            constraints=SchedulingConstraints(
                specialty=Specialty.CARDIOLOGY,
                date=date(2026, 2, 9),
                time_window=TimeWindow(start=time(9, 0), end=time(12, 0))
            )
        )
        
        result = solver.solve(request)
        
        assert isinstance(result, SchedulerFailure)
        assert result.failure_reason == FailureCode.NO_FEASIBLE_SOLUTION
    
    def test_duration_exceeds_window(self, sample_doctors, sample_rooms):
        """Test failure when appointment is longer than window."""
        policy = {
            "duration_minutes": 60,  # 1 hour
            "buffer_before_minutes": 5,
            "buffer_after_minutes": 10
        }
        
        solver = GreedySolver(
            doctors=sample_doctors,
            rooms=sample_rooms,
            policy=policy,
            existing_appointments={}
        )
        
        request = SchedulingRequest(
            request_id=uuid4(),
            constraints=SchedulingConstraints(
                specialty=Specialty.CARDIOLOGY,
                date=date(2026, 2, 9),
                time_window=TimeWindow(start=time(9, 0), end=time(9, 30))  # Only 30 min window
            )
        )
        
        result = solver.solve(request)
        
        assert isinstance(result, SchedulerFailure)
        assert result.failure_reason == FailureCode.DURATION_EXCEEDS_WINDOW
    
    # =========================================================================
    # Edge Cases
    # =========================================================================
    
    def test_preferred_doctor_prioritized(self, sample_doctors, sample_rooms, sample_policy):
        """Test that preferred doctor is scheduled if available."""
        solver = GreedySolver(
            doctors=sample_doctors,
            rooms=sample_rooms,
            policy=sample_policy,
            existing_appointments={}
        )
        
        request = SchedulingRequest(
            request_id=uuid4(),
            constraints=SchedulingConstraints(
                specialty=Specialty.CARDIOLOGY,
                preferred_doctor_id="D102",  # Prefer Dr. Sharma
                date=date(2026, 2, 9),
                time_window=TimeWindow(start=time(9, 0), end=time(12, 0))
            )
        )
        
        result = solver.solve(request)
        
        assert isinstance(result, SchedulerSuccess)
        assert result.appointment.doctor_id == "D102"
