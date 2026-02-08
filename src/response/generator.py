"""
Hospital Scheduling System - Response Generator

LLM formats results for human consumption.
NO logic, only presentation.
"""
from typing import Union

from src.contracts.schemas import (
    SchedulerSuccess, SchedulerFailure, ChatResponse, IntentResponse
)
from src.contracts.enums import FailureCode


class ResponseGenerator:
    """
    Generates human-friendly responses from scheduler results.
    
    The LLM could be used here for more natural phrasing,
    but for V1 we use templates for reliability.
    """
    
    def format_success(self, result: SchedulerSuccess) -> ChatResponse:
        """
        Format a successful scheduling result.
        
        Args:
            result: SchedulerSuccess with appointment details
            
        Returns:
            ChatResponse with formatted message
        """
        appt = result.appointment
        
        # Format time nicely
        start = appt.start_time.strftime("%I:%M %p")
        end = appt.end_time.strftime("%I:%M %p")
        date_str = appt.start_time.strftime("%A, %B %d")
        
        message = (
            f"Great! I've found an available slot for you.\n\n"
            f"**Doctor:** {appt.doctor_name}\n"
            f"**Date:** {date_str}\n"
            f"**Time:** {start} – {end}\n\n"
            f"Would you like me to confirm this booking?"
        )
        
        return ChatResponse(
            request_id=result.request_id,
            success=True,
            message=message,
            appointment=appt
        )
    
    def format_failure(self, result: SchedulerFailure) -> ChatResponse:
        """
        Format a scheduling failure with actionable message.
        
        Args:
            result: SchedulerFailure with reason
            
        Returns:
            ChatResponse with helpful message
        """
        # Map failure codes to user-friendly messages with suggestions
        suggestions = self._get_suggestions(result.failure_reason)
        
        message = f"{result.explanation}"
        if suggestions:
            message += f"\n\n**Suggestions:**\n{suggestions}"
        
        return ChatResponse(
            request_id=result.request_id,
            success=False,
            message=message
        )
    
    def format_clarification(self, intent: IntentResponse) -> ChatResponse:
        """
        Format a clarification request.
        
        Args:
            intent: IntentResponse needing clarification
            
        Returns:
            ChatResponse asking for more info
        """
        question = intent.clarification_question or "Could you please provide more details?"
        
        return ChatResponse(
            request_id=intent.request_id,
            success=False,
            message=question,
            needs_clarification=True,
            clarification_question=question
        )
    
    def _get_suggestions(self, failure_code: FailureCode) -> str:
        """Get suggestions based on failure type."""
        suggestions_map = {
            FailureCode.NO_DOCTOR_AVAILABLE: (
                "- Try a different time window (morning, afternoon, or evening)\n"
                "- Try a different day\n"
                "- Check if another doctor of the same specialty is available"
            ),
            FailureCode.NO_ROOM_AVAILABLE: (
                "- Try a different time slot\n"
                "- Check availability later in the day"
            ),
            FailureCode.NO_FEASIBLE_SOLUTION: (
                "- Try a broader time window\n"
                "- Try a different day\n"
                "- Consider a different specialty if applicable"
            ),
            FailureCode.DURATION_EXCEEDS_WINDOW: (
                "- Choose a longer time window\n"
                "- Try a different time of day"
            ),
            FailureCode.UNSUPPORTED_TIME_EXPRESSION: (
                "- Use specific times like 'morning', 'afternoon', or 'evening'\n"
                "- Use specific dates like 'today' or 'tomorrow'"
            ),
            FailureCode.BUFFER_CONFLICT: (
                "- The available slots are too close to other appointments\n"
                "- Try a different time that allows for buffer periods"
            )
        }
        
        return suggestions_map.get(failure_code, "")
