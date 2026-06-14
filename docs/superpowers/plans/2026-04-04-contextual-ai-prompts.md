# Contextual AI Prompts Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** When Clarity AI opens from any page, it generates 4 smart, personalized prompt suggestions based on the current context (document data, page type) using Claude Haiku instead of showing hardcoded generic prompts.

**Architecture:** A React context (`ClarityAIContextProvider`) propagates page/document context throughout the app. The floating AI orb moves from `DataInfrastructure.tsx` to `Layout.tsx` so it's available on every page. When the chat opens, `ClarityAIQuickWorkflows` calls a new backend endpoint (`POST /api/chat/contextual-prompts`) that uses Claude Haiku to generate personalized prompts from the extracted document data or page type.

**Tech Stack:** React (context API, hooks), FastAPI, Anthropic Python SDK (Claude Haiku), TypeScript

---

## File Structure

**New files:**
- `frontend/src/app/contexts/ClarityAIContext.tsx` — React context: stores `pageType`, `documentId`, `documentType`, `extractedData`, `documentName`. Provider + hook.
- `backend/services/contextual_prompts_service.py` — Haiku prompt generation. Takes page/document context, returns greeting + 4 prompts.

**Modified files:**
- `frontend/src/lib/api.ts` — Add `fetchContextualPrompts()` API function
- `frontend/src/app/components/clarity-ai/ClarityAIQuickWorkflows.tsx` — Replace hardcoded prompts with dynamic Haiku-generated ones
- `frontend/src/app/components/clarity-ai/ClarityAIWelcome.tsx` — Accept dynamic greeting
- `frontend/src/app/components/clarity-ai/ClarityAIChat.tsx` — Accept + pass context, send `documentId` with messages
- `frontend/src/app/components/data-infrastructure/ClarityAIView.tsx` — Read context from provider, pass to chat
- `frontend/src/app/components/data-infrastructure/ItemDetailView.tsx` — Set document context when "Ask Clarity AI" clicked
- `frontend/src/app/pages/DataInfrastructure.tsx` — Remove orb + bottom sheet (moved to Layout), set context
- `frontend/src/app/components/Layout.tsx` — Add context provider, floating orb, bottom sheet
- `backend/routes/chat.py` — Add `POST /api/chat/contextual-prompts` endpoint

---

### Task 1: Backend — Contextual Prompts Service

**Files:**
- Create: `backend/services/contextual_prompts_service.py`

- [ ] **Step 1: Create the contextual prompts service**

```python
# backend/services/contextual_prompts_service.py
"""
Generates context-aware AI prompt suggestions using Claude Haiku.
Called when the Clarity AI chat opens to show personalized quick actions.
"""

import json
import logging
from typing import Any, Optional

from anthropic import Anthropic

logger = logging.getLogger(__name__)

client = Anthropic()

DOCUMENT_SYSTEM_PROMPT = """You are a prompt suggestion engine for Clarity, an Indian personal finance app.

Given a user's document data, generate exactly 4 short, actionable prompt suggestions that reference specific numbers and names from the data.

Rules:
- Each prompt label must be under 8 words
- Each prompt query must be detailed enough for an AI agent to act on (include specific numbers, names, dates from the data)
- Reference actual values from the extracted data (e.g., "Your ₹1.2L TDS" not "Your TDS")
- Format Indian currency in lakhs/crores shorthand (₹1.2L, ₹45K, ₹2.3Cr)
- Prompts should be actionable: analyze, compare, check, estimate, summarize
- Generate a short greeting that mentions the document name/type and key identifier (employer name, bank name, etc.)

Respond with valid JSON only, no markdown:
{
  "greeting": "string — short context line about this document",
  "prompts": [
    {"label": "short label", "query": "detailed query with specific numbers"},
    {"label": "short label", "query": "detailed query with specific numbers"},
    {"label": "short label", "query": "detailed query with specific numbers"},
    {"label": "short label", "query": "detailed query with specific numbers"}
  ]
}"""

PAGE_SYSTEM_PROMPT = """You are a prompt suggestion engine for Clarity, an Indian personal finance app.

Given a page type, generate exactly 4 short, actionable prompt suggestions relevant to that page.

Page types and their purpose:
- home: User's dashboard. Suggest overview actions (morning brief, net worth, ITR readiness, upcoming deadlines).
- markets: NSE/BSE market intelligence. Suggest market exploration (FII/DII flows, top movers, market news, stock analysis).
- vault: Document vault overview. Suggest vault-wide analysis (total TDS, insurance coverage, 80C deductions, cashflow).
- workbench: Research lab. Suggest research workflows (equity research report, DCF model, comp table, sector analysis).
- tax: Tax intelligence. Suggest tax actions (tax optimization, deduction check, ITR readiness, advance tax).
- research: Research page. Suggest research actions (stock analysis, sector comparison, earnings review, insider activity).

Rules:
- Each prompt label must be under 8 words
- Each prompt query must be detailed enough for an AI agent to act on
- Generate a short greeting appropriate for the page

Respond with valid JSON only, no markdown:
{
  "greeting": "string — short greeting for this page",
  "prompts": [
    {"label": "short label", "query": "detailed query"},
    {"label": "short label", "query": "detailed query"},
    {"label": "short label", "query": "detailed query"},
    {"label": "short label", "query": "detailed query"}
  ]
}"""

FALLBACK_PROMPTS = {
    "greeting": "How can I help?",
    "prompts": [
        {"label": "What's my total TDS this year?", "query": "What's my total TDS this year?"},
        {"label": "Summarize my insurance coverage", "query": "Summarize my insurance coverage"},
        {"label": "Am I ready to file ITR?", "query": "Am I ready to file my ITR? What documents are missing?"},
        {"label": "Review my finances", "query": "Review my finances and tell me how I'm doing overall"},
    ],
}


def generate_contextual_prompts(
    page_type: str,
    document_type: Optional[str] = None,
    document_name: Optional[str] = None,
    extracted_data: Optional[dict[str, Any]] = None,
) -> dict:
    """Generate 4 contextual prompt suggestions using Claude Haiku.

    Args:
        page_type: Current page ("home", "markets", "vault", "document", "workbench", "tax", "research")
        document_type: e.g. "form_16", "bank_statement" (only when page_type == "document")
        document_name: Display name of the document
        extracted_data: Structured data extracted from the document

    Returns:
        Dict with "greeting" (str) and "prompts" (list of {"label", "query"})
    """
    try:
        if page_type == "document" and extracted_data:
            return _generate_document_prompts(document_type, document_name, extracted_data)
        else:
            return _generate_page_prompts(page_type)
    except Exception as e:
        logger.warning(f"Failed to generate contextual prompts: {e}")
        return FALLBACK_PROMPTS


def _generate_document_prompts(
    document_type: Optional[str],
    document_name: Optional[str],
    extracted_data: dict[str, Any],
) -> dict:
    """Generate prompts personalized to a specific document's extracted data."""
    # Build a concise data summary — strip large/nested fields
    data_summary = {}
    for key, val in extracted_data.items():
        if val is None or val == "":
            continue
        if isinstance(val, (list, dict)):
            continue  # skip nested structures to keep prompt small
        data_summary[key] = val

    user_message = json.dumps(
        {
            "documentType": document_type or "unknown",
            "documentName": document_name or "Untitled",
            "extractedData": data_summary,
        },
        ensure_ascii=False,
        default=str,
    )

    response = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=300,
        temperature=0.0,
        system=DOCUMENT_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_message}],
    )

    return _parse_response(response)


def _generate_page_prompts(page_type: str) -> dict:
    """Generate prompts relevant to a page type (no document data)."""
    response = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=300,
        temperature=0.0,
        system=PAGE_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": f"Page type: {page_type}"}],
    )

    return _parse_response(response)


def _parse_response(response) -> dict:
    """Parse the Haiku response JSON. Falls back to defaults on any error."""
    try:
        text = response.content[0].text.strip()
        # Strip markdown code fences if present
        if text.startswith("```"):
            text = text.split("\n", 1)[1]
            if text.endswith("```"):
                text = text[: text.rfind("```")]
            text = text.strip()
        data = json.loads(text)
        # Validate structure
        if not isinstance(data.get("greeting"), str):
            return FALLBACK_PROMPTS
        prompts = data.get("prompts", [])
        if not isinstance(prompts, list) or len(prompts) < 2:
            return FALLBACK_PROMPTS
        for p in prompts:
            if not isinstance(p, dict) or "label" not in p or "query" not in p:
                return FALLBACK_PROMPTS
        return {"greeting": data["greeting"], "prompts": prompts[:4]}
    except (json.JSONDecodeError, IndexError, KeyError) as e:
        logger.warning(f"Failed to parse Haiku contextual prompts response: {e}")
        return FALLBACK_PROMPTS
