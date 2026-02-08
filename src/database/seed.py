"""
Hospital Scheduling System - Database Seeder

Populate database with test data.
"""
from datetime import date, time, timedelta
from sqlalchemy.orm import Session

from src.contracts.enums import Specialty, RoomType
from .models import (
    Doctor, DoctorAvailability, Room, RoomAvailability,
    AppointmentPolicy, SessionLocal
)


def seed_database():
    """Seed database with test data."""
    db = SessionLocal()
    
    try:
        # Check if already seeded
        if db.query(Doctor).first():
            print("Database already seeded.")
            return
        
        # =====================================================================
        # Doctors
        # =====================================================================
        doctors = [
            Doctor(id="D101", name="Dr. Rao", specialty=Specialty.CARDIOLOGY),
            Doctor(id="D102", name="Dr. Sharma", specialty=Specialty.CARDIOLOGY),
            Doctor(id="D103", name="Dr. Patel", specialty=Specialty.DERMATOLOGY),
            Doctor(id="D104", name="Dr. Kumar", specialty=Specialty.ORTHOPEDICS),
            Doctor(id="D105", name="Dr. Singh", specialty=Specialty.GENERAL),
        ]
        db.add_all(doctors)
        
        # =====================================================================
        # Doctor Availability (next 7 days)
        # =====================================================================
        today = date.today()
        for doctor in doctors:
            for day_offset in range(7):
                target_date = today + timedelta(days=day_offset)
                
                # Morning shift: 09:00 - 13:00
                db.add(DoctorAvailability(
                    doctor_id=doctor.id,
                    date=target_date,
                    start_time=time(9, 0),
                    end_time=time(13, 0)
                ))
                
                # Evening shift: 17:00 - 20:00
                db.add(DoctorAvailability(
                    doctor_id=doctor.id,
                    date=target_date,
                    start_time=time(17, 0),
                    end_time=time(20, 0)
                ))
        
        # =====================================================================
        # Rooms
        # =====================================================================
        rooms = [
            Room(id="R01", name="Consultation Room 1", room_type=RoomType.CONSULTATION),
            Room(id="R02", name="Consultation Room 2", room_type=RoomType.CONSULTATION),
            Room(id="R03", name="Examination Room 1", room_type=RoomType.EXAMINATION),
            Room(id="R04", name="Procedure Room 1", room_type=RoomType.PROCEDURE),
        ]
        db.add_all(rooms)
        
        # =====================================================================
        # Room Availability (next 7 days, full day)
        # =====================================================================
        for room in rooms:
            for day_offset in range(7):
                target_date = today + timedelta(days=day_offset)
                
                db.add(RoomAvailability(
                    room_id=room.id,
                    date=target_date,
                    start_time=time(8, 0),
                    end_time=time(21, 0)
                ))
        
        # =====================================================================
        # Appointment Policies
        # =====================================================================
        policies = [
            AppointmentPolicy(
                appointment_type="CONSULTATION",
                duration_minutes=30,
                buffer_before_minutes=5,
                buffer_after_minutes=10
            ),
            AppointmentPolicy(
                appointment_type="EXAMINATION",
                duration_minutes=45,
                buffer_before_minutes=5,
                buffer_after_minutes=15
            ),
            AppointmentPolicy(
                appointment_type="PROCEDURE",
                duration_minutes=60,
                buffer_before_minutes=10,
                buffer_after_minutes=20
            ),
        ]
        db.add_all(policies)
        
        db.commit()
        print("Database seeded successfully!")
        
    finally:
        db.close()


if __name__ == "__main__":
    from .models import create_tables
    create_tables()
    seed_database()
