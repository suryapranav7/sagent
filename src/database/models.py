"""
Hospital Scheduling System - Database Models

SQLAlchemy models for all entities.
"""
from datetime import datetime, date, time
from typing import List, Optional
from sqlalchemy import (
    create_engine, Column, String, Integer, DateTime, Date, Time,
    ForeignKey, Enum as SQLEnum, Boolean, JSON
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

from config import DATABASE_URL
from src.contracts.enums import Specialty, AppointmentState, RoomType

Base = declarative_base()
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    """Get database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_tables():
    """Create all database tables."""
    Base.metadata.create_all(bind=engine)


# =============================================================================
# Doctor Model
# =============================================================================

class Doctor(Base):
    """Doctor entity with availability."""
    __tablename__ = "doctors"
    
    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    specialty = Column(SQLEnum(Specialty), nullable=False)
    
    # Relationships
    availability_windows = relationship("DoctorAvailability", back_populates="doctor")
    appointments = relationship("Appointment", back_populates="doctor")


class DoctorAvailability(Base):
    """Doctor availability windows."""
    __tablename__ = "doctor_availability"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    doctor_id = Column(String, ForeignKey("doctors.id"), nullable=False)
    date = Column(Date, nullable=False)
    start_time = Column(Time, nullable=False)
    end_time = Column(Time, nullable=False)
    
    # Relationships
    doctor = relationship("Doctor", back_populates="availability_windows")


# =============================================================================
# Room Model
# =============================================================================

class Room(Base):
    """Room entity with availability."""
    __tablename__ = "rooms"
    
    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    room_type = Column(SQLEnum(RoomType), nullable=False)
    
    # Relationships
    availability_windows = relationship("RoomAvailability", back_populates="room")
    appointments = relationship("Appointment", back_populates="room")


class RoomAvailability(Base):
    """Room availability windows."""
    __tablename__ = "room_availability"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    room_id = Column(String, ForeignKey("rooms.id"), nullable=False)
    date = Column(Date, nullable=False)
    start_time = Column(Time, nullable=False)
    end_time = Column(Time, nullable=False)
    
    # Relationships
    room = relationship("Room", back_populates="availability_windows")


# =============================================================================
# Appointment Policy
# =============================================================================

class AppointmentPolicy(Base):
    """Appointment type configurations."""
    __tablename__ = "appointment_policies"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    appointment_type = Column(String, unique=True, nullable=False)
    duration_minutes = Column(Integer, nullable=False, default=30)
    buffer_before_minutes = Column(Integer, nullable=False, default=5)
    buffer_after_minutes = Column(Integer, nullable=False, default=10)


# =============================================================================
# Appointment Model
# =============================================================================

class Appointment(Base):
    """Booked appointment entity."""
    __tablename__ = "appointments"
    
    id = Column(String, primary_key=True)
    request_id = Column(String, nullable=False)  # For traceability
    patient_id = Column(String, nullable=False)
    doctor_id = Column(String, ForeignKey("doctors.id"), nullable=False)
    room_id = Column(String, ForeignKey("rooms.id"), nullable=False)
    
    start_time = Column(DateTime, nullable=False)
    end_time = Column(DateTime, nullable=False)
    
    state = Column(SQLEnum(AppointmentState), nullable=False, default=AppointmentState.CONFIRMED)
    
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)
    
    # For rescheduling: link to original appointment
    original_appointment_id = Column(String, ForeignKey("appointments.id"), nullable=True)
    
    # Relationships
    doctor = relationship("Doctor", back_populates="appointments")
    room = relationship("Room", back_populates="appointments")
