"""
Tests for Time Normalizer

Tests all date and time expression combinations, including rejection of unsafe expressions.
"""
import pytest
from datetime import date, time, timedelta

from src.time_normalizer import TimeNormalizer, TimeNormalizationError
from src.contracts.enums import FailureCode


class TestTimeNormalizer:
    """Tests for the TimeNormalizer class."""
    
    @pytest.fixture
    def normalizer(self):
        """Create a normalizer with a fixed system date for reproducibility."""
        return TimeNormalizer(system_date=date(2026, 2, 8))
    
    # =========================================================================
    # Date Expression Tests
    # =========================================================================
    
    def test_today(self, normalizer):
        """Test 'today' expression."""
        result = normalizer.normalize_date("today")
        assert result == date(2026, 2, 8)
    
    def test_tomorrow(self, normalizer):
        """Test 'tomorrow' expression."""
        result = normalizer.normalize_date("tomorrow")
        assert result == date(2026, 2, 9)
    
    def test_day_after_tomorrow(self, normalizer):
        """Test 'day after tomorrow' expression."""
        result = normalizer.normalize_date("day after tomorrow")
        assert result == date(2026, 2, 10)
    
    def test_date_case_insensitive(self, normalizer):
        """Test that date expressions are case insensitive."""
        assert normalizer.normalize_date("TODAY") == date(2026, 2, 8)
        assert normalizer.normalize_date("Tomorrow") == date(2026, 2, 9)
    
    def test_invalid_date_expression(self, normalizer):
        """Test that invalid date expressions raise error."""
        with pytest.raises(TimeNormalizationError) as exc_info:
            normalizer.normalize_date("next week")
        assert exc_info.value.code == FailureCode.UNSUPPORTED_TIME_EXPRESSION
    
    def test_empty_date_expression(self, normalizer):
        """Test that empty date expression raises error."""
        with pytest.raises(TimeNormalizationError) as exc_info:
            normalizer.normalize_date("")
        assert exc_info.value.code == FailureCode.INVALID_DATE_EXPRESSION
    
    # =========================================================================
    # Time Expression Tests
    # =========================================================================
    
    def test_morning(self, normalizer):
        """Test 'morning' expression."""
        result = normalizer.normalize_time("morning")
        assert result.start == time(9, 0)
        assert result.end == time(12, 0)
    
    def test_afternoon(self, normalizer):
        """Test 'afternoon' expression."""
        result = normalizer.normalize_time("afternoon")
        assert result.start == time(12, 0)
        assert result.end == time(17, 0)
    
    def test_evening(self, normalizer):
        """Test 'evening' expression."""
        result = normalizer.normalize_time("evening")
        assert result.start == time(17, 0)
        assert result.end == time(20, 0)
    
    def test_time_case_insensitive(self, normalizer):
        """Test that time expressions are case insensitive."""
        result = normalizer.normalize_time("MORNING")
        assert result.start == time(9, 0)
    
    def test_invalid_time_expression(self, normalizer):
        """Test that invalid time expressions raise error."""
        with pytest.raises(TimeNormalizationError) as exc_info:
            normalizer.normalize_time("sometime")
        assert exc_info.value.code == FailureCode.UNSUPPORTED_TIME_EXPRESSION
    
    # =========================================================================
    # Unsafe Expression Tests (Critical for V1)
    # =========================================================================
    
    @pytest.mark.parametrize("expression", [
        "next week",
        "sometime",
        "later", 
        "after lunch",
        "soon",
        "whenever",
        "anytime"
    ])
    def test_unsafe_date_expressions_rejected(self, normalizer, expression):
        """Test that unsafe date expressions are explicitly rejected."""
        with pytest.raises(TimeNormalizationError) as exc_info:
            normalizer.normalize_date(expression)
        assert exc_info.value.code == FailureCode.UNSUPPORTED_TIME_EXPRESSION
    
    @pytest.mark.parametrize("expression", [
        "after lunch",
        "later",
        "sometime"
    ])
    def test_unsafe_time_expressions_rejected(self, normalizer, expression):
        """Test that unsafe time expressions are explicitly rejected."""
        with pytest.raises(TimeNormalizationError) as exc_info:
            normalizer.normalize_time(expression)
        assert exc_info.value.code == FailureCode.UNSUPPORTED_TIME_EXPRESSION
    
    # =========================================================================
    # Full Normalization Tests
    # =========================================================================
    
    def test_full_normalization(self, normalizer):
        """Test complete normalization flow."""
        result = normalizer.normalize("tomorrow", "morning")
        
        assert result.date == date(2026, 2, 9)
        assert result.time_window.start == time(9, 0)
        assert result.time_window.end == time(12, 0)
    
    def test_time_window_to_minutes(self, normalizer):
        """Test conversion of time window to minutes."""
        from src.contracts.schemas import TimeWindow
        
        window = TimeWindow(start=time(9, 30), end=time(11, 45))
        start_min, end_min = normalizer.time_window_to_minutes(window)
        
        assert start_min == 9 * 60 + 30  # 570
        assert end_min == 11 * 60 + 45   # 705