```

- [ ] **Step 2: Verify the file was created correctly**

Run: `cd /Users/spoorthiv/Desktop/Clarity && python -c "from services.contextual_prompts_service import generate_contextual_prompts, FALLBACK_PROMPTS; print('OK:', len(FALLBACK_PROMPTS['prompts']), 'fallback prompts')"`

Expected: `OK: 4 fallback prompts`

- [ ] **Step 3: Commit**

```bash
git add backend/services/contextual_prompts_service.py
git commit -m "feat: add contextual prompts service using Claude Haiku"
```

---

### Task 2: Backend — API Endpoint

**Files:**
- Modify: `backend/routes/chat.py` — add endpoint at the end of the file

- [ ] **Step 1: Add the Pydantic model and endpoint to chat.py**

Add these imports near the top of `backend/routes/chat.py`, after the existing imports:

```python
from services.contextual_prompts_service import generate_contextual_prompts
```

Add this Pydantic model after the existing model definitions (around line 70):

```python
class ContextualPromptsRequest(BaseModel):
    """Request for context-aware AI prompt suggestions"""
    page_type: str = Field(..., description="Current page: home, markets, vault, document, workbench, tax, research")
    document_type: Optional[str] = Field(None, description="Document type when page_type is 'document'")
    document_name: Optional[str] = Field(None, description="Document display name")
    extracted_data: Optional[Dict[str, Any]] = Field(None, description="Structured data extracted from document")
```

Add this endpoint at the end of the file, before the last line:

```python
@router.post("/contextual-prompts")
async def get_contextual_prompts(request: ContextualPromptsRequest):
    """Generate context-aware prompt suggestions for the Clarity AI chat.

    Uses Claude Haiku to generate 4 personalized prompts based on the current
    page context or document data. Falls back to generic prompts on failure.
    """
    try:
        result = generate_contextual_prompts(
            page_type=request.page_type,
            document_type=request.document_type,
            document_name=request.document_name,
            extracted_data=request.extracted_data,
        )
        return result
    except Exception as e:
        logger.warning(f"Contextual prompts endpoint error: {e}")
        return {
            "greeting": "How can I help?",
            "prompts": [
                {"label": "What's my total TDS this year?", "query": "What's my total TDS this year?"},
                {"label": "Summarize my insurance coverage", "query": "Summarize my insurance coverage"},
                {"label": "Am I ready to file ITR?", "query": "Am I ready to file my ITR? What documents are missing?"},
                {"label": "Review my finances", "query": "Review my finances and tell me how I'm doing overall"},
            ],
        }
```

- [ ] **Step 2: Verify the endpoint is registered**

Run: `cd /Users/spoorthiv/Desktop/Clarity && python -c "from routes.chat import router; routes = [r.path for r in router.routes]; print('/contextual-prompts' in routes)"`

Expected: `True`

- [ ] **Step 3: Commit**

```bash
git add backend/routes/chat.py
git commit -m "feat: add POST /api/chat/contextual-prompts endpoint"
```

---

### Task 3: Frontend — API Function

**Files:**
- Modify: `frontend/src/lib/api.ts`

- [ ] **Step 1: Add the TypeScript types and API function**

Add these types near the other type definitions in `api.ts` (around line 250, after the ChatResponse type):

```typescript
export interface ContextualPrompt {
  label: string;
  query: string;
}

export interface ContextualPromptsResponse {
  greeting: string;
  prompts: ContextualPrompt[];
}

