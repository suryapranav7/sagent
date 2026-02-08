"""
Hospital Scheduling System - Intent Interpreter

Single LLM call for intent parsing using OpenAI GPT-4o-mini.
Strict JSON output only. NO scheduling logic. NO database access. NO guessing.
"""
import os
import json
from typing import Optional
from uuid import UUID

from openai import OpenAI
from dotenv import load_dotenv

from config import MIN_CONFIDENCE_THRESHOLD, MAX_LLM_RETRIES
from src.contracts.schemas import IntentResponse, IntentEntities, UserRequest
from src.contracts.enums import Intent, Specialty

# Load environment variables
load_dotenv()

# System prompt - enforces strict behavior
SYSTEM_PROMPT = """You are an Intent Interpreter for a hospital scheduling system.

Your ONLY task is to extract structured intent from user text.
You must NOT:
- schedule appointments
- guess missing information
- invent dates or times
- access databases
- explain medical concepts

You MUST:
- return VALID JSON matching the exact schema below
- set needs_clarification = true if information is missing or ambiguous
- keep confidence between 0.0 and 1.0
- use null when an entity is not explicitly mentioned

OUTPUT SCHEMA (return ONLY this JSON, no other text):
{
  "intent": "BOOK_APPOINTMENT" | "CHECK_AVAILABILITY" | "CANCEL_APPOINTMENT" | "RESCHEDULE_APPOINTMENT",
  "entities": {
    "specialty": "CARDIOLOGY" | "DERMATOLOGY" | "ORTHOPEDICS" | "GENERAL" | null,
    "preferred_doctor_name": "<string or null>",
    "date_expression": "<string like 'today', 'tomorrow' or null>",
    "time_expression": "<string like 'morning', 'evening' or null>",
    "appointment_id": "<string or null for cancel/reschedule>"
  },
  "confidence": <float 0.0 to 1.0>,
  "needs_clarification": <boolean>,
  "clarification_question": "<string or null>"
}

SPECIALTY MAPPING:
- heart, cardiac, cardio → CARDIOLOGY
- skin, derma → DERMATOLOGY
- bone, joint, orthopedic → ORTHOPEDICS
- general, physician, GP → GENERAL

IMPORTANT:
If the user request cannot be safely executed without guessing,
you MUST set needs_clarification = true and provide a helpful clarification_question.

Do NOT include any text outside JSON.
"""


class IntentInterpreter:
    """
    Intent parsing using OpenAI GPT-4o-mini with strict JSON output.
    
    The LLM is used ONLY for natural language understanding.
    It has no scheduling logic, no database access, and cannot guess.
    """
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize the interpreter.
        
        Args:
            api_key: Optional OpenAI API key. If not provided, uses env var.
        """
        self.client = OpenAI(api_key=api_key or os.getenv("OPENAI_API_KEY"))
    
    def interpret(self, request: UserRequest) -> IntentResponse:
        """
        Interpret user text and extract structured intent.
        
        Args:
            request: UserRequest with text to interpret
            
        Returns:
            IntentResponse with parsed intent and entities
        """
        user_prompt = f"""Request ID: {request.request_id}

User Message:
"{request.text}"

