"""
Hospital Scheduling System - Intent Validator

Post-LLM validation pipeline. Ensures LLM output is safe.
"""
from typing import Optional, Tuple

from config import MIN_CONFIDENCE_THRESHOLD
from src.contracts.schemas import IntentResponse
from src.contracts.enums import FailureCode, FailureCategory, Intent


class IntentValidationError(Exception):
    """Error during intent validation."""
    def __init__(self, code: FailureCode, message: str):
        self.code = code
        self.message = message
        super().__init__(message)


class IntentValidator:
    """
    Validates LLM intent output before passing to scheduler.
    
    Validation pipeline:
    1. Schema validation (implicit via Pydantic)
    2. Enum validation
    3. Confidence bounds check
    4. Clarification logic check
    """
    
    def __init__(self, min_confidence: float = MIN_CONFIDENCE_THRESHOLD):
        self.min_confidence = min_confidence
    
    def validate(self, intent: IntentResponse) -> Tuple[bool, Optional[str]]:
        """
        Validate an IntentResponse.
        
        Args:
            intent: The LLM output to validate
            
        Returns:
            (is_valid, error_message) tuple
        """
        # Check 1: Confidence bounds
        if not (0.0 <= intent.confidence <= 1.0):
            return False, f"Confidence {intent.confidence} out of bounds [0.0, 1.0]"
        
        # Check 2: Clarification logic
        if intent.needs_clarification and not intent.clarification_question:
            return False, "needs_clarification is true but clarification_question is missing"
        
        # Check 3: Low confidence without clarification
        if intent.confidence < self.min_confidence and not intent.needs_clarification:
            return False, f"Low confidence ({intent.confidence}) without clarification request"
        
        # Check 4: Intent-specific validation
        if intent.intent in [Intent.CANCEL_APPOINTMENT, Intent.RESCHEDULE_APPOINTMENT]:
            if not intent.entities.appointment_id and not intent.needs_clarification:
                return False, f"{intent.intent.value} requires appointment_id or clarification"
        
        # Check 5: Booking requires minimal info
        if intent.intent == Intent.BOOK_APPOINTMENT:
            has_specialty = intent.entities.specialty is not None
            has_doctor = intent.entities.preferred_doctor_name is not None
            has_date = intent.entities.date_expression is not None
            
            if not (has_specialty or has_doctor) and not intent.needs_clarification:
                return False, "Booking requires specialty or doctor name"
        
        return True, None
    
    def should_request_clarification(self, intent: IntentResponse) -> bool:
        """
        Determine if we should ask user for clarification.
        
        Args:
            intent: The parsed intent
            
        Returns:
            True if clarification is needed
        """
        # Explicit clarification request
        if intent.needs_clarification:
            return True
        
        # Low confidence
        if intent.confidence < self.min_confidence:
            return True
        
        # Missing critical info for booking
        if intent.intent == Intent.BOOK_APPOINTMENT:
            missing = []
            if not intent.entities.specialty and not intent.entities.preferred_doctor_name:
                missing.append("specialty or doctor name")
            if not intent.entities.date_expression:
                missing.append("date")
            if not intent.entities.time_expression:
                missing.append("time")
            
            if missing:
                return True
        
        return False
    
    def generate_clarification_question(self, intent: IntentResponse) -> str:
        """
        Generate a helpful clarification question based on what's missing.
        
        Args:
            intent: The parsed intent with missing info
            
        Returns:
            Human-friendly clarification question
        """
        if intent.clarification_question:
            return intent.clarification_question
        
        missing = []
        
        if intent.intent == Intent.BOOK_APPOINTMENT:
            if not intent.entities.specialty and not intent.entities.preferred_doctor_name:
                missing.append("which type of doctor (e.g., cardiologist, dermatologist)")
            if not intent.entities.date_expression:
                missing.append("when (e.g., today, tomorrow)")
            if not intent.entities.time_expression:
                missing.append("what time (e.g., morning, afternoon, evening)")
        
        elif intent.intent in [Intent.CANCEL_APPOINTMENT, Intent.RESCHEDULE_APPOINTMENT]:
            if not intent.entities.appointment_id:
                missing.append("which appointment you'd like to modify")
        
        if missing:
            return f"Could you please specify {', '.join(missing)}?"
        
        return "Could you please provide more details about your request?"
