"""
Hospital Scheduling System - Time Normalizer

Deterministic time grounding. NO LLM involved.
"""
from datetime import date, time, timedelta
from typing import Union

from config import (
    TIME_WINDOWS, SUPPORTED_DATE_EXPRESSIONS, 
    SUPPORTED_TIME_EXPRESSIONS, UNSAFE_TIME_EXPRESSIONS
)
from src.contracts.schemas import TimeWindow, NormalizedTime
from src.contracts.enums import FailureCategory, FailureCode


class TimeNormalizationError(Exception):
    """Error during time normalization."""
    def __init__(self, code: FailureCode, message: str):
        self.code = code
        self.message = message
        super().__init__(message)


class TimeNormalizer:
    """
    Deterministic time normalizer.
    
    Converts human expressions like "tomorrow morning" into concrete dates and time windows.
    This is pure code - no LLM, no guessing.
    """
    
    def __init__(self, system_date: date = None):
        """
        Initialize with a system date for reproducibility.
        
        Args:
            system_date: The reference date for "today". Defaults to actual today.
        """
        self.system_date = system_date or date.today()
    
    def normalize_date(self, date_expression: str) -> date:
        """
        Convert date expression to concrete date.
        
        Args:
            date_expression: Human expression like "today", "tomorrow"
            
        Returns:
            Concrete date
            
        Raises:
            TimeNormalizationError: If expression is unsupported
        """
        if not date_expression:
            raise TimeNormalizationError(
                FailureCode.INVALID_DATE_EXPRESSION,
                "Date expression is required"
            )
        
        normalized = date_expression.lower().strip()
        
        # Check for unsafe expressions first
        for unsafe in UNSAFE_TIME_EXPRESSIONS:
            if unsafe in normalized:
                raise TimeNormalizationError(
                    FailureCode.UNSUPPORTED_TIME_EXPRESSION,
                    f"'{date_expression}' is not specific enough. Please specify a concrete date like 'today' or 'tomorrow'."
                )
        
        # Map expressions to dates
        if normalized == "today":
            return self.system_date
        elif normalized == "tomorrow":
            return self.system_date + timedelta(days=1)
        elif normalized == "day after tomorrow":
            return self.system_date + timedelta(days=2)
        else:
            raise TimeNormalizationError(
                FailureCode.INVALID_DATE_EXPRESSION,
                f"'{date_expression}' is not a supported date expression. Use 'today' or 'tomorrow'."
            )
    
    def normalize_time(self, time_expression: str) -> TimeWindow:
        """
        Convert time expression to concrete time window.
        
        Args:
            time_expression: Human expression like "morning", "evening"
            
        Returns:
            TimeWindow with start and end times
            
        Raises:
            TimeNormalizationError: If expression is unsupported
        """
        if not time_expression:
            raise TimeNormalizationError(
                FailureCode.UNSUPPORTED_TIME_EXPRESSION,
                "Time expression is required"
            )
        
        normalized = time_expression.lower().strip()
        
        # Check for unsafe expressions first
        for unsafe in UNSAFE_TIME_EXPRESSIONS:
            if unsafe in normalized:
                raise TimeNormalizationError(
                    FailureCode.UNSUPPORTED_TIME_EXPRESSION,
                    f"'{time_expression}' is not specific enough. Please specify 'morning', 'afternoon', or 'evening'."
                )
        
        # Map expressions to time windows
        if normalized in TIME_WINDOWS:
            start_str, end_str = TIME_WINDOWS[normalized]
            return TimeWindow(
                start=time.fromisoformat(start_str),
                end=time.fromisoformat(end_str)
            )
        else:
            raise TimeNormalizationError(
                FailureCode.UNSUPPORTED_TIME_EXPRESSION,
                f"'{time_expression}' is not a supported time expression. Use 'morning', 'afternoon', or 'evening'."
            )
    
    def normalize(
        self, 
        date_expression: str, 
        time_expression: str
    ) -> NormalizedTime:
        """
        Full normalization: date + time expressions to concrete values.
        
        Args:
            date_expression: Human date like "tomorrow"
            time_expression: Human time like "morning"
            
        Returns:
            NormalizedTime with concrete date and time window
            
        Raises:
            TimeNormalizationError: If any expression is unsupported
        """
        normalized_date = self.normalize_date(date_expression)
        normalized_time = self.normalize_time(time_expression)
        
        return NormalizedTime(
            date=normalized_date,
            time_window=normalized_time
        )
    
    def time_window_to_minutes(self, window: TimeWindow) -> tuple:
        """
        Convert time window to minutes from midnight.
        
        Args:
            window: TimeWindow object
            
        Returns:
            (start_minutes, end_minutes) tuple
        """
        start_minutes = window.start.hour * 60 + window.start.minute
        end_minutes = window.end.hour * 60 + window.end.minute
        return (start_minutes, end_minutes)
