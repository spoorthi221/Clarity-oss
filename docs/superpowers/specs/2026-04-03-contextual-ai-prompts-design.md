# Contextual AI Prompts — Design Spec

**Date:** 2026-04-03
**Status:** Draft

## Problem

When a user opens Clarity AI from any page (document view, home, markets, etc.), the chat shows the same 8 hardcoded generic prompts regardless of context. The AI has no awareness of what the user is currently looking at.

## Solution

Make Clarity AI context-aware. When the chat opens, it dynamically generates 4 smart, personalized prompt suggestions based on the user's current page and document data using Claude Haiku.

## How It Works

### 1. Context Passing

A React context (`ClarityAIContextProvider`) wraps the app layout. Each page sets its context, and the floating orb + chat sheet reads it.

**Context shape:**

```typescript
type ClarityAIContext = {
  pageType: "home" | "markets" | "vault" | "document" | "workbench" | "tax" | "research";
  documentId?: string;
  documentType?: string;
  extractedData?: Record<string, any>;
  documentName?: string;
};
```

**Context per route:**

| Route | Context |
|---|---|
| `/app` (Home) | `{ pageType: "home" }` |
| `/app/morning-brief` (Markets) | `{ pageType: "markets" }` |
| `/app/data-edge` (Vault overview) | `{ pageType: "vault" }` |
| `/app/data-edge` (document detail) | `{ pageType: "document", documentId, documentType, extractedData, documentName }` |
| `/app/workbench` | `{ pageType: "workbench" }` |
| `/app/tax-intelligence` | `{ pageType: "tax" }` |

### 2. Floating Orb on Every Page

Move the floating gold orb from `DataInfrastructure.tsx` into `Layout.tsx` so it appears on all `/app/*` routes except `/app/ai-chat` (already in chat) and `/app/onboarding`. The orb opens the same bottom sheet as today, but `ClarityAIView` now receives context from `ClarityAIContextProvider`.

### 3. Smart Prompt Generation (Backend)

**New endpoint:** `POST /api/chat/contextual-prompts`

**Request:**
```json
{
  "context": "document",
  "pageType": "document",
  "documentId": "abc123",
  "documentType": "form_16",
  "extractedData": {
    "employerName": "TATA CONSULTANCY SERVICES LIMITED",
    "financialYear": "2023-24",
    "pan": "ARDPV4810F",
    "grossSalary": 1200000,
    "totalTds": 120000,
    "section80C": 150000
  }
}
```

**Response:**
```json
{
  "greeting": "Here's your Form 16 from TCS for FY 2023-24",
  "prompts": [
    {
      "label": "Your ₹1.2L TDS — is it optimal?",
      "query": "Analyze my TDS of ₹1,20,000 from TCS for FY 2023-24. Is it optimal for my gross salary of ₹12,00,000? What deductions could reduce it?"
    },
    {
      "label": "Check for missing deductions",
      "query": "I have ₹1.5L in 80C deductions on my Form 16 from TCS. What other deductions (80D, 80E, 24b, HRA) might I be missing based on my salary profile?"
    },
    {
      "label": "Estimate refund or liability",
      "query": "Based on my Form 16 from TCS (FY 2023-24), gross salary ₹12L, TDS ₹1.2L, 80C ₹1.5L — estimate my tax refund or additional liability."
    },
    {
      "label": "Cross-check with my 26AS",
      "query": "Compare this Form 16 TDS of ₹1,20,000 from TCS (TAN: MUMT11446B) with my Form 26AS. Are all credits matching?"
    }
  ]
}
```

**Implementation details:**
- Uses Claude Haiku (`claude-haiku-4-5-20251001`)
- Temperature: 0.0
- `max_tokens`: 300
- System prompt instructs Haiku to: reference actual numbers/names from extracted data, keep labels under 8 words, make queries detailed enough for the AI agent to act on
- For page-level contexts (no document data), prompts are contextual but general (e.g., "What's moving in the market today?")
- Stateless — no extracted data is logged or persisted from this endpoint

### 4. Frontend Chat Changes

**`ClarityAIQuickWorkflows.tsx` (replace entirely):**
- Remove hardcoded `QUICK_PROMPTS` array
- Accept `context: ClarityAIContext` as prop
- On mount, call `POST /api/chat/contextual-prompts` with the context
- Show shimmer skeleton (~1-2 seconds) while loading
- Render personalized greeting + 4 prompt chips
- On chip click, send the full `query` (not just the label) as a chat message with `documentId` attached

**`ClarityAIChat.tsx`:**
- Accept optional `documentId` and `documentContext` props
- When sending a message triggered by a contextual prompt, include `documentId` in the request so the backend agent has full context

**`ItemDetailView.tsx`:**
- When "Ask Clarity AI" is clicked, pass `{ documentId, documentType, extractedData, documentName }` through `onNavigateToSection`

**`DataInfrastructure.tsx`:**
- Thread document context through to `ClarityAIView` when opening from a document detail
- Remove the floating orb (now lives in Layout)

**`Layout.tsx`:**
- Add `ClarityAIContextProvider` wrapping the outlet
- Add floating gold orb (moved from DataInfrastructure)
- Add bottom sheet with `ClarityAIView`
- Each page sets its context via the provider's setter

### 5. Fallback Behavior

- If the `/api/chat/contextual-prompts` endpoint fails or times out (>3 seconds), fall back to the existing generic prompts from `QUICK_PROMPTS`
- The chat must never be blocked from opening due to prompt generation failure
- If `extractedData` is empty or the document is still parsing (`parseStatus !== "completed"`), fall back to generic prompts for that document type

### 6. Files Changed

**Frontend (modified):**
- `frontend/src/app/components/clarity-ai/ClarityAIQuickWorkflows.tsx` — replace hardcoded prompts with dynamic generation
- `frontend/src/app/components/clarity-ai/ClarityAIChat.tsx` — accept document context props
- `frontend/src/app/components/clarity-ai/ClarityAIWelcome.tsx` — use dynamic greeting
- `frontend/src/app/components/data-infrastructure/ClarityAIView.tsx` — pass context through
- `frontend/src/app/components/data-infrastructure/ItemDetailView.tsx` — pass document data on "Ask Clarity AI" click
- `frontend/src/app/pages/DataInfrastructure.tsx` — remove orb, thread document context
- `frontend/src/app/components/Layout.tsx` — add orb, bottom sheet, context provider

**Frontend (new):**
- `frontend/src/app/contexts/ClarityAIContext.tsx` — React context for page/document awareness

**Backend (new):**
- `backend/routes/chat.py` — add `POST /api/chat/contextual-prompts` endpoint
- `backend/services/contextual_prompts_service.py` — Haiku prompt generation logic

### 7. What Stays the Same

- The chat sheet UI (bottom sheet, message bubbles, input bar, session history)
- The full multi-agent system behind chat responses (supervisor, sub-agents, tools)
- Document pipeline (upload, classify, extract, embed)
- The `/api/chat/stream` endpoint for actual conversations
- The "Cross-check with 26AS" button on document views (separate feature)

### 8. Out of Scope

- Pre-generating prompts at upload time
- Caching generated prompts
- LLM-enriched prompts that evolve as the vault grows
- Changing the chat agent's behavior — only the welcome/prompt screen changes
