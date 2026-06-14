# Shareable Insight Cards — Design Spec

## Problem
Clarity has no viral growth mechanism. Users get financial insights but can't share them. The best Indian fintech apps grow through WhatsApp. Nobody shares a chat screenshot, but people share "My Tax Readiness: 87%".

## Solution
Shareable link-based insight cards. User generates a short link from any vault insight. When opened (or pasted in WhatsApp), the link shows a branded card with the user's score. Full detail breakdown requires a 4-digit PIN.

## Approach
Server-rendered HTML cards (Approach A). No image generation library needed. FastAPI serves an HTML page with OG meta tags for rich WhatsApp/Twitter previews. PIN-protected detail section rendered client-side after verification.

## Data Flow

```
1. User taps "Share" on any insight in the app
2. Frontend: POST /api/share/create { card_type: "tax_readiness", pin: "1234" }
3. Backend:
   a. Calls vault_intelligence with the card_type's query_type → gets fresh data
   b. Extracts public_fields → public_snapshot (scores/percentages only)
   c. Stores full result as detail_snapshot
   d. Hashes PIN with bcrypt → pin_hash
   e. Generates 8-char unique ID (secrets.token_urlsafe(6))
   f. Saves to Firestore shares/{id}
   g. Returns { share_id, share_url }
4. User copies link, shares on WhatsApp
5. Recipient opens link → GET /share/{share_id}
   a. Server returns HTML with OG tags + public card + PIN form
   b. WhatsApp shows rich preview from OG tags
6. Recipient enters PIN → POST /api/share/{share_id}/verify { pin }
   a. Returns detail_data or 401
   b. Frontend renders full breakdown below the card
```

## Key Decisions

- **Snapshot, not live data.** Card shows data frozen at share time. Simpler and more private.
- **PIN is bcrypt-hashed.** Never stored in plain text.
- **Links expire after 30 days** by default. Configurable per card.
- **View count tracked** so the sharer sees engagement.
- **No personal data in public layer.** Only scores, percentages, and ratios. No name, PAN, or rupee amounts visible without PIN.

## Card Types (v1 — 3 cards)

Each card type is a dict entry in CARD_TYPES. Adding a new type = one dict + one HTML template.

### Card 1: Tax Readiness Score
- **query_type:** `tax_readiness`
- **Public fields:** score (0-100), docs_uploaded count, docs_expected count
- **Public card:** Circular progress ring, "Tax Readiness" title, doc count, Clarity logo, CTA
- **PIN detail:** Missing documents list, TDS reconciliation status, 80C/80D utilization bars, estimated tax liability
- **OG title:** "Tax Readiness: {score}% | Clarity"
- **OG description:** "I've uploaded {n}/{m} documents for FY2024-25. Check your ITR readiness."

### Card 2: Net Worth Summary
- **query_type:** `net_worth`
- **Public fields:** yoy_growth_percent, asset_liability_ratio
- **Public card:** Large growth percentage, asset/liability ratio bar, Clarity branding
- **PIN detail:** Per-asset-class rupee amounts (FD, MF, stocks, EPF, real estate), per-liability amounts, per-category breakdown
- **OG title:** "Net Worth: +{growth}% this year | Clarity"
- **OG description:** "Tracking my financial growth with Clarity."

### Card 3: Financial Health Score
- **query_type:** `full_insights`
- **Public fields:** composite_score (0-100), sub_scores (insurance, emergency_fund, tax, debt — each 0-100)
- **Public card:** Single 0-100 score with color (red <40, yellow 40-70, green >70), 4 mini-gauges, Clarity branding
- **PIN detail:** Insurance coverage vs recommended, emergency fund months, 80C utilization %, debt-to-income ratio
- **OG title:** "Financial Health: {score}/100 | Clarity"
- **OG description:** "How healthy are your finances? Check with Clarity."

### Generic Card Registry
```python
CARD_TYPES = {
    "tax_readiness": {
        "title": "Tax Readiness",
        "query_type": "tax_readiness",
        "public_fields": ["score", "docs_uploaded", "docs_expected"],
        "og_title_template": "Tax Readiness: {score}% | Clarity",
        "og_description_template": "I've uploaded {docs_uploaded}/{docs_expected} documents. Check your ITR readiness.",
        "template": "cards/tax_readiness.html",
    },
    "net_worth": {
        "title": "Net Worth",
        "query_type": "net_worth",
        "public_fields": ["yoy_growth_percent", "asset_liability_ratio"],
        "og_title_template": "Net Worth: +{yoy_growth_percent}% this year | Clarity",
        "og_description_template": "Tracking my financial growth with Clarity.",
        "template": "cards/net_worth.html",
    },
    "financial_health": {
        "title": "Financial Health",
        "query_type": "full_insights",
        "public_fields": ["composite_score", "sub_scores"],
        "og_title_template": "Financial Health: {composite_score}/100 | Clarity",
        "og_description_template": "How healthy are your finances? Check with Clarity.",
        "template": "cards/financial_health.html",
    },
}
```

