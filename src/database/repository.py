"""
Hospital Scheduling System - Database Repository

Data access layer for all database operations.
"""
from datetime import date, time, datetime, timedelta
from typing import List, Optional
from uuid import uuid4
from sqlalchemy.orm import Session

from src.contracts.enums import Specialty, AppointmentState, RoomType
from .models import (
    Doctor, DoctorAvailability, Room, RoomAvailability,
    AppointmentPolicy, Appointment
)


class HospitalRepository:
    """Repository for hospital scheduling data access."""
    
    def __init__(self, db: Session):
        self.db = db
    
    # =========================================================================
    # Doctor Operations
    # =========================================================================
    
    def get_doctors_by_specialty(self, specialty: Specialty) -> List[Doctor]:
        """Get all doctors of a given specialty."""
        return self.db.query(Doctor).filter(Doctor.specialty == specialty).all()
    
    def get_doctor_by_id(self, doctor_id: str) -> Optional[Doctor]:
        """Get a doctor by ID."""
        return self.db.query(Doctor).filter(Doctor.id == doctor_id).first()
    
    def get_doctor_by_name(self, name: str) -> Optional[Doctor]:
        """Get a doctor by name (partial match)."""
        return self.db.query(Doctor).filter(Doctor.name.ilike(f"%{name}%")).first()
    
    def get_doctor_availability(
        self, doctor_id: str, target_date: date
    ) -> List[DoctorAvailability]:
        """Get availability windows for a doctor on a specific date."""
        return self.db.query(DoctorAvailability).filter(
            DoctorAvailability.doctor_id == doctor_id,
            DoctorAvailability.date == target_date
        ).all()
    
    def get_all_doctors(self) -> List[Doctor]:
        """Get all doctors."""
        return self.db.query(Doctor).all()
    
    def create_doctor(self, name: str, specialty: Specialty) -> Doctor:
        """Create a new doctor."""
        from uuid import uuid4
        doctor = Doctor(
            id=f"D{str(uuid4())[:8].upper()}",
            name=name,
            specialty=specialty
        )
        self.db.add(doctor)
        self.db.commit()
        self.db.refresh(doctor)
        return doctor
    
    def update_doctor(self, doctor_id: str, name: str = None, specialty: Specialty = None) -> Optional[Doctor]:
        """Update a doctor's info."""
        doctor = self.get_doctor_by_id(doctor_id)
        if doctor:
            if name:
                doctor.name = name
            if specialty:
                doctor.specialty = specialty
            self.db.commit()
            self.db.refresh(doctor)
        return doctor
    
    def delete_doctor(self, doctor_id: str) -> bool:
        """Delete a doctor (soft delete by removing)."""
        doctor = self.get_doctor_by_id(doctor_id)
        if doctor:
            # Delete availability first
            self.db.query(DoctorAvailability).filter(
                DoctorAvailability.doctor_id == doctor_id
            ).delete()
            self.db.delete(doctor)
            self.db.commit()
            return True
        return False
    
    def add_doctor_availability(
        self, doctor_id: str, target_date: date, start_time: time, end_time: time
    ) -> Optional[DoctorAvailability]:
        """Add availability window for a doctor."""
        from uuid import uuid4
        doctor = self.get_doctor_by_id(doctor_id)
        if not doctor:
            return None
        
        availability = DoctorAvailability(
            doctor_id=doctor_id,
            date=target_date,
            start_time=start_time,
            end_time=end_time
        )
        self.db.add(availability)
        self.db.commit()
        self.db.refresh(availability)
        return availability
    
    def get_all_doctor_availability(self, doctor_id: str) -> List[DoctorAvailability]:
        """Get all availability windows for a doctor."""
        return self.db.query(DoctorAvailability).filter(
            DoctorAvailability.doctor_id == doctor_id
        ).all()
    
    def delete_availability(self, availability_id: str) -> bool:
        """Delete an availability window."""
        avail = self.db.query(DoctorAvailability).filter(
            DoctorAvailability.id == availability_id
        ).first()
        if avail:
            self.db.delete(avail)
            self.db.commit()
            return True
        return False
    
    # =========================================================================
    # Room Operations
    # =========================================================================
    
    def get_rooms_by_type(self, room_type: RoomType) -> List[Room]:
        """Get all rooms of a given type."""
        return self.db.query(Room).filter(Room.room_type == room_type).all()
    
    def get_all_rooms(self) -> List[Room]:
        """Get all rooms."""
        return self.db.query(Room).all()
    
    def get_room_availability(
        self, room_id: str, target_date: date
    ) -> List[RoomAvailability]:
        """Get availability windows for a room on a specific date."""
        return self.db.query(RoomAvailability).filter(
            RoomAvailability.room_id == room_id,
            RoomAvailability.date == target_date
        ).all()
    
    # =========================================================================
    # Appointment Policy
    # =========================================================================
    
    def get_appointment_policy(self, appointment_type: str) -> Optional[AppointmentPolicy]:
        """Get policy for an appointment type."""
        return self.db.query(AppointmentPolicy).filter(
            AppointmentPolicy.appointment_type == appointment_type
        ).first()
    
    # =========================================================================
    # Appointment Operations
    # =========================================================================
    
    def get_appointments_for_doctor(
        self, doctor_id: str, target_date: date
    ) -> List[Appointment]:
        """Get all non-cancelled appointments for a doctor on a date."""
        start_of_day = datetime.combine(target_date, time(0, 0))
        end_of_day = datetime.combine(target_date, time(23, 59, 59))
        
        return self.db.query(Appointment).filter(
            Appointment.doctor_id == doctor_id,
            Appointment.start_time >= start_of_day,
            Appointment.start_time <= end_of_day,
            Appointment.state.in_([
                AppointmentState.CONFIRMED,
                AppointmentState.PENDING_CONFIRMATION
            ])
        ).all()
    
    def get_appointments_for_room(
        self, room_id: str, target_date: date
    ) -> List[Appointment]:
        """Get all non-cancelled appointments for a room on a date."""
        start_of_day = datetime.combine(target_date, time(0, 0))
        end_of_day = datetime.combine(target_date, time(23, 59, 59))
        
        return self.db.query(Appointment).filter(
            Appointment.room_id == room_id,
            Appointment.start_time >= start_of_day,
            Appointment.start_time <= end_of_day,
            Appointment.state.in_([
                AppointmentState.CONFIRMED,
                AppointmentState.PENDING_CONFIRMATION
            ])
        ).all()
    
    def get_appointment_by_id(self, appointment_id: str) -> Optional[Appointment]:
        """Get an appointment by ID."""
        return self.db.query(Appointment).filter(Appointment.id == appointment_id).first()
    
    def create_appointment(
        self,
        request_id: str,
        patient_id: str,
        doctor_id: str,
        room_id: str,
        start_time: datetime,
        end_time: datetime,
        state: AppointmentState = AppointmentState.CONFIRMED
    ) -> Appointment:
        """Create a new appointment."""
        appointment = Appointment(
            id=str(uuid4()),
            request_id=request_id,
            patient_id=patient_id,
            doctor_id=doctor_id,
            room_id=room_id,
            start_time=start_time,
            end_time=end_time,
            state=state
        )
        self.db.add(appointment)
        self.db.commit()
        self.db.refresh(appointment)
        return appointment
    
    def update_appointment_state(
        self, appointment_id: str, new_state: AppointmentState
    ) -> Optional[Appointment]:
        """Update appointment state."""
        appointment = self.get_appointment_by_id(appointment_id)
        if appointment:
            appointment.state = new_state
            appointment.updated_at = datetime.now()
            self.db.commit()
            self.db.refresh(appointment)
        return appointment
    
    # =========================================================================
    # Unavailability Computation (Buffers included)
    # =========================================================================
    
    def get_doctor_unavailable_intervals(
        self, doctor_id: str, target_date: date, buffer_before: int, buffer_after: int
    ) -> List[tuple]:
        """
        Get unavailable intervals for a doctor (existing appointments + buffers).
        Returns list of (start_minutes, end_minutes) tuples.
        """
        appointments = self.get_appointments_for_doctor(doctor_id, target_date)
        intervals = []
        
        for appt in appointments:
            # Convert to minutes from midnight
            start_minutes = appt.start_time.hour * 60 + appt.start_time.minute
            end_minutes = appt.end_time.hour * 60 + appt.end_time.minute
            
            # Add buffers
            blocked_start = start_minutes - buffer_before
            blocked_end = end_minutes + buffer_after
            
            intervals.append((blocked_start, blocked_end))
        
        return intervals
    
    def get_room_unavailable_intervals(
        self, room_id: str, target_date: date, buffer_before: int, buffer_after: int
    ) -> List[tuple]:
        """
        Get unavailable intervals for a room (existing appointments + buffers).
        Returns list of (start_minutes, end_minutes) tuples.
        """
        appointments = self.get_appointments_for_room(room_id, target_date)
        intervals = []
        
        for appt in appointments:
            start_minutes = appt.start_time.hour * 60 + appt.start_time.minute
            end_minutes = appt.end_time.hour * 60 + appt.end_time.minute
            
            blocked_start = start_minutes - buffer_before
            blocked_end = end_minutes + buffer_after
            
            intervals.append((blocked_start, blocked_end))
        
        return intervals
