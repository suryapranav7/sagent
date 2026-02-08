"""
Tests for Intent Validator

Tests validation logic including confidence thresholds and clarification requirements.
"""
import pytest
from uuid import uuid4

from src.intent.validator import IntentValidator
from src.contracts.schemas import IntentResponse, IntentEntities
from src.contracts.enums import Intent, Specialty


class TestIntentValidator:
    """Tests for the IntentValidator class."""
    
    @pytest.fixture
    def validator(self):
        """Create a validator with default settings."""
        return IntentValidator(min_confidence=0.6)
    
    # =========================================================================
    # Valid Intent Tests
    # =========================================================================
    
    def test_valid_booking_intent(self, validator):
        """Test validation of a valid booking intent."""
        intent = IntentResponse(
            request_id=uuid4(),
            intent=Intent.BOOK_APPOINTMENT,
            entities=IntentEntities(
                specialty=Specialty.CARDIOLOGY,
                date_expression="tomorrow",
                time_expression="morning"
            ),
            confidence=0.9,
            needs_clarification=False
        )
        
        is_valid, error = validator.validate(intent)
        assert is_valid
        assert error is None
    
    def test_valid_availability_check(self, validator):
        """Test validation of an availability check intent."""
        intent = IntentResponse(
            request_id=uuid4(),
            intent=Intent.CHECK_AVAILABILITY,
            entities=IntentEntities(
                specialty=Specialty.DERMATOLOGY,
                date_expression="today",
                time_expression="evening"
            ),
            confidence=0.85,
            needs_clarification=False
        )
        
        is_valid, error = validator.validate(intent)
        assert is_valid
    
    # =========================================================================
    # Invalid Intent Tests
    # =========================================================================
    
    def test_confidence_out_of_bounds(self, validator):
        """Test that out-of-bounds confidence is rejected by Pydantic."""
        # Pydantic validates confidence bounds at model creation time
        from pydantic import ValidationError
        
        with pytest.raises(ValidationError):
            intent = IntentResponse(
                request_id=uuid4(),
                intent=Intent.BOOK_APPOINTMENT,
                entities=IntentEntities(specialty=Specialty.CARDIOLOGY),
                confidence=1.5,  # Out of bounds - Pydantic rejects this
                needs_clarification=False
            )
    
    def test_clarification_without_question(self, validator):
        """Test that needs_clarification=true requires a question."""
        intent = IntentResponse(
            request_id=uuid4(),
            intent=Intent.BOOK_APPOINTMENT,
            entities=IntentEntities(),
            confidence=0.4,
            needs_clarification=True,
            clarification_question=None  # Missing!
        )
        
        is_valid, error = validator.validate(intent)
        assert not is_valid
        assert "clarification_question is missing" in error
    
    def test_low_confidence_without_clarification(self, validator):
        """Test that low confidence without clarification is flagged."""
        intent = IntentResponse(
            request_id=uuid4(),
            intent=Intent.BOOK_APPOINTMENT,
            entities=IntentEntities(specialty=Specialty.CARDIOLOGY),
            confidence=0.3,  # Below threshold
            needs_clarification=False
        )
        
        is_valid, error = validator.validate(intent)
        assert not is_valid
        assert "Low confidence" in error
    
    def test_cancel_without_appointment_id(self, validator):
        """Test that cancel requires appointment_id or clarification."""
        intent = IntentResponse(
            request_id=uuid4(),
            intent=Intent.CANCEL_APPOINTMENT,
            entities=IntentEntities(),  # No appointment_id
            confidence=0.9,
            needs_clarification=False
        )
        
        is_valid, error = validator.validate(intent)
        assert not is_valid
        assert "requires appointment_id" in error
    
    # =========================================================================
    # Clarification Logic Tests
    # =========================================================================
    
    def test_should_request_clarification_explicit(self, validator):
        """Test explicit clarification request."""
        intent = IntentResponse(
            request_id=uuid4(),
            intent=Intent.BOOK_APPOINTMENT,
            entities=IntentEntities(),
            confidence=0.9,
            needs_clarification=True,
            clarification_question="What time?"
        )
        
        assert validator.should_request_clarification(intent)
    
    def test_should_request_clarification_low_confidence(self, validator):
        """Test clarification for low confidence."""
        intent = IntentResponse(
            request_id=uuid4(),
            intent=Intent.BOOK_APPOINTMENT,
            entities=IntentEntities(specialty=Specialty.CARDIOLOGY),
            confidence=0.4,
            needs_clarification=False
        )
        
        assert validator.should_request_clarification(intent)
    
    def test_should_request_clarification_missing_info(self, validator):
        """Test clarification for missing required info."""
        intent = IntentResponse(
            request_id=uuid4(),
            intent=Intent.BOOK_APPOINTMENT,
            entities=IntentEntities(
                specialty=Specialty.CARDIOLOGY
                # Missing date and time
            ),
            confidence=0.9,
            needs_clarification=False
        )
        
        assert validator.should_request_clarification(intent)
    
    # =========================================================================
    # Generated Question Tests
    # =========================================================================
    
    def test_generate_clarification_question_missing_specialty(self, validator):
        """Test question generation for missing specialty."""
        intent = IntentResponse(
            request_id=uuid4(),
            intent=Intent.BOOK_APPOINTMENT,
            entities=IntentEntities(
                date_expression="tomorrow",
                time_expression="morning"
            ),
            confidence=0.9,
            needs_clarification=False
        )
        
        question = validator.generate_clarification_question(intent)
        assert "type of doctor" in question.lower()
    
    def test_generate_clarification_question_missing_time(self, validator):
        """Test question generation for missing time."""
        intent = IntentResponse(
            request_id=uuid4(),
            intent=Intent.BOOK_APPOINTMENT,
            entities=IntentEntities(
                specialty=Specialty.CARDIOLOGY,
                date_expression="tomorrow"
                # Missing time
            ),
            confidence=0.9,
            needs_clarification=False
        )
        
        question = validator.generate_clarification_question(intent)
        assert "time" in question.lower()
    
    def test_uses_existing_clarification_question(self, validator):
        """Test that existing clarification question is used."""
        intent = IntentResponse(
            request_id=uuid4(),
            intent=Intent.BOOK_APPOINTMENT,
            entities=IntentEntities(),
            confidence=0.5,
            needs_clarification=True,
            clarification_question="Custom question?"
        )
        
        question = validator.generate_clarification_question(intent)
        assert question == "Custom question?"
