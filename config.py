"""
Hospital Scheduling System - Configuration

All configuration values are centralized here.
"""
from datetime import timezone, timedelta

# Timezone
TIMEZONE = timezone(timedelta(hours=5, minutes=30))  # Asia/Kolkata
TIMEZONE_NAME = "Asia/Kolkata"

# Time slot granularity (in minutes)
SLOT_SIZE_MINUTES = 5

# Time window definitions (24-hour format)
TIME_WINDOWS = {
    "morning": ("09:00", "12:00"),
    "afternoon": ("12:00", "17:00"),
    "evening": ("17:00", "20:00"),
}

# Appointment defaults (in minutes)
DEFAULT_APPOINTMENT_DURATION = 30
DEFAULT_BUFFER_BEFORE = 5
DEFAULT_BUFFER_AFTER = 10

# Solver configuration
CP_SAT_TIMEOUT_SECONDS = 1.0  # Max time before fallback to greedy

# Intent interpreter
MIN_CONFIDENCE_THRESHOLD = 0.6
MAX_LLM_RETRIES = 1

# Database
DATABASE_URL = "sqlite:///./hospital_scheduling.db"

# Supported expressions for time normalizer
SUPPORTED_DATE_EXPRESSIONS = ["today", "tomorrow"]
SUPPORTED_TIME_EXPRESSIONS = ["morning", "afternoon", "evening"]

# Unsafe expressions that should be rejected
UNSAFE_TIME_EXPRESSIONS = [
    "next week", "sometime", "later", "after lunch",
    "soon", "whenever", "anytime", "eventually"
]
