# Clarity API Documentation

> **Base URL:** `http://localhost:8000` (development)
>
> **Interactive docs:** `/docs` (Swagger UI) | `/redoc` (ReDoc)

---

## Table of Contents

1. [Authentication](#1-authentication)
2. [User](#2-user)
3. [Chat](#3-chat)
4. [Document Vault](#4-document-vault)
5. [Vault Intelligence](#5-vault-intelligence)
6. [Indian Market](#6-indian-market)
7. [Research](#7-research)
8. [Morning Brief](#8-morning-brief)
9. [Workbench](#9-workbench)
10. [Clarity V2 (Fast Query)](#10-clarity-v2-fast-query)
11. [Clarity AI Intelligence](#11-clarity-ai-intelligence)
12. [Memory](#12-memory)
13. [Gamification](#13-gamification)
14. [Voice](#14-voice)

---

## Auth Patterns

All authenticated endpoints accept one of:

| Method | Header | When |
|--------|--------|------|
| **Bearer Token** | `Authorization: Bearer <jwt>` | Production + Dev |
| **X-User-Id** | `X-User-Id: <firebase_uid>` | Dev/local only |

Tokens are returned by `/auth/login`, `/auth/register`, and `/auth/google`.

---

## 1. Authentication

**Prefix:** `/auth` &nbsp;|&nbsp; **Auth:** None

### `POST /auth/send-otp`

Send OTP to email and phone for verification.

**Request Body:**
```json
{
  "email": "user@example.com",
  "phone": "+919876543210"
}
```

**Response:** `OTPResponse`
```json
{
  "success": true,
  "message": "OTP sent",
  "otp_valid_until": "2024-01-01T00:05:00Z"
}
```

---

### `POST /auth/verify-otp`

Verify the OTP code sent to user's email.

**Request Body:**
```json
{
  "email": "user@example.com",
  "otp": "123456"
}
```

**Response:** `OTPResponse`

---

### `POST /auth/register`

Register a new user. Requires prior OTP verification.

**Request Body:**
```json
{
  "name": "Rahul Sharma",
  "email": "rahul@example.com",
  "phone": "+919876543210",
  "password": "securePassword123",
  "confirm_password": "securePassword123",
  "investor_type": "beginner",
  "interests": ["stocks", "mutual_funds"],
  "firebase_id_token": "optional-firebase-token"
}
```

**Response:** `AuthResponse`
```json
{
  "success": true,
  "message": "User registered",
  "user": {
    "id": "uid123",
    "name": "Rahul Sharma",
    "email": "rahul@example.com",
    "phone": "+919876543210",
    "investor_type": "beginner",
    "interests": ["stocks", "mutual_funds"],
    "created_at": "2024-01-01T00:00:00Z",
    "is_verified": true
  },
  "token": "eyJhbGciOiJIUzI1NiIs..."
}
```

---

### `GET /auth/check-email/{email}`

Check if an email is available for registration.

**Path Params:** `email` (EmailStr)

**Response:** `CheckEmailResponse`
```json
{ "available": true, "message": "Email is available" }
```

---

### `POST /auth/login`

Login with email and password.

**Request Body:**
```json
{
  "email": "user@example.com",
  "password": "securePassword123"
}
```

**Response:** `AuthResponse` (same as register)

---

### `POST /auth/google`

Google Sign-In / auto-register using Firebase ID token.

**Request Body:**
```json
{ "id_token": "google-firebase-id-token" }
```

**Response:** `AuthResponse`

---

## 2. User

**Prefix:** `/user` &nbsp;|&nbsp; **Auth:** Required (Bearer or X-User-Id)

### `GET /user/me`

Get current user profile and onboarding status.

**Response:**
```json
{
  "uid": "abc123",
  "name": "Rahul Sharma",
  "email": "rahul@example.com",
  "onboarding": { "completed": true, "interests": ["stocks"] }
}
```

---

### `GET /user/onboarding`

Get onboarding data and completion status.

### `PUT /user/onboarding`

Save onboarding preferences.

**Request Body:**
```json
{
  "interests": ["stocks", "mutual_funds", "tax_planning"],
  "experience": "intermediate",
  "explanationStyle": "balanced",
  "checkFrequency": "daily",
  "notifications": {
    "dailyBrief": true,
    "marketAlerts": false,
    "weeklyDigest": true
  }
}
```

---

### `GET /user/portfolio`

Get user's portfolio data.

### `PUT /user/profile`

Update profile fields (partial update).

**Request Body:**
```json
{
  "name": "Rahul S.",
  "phone": "+919876543210",
  "investor_type": "intermediate",
  "interests": ["stocks", "options"]
}
```

All fields are optional.

---

### `GET /user/settings`

Get user app settings.

### `PUT /user/settings`

Save user settings.

**Request Body:** `UserSettingsPayload` (varies by setting type)

---

## 3. Chat

**Prefix:** `/chat` &nbsp;|&nbsp; **Auth:** Bearer (optional for chat, required for session management)

### `POST /chat/`

Send a message to Clarity AI.

**Request Body:**
```json
{
  "message": "What is HDFC Bank's PE ratio?",
  "session_id": "optional-session-id",
  "user_id": "optional-user-id",
  "user_context": {}
}
```

- `message`: 1-2000 characters

**Response:** `ChatResponse`
```json
{
  "response": "HDFC Bank's current PE ratio is...",
  "reasoning_steps": [
    { "tool": "MarketDataTool", "input": "HDFCBANK fundamentals", "output": "..." }
  ],
  "tools_used": ["MarketDataTool"],
  "media": null,
  "portfolio_nudge": null,
  "learn_suggestion": null,
  "session_id": "sess_abc123",
  "timestamp": "2024-01-01T00:00:00Z"
}
```

---

### `POST /chat/stream`

Streaming chat via Server-Sent Events (SSE).

**Request Body:** Same as `POST /chat/`

**Response:** SSE stream with token-by-token output.

---

### `POST /chat/multimodal`

Send images or documents with a message.

**Request:** `multipart/form-data`

| Field | Type | Description |
|-------|------|-------------|
| `message` | string | User's question |
| `session_id` | string | Optional session ID |
| `user_id` | string | Optional user ID |
| `files` | file[] | Images or PDFs |

**Response:** SSE StreamingResponse

---

### `GET /chat/tools`

List available AI tools. No auth required.

**Response:**
```json
[
  { "name": "MarketDataTool", "description": "Fetches stock market data..." },
  { "name": "RAGTool", "description": "Searches knowledge base..." }
]
```

---

### `GET /chat/sessions`

List all chat sessions for the authenticated user. **Auth required.**

### `GET /chat/sessions/{session_id}/messages`

Get messages for a specific session. **Auth required.**

### `PATCH /chat/sessions/{session_id}`

Update session title. **Auth required.**

**Request Body:**
```json
{ "title": "HDFC Bank Analysis" }
```

### `DELETE /chat/sessions/{session_id}`

Delete a chat session. **Auth required.**

### `GET /chat/sessions/{session_id}/export`

Export chat session as PDF or HTML. **Auth required.**

**Query Params:** `format` — `"pdf"` or `"html"`

---

### `POST /chat/clear`

Clear session memory. No auth required.

**Query Params:** `session_id`

### `GET /chat/health`

Health check. No auth required.

### `GET /chat/analytics/guardrails`

Guardrail trigger analytics. No auth required.

**Query Params:** `days` (1-90, default 7), `limit` (1-1000, default 100)

---

## 4. Document Vault

**Prefix:** `/vault` &nbsp;|&nbsp; **Auth:** Required (Bearer or X-User-Id)

### `POST /vault/upload`

Upload financial documents. Supports multi-file upload with deduplication.

**Request:** `multipart/form-data` — field `files` (List of UploadFile)

**Response:**
```json
{
  "results": [
    { "fileName": "form16.pdf", "documentId": "doc_abc", "status": "processing" }
  ]
}
```

Documents go through a 4-phase pipeline: Dedup -> Classify -> Extract -> Embed.

---

### `POST /vault/document`

Register a pre-uploaded document (already in Firebase Storage).

**Request Body:**
```json
{
  "fileName": "salary_slip_jan.pdf",
  "fileType": "application/pdf",
  "fileSize": 245000,
  "storageUrl": "gs://bucket/path/to/file.pdf",
  "isPrivate": true
}
```

---

### `GET /vault/documents`

List all documents.

**Query Params:**

| Param | Type | Description |
|-------|------|-------------|
| `collectionId` | string | Filter by collection |
| `folderId` | string | Filter by folder |

---

### `GET /vault/document/{doc_id}`

Get a single document's metadata and extracted data.

### `PATCH /vault/document/{doc_id}`

Update document metadata.

**Request Body:**
```json
{
  "documentType": "form_16",
  "collectionId": "tax_fy2024",
  "folderId": "income_tax",
  "tags": ["salary", "tds"],
  "summary": "Form 16 from Infosys for FY2023-24",
  "structuredData": {}
}
```

All fields optional.

### `DELETE /vault/document/{doc_id}`

Delete document (removes from Pinecone + Firebase Storage + Firestore).

---

### `POST /vault/document/{doc_id}/reprocess`

Re-trigger the extraction pipeline for a failed document.

### `POST /vault/reprocess-failed`

Re-trigger pipeline for ALL documents with `parseStatus: "failed"`.

---

### `GET /vault/stats`

Get vault statistics (document counts, storage used, etc.).

### `GET /vault/collections`

List document collections/folders.

### `GET /vault/health`

Debug endpoint showing vault status and document list.

---

### Vault Insights

### `GET /vault/insights`

Full insights dashboard (net worth + insurance + tax readiness combined).

### `GET /vault/insights/net-worth`

Net worth breakdown from vault documents.

### `GET /vault/insights/insurance`

Insurance coverage summary.

### `GET /vault/insights/tax-readiness`

Tax readiness score and missing document checklist.

---

### Vault Alerts & Reminders

### `GET /vault/alerts`

Get active alerts (insurance expiries, tax deadlines, etc.).

### `POST /vault/reminders`

Create a reminder.

**Request Body:**
```json
{
  "title": "Upload Form 16",
  "message": "Form 16 from employer is due",
  "dueAt": "2024-07-15T00:00:00Z",
  "documentType": "form_16",
  "type": "document_upload"
}
```

### `GET /vault/reminders`

List reminders. **Query:** `status`, `limit`

### `POST /vault/reminders/{reminder_id}/snooze`

Snooze a reminder. **Query:** `hours` (default 24)

### `POST /vault/reminders/{reminder_id}/complete`

Mark reminder as completed.

### `DELETE /vault/reminders/{reminder_id}`

Dismiss a reminder.

---

### Vault PIN

### `POST /vault/pin/setup`

Set a vault access PIN.

**Request Body:** `{ "pin": "1234" }` (4-6 digits)

### `POST /vault/pin/verify`

Verify vault PIN. **Request Body:** `{ "pin": "1234" }`

### `GET /vault/pin/status`

Check if a vault PIN is configured.

### `DELETE /vault/pin`

Remove vault PIN.

---

### Vault Export

### `POST /vault/export`

Export vault data as a PDF report.

**Request Body:** `VaultExportRequest`

---

## 5. Vault Intelligence

**Prefix:** `/vault/intelligence` &nbsp;|&nbsp; **Auth:** Required

Cross-document analysis endpoints that reconcile data across uploaded documents.

### `GET /vault/intelligence/tds-reconciliation`

Reconcile TDS across Form 16, Form 16A, Form 26AS, and salary slips.

**Query Params:** `financialYear` (e.g., `"2023-24"`)

### `GET /vault/intelligence/income`

Aggregate total income from all uploaded documents.

**Query Params:** `financialYear`

### `GET /vault/intelligence/deductions`

Get deduction summary (Section 80C, 80D, 24b, etc.).

**Query Params:** `financialYear`

### `GET /vault/intelligence/salary-validation`

Compare salary slip data vs Form 16 for discrepancies.

**Query Params:** `financialYear`

### `GET /vault/intelligence/full-report`

Complete cross-document intelligence report.

**Query Params:** `financialYear`

### `GET /vault/intelligence/tax-deadlines`

Get upcoming tax-related deadlines.

---

## 6. Indian Market

**Prefix:** `/api/market` &nbsp;|&nbsp; **Auth:** None (public)

### `GET /api/market/stock/{symbol}/fundamentals`

Get fundamental analysis for an NSE/BSE stock.

**Path Params:** `symbol` — NSE symbol (e.g., `HDFCBANK`, `RELIANCE`, `TCS`)

**Response:** Market cap, PE, PB, dividend yield, revenue, profit margins, etc.

---

### `GET /api/market/stock/{symbol}/insiders`

Get SEBI PIT insider trading disclosures.

**Query Params:** `months` (1-24, default 6)

---

### `GET /api/market/stock/{symbol}/shareholding`

Get shareholding pattern — Promoter, FII, DII, Public percentages.

---

### `GET /api/market/stock/{symbol}/news`

Get latest news and earnings articles for a stock.

---

### `GET /api/market/stock/{symbol}/history`

Get historical OHLCV price data.

**Query Params:**

| Param | Values | Default |
|-------|--------|---------|
| `period` | `1d`, `5d`, `1mo`, `3mo`, `6mo`, `1y`, `2y`, `5y`, `max` | — |
| `interval` | `1m`, `5m`, `15m`, `1h`, `1d`, `1wk`, `1mo` | — |

---

### `GET /api/market/compare`

Compare two stocks side-by-side.

**Query Params:** `stock1`, `stock2`

### `GET /api/market/compare/v2`

Enhanced comparison with 65+ metrics.

**Query Params:** `stock1`, `stock2`, `ai_insights` (bool, default `true`)

---

### `GET /api/market/watchlist`

Get user's watchlist. **Query:** `user_id`

### `POST /api/market/watchlist/add`

Add stock to watchlist. **Query:** `symbol`, `user_id`

### `DELETE /api/market/watchlist/remove`

Remove stock from watchlist. **Query:** `symbol`, `user_id`

---

## 7. Research

**Prefix:** `/api/research` &nbsp;|&nbsp; **Auth:** None (public)

### `POST /api/research/generate`

Generate a full equity research report.

**Request Body:**
```json
{
  "symbol": "HDFCBANK",
  "format": "pdf",
  "report_type": "full",
  "include_technical": true,
  "include_news": true,
  "user_id": "optional"
}
```

**`report_type` options:** `full`, `financials`, `technical`, `valuation`, `news`, `shareholding`, `trader_brief`, `investor_brief`

**Response:**
```json
{
  "symbol": "HDFCBANK",
  "format": "pdf",
  "status": "completed",
  "report_id": "rpt_abc123",
  "download_url": "/api/research/download/rpt_abc123",
  "preview": { "summary": "..." },
  "pages": 12,
  "generated_at": "2024-01-01T00:00:00Z"
}
```

---

### `GET /api/research/preview/{symbol}`

Quick preview with basic info before generating a full report.

### `GET /api/research/download/{report_id}`

Download a previously generated report. *(Not yet implemented — returns 501)*

---

## 8. Morning Brief

**Prefix:** `/api/brief` &nbsp;|&nbsp; **Auth:** None (public)

### `GET /api/brief/`

Get the comprehensive morning brief with 6 sections: market overview, top movers, sector performance, global cues, news highlights, and portfolio-specific insights.

**Query Params:** `user_id` (optional — personalizes the brief)

### `POST /api/brief/refresh`

Force refresh the brief (clears cache). **Query:** `user_id`

### `GET /api/brief/health`

Health check for the brief service.

---

## 9. Workbench

**Prefix:** `/workbench` &nbsp;|&nbsp; **Auth:** Bearer/X-User-Id (optional, falls back to guest)

### `GET /workbench/workflows`

List all available workflows.

**Response:**
```json
{
  "workflows": [
    {
      "id": "research_to_report",
      "name": "Research to Report",
      "description": "NSE/BSE data -> analysis -> equity research report",
      "steps": ["gather_data", "analyze", "draft_report", "review_export"],
      "estimated_time": "15-40 min"
    }
  ],
  "total": 2
}
```

---

### `GET /workbench/workflows/{workflow_id}`

Get full workflow details including step definitions.

---

### `POST /workbench/sessions`

Start a new workflow session.

**Request Body:**
```json
{
  "workflow_id": "research_to_report",
  "inputs": { "symbol": "RELIANCE", "report_type": "full" }
}
```

---

### `GET /workbench/sessions`

List all sessions for the current user.

### `GET /workbench/sessions/{session_id}`

Get session state and progress.

---

### `POST /workbench/sessions/{session_id}/step`

Execute the next step in the workflow.

**Request Body (optional):**
```json
{ "data": { "include_charts": true } }
```

---

### `POST /workbench/sessions/{session_id}/generate`

Generate the final output file.

**Request Body:**
```json
{ "format": "pdf" }
```

**Response:** Contains a download token.

### `GET /workbench/download/{token}`

Download the generated file using the token. No auth required.

---

## 10. Clarity V2 (Fast Query)

**Prefix:** `/api/v2` &nbsp;|&nbsp; **Auth:** None (public)

A faster query architecture with classification, caching, and prefetch.

### `POST /api/v2/query`

**Request Body:**
```json
{
  "query": "What is Reliance's market cap?",
  "user_id": "optional"
}
```

**Response:**
```json
{
  "answer": "Reliance Industries has a market cap of...",
  "sources": ["yfinance", "nse_data"],
  "confidence": 0.95,
  "path": "market_data",
  "response_time_ms": 1200,
  "classification_time_ms": 50,
  "query_type": "MARKET",
  "from_cache": false
}
```

---

### `POST /api/v2/query/stream`

Streaming version via SSE. Same request body as above.

### `GET /api/v2/stats`

System statistics: cache hit rate, handler counts, specialist availability.

---

## 11. Clarity AI Intelligence

**Prefix:** `/clarity-ai` &nbsp;|&nbsp; **Auth:** Required (Bearer or X-User-Id)

Advanced financial intelligence features built on top of vault documents.

### `GET /clarity-ai/overview`

Combined view: insights + alerts + goals.

### `GET /clarity-ai/anomalies`

Detect anomalies across financial documents (mismatched TDS, unusual transactions).

**Query Params:** `financialYear`

### `GET /clarity-ai/calendar`

Financial calendar with tax deadlines, insurance renewals, SIP dates.

### `GET /clarity-ai/smart-requests`

AI-suggested documents the user should upload next (based on what's missing).

### `GET /clarity-ai/compare-years`

Compare two financial years side-by-side.

**Query Params:** `fy1`, `fy2` (e.g., `"2022-23"`, `"2023-24"`)

### `GET /clarity-ai/expenses`

Categorize expenses from bank and credit card statements.

### `GET /clarity-ai/goals`

Track financial goals: 80C limit, insurance adequacy, emergency fund.

**Query Params:** `financialYear`

### `GET /clarity-ai/itr-prefill`

Map uploaded documents to ITR schedules for pre-filling.

**Query Params:** `financialYear`

### `GET /clarity-ai/family`

Family-wide financial view (aggregates across family members).

---

## 12. Memory

**Prefix:** `/memory` &nbsp;|&nbsp; **Auth:** Required (Bearer token)

User profile learning and conversation memory management.

### `GET /memory/profile`

Get the AI-learned user profile (interests, experience level, preferred style).

**Query Params:** `user_id` (optional, defaults to authenticated user)

### `PUT /memory/profile`

Manually update profile preferences.

**Request Body:**
```json
{
  "experience_level": "intermediate",
  "preferred_style": "detailed",
  "interests": ["large_cap", "banking"],
  "sectors_of_interest": ["IT", "BFSI", "Pharma"]
}
```

### `GET /memory/stats`

Memory statistics: total conversations, messages, active since, top interests.

### `GET /memory/export`

Export all user data (GDPR compliance). Returns complete memory dump.

### `DELETE /memory/conversations`

Clear conversation history.

**Query Params:** `user_id`, `before_date` (optional, ISO datetime)

### `POST /memory/preferences`

Set memory preferences.

**Query Params:** `user_id`, `memory_enabled` (bool), `memory_retention_days` (int), `sectors_of_interest` (list)

### `POST /memory/analyze`

Trigger an AI analysis of the user's profile based on conversation history.

### `GET /memory/health`

Health check. No auth required.

---

## 13. Gamification

**Prefix:** `/gamification` &nbsp;|&nbsp; **Auth:** Required (Bearer token)

### `GET /gamification/profile`

Get user's gamification profile: score, level, badges, streaks.

### `GET /gamification/history`

Recent points-earning events.

**Query Params:** `limit` (int, default 20)

### `GET /gamification/badges`

List all earnable badges with lock/unlock status.

---

## 14. Voice

**Prefix:** `/voice` &nbsp;|&nbsp; **Auth:** None (public)

### `POST /voice/transcribe`

Voice chat: upload audio -> Whisper STT -> AI agent -> optional TTS response.

**Request:** `multipart/form-data`

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `audio` | file | required | Audio file (WAV, MP3, etc.) |
| `session_id` | string | optional | Chat session ID |
| `user_id` | string | optional | User ID |
| `tts` | string | `"true"` | Return audio response |

**Response:** JSON with transcription, AI response text, and optional base64 audio.

### `GET /voice/health`

Voice service health check.

---

## Error Responses

All endpoints return errors in this format:

```json
{
  "detail": "Error description"
}
```

Common HTTP status codes:

| Code | Meaning |
|------|---------|
| 400 | Bad request / validation error |
| 401 | Unauthorized (missing or invalid token) |
| 403 | Forbidden (cross-user access blocked) |
| 404 | Resource not found |
| 422 | Validation error (Pydantic) |
| 500 | Internal server error |
| 501 | Not implemented |

---

## Rate Limits & Caching

- **News data:** Redis cached, 20-minute TTL
- **Market data:** Redis cached, 1-hour TTL
- **Morning brief:** Cached, refreshed via `/api/brief/refresh`
- **Research reports:** Generated on-demand, not cached

---

## Indian Market Symbols

Use NSE ticker symbols without exchange suffix:

| Company | Symbol |
|---------|--------|
| Reliance Industries | `RELIANCE` |
| HDFC Bank | `HDFCBANK` |
| TCS | `TCS` |
| Infosys | `INFY` |
| ICICI Bank | `ICICIBANK` |

For BSE-only stocks, use the BSE scrip code.