## API Endpoints

### POST /api/share/create (auth required)
```
Request: { card_type: str, pin: str (4-6 digits) }
Response: { share_id: str, share_url: str }
Errors: 400 (invalid card_type or PIN), 401 (not authenticated), 500 (vault_intelligence failed)
```

Internal steps:
1. Validate card_type exists in CARD_TYPES
2. Validate PIN is 4-6 digits
3. Call vault_intelligence tool with query_type from CARD_TYPES[card_type]
4. Extract public_fields from result → public_snapshot
5. Store full result as detail_snapshot
6. Hash PIN with bcrypt
7. Generate unique 8-char ID
8. Save to Firestore shares/{id}
9. Return share_url

### GET /share/{share_id} (no auth — public)
```
Response: HTML page
Errors: 404 (not found or expired)
```

Internal steps:
1. Fetch shares/{id} from Firestore
2. Check expiry — return 404 if expired
3. Increment view_count
4. Render HTML template with:
   - OG meta tags (populated from public_snapshot + og templates)
   - Public card section (score/percentage only)
   - PIN input form (for detail section)
   - Clarity branding + CTA "Get your score at clarity.app"

### POST /api/share/{share_id}/verify (no auth — public)
```
Request: { pin: str }
Response: { status: "ok", detail_data: {...} } or { status: "error", message: "Incorrect PIN" }
Errors: 401 (wrong PIN), 404 (not found), 429 (rate limited — max 5 attempts)
```

Internal steps:
1. Fetch shares/{id} from Firestore
2. Compare PIN against pin_hash (bcrypt)
3. Rate limit: max 5 attempts per share_id per IP per hour
4. If match: return detail_snapshot
5. If no match: return 401

## Firestore Schema

### Collection: shares
```
shares/{id}: {
    card_type: str,          // "tax_readiness" | "net_worth" | "financial_health"
    public_snapshot: dict,   // Only public_fields — safe to expose
    detail_snapshot: dict,   // Full vault_intelligence response
    pin_hash: str,           // bcrypt hash of 4-6 digit PIN
    user_id: str,            // Creator's UID
    created_at: timestamp,
    expires_at: timestamp,   // created_at + 30 days
    view_count: int,         // Incremented on each GET
    pin_attempts: dict,      // { "ip_address": { count: int, last_attempt: timestamp } } — max 5 per IP per hour
}
```

## File Structure

### Backend (new)
```
backend/
  routes/share.py               — 3 endpoints (create, view, verify)
  services/share_service.py     — Share CRUD, PIN hashing, expiry
  services/share_card_types.py  — CARD_TYPES registry
  templates/
    share_base.html             — Base template (OG tags, branding, PIN form)
    cards/
      tax_readiness.html        — Tax readiness card partial
      net_worth.html            — Net worth card partial
      financial_health.html     — Financial health card partial
```

### Frontend (new)
```
frontend/src/app/components/share/
  ShareButton.tsx               — "Share" button on insight cards
  ShareDialog.tsx               — Modal: set PIN, get link, copy button
```

## Dependencies

No new libraries required:
- `Jinja2Templates` — already in FastAPI (`pip install jinja2`, likely already installed)
- `bcrypt` — standard, lightweight (`pip install bcrypt`)
- `secrets.token_urlsafe(6)` — Python stdlib
- OG image: static branded image per card type (designed once, stored in /static/)

## Security

- PIN hashed with bcrypt (cost factor 12)
- Rate limiting: 5 PIN attempts per share_id per IP per hour
- No personal data (name, PAN, Aadhaar, rupee amounts) in public_snapshot
- detail_snapshot stored as-is in Firestore (Firestore security rules restrict access)
- Share links expire after 30 days
- Creator can delete their share links via the app

## Error Handling

- vault_intelligence fails during create → return 500 with "Unable to generate insight. Try again."
- Share not found or expired → return 404 HTML page with "This insight has expired" + CTA
- Wrong PIN → return 401 with "Incorrect PIN" + remaining attempts count
- Rate limited → return 429 with "Too many attempts. Try again in 1 hour."

## Success Metrics

- Share links created per week
- Share links opened (view_count)
- PIN verification success rate
- New user signups from share CTA ("Get your score at clarity.app")

## Future Extensions (not in v1)

- Dynamic OG images (render score into an image for richer WhatsApp previews)
- Share analytics dashboard for the creator
- More card types (deduction_summary, anomaly_detection, cashflow)
- QR code generation for in-person sharing
- Time-limited PINs (expire after 24 hours)