export interface ContextualPromptsRequest {
  page_type: string;
  document_type?: string;
  document_name?: string;
  extracted_data?: Record<string, unknown>;
}
```

Add this function after the `sendChatMessage` function (around line 270):

```typescript
export async function fetchContextualPrompts(
  request: ContextualPromptsRequest
): Promise<ContextualPromptsResponse> {
  const res = await fetch(`${getApiUrl()}/chat/contextual-prompts`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${localStorage.getItem('clarity_auth_token') || ''}`,
    },
    body: JSON.stringify(request),
  });
  if (!res.ok) {
    throw new Error(`Failed to fetch contextual prompts: ${res.status}`);
  }
  return res.json();
}
```

- [ ] **Step 2: Verify no TypeScript errors**

Run: `cd /Users/spoorthiv/Desktop/Clarity/frontend && npx tsc --noEmit --pretty 2>&1 | head -20`

Expected: No errors related to `fetchContextualPrompts` or `ContextualPromptsResponse`

- [ ] **Step 3: Commit**

```bash
git add frontend/src/lib/api.ts
git commit -m "feat: add fetchContextualPrompts API function"
```

---

### Task 4: Frontend — ClarityAI Context Provider

**Files:**
- Create: `frontend/src/app/contexts/ClarityAIContext.tsx`

- [ ] **Step 1: Create the contexts directory and context file**

```bash
mkdir -p /Users/spoorthiv/Desktop/Clarity/frontend/src/app/contexts
```

```typescript
// frontend/src/app/contexts/ClarityAIContext.tsx
import { createContext, useContext, useState, useCallback, type ReactNode } from 'react';

export interface ClarityAIPageContext {
  pageType: 'home' | 'markets' | 'vault' | 'document' | 'workbench' | 'tax' | 'research';
  documentId?: string;
  documentType?: string;
  extractedData?: Record<string, unknown>;
  documentName?: string;
}

interface ClarityAIContextValue {
  context: ClarityAIPageContext;
  setContext: (ctx: ClarityAIPageContext) => void;
  clarityAIOpen: boolean;
  setClarityAIOpen: (open: boolean) => void;
}

const defaultContext: ClarityAIPageContext = { pageType: 'home' };

const ClarityAICtx = createContext<ClarityAIContextValue>({
  context: defaultContext,
  setContext: () => {},
  clarityAIOpen: false,
  setClarityAIOpen: () => {},
});

export function ClarityAIContextProvider({ children }: { children: ReactNode }) {
  const [context, setContextState] = useState<ClarityAIPageContext>(defaultContext);
  const [clarityAIOpen, setClarityAIOpen] = useState(false);

  const setContext = useCallback((ctx: ClarityAIPageContext) => {
    setContextState(ctx);
  }, []);

  return (
    <ClarityAICtx.Provider value={{ context, setContext, clarityAIOpen, setClarityAIOpen }}>
      {children}
    </ClarityAICtx.Provider>
  );
}

export function useClarityAIContext() {
  return useContext(ClarityAICtx);
}
```

- [ ] **Step 2: Verify no TypeScript errors**

Run: `cd /Users/spoorthiv/Desktop/Clarity/frontend && npx tsc --noEmit --pretty 2>&1 | grep -i "ClarityAIContext" | head -5`

Expected: No errors

- [ ] **Step 3: Commit**

```bash
git add frontend/src/app/contexts/ClarityAIContext.tsx
git commit -m "feat: add ClarityAIContext provider for page/document awareness"
```

---

### Task 5: Frontend — Replace Hardcoded Quick Workflows

**Files:**
- Modify: `frontend/src/app/components/clarity-ai/ClarityAIQuickWorkflows.tsx`

- [ ] **Step 1: Rewrite ClarityAIQuickWorkflows to use dynamic prompts**

Replace the entire contents of `frontend/src/app/components/clarity-ai/ClarityAIQuickWorkflows.tsx` with:

```typescript
import { useState, useEffect } from 'react';
import { motion } from 'motion/react';
import { fetchContextualPrompts, type ContextualPrompt } from '../../../lib/api';
import type { ClarityAIPageContext } from '../../contexts/ClarityAIContext';

const FALLBACK_PROMPTS: ContextualPrompt[] = [
  { label: "What's my total TDS this year?", query: "What's my total TDS this year?" },
  { label: 'Summarize my insurance coverage', query: 'Summarize my insurance coverage' },
  { label: 'Am I ready to file ITR?', query: 'Am I ready to file my ITR? What documents are missing?' },
  { label: 'Review my finances', query: "Review my finances and tell me how I'm doing overall" },
];

interface ClarityAIQuickWorkflowsProps {
  onSelectWorkflow: (prompt: string) => void;
  compact?: boolean;
  context?: ClarityAIPageContext;
  onGreetingLoaded?: (greeting: string) => void;
}

export function ClarityAIQuickWorkflows({
  onSelectWorkflow,
  context,
  onGreetingLoaded,
}: ClarityAIQuickWorkflowsProps) {
  const [prompts, setPrompts] = useState<ContextualPrompt[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);

    const timeoutId = setTimeout(() => {
      if (!cancelled) {
        // 3-second timeout — fall back to defaults
        setPrompts(FALLBACK_PROMPTS);
        setLoading(false);
      }
    }, 3000);

    fetchContextualPrompts({
      page_type: context?.pageType || 'home',
      document_type: context?.documentType,
      document_name: context?.documentName,
      extracted_data: context?.extractedData,
    })
      .then((result) => {
        if (cancelled) return;
        clearTimeout(timeoutId);
        setPrompts(result.prompts);
        if (result.greeting) {
          onGreetingLoaded?.(result.greeting);
        }
        setLoading(false);
      })
      .catch(() => {
        if (cancelled) return;
        clearTimeout(timeoutId);
        setPrompts(FALLBACK_PROMPTS);
        setLoading(false);
      });

    return () => {
      cancelled = true;
      clearTimeout(timeoutId);
    };
  }, [context?.pageType, context?.documentId, context?.documentType]);

  // Shimmer skeleton while loading
  if (loading) {
    return (
      <div className="overflow-x-auto pb-2 -mx-2 px-2" style={{ scrollbarWidth: 'none' }}>
        <div className="flex gap-2.5 w-max">
          {Array.from({ length: 4 }).map((_, i) => (
            <div
              key={i}
              className="shrink-0 h-10 rounded-full animate-pulse"
              style={{
                width: `${100 + i * 20}px`,
                backgroundColor: '#F5F0E8',
              }}
            />
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="overflow-x-auto pb-2 -mx-2 px-2" style={{ scrollbarWidth: 'none' }}>
      <div className="flex gap-2.5 w-max">
        {prompts.map((p, i) => (
          <motion.button
            key={`${p.label}-${i}`}
            initial={{ opacity: 0, x: 12 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ duration: 0.25, delay: 0.04 * i }}
            whileTap={{ scale: 0.96 }}
            onClick={() => onSelectWorkflow(p.query)}
            className="shrink-0 px-4 py-2.5 rounded-full text-sm whitespace-nowrap transition-colors cursor-pointer"
            style={{
              backgroundColor: '#F5F0E8',
              border: '1px solid rgba(200,169,111,0.3)',
              color: '#4D463A',
            }}
          >
            {p.label}
          </motion.button>
        ))}
      </div>
    </div>
  );
}
```

- [ ] **Step 2: Verify no TypeScript errors**

Run: `cd /Users/spoorthiv/Desktop/Clarity/frontend && npx tsc --noEmit --pretty 2>&1 | grep -i "QuickWorkflows\|quickworkflow" | head -5`

Expected: No errors (there may be errors in other files that still pass the old props — those are fixed in later tasks)

- [ ] **Step 3: Commit**

```bash
git add frontend/src/app/components/clarity-ai/ClarityAIQuickWorkflows.tsx
git commit -m "feat: replace hardcoded prompts with dynamic Haiku-generated ones"
```

---

### Task 6: Frontend — Update ClarityAIWelcome for Dynamic Greeting

**Files:**
- Modify: `frontend/src/app/components/clarity-ai/ClarityAIWelcome.tsx`

- [ ] **Step 1: Update ClarityAIWelcome to accept dynamic greeting**

Replace the entire contents of `frontend/src/app/components/clarity-ai/ClarityAIWelcome.tsx` with:

```typescript
import { ClarityAIAvatar, type ClarityAIState } from './ClarityAIAvatar';

interface ClarityAIWelcomeProps {
  state?: ClarityAIState;
  greeting?: string;
}

export function ClarityAIWelcome({
  state = 'idle',
  greeting,
}: ClarityAIWelcomeProps) {
  return (
    <div className="flex flex-col items-center text-center pt-8 pb-4">
      {/* Large gold gradient avatar with decorative ring */}
      <div className="relative mb-5">
        <div
          className="w-24 h-24 rounded-full flex items-center justify-center"
          style={{
            background: 'radial-gradient(circle, #FFDEA3 0%, #C8A96F 100%)',
            boxShadow: '0 8px 32px rgba(200,169,111,0.3)',
          }}
        >
          <ClarityAIAvatar size="lg" state={state} />
        </div>
        {/* Decorative pulse ring */}
        <div
          className="absolute -inset-2 rounded-full animate-pulse"
          style={{ border: '1px solid rgba(200,169,111,0.2)' }}
        />
      </div>

      <h2
        className="text-3xl font-bold mb-2"
        style={{ fontFamily: "'Playfair Display', serif", color: '#1C1917' }}
      >
        Ask Clarity AI
      </h2>

      <p
        className="text-sm max-w-[280px] leading-relaxed"
        style={{ color: '#78716C' }}
      >
        {greeting || "Your vault AI knows every document you've uploaded"}
      </p>
    </div>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/app/components/clarity-ai/ClarityAIWelcome.tsx
git commit -m "feat: update ClarityAIWelcome to accept dynamic greeting"
```

---

### Task 7: Frontend — Update ClarityAIChat to Pass Context

**Files:**
- Modify: `frontend/src/app/components/clarity-ai/ClarityAIChat.tsx`

- [ ] **Step 1: Add context prop and wire greeting + context to children**

In `frontend/src/app/components/clarity-ai/ClarityAIChat.tsx`, make these changes:

**1a.** Add import at the top (after existing imports):

```typescript
import type { ClarityAIPageContext } from '../../contexts/ClarityAIContext';
```

**1b.** Add `pageContext` to the props interface. Change the `ClarityAIChatProps` interface (around line 31) from:

```typescript
interface ClarityAIChatProps {
  onOpenUpload?: () => void;
  loadSessionId?: string;
  onSessionCreated?: (sessionId: string) => void;
  onNewChat?: () => void;
  currentSessionId?: string;
}
```

to:

```typescript
interface ClarityAIChatProps {
  onOpenUpload?: () => void;
  loadSessionId?: string;
  onSessionCreated?: (sessionId: string) => void;
  onNewChat?: () => void;
  currentSessionId?: string;
  pageContext?: ClarityAIPageContext;
}
```

**1c.** Destructure `pageContext` in the component function signature (around line 79). Change:

```typescript
export function ClarityAIChat({ onOpenUpload, loadSessionId, onSessionCreated, onNewChat, currentSessionId }: ClarityAIChatProps) {
```

to:

```typescript
export function ClarityAIChat({ onOpenUpload, loadSessionId, onSessionCreated, onNewChat, currentSessionId, pageContext }: ClarityAIChatProps) {
```

**1d.** Add a greeting state after the existing state declarations (around line 89):

```typescript
  const [dynamicGreeting, setDynamicGreeting] = useState<string | undefined>(undefined);
```

**1e.** Update the empty-state rendering (around line 332-336). Change:

```typescript
          <div className="flex flex-col h-full justify-center">
            <ClarityAIWelcome state={assistantState} />
            <div className="mt-2">
              <ClarityAIQuickWorkflows onSelectWorkflow={handleWorkflowSelect} compact />
            </div>
          </div>
```

to:

```typescript
          <div className="flex flex-col h-full justify-center">
            <ClarityAIWelcome state={assistantState} greeting={dynamicGreeting} />
            <div className="mt-2">
              <ClarityAIQuickWorkflows
                onSelectWorkflow={handleWorkflowSelect}
                compact
                context={pageContext}
                onGreetingLoaded={setDynamicGreeting}
              />
            </div>
          </div>
```

- [ ] **Step 2: Verify no TypeScript errors**

Run: `cd /Users/spoorthiv/Desktop/Clarity/frontend && npx tsc --noEmit --pretty 2>&1 | grep -i "ClarityAIChat" | head -5`

Expected: No errors in ClarityAIChat.tsx

- [ ] **Step 3: Commit**

```bash
git add frontend/src/app/components/clarity-ai/ClarityAIChat.tsx
git commit -m "feat: wire page context and dynamic greeting into ClarityAIChat"
```

---

### Task 8: Frontend — Update ClarityAIView to Read Context

**Files:**
- Modify: `frontend/src/app/components/data-infrastructure/ClarityAIView.tsx`

- [ ] **Step 1: Pass context from provider to ClarityAIChat**

In `frontend/src/app/components/data-infrastructure/ClarityAIView.tsx`, make these changes:

**1a.** Add import at the top:

```typescript
import { useClarityAIContext } from '../../contexts/ClarityAIContext';
```

**1b.** Inside the `ClarityAIView` component function, after the existing state declarations (around line 32), add:

```typescript
  const { context: pageContext } = useClarityAIContext();
```

**1c.** Pass `pageContext` to `ClarityAIChat`. Change (around line 101):

```typescript
          <ClarityAIChat
            onOpenUpload={onOpenUpload}
            loadSessionId={loadSessionId}
            onSessionCreated={handleSessionCreated}
            onNewChat={handleNewChat}
            currentSessionId={currentSessionId}
          />
```

to:

```typescript
          <ClarityAIChat
            onOpenUpload={onOpenUpload}
            loadSessionId={loadSessionId}
            onSessionCreated={handleSessionCreated}
            onNewChat={handleNewChat}
            currentSessionId={currentSessionId}
            pageContext={pageContext}
          />
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/app/components/data-infrastructure/ClarityAIView.tsx
git commit -m "feat: pass page context from provider to ClarityAIChat"
```

---

### Task 9: Frontend — Move Floating Orb + Bottom Sheet to Layout

**Files:**
- Modify: `frontend/src/app/components/Layout.tsx`
- Modify: `frontend/src/app/pages/DataInfrastructure.tsx`

This is the largest task. It moves the orb and bottom sheet from `DataInfrastructure.tsx` to `Layout.tsx`, wraps the app in the context provider, and makes the orb available on every page.

- [ ] **Step 1: Update Layout.tsx — add context provider, orb, and bottom sheet**

In `frontend/src/app/components/Layout.tsx`, make these changes:

**1a.** Add imports at the top. After the existing imports, add:

```typescript
import { ClarityAIContextProvider, useClarityAIContext } from '../contexts/ClarityAIContext';
import { ClarityAIView } from './data-infrastructure/ClarityAIView';
import { X } from 'lucide-react';
```

**1b.** Extract the inner layout into a separate component that can use the context. After the `PAGE_TITLES` object (around line 41), add the `LayoutInner` component. This is necessary because `useClarityAIContext` must be called inside the provider.

Replace the entire `export function Layout()` component (from around line 43 to the end of the file) with:

```typescript
function LayoutInner() {
  const [cmdOpen, setCmdOpen] = useState(false);
  const [showUserMenu, setShowUserMenu] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();
  const user = getCurrentUser();
  const { clarityAIOpen, setClarityAIOpen, setContext } = useClarityAIContext();

  // Set page context based on current route
  useEffect(() => {
    const path = location.pathname;
    if (path === '/app') {
      setContext({ pageType: 'home' });
    } else if (path.startsWith('/app/morning-brief')) {
      setContext({ pageType: 'markets' });
    } else if (path.startsWith('/app/workbench')) {
      setContext({ pageType: 'workbench' });
    } else if (path.startsWith('/app/tax-intelligence')) {
      setContext({ pageType: 'tax' });
    } else if (path.startsWith('/app/data-edge')) {
      // Vault pages set their own context (document detail sets document context)
      // Only set vault context for the overview — document detail overrides this
      setContext({ pageType: 'vault' });
    }
    // Don't set context for ai-chat or onboarding — they don't show the orb
  }, [location.pathname, setContext]);

  // Auth guard — redirect to sign-in if not authenticated
  useEffect(() => {
    if (!user?.id && location.pathname.startsWith("/app")) {
      navigate("/signin", { replace: true });
    }
  }, [user?.id, location.pathname, navigate]);

  // Keep Firebase token fresh
  useEffect(() => {
    const method = getAuthMethod();
    let unsub: (() => void) | undefined;

    if (method === "firebase") {
      try {
        unsub = setupAuthTokenRefresh((token) => {
          localStorage.setItem("clarity_auth_token", token);
        });
      } catch {
        // Firebase not configured — no-op
      }

      if (user?.id && isTokenExpired()) {
        waitForFirebaseAuth().then(() => refreshFirebaseToken()).then((token) => {
          if (token) localStorage.setItem("clarity_auth_token", token);
        }).catch(() => {});
      }
    }

    return () => unsub?.();
  }, [user?.id]);

  // Onboarding redirect
  useEffect(() => {
    if (location.pathname !== "/app" || !user?.id) return;
    const state = location.state as {
      onboardingJustCompleted?: boolean;
      fromRegistration?: boolean;
    } | null;
    if (state?.onboardingJustCompleted) return;
    if (state?.fromRegistration) {
      navigate("/app/onboarding", { replace: true });
    }
  }, [location.pathname, location.state, user?.id, navigate]);

  // Cmd+K shortcut
  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === "k") {
        e.preventDefault();
        setCmdOpen(true);
      }
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, []);

  // Close user menu on click outside
  useEffect(() => {
    if (!showUserMenu) return;
    const h = () => setShowUserMenu(false);
    document.addEventListener("click", h);
    return () => document.removeEventListener("click", h);
  }, [showUserMenu]);

  const isActive = (path: string) =>
    path === "/app"
      ? location.pathname === "/app"
      : location.pathname.startsWith(path);

  const initials = (user?.name || user?.email || "U")[0].toUpperCase();
  const isChat = location.pathname === "/app/ai-chat";
  const isHome = location.pathname === "/app";
  const isOnboarding = location.pathname === "/app/onboarding";

  // Hide orb on chat page (already in chat) and onboarding
  const showOrb = !isChat && !isOnboarding && !clarityAIOpen;

  const pageTitle = (() => {
    for (const [path, title] of Object.entries(PAGE_TITLES)) {
      if (path === "/app" && location.pathname === "/app") return title;
      if (path !== "/app" && location.pathname.startsWith(path)) return title;
    }
    return "Clarity";
  })();

  return (
    <div
      className="flex flex-col h-screen overflow-hidden"
      style={{ backgroundColor: '#FAF8F5' }}
    >
      {/* Top bar — hidden on home (has its own header) */}
      <header
        className={`shrink-0 flex items-center gap-3 px-4 md:px-6 h-14 z-20 ${isHome ? 'hidden' : ''}`}
        style={{ backgroundColor: '#FFFFFF', boxShadow: '0 1px 3px 0 rgba(0,0,0,0.1), 0 1px 2px -1px rgba(0,0,0,0.1)' }}
      >
        {/* Logo + brand */}
        <div className="flex items-center gap-2.5 shrink-0">
          <button
            onClick={() => navigate("/app")}
            className="w-8 h-8 rounded-lg flex items-center justify-center transition-shadow"
            style={{
              boxShadow: '0 0 0 0 rgba(200,169,111,0.2)',
            }}
            onMouseEnter={(e) => { (e.currentTarget as HTMLElement).style.boxShadow = '0 10px 15px -3px rgba(200,169,111,0.2)'; }}
            onMouseLeave={(e) => { (e.currentTarget as HTMLElement).style.boxShadow = '0 0 0 0 rgba(200,169,111,0.2)'; }}
            aria-label="Go to home"
          >
            <svg viewBox="0 0 64 64" className="w-5 h-5">
              <polygon points="18,10 46,10 42,16 14,16" fill="#D9C48A"/>
              <polygon points="14,16 42,16 42,22 14,22" fill="#B99B5E"/>
              <polygon points="14,16 18,10 18,48 14,54" fill="#D9C48A"/>
              <polygon points="14,16 14,54 24,54 24,22" fill="#C8A96E"/>
              <polygon points="14,42 42,42 46,36 18,36" fill="#D9C48A"/>
              <polygon points="14,42 42,42 42,54 14,54" fill="#B99B5E"/>
              <line x1="22" y1="8" x2="36" y2="56" stroke="#6B8F71" strokeWidth="2.5" strokeLinecap="round"/>
            </svg>
          </button>
          <span
            className="hidden sm:block text-sm font-semibold tracking-tight"
            style={{ color: '#1C1917', fontFamily: "'Playfair Display', serif" }}
          >
            Clarity
          </span>
        </div>

        {/* Separator */}
        <div
          className="hidden md:block w-px h-5"
          style={{ backgroundColor: '#E8E0D4' }}
        />

        {/* Back button + page title (sub-pages only) */}
        {!isHome && (
          <div className="flex items-center gap-2">
            <button
              onClick={() => navigate("/app")}
              className="flex items-center gap-1 transition-colors text-sm"
              style={{ color: '#78716C' }}
              onMouseEnter={(e) => { (e.currentTarget as HTMLElement).style.color = '#1C1917'; }}
              onMouseLeave={(e) => { (e.currentTarget as HTMLElement).style.color = '#78716C'; }}
              aria-label="Back to home"
            >
              <ArrowLeft className="w-4 h-4" />
              <span className="hidden sm:inline">Home</span>
            </button>
            <h2
              className="text-sm font-semibold tracking-tight"
              style={{ color: '#1C1917' }}
            >
              {pageTitle}
            </h2>
          </div>
        )}

        {isHome && (
          <h2
            className="hidden md:block text-sm font-semibold tracking-tight"
            style={{ color: '#1C1917' }}
          >
            {pageTitle}
          </h2>
        )}

        {/* Spacer */}
        <div className="flex-1" />

        {/* Search trigger */}
        <button
          onClick={() => setCmdOpen(true)}
          aria-label="Open search"
          className="flex items-center gap-2 px-3 py-1.5 rounded-lg text-[13px] transition-all"
          style={{
            color: '#78716C',
            borderWidth: '1px',
            borderStyle: 'solid',
            borderColor: '#E8E0D4',
            backgroundColor: '#FFFFFF',
          }}
          onMouseEnter={(e) => {
            const el = e.currentTarget as HTMLElement;
            el.style.color = '#1C1917';
            el.style.borderColor = '#C8A96F';
            el.style.boxShadow = '0 4px 6px -1px rgba(200,169,111,0.1)';
          }}
          onMouseLeave={(e) => {
            const el = e.currentTarget as HTMLElement;
            el.style.color = '#78716C';
            el.style.borderColor = '#E8E0D4';
            el.style.boxShadow = 'none';
          }}
        >
          <Search className="w-3.5 h-3.5 shrink-0" />
          <span className="hidden sm:inline">Search</span>
          <kbd
            className="hidden sm:inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded text-[10px] font-mono"
            style={{
              color: '#78716C',
              backgroundColor: '#F5F0E8',
              borderWidth: '1px',
              borderStyle: 'solid',
              borderColor: '#E8E0D4',
            }}
          >
            {"\u2318"}K
          </kbd>
        </button>

        {/* Notifications */}
        <button
          onClick={() => navigate("/app/notifications")}
          aria-label="Notifications"
          className="relative w-8 h-8 flex items-center justify-center rounded-lg transition-colors"
          style={{ color: '#78716C' }}
          onMouseEnter={(e) => {
            const el = e.currentTarget as HTMLElement;
            el.style.color = '#1C1917';
            el.style.backgroundColor = '#F5F0E8';
          }}
          onMouseLeave={(e) => {
            const el = e.currentTarget as HTMLElement;
            el.style.color = '#78716C';
            el.style.backgroundColor = 'transparent';
          }}
        >
          <Bell className="w-4 h-4" />
          <span
            className="absolute top-1.5 right-1.5 w-2 h-2 rounded-full"
            style={{ backgroundColor: '#B85C38' }}
          />
        </button>

        {/* Avatar */}
        {user?.id && (
          <div className="relative">
            <button
              onClick={(e) => {
                e.stopPropagation();
                setShowUserMenu((v) => !v);
              }}
              aria-label="User menu"
              className="w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold transition-all"
              style={{
                backgroundColor: 'rgba(200,169,111,0.1)',
                boxShadow: '0 0 0 2px rgba(200,169,111,0.3)',
                color: '#C8A96F',
              }}
              onMouseEnter={(e) => { (e.currentTarget as HTMLElement).style.boxShadow = '0 0 0 2px rgba(200,169,111,0.5)'; }}
              onMouseLeave={(e) => { (e.currentTarget as HTMLElement).style.boxShadow = '0 0 0 2px rgba(200,169,111,0.3)'; }}
            >
              {initials}
            </button>
            {showUserMenu && (
              <div
                className="absolute right-0 top-full mt-2 w-52 rounded-xl p-2 z-50"
                style={{
                  backgroundColor: '#FFFFFF',
                  borderWidth: '1px',
                  borderStyle: 'solid',
                  borderColor: '#E8E0D4',
                  boxShadow: '0 25px 50px -12px rgba(0,0,0,0.25)',
                }}
              >
                <div
                  className="px-3 py-2 mb-1"
                  style={{ borderBottomWidth: '1px', borderBottomStyle: 'solid', borderBottomColor: '#E8E0D4' }}
                >
                  <p
                    className="text-sm font-medium truncate"
                    style={{ color: '#1C1917' }}
                  >
                    {user?.name || "User"}
                  </p>
                  <p
                    className="text-[11px] truncate"
                    style={{ color: '#78716C' }}
                  >
                    {user?.email || ""}
                  </p>
                </div>
                <button
                  onClick={() => {
                    navigate("/app/profile");
                    setShowUserMenu(false);
                  }}
                  className="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-[13px] transition-colors"
                  style={{ color: '#1C1917' }}
                  onMouseEnter={(e) => { (e.currentTarget as HTMLElement).style.backgroundColor = '#F5F0E8'; }}
                  onMouseLeave={(e) => { (e.currentTarget as HTMLElement).style.backgroundColor = 'transparent'; }}
                >
                  <User className="w-3.5 h-3.5" />
                  Profile
                </button>
                <button
                  onClick={() => {
                    navigate("/app/settings");
                    setShowUserMenu(false);
                  }}
                  className="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-[13px] transition-colors"
                  style={{ color: '#1C1917' }}
                  onMouseEnter={(e) => { (e.currentTarget as HTMLElement).style.backgroundColor = '#F5F0E8'; }}
                  onMouseLeave={(e) => { (e.currentTarget as HTMLElement).style.backgroundColor = 'transparent'; }}
                >
                  <Settings className="w-3.5 h-3.5" />
                  Settings
                </button>
                <button
                  onClick={() => {
                    localStorage.removeItem("clarity_auth_user");
                    localStorage.removeItem("clarity_auth_token");
                    navigate("/", { replace: true });
                  }}
                  className="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-[13px] transition-colors"
                  style={{ color: '#DC6B5A' }}
                  onMouseEnter={(e) => { (e.currentTarget as HTMLElement).style.backgroundColor = '#FDF0EE'; }}
                  onMouseLeave={(e) => { (e.currentTarget as HTMLElement).style.backgroundColor = 'transparent'; }}
                >
                  <LogOut className="w-3.5 h-3.5" />
                  Sign out
                </button>
              </div>
            )}
          </div>
        )}
      </header>

      {/* Page content */}
      <main
        className={`flex-1 overflow-y-auto scrollbar-thin ${
          isChat || isHome ? "" : "px-4 md:px-8 py-6 pb-6 safe-area-inset"
        }`}
      >
        {isChat || isHome ? (
          <div className={isChat ? "h-full" : "h-full overflow-y-auto scrollbar-thin"}>
            <ErrorBoundary>
              <Outlet />
            </ErrorBoundary>
          </div>
        ) : (
          <div className="mx-auto h-full max-w-lg md:max-w-3xl">
            <AnimatePresence mode="wait">
              <motion.div
                key={location.pathname}
                initial={{ opacity: 0, y: 4 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -4 }}
                transition={{ duration: 0.2, ease: [0.4, 0, 0.2, 1] }}
                className="h-full"
              >
                <ErrorBoundary>
                  <Outlet />
                </ErrorBoundary>
              </motion.div>
            </AnimatePresence>
          </div>
        )}
      </main>

      {/* ═══ FLOATING CLARITY AI ORB — available on all pages except chat & onboarding ═══ */}
      {showOrb && (
        <div className="fixed z-50 bottom-[88px] left-0 right-0 flex justify-center pointer-events-none">
          <motion.button
            type="button"
            onClick={() => setClarityAIOpen(true)}
            initial={{ scale: 0, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            transition={{ type: 'spring', stiffness: 300, damping: 20, delay: 0.5 }}
            whileHover={{ scale: 1.1 }}
            whileTap={{ scale: 0.9 }}
            className="relative flex items-center justify-center rounded-full pointer-events-auto cursor-pointer"
            style={{
              width: '60px',
              height: '60px',
              background: 'linear-gradient(135deg, #C8A96F 0%, #B89A5E 100%)',
              boxShadow: '0 4px 20px rgba(200,169,111,0.4), 0 0 0 4px rgba(200,169,111,0.1)',
            }}
            aria-label="Open Clarity AI assistant"
          >
            <motion.div
              className="absolute inset-0 rounded-full"
              style={{ border: '2px solid rgba(200,169,111,0.3)' }}
              animate={{ scale: [1, 1.25, 1], opacity: [0.6, 0, 0.6] }}
              transition={{ duration: 2.5, repeat: Infinity, ease: 'easeInOut' }}
            />
            <motion.div
              className="absolute inset-0 rounded-full"
              style={{ border: '1.5px solid rgba(200,169,111,0.2)' }}
              animate={{ scale: [1, 1.5, 1], opacity: [0.4, 0, 0.4] }}
              transition={{ duration: 2.5, repeat: Infinity, ease: 'easeInOut', delay: 0.8 }}
            />
            <motion.div
              className="absolute inset-1 rounded-full"
              style={{ background: 'radial-gradient(circle, rgba(255,255,255,0.3) 0%, transparent 70%)' }}
              animate={{ opacity: [0.5, 0.8, 0.5] }}
              transition={{ duration: 3, repeat: Infinity, ease: 'easeInOut' }}
            />
            <MessageCircle className="relative z-10 w-6 h-6 text-white" />
          </motion.button>
        </div>
      )}

      {/* ═══ CLARITY AI BOTTOM SHEET ═══ */}
      <AnimatePresence>
        {clarityAIOpen && (
          <>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.2 }}
              className="fixed inset-0 z-[500]"
              style={{ backgroundColor: 'rgba(0,0,0,0.4)', backdropFilter: 'blur(4px)' }}
              onClick={() => setClarityAIOpen(false)}
            />
            <motion.div
              initial={{ y: '100%' }}
              animate={{ y: 0 }}
              exit={{ y: '100%' }}
              transition={{ type: 'spring', stiffness: 300, damping: 30 }}
              className="fixed bottom-0 left-0 right-0 z-[510] rounded-t-2xl flex flex-col"
              style={{
                height: 'calc(100vh - 60px)',
                maxHeight: '85vh',
                backgroundColor: '#FAF8F5',
                boxShadow: '0 -4px 20px rgba(0,0,0,0.1)',
              }}
            >
              <div className="flex items-center justify-between px-4 pt-3 pb-2 shrink-0">
                <div className="flex items-center gap-2">
                  <div
                    className="w-6 h-6 rounded-full flex items-center justify-center"
                    style={{ background: 'linear-gradient(135deg, #C8A96F, #B89A5E)' }}
                  >
                    <MessageCircle className="w-3 h-3 text-white" />
                  </div>
                  <span className="text-sm font-bold" style={{ color: '#1C1917' }}>Clarity AI</span>
                  <span className="text-[10px] font-medium px-1.5 py-0.5 rounded" style={{ backgroundColor: '#F5F0E8', color: '#78716C' }}>AI</span>
                </div>
                <button
                  onClick={() => setClarityAIOpen(false)}
                  className="w-8 h-8 rounded-full flex items-center justify-center transition-colors hover:bg-[#F5F0E8]"
                >
                  <X className="w-4 h-4" style={{ color: '#78716C' }} />
                </button>
              </div>
              <div className="shrink-0" style={{ height: '1px', backgroundColor: '#E8E0D4' }} />
              <div className="flex-1 min-h-0 overflow-hidden">
                <ErrorBoundary>
                  <ClarityAIView />
                </ErrorBoundary>
              </div>
            </motion.div>
          </>
        )}
      </AnimatePresence>

      {/* Command palette */}
      <CommandPalette isOpen={cmdOpen} onClose={() => setCmdOpen(false)} />
    </div>
  );
}

export function Layout() {
  return (
    <ClarityAIContextProvider>
      <LayoutInner />
    </ClarityAIContextProvider>
  );
}
```

- [ ] **Step 2: Remove orb and bottom sheet from DataInfrastructure.tsx**

In `frontend/src/app/pages/DataInfrastructure.tsx`, make these changes:

**2a.** Remove unused imports. Remove `MessageCircle` and `X` from the lucide-react import (around line 25-29). Change:

```typescript
import {
  Upload,
  LayoutGrid,
  AlertTriangle,
  MessageCircle,
  X,
} from 'lucide-react';
```

to:

```typescript
import {
  Upload,
  LayoutGrid,
  AlertTriangle,
} from 'lucide-react';
```

**2b.** Remove the `ClarityAIView` import (around line 10):

```typescript
import { ClarityAIView } from '../components/data-infrastructure/ClarityAIView';
```

**2c.** Add the context import:

```typescript
import { useClarityAIContext } from '../contexts/ClarityAIContext';
```

**2d.** Remove `clarityAIOpen` state (around line 93). Delete this line:

```typescript
  const [clarityAIOpen, setClarityAIOpen] = useState(false);
```

**2e.** Inside the `DataEdge` component, after the existing state declarations, add:

```typescript
  const { setClarityAIOpen, setContext } = useClarityAIContext();
```

**2f.** Update `onNavigateToSection` handler (around line 318). The `clarity-ai` case currently sets local state — change it to use context. Change:

```typescript
            onNavigateToSection={(section) => {
              if (section === 'clarity-ai') {
                setClarityAIOpen(true);
                return;
              }
```

to:

```typescript
            onNavigateToSection={(section) => {
              if (section === 'clarity-ai') {
                // Set document context so AI chat knows what document we're viewing
                if (selectedDocument) {
                  setContext({
                    pageType: 'document',
                    documentId: selectedDocId || undefined,
                    documentType: selectedDocument.documentType,
                    extractedData: selectedDocument.structuredData as Record<string, unknown> | undefined,
                    documentName: selectedDocument.fileName || selectedDocument.summary || undefined,
                  });
                }
                setClarityAIOpen(true);
                return;
              }
```

**2g.** Remove the `handleVaultLocked` effect that references `setClarityAIOpen` local state (around line 153-162). Remove:

```typescript
  useEffect(() => {
    const handleVaultLocked = () => {
      setVaultUnlocked(false);
      setUploadModalOpen(false);
      setClarityAIOpen(false);
    };

    window.addEventListener("clarity:vault-locked", handleVaultLocked);
    return () => window.removeEventListener("clarity:vault-locked", handleVaultLocked);
  }, []);
```

Replace with:

```typescript
  useEffect(() => {
    const handleVaultLocked = () => {
      setVaultUnlocked(false);
      setUploadModalOpen(false);
    };

    window.addEventListener("clarity:vault-locked", handleVaultLocked);
    return () => window.removeEventListener("clarity:vault-locked", handleVaultLocked);
  }, []);
```

**2h.** Delete the entire floating orb section (around lines 367-432). Remove everything from `{/* ═══ FLOATING CLARITY AI ORB` to the closing `</div>` of the orb container.

**2i.** Delete the entire bottom sheet section (around lines 434-492). Remove everything from `{/* ═══ CLARITY AI BOTTOM SHEET ═══ */}` to its closing `</AnimatePresence>`.

- [ ] **Step 3: Verify the app compiles**

Run: `cd /Users/spoorthiv/Desktop/Clarity/frontend && npx tsc --noEmit --pretty 2>&1 | head -20`

Expected: No errors (or only pre-existing unrelated ones)

- [ ] **Step 4: Commit**

```bash
git add frontend/src/app/components/Layout.tsx frontend/src/app/pages/DataInfrastructure.tsx
git commit -m "feat: move floating orb and bottom sheet to Layout, available on all pages"
```

---

### Task 10: Frontend — Set Document Context from ItemDetailView

**Files:**
- Modify: `frontend/src/app/components/data-infrastructure/ItemDetailView.tsx`

- [ ] **Step 1: Set document context when navigating to AI**

In `frontend/src/app/components/data-infrastructure/ItemDetailView.tsx`:

**1a.** Add context import at the top:

```typescript
import { useClarityAIContext } from '../../contexts/ClarityAIContext';
```

**1b.** Inside the `ItemDetailView` component function (around line 105), after the existing state declarations, add:

```typescript
    const { setContext, setClarityAIOpen } = useClarityAIContext();
```

**1c.** Update the "Ask Clarity AI" button's `onClick` handler (around line 441). Change:

```typescript
                            <button
                                onClick={() => onNavigateToSection('clarity-ai')}
                                className="flex flex-col text-left bg-white p-4 rounded-xl border shadow-sm active:scale-95 transition-transform"
                                style={{ borderColor: '#E8E0D4', borderLeftWidth: '3px', borderLeftColor: '#C8A96F' }}
                            >
```

to:

```typescript
                            <button
                                onClick={() => {
                                    setContext({
                                        pageType: 'document',
                                        documentId: documentId || undefined,
                                        documentType: doc.documentType,
                                        extractedData: doc.structuredData as Record<string, unknown> | undefined,
                                        documentName: doc.fileName || doc.summary || undefined,
                                    });
                                    setClarityAIOpen(true);
                                }}
                                className="flex flex-col text-left bg-white p-4 rounded-xl border shadow-sm active:scale-95 transition-transform"
                                style={{ borderColor: '#E8E0D4', borderLeftWidth: '3px', borderLeftColor: '#C8A96F' }}
                            >
```

- [ ] **Step 2: Verify no TypeScript errors**

Run: `cd /Users/spoorthiv/Desktop/Clarity/frontend && npx tsc --noEmit --pretty 2>&1 | grep -i "ItemDetailView" | head -5`

Expected: No errors

- [ ] **Step 3: Commit**

```bash
git add frontend/src/app/components/data-infrastructure/ItemDetailView.tsx
git commit -m "feat: set document context when opening Clarity AI from document view"
```

---

### Task 11: Manual Smoke Test

- [ ] **Step 1: Start the frontend dev server**

Run: `cd /Users/spoorthiv/Desktop/Clarity/frontend && npm run dev`

- [ ] **Step 2: Start the backend server**

Run: `cd /Users/spoorthiv/Desktop/Clarity && python -m uvicorn main:app --reload --port 8000`

- [ ] **Step 3: Test the floating orb on Home page**

Navigate to `http://localhost:3000/app`. Verify:
- The gold floating orb appears at the bottom center
- Clicking it opens the bottom sheet
- The sheet shows a shimmer skeleton briefly, then 4 context-aware prompts for "home" page type
- Clicking a prompt sends it as a chat message

- [ ] **Step 4: Test from a document view**

Navigate to Document Vault → open any completed document (e.g., Form 16). Verify:
- Click "Ask Clarity AI" button
- Bottom sheet opens
- Shimmer skeleton appears for ~1-2s
- 4 personalized prompts appear that reference actual data from the document (e.g., employer name, TDS amount)
- The greeting references the document

- [ ] **Step 5: Test orb on Markets page**

Navigate to Markets page. Verify:
- Orb is visible
- Opening it shows market-relevant prompts (FII/DII, top movers, etc.)

- [ ] **Step 6: Verify orb is hidden on chat page**

Navigate to `/app/ai-chat`. Verify the floating orb does NOT appear.

- [ ] **Step 7: Test fallback behavior**

Temporarily disable the backend server and try opening the AI chat. Verify:
- After ~3 seconds, the generic fallback prompts appear
- The chat is not blocked from opening
