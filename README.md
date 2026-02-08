# Hospital Intelligent Scheduling System

A production-grade hospital appointment scheduling system with deterministic constraint-based scheduling.

## Philosophy

- **LLM = translator** (intent parsing only)
- **Solver = brain** (OR-Tools CP-SAT)
- **DB = truth** (SQLite)

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Run the server
uvicorn main:app --reload

# Test endpoint
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"user_id": "P123", "text": "Book a cardiologist tomorrow morning"}'
```

## Project Structure

```
sagent/
├── main.py              # FastAPI entry point
├── config.py            # Configuration
├── src/
│   ├── contracts/       # Enums & Pydantic schemas
│   ├── database/        # SQLAlchemy models & repository
│   ├── time_normalizer/ # Deterministic time grounding
│   ├── intent/          # LLM intent parsing + validation
│   ├── scheduler/       # Greedy & CP-SAT solvers
│   ├── response/        # Response formatting
│   ├── errors/          # Failure taxonomy
│   └── api/             # FastAPI routes
└── tests/               # Unit & integration tests
```

## Key Features

- Natural language appointment booking
- Constraint-based scheduling (doctors + rooms + buffers)
- Explicit failure handling with actionable messages
- Dry-run mode for UI previews
- Safe rescheduling (no auto-shifting other patients)
