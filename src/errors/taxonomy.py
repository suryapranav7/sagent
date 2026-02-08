"""
Hospital Scheduling System - Failure Taxonomy

All failure types are defined here with their properties.
"""
from typing import Dict
from uuid import UUID
from datetime import datetime

from src.contracts.schemas import FailureResponse
from src.contracts.enums import FailureCategory, FailureCode


# Map failure codes to their categories and properties
FAILURE_TAXONOMY: Dict[FailureCode, Dict] = {
    # USER_INPUT_ERRORS
    FailureCode.MISSING_DATE: {
        "category": FailureCategory.USER_INPUT_ERRORS,
        "retryable": True,
        "user_message": "Please specify when you would like to schedule the appointment."
    },
    FailureCode.MISSING_TIME: {
        "category": FailureCategory.USER_INPUT_ERRORS,
        "retryable": True,
        "user_message": "Please specify a preferred time (morning, afternoon, or evening)."
    },
    FailureCode.AMBIGUOUS_INTENT: {
        "category": FailureCategory.USER_INPUT_ERRORS,
        "retryable": True,
        "user_message": "I'm not sure what you'd like to do. Could you clarify?"
    },
    FailureCode.UNSUPPORTED_REQUEST: {
        "category": FailureCategory.USER_INPUT_ERRORS,
        "retryable": False,
        "user_message": "This type of request is not supported at the moment."
    },
    
    # INTENT_PARSING_FAILURES
    FailureCode.INVALID_JSON: {
        "category": FailureCategory.INTENT_PARSING_FAILURES,
        "retryable": True,
        "user_message": "I had trouble understanding your request. Could you rephrase it?"
    },
    FailureCode.SCHEMA_MISMATCH: {
        "category": FailureCategory.INTENT_PARSING_FAILURES,
        "retryable": True,
        "user_message": "I couldn't process your request properly. Please try again."
    },
    FailureCode.LOW_CONFIDENCE: {
        "category": FailureCategory.INTENT_PARSING_FAILURES,
        "retryable": True,
        "user_message": "I'm not confident I understood correctly. Could you provide more details?"
    },
    FailureCode.CLARIFICATION_REQUIRED: {
        "category": FailureCategory.INTENT_PARSING_FAILURES,
        "retryable": True,
        "user_message": "I need more information to help you."
    },
    
    # TIME_GROUNDING_FAILURES
    FailureCode.INVALID_DATE_EXPRESSION: {
        "category": FailureCategory.TIME_GROUNDING_FAILURES,
        "retryable": True,
        "user_message": "Please use a specific date like 'today' or 'tomorrow'."
    },
    FailureCode.UNSUPPORTED_TIME_EXPRESSION: {
        "category": FailureCategory.TIME_GROUNDING_FAILURES,
        "retryable": True,
        "user_message": "Please use a specific time like 'morning', 'afternoon', or 'evening'."
    },
    FailureCode.OUT_OF_RANGE_DATE: {
        "category": FailureCategory.TIME_GROUNDING_FAILURES,
        "retryable": True,
        "user_message": "The requested date is too far in the future. Please choose a closer date."
    },
    FailureCode.TIMEZONE_MISMATCH: {
        "category": FailureCategory.TIME_GROUNDING_FAILURES,
        "retryable": True,
        "user_message": "There was a timezone issue. Please confirm your timezone."
    },
    
    # RESOURCE_UNAVAILABLE
    FailureCode.NO_DOCTOR_AVAILABLE: {
        "category": FailureCategory.RESOURCE_UNAVAILABLE,
        "retryable": True,
        "user_message": "No doctors of that specialty are available at the requested time."
    },
    FailureCode.NO_ROOM_AVAILABLE: {
        "category": FailureCategory.RESOURCE_UNAVAILABLE,
        "retryable": True,
        "user_message": "No rooms are available at the requested time."
    },
    FailureCode.NO_EQUIPMENT_AVAILABLE: {
        "category": FailureCategory.RESOURCE_UNAVAILABLE,
        "retryable": True,
        "user_message": "Required equipment is not available at the requested time."
    },
    
    # CONSTRAINT_INFEASIBLE
    FailureCode.BUFFER_CONFLICT: {
        "category": FailureCategory.CONSTRAINT_INFEASIBLE,
        "retryable": True,
        "user_message": "The time slot conflicts with required buffer periods."
    },
    FailureCode.OVERLAPPING_APPOINTMENTS: {
        "category": FailureCategory.CONSTRAINT_INFEASIBLE,
        "retryable": True,
        "user_message": "This time slot conflicts with an existing appointment."
    },
    FailureCode.DURATION_EXCEEDS_WINDOW: {
        "category": FailureCategory.CONSTRAINT_INFEASIBLE,
        "retryable": True,
        "user_message": "The appointment duration is too long for the requested time window."
    },
    FailureCode.NO_FEASIBLE_SOLUTION: {
        "category": FailureCategory.CONSTRAINT_INFEASIBLE,
        "retryable": True,
        "user_message": "No available slots match all your requirements."
    },
    
    # RESCHEDULING_FAILURES
    FailureCode.ORIGINAL_APPOINTMENT_NOT_FOUND: {
        "category": FailureCategory.RESCHEDULING_FAILURES,
        "retryable": False,
        "user_message": "Could not find the specified appointment."
    },
    FailureCode.APPOINTMENT_NOT_RESCHEDULABLE: {
        "category": FailureCategory.RESCHEDULING_FAILURES,
        "retryable": False,
        "user_message": "This appointment cannot be rescheduled in its current state."
    },
    FailureCode.RESCHEDULE_NO_FEASIBLE_SLOT: {
        "category": FailureCategory.RESCHEDULING_FAILURES,
        "retryable": True,
        "user_message": "Could not find a new slot. Your original appointment is preserved."
    },
    
    # SYSTEM_FAILURES
    FailureCode.DATABASE_UNAVAILABLE: {
        "category": FailureCategory.SYSTEM_FAILURES,
        "retryable": True,
        "user_message": "The system is temporarily unavailable. Please try again later."
    },
    FailureCode.SOLVER_TIMEOUT: {
        "category": FailureCategory.SYSTEM_FAILURES,
        "retryable": True,
        "user_message": "The request took too long to process. Please try again."
    },
    FailureCode.INTERNAL_EXCEPTION: {
        "category": FailureCategory.SYSTEM_FAILURES,
        "retryable": True,
        "user_message": "An unexpected error occurred. Please try again."
    },
}


def create_failure_response(
    request_id: UUID,
    code: FailureCode,
    internal_message: str = None
) -> FailureResponse:
    """
    Create a failure response from a failure code.
    
    Args:
        request_id: The request ID for tracing
        code: The failure code
        internal_message: Optional internal details
        
    Returns:
        Complete FailureResponse object
    """
    taxonomy = FAILURE_TAXONOMY.get(code, {
        "category": FailureCategory.SYSTEM_FAILURES,
        "retryable": True,
        "user_message": "An error occurred."
    })
    
    return FailureResponse(
        request_id=request_id,
        category=taxonomy["category"],
        code=code,
        retryable=taxonomy["retryable"],
        user_message=taxonomy["user_message"],
        internal_message=internal_message,
        timestamp=datetime.now()
    )