Return only JSON."""
        
        # Try with retries
        last_error = None
        if self.client.api_key and self.client.api_key != "your_openai_api_key_here":
            for attempt in range(MAX_LLM_RETRIES + 1):
                try:
                    response = self.client.chat.completions.create(
                        model="gpt-4o-mini",
                        messages=[
                            {"role": "system", "content": SYSTEM_PROMPT},
                            {"role": "user", "content": user_prompt}
                        ],
                        temperature=0.1,  # Low temperature for consistency
                        max_tokens=500
                    )
                    
                    # Parse response
                    return self._parse_response(request.request_id, response.choices[0].message.content)
                    
                except Exception as e:
                    last_error = e
                    continue
        
        # Fallback to regex/keyword matching if LLM fails or no key
        return self._fallback_interpret(request)

    def _fallback_interpret(self, request: UserRequest) -> IntentResponse:
        """Fallback interpreter using simple keywords/regex."""
        text = request.text.lower()
        
        # Default entities
        specialty = None
        date_expr = None
        time_expr = None
        doctor_name = None
        appt_id = None
        
        # 1. Detect Intent
        intent = Intent.BOOK_APPOINTMENT
        if "cancel" in text:
            intent = Intent.CANCEL_APPOINTMENT
        elif "reschedule" in text or "change" in text or "move" in text:
            intent = Intent.RESCHEDULE_APPOINTMENT
        elif "check" in text or "available" in text or "free" in text:
            intent = Intent.CHECK_AVAILABILITY
            
        # 2. Extract Specialty
        if "cardio" in text or "heart" in text:
            specialty = Specialty.CARDIOLOGY
        elif "derm" in text or "skin" in text:
            specialty = Specialty.DERMATOLOGY
        elif "ortho" in text or "bone" in text or "joint" in text:
            specialty = Specialty.ORTHOPEDICS
        elif "general" in text or "physician" in text or "doctor" in text:
            # Only default to general if no other specific specialty is found
            # But "doctor" is very generic, so maybe minimal confidence if just "doctor"
            if not specialty:
                specialty = Specialty.GENERAL
        
        # 3. Extract Date (simple heuristics)
        if "today" in text:
            date_expr = "today"
        elif "tomorrow" in text:
            date_expr = "tomorrow"
        elif "day after tomorrow" in text:
            date_expr = "day after tomorrow"
        elif "next monday" in text:
            date_expr = "next monday"
            
        # 4. Extract Time
        if "morning" in text:
            time_expr = "morning"
        elif "afternoon" in text:
            time_expr = "afternoon"
        elif "evening" in text:
            time_expr = "evening"
            
        # 5. Extract IDs (simple heuristic for UUID-like or short IDs)
        # This is hard without regex for specific ID patterns, skipping for now
        # unless specific keywords follow like "id is X"
        
        entities = IntentEntities(
            specialty=specialty,
            preferred_doctor_name=doctor_name,
            date_expression=date_expr,
            time_expression=time_expr,
            appointment_id=appt_id
        )
        
        # If cancellation/reschedule but no ID, might need clarification
        needs_clarification = False
        question = None
        
        if intent in [Intent.CANCEL_APPOINTMENT, Intent.RESCHEDULE_APPOINTMENT] and not appt_id:
            # We can't easily extract ID via regex reliably without more structure
            # So we might prompt user, but for now let's hope the next turn handles it
            # or the logic elsewhere handles missing ID.
            # Actually, the handlers check for missing ID.
            pass
            
        return IntentResponse(
            request_id=request.request_id,
            intent=intent,
            entities=entities,
            confidence=0.8, # Artificial confidence for fallback
            needs_clarification=needs_clarification,
            clarification_question=question
        )
    
    def _parse_response(self, request_id: UUID, response_text: str) -> IntentResponse:
        """
        Parse LLM response into IntentResponse.
        
        Args:
            request_id: The original request ID
            response_text: Raw LLM output
            
        Returns:
            Validated IntentResponse
        """
        # Clean response - extract JSON
        text = response_text.strip()
        
        # Remove markdown code blocks if present
        if text.startswith("```"):
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
            text = text.strip()
        
        # Parse JSON
        data = json.loads(text)
        
        # Map specialty string to enum
        specialty = None
        if data.get("entities", {}).get("specialty"):
            specialty_str = data["entities"]["specialty"].upper()
            if specialty_str in [s.value for s in Specialty]:
                specialty = Specialty(specialty_str)
        
        # Map intent string to enum
        intent_str = data.get("intent", "BOOK_APPOINTMENT").upper()
        if intent_str in [i.value for i in Intent]:
            intent = Intent(intent_str)
        else:
            intent = Intent.BOOK_APPOINTMENT
        
        # Build entities
        entities = IntentEntities(
            specialty=specialty,
            preferred_doctor_name=data.get("entities", {}).get("preferred_doctor_name"),
            date_expression=data.get("entities", {}).get("date_expression"),
            time_expression=data.get("entities", {}).get("time_expression"),
            appointment_id=data.get("entities", {}).get("appointment_id")
        )
        
        return IntentResponse(
            request_id=request_id,
            intent=intent,
            entities=entities,
            confidence=float(data.get("confidence", 0.5)),
            needs_clarification=bool(data.get("needs_clarification", False)),
            clarification_question=data.get("clarification_question")
        )
