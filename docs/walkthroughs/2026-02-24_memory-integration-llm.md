# Memory Integration into LLM

## What Changed

### 1. `chat_stream()` now injects memory — `react_agent.py`

Previously only `chat()` injected user memory context. The streaming path (used by the frontend SSE `/chat/stream` endpoint) skipped it entirely. Now both paths call `context_selector.select_relevant_context()` identically.

### 2. Onboarding data ingested — `context_selector.py`

New `_build_onboarding_context()` method reads `users/{uid}` Firestore doc → `onboarding` field. Maps raw IDs to readable labels and injects as priority 110 (highest). The LLM now knows:
- User's interests (IT, Banking, Indices, etc.)
- Experience level (beginner/intermediate/advanced)
- Preferred explanation style (simple/balanced/detailed)
- Market check frequency

### 3. System prompt teaches LLM to use memory — `clarity_v8_prompt.py`

New **L1.5 — USER AWARENESS** section between Identity and Hard Constraints. Static instructions that tell the LLM how to use injected context without parroting it back. Kept static to preserve Anthropic prompt caching.

## Why

The memory system existed (`memory_service.py`, `context_selector.py`) but was only partially wired:
- Streaming path had no memory injection at all
- Onboarding answers (saved to Firestore by the frontend) were never read by the backend
- System prompt had no instructions on how to use user memory context

## Validation

| Check | Result |
|-------|--------|
| `react_agent.py` syntax | ✅ |
| `context_selector.py` syntax | ✅ |
| `clarity_v8_prompt.py` syntax | ✅ |

## Data Flow

```
Frontend → /chat/stream → chat_stream()
                            ↓
              context_selector.select_relevant_context()
                ├── _build_onboarding_context()  → Firestore: users/{uid} → onboarding
                ├── _build_profile_context()     → Firestore: users/{uid}/memory/main
                ├── _build_recent_context()      → Firestore: users/{uid}/memory/main
                └── ...
                            ↓
              SystemMessage injected into LLM messages
                            ↓
              LLM uses L1.5 instructions to personalize response
```
