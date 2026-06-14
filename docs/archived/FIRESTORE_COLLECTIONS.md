# Firestore Collections Reference

Every entity in Clarity has a dedicated Firestore collection. Collections are created implicitly when the first document is written.

---

## Auth & Users

| Collection | Purpose | Document ID | Access |
|------------|---------|-------------|--------|
| `users` | User profiles (name, email, investor_type, interests, settings) | Auto or `userId` | Own read/write |
| `otp_verifications` | Ephemeral OTP codes for email verification | Auto | Backend only |
| `kite_sessions` | Zerodha Kite access tokens per user | Auto | Own read/write/delete |

---

## Discovery & Questions

| Collection | Purpose | Document ID | Access |
|------------|---------|-------------|--------|
| `dumb_questions` | Curated “dumb questions” library | `questionId` | Public read; backend write |
| `question_views` | Log of which user viewed which question | Auto | Own read; create via backend |
| `question_analytics` | Aggregated analytics for questions | Auto | Backend only |

---

## Historical Patterns

| Collection | Purpose | Document ID | Access |
|------------|---------|-------------|--------|
| `historical_patterns` | Pattern definitions for pattern search | `patternId` | Public read; backend write |
| `pattern_searches` | Log of pattern search queries and results | Auto | Own read; create via backend |

---

## Portfolio

| Collection | Purpose | Document ID | Access |
|------------|---------|-------------|--------|
| `user_portfolios` | User holdings (tickers, percentages) | `userId` | Own read/write/delete |
| `portfolio_analyses` | Log of AI portfolio analysis requests | Auto | Own read; backend create |
| `transactions` | Buy/sell/transfer history per user | Auto | Own read/write/delete |

---

## Chat

| Collection | Purpose | Document ID | Access |
|------------|---------|-------------|--------|
| `chat_sessions` | Chat conversation sessions | Auto | Own read/write/delete |
| `chat_messages` | Messages within a session | Auto | Authenticated read/create |

---

## Community

| Collection | Purpose | Document ID | Access |
|------------|---------|-------------|--------|
| `discussions` | Community discussion threads | Auto | Public read; author create/update/delete |
| `replies` | Replies to discussions (including nested) | Auto | Public read; author create/update/delete |
| `likes` | Likes on discussions or replies | Auto | Public read; own create/delete |
| `reports` | User reports (spam, violation, etc.) | Auto | Create only; backend read |
| `saved_discussions` | User’s saved/bookmarked discussions | Auto | Own read/create/delete |
| `follows` | User follows (users or tags) | Auto | Own read/create/delete |
| `user_interests` | User’s interest tags (e.g. for feed) | `userId` | Own read/write |

---

## Notifications & Content

| Collection | Purpose | Document ID | Access |
|------------|---------|-------------|--------|
| `notifications` | In-app notifications per user | Auto | Own read/update/delete; backend create |
| `daily_briefs` | Daily market brief content per user | Auto | Own read; backend write |
| `saved_insights` | User-saved insights or snippets | Auto | Own read/write/delete |

---

## Backend Constants

Collection names are defined in **`backend/firebase_admin_setup.py`** in the `Collections` class. Use these constants in code instead of string literals:

```python
from firebase_admin_setup import get_firestore_db, Collections

db = get_firestore_db()
db.collection(Collections.USERS).document(user_id).set(...)
db.collection(Collections.DISCUSSIONS).add(...)
```

---

## Security & Indexes

- **Rules:** `firestore.rules` — every collection above has a matching rule block.
- **Indexes:** `firestore.indexes.json` — composite indexes for common queries (e.g. `user_id` + `created_at`, `discussion_id` + `created_at`).

Deploy after changes:

```bash
firebase deploy --only firestore:rules --project clarity-c6def
firebase deploy --only firestore:indexes --project clarity-c6def
```

---

## Summary

| Category | Collections |
|----------|-------------|
| Auth & Users | `users`, `otp_verifications`, `kite_sessions` |
| Discovery | `dumb_questions`, `question_views`, `question_analytics` |
| Patterns | `historical_patterns`, `pattern_searches` |
| Portfolio | `user_portfolios`, `portfolio_analyses`, `transactions` |
| Chat | `chat_sessions`, `chat_messages` |
| Community | `discussions`, `replies`, `likes`, `reports`, `saved_discussions`, `follows`, `user_interests` |
| Notifications & Content | `notifications`, `daily_briefs`, `saved_insights` |

**Total: 22 collections** — one for every entity in the app.
