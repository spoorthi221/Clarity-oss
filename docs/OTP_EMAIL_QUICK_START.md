# Quick Start: OTP & Email Setup

## 5-Minute Setup

### Step 1: Get API Keys

#### SendGrid (Email)
1. Go to https://sendgrid.com
2. Sign up for free account
3. Go to Settings → API Keys
4. Create new API Key
5. Copy the key

#### MSG91 (SMS)
1. Go to https://msg91.com
2. Create account and verify phone
3. Go to API section
4. Copy your API key

### Step 2: Update Environment

Add to `.env` in the project root:

```bash
# Email
EMAIL_PROVIDER=sendgrid
SENDGRID_API_KEY=SG.xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
SENDER_EMAIL=noreply@clarity.ai
SENDER_NAME=Clarity

# SMS
MSG91_API_KEY=xxxxxxxxx
MSG91_ROUTE=4

# OTP
OTP_EXPIRY_MINUTES=10
OTP_LENGTH=6

# Redis (optional for OTP storage)
REDIS_HOST=localhost
REDIS_PORT=6379
```

### Step 3: Install & Run

```bash
# Backend
cd backend
pip install -r requirements.txt
python main.py

# Frontend (in another terminal)
cd frontend
npm run dev
```

Visit http://localhost:3000/register

## How It Works

### User Registration Flow

```
1. User enters email + phone on register page
   ↓
2. Click "Send OTP"
   ↓
3. Backend generates 6-digit code
   ↓
4. Sends via:
   - Email (SendGrid)
   - SMS (MSG91)
   ↓
5. User enters OTP
   ↓
6. Verify OTP endpoint confirms
   ↓
7. User fills in profile (name, password, type, interests)
   ↓
8. Click "Complete Setup"
   ↓
9. Backend creates user in Firestore
   ↓
10. Sends welcome email
   ↓
11. User redirected to onboarding
```

## Email Preview

### OTP Email
- Shows 6-digit code prominently in blue
- Valid for 10 minutes warning
- Security notice
- Clarity branding

### Welcome Email
- Personalized greeting
- Feature highlights
- Quick tips
- Support contact

## Testing Without Keys

If you don't have SendGrid/MSG91 keys yet, the system will:
- Warn in logs but continue
- Print OTP to console for testing
- Store OTP in Redis/memory

To test manually:

```bash
# Send OTP
curl -X POST http://localhost:8000/auth/send-otp \
  -H "Content-Type: application/json" \
  -d '{"email":"test@test.com","phone":"9876543210"}'

# Check backend logs for OTP code
# Then verify:
curl -X POST http://localhost:8000/auth/verify-otp \
  -H "Content-Type: application/json" \
  -d '{"email":"test@test.com","otp":"123456"}'
```

## API Endpoints

### Send OTP
- **POST** `/auth/send-otp`
- Body: `{ email, phone }`
- Returns: success, message, otp_valid_until

### Verify OTP
- **POST** `/auth/verify-otp`
- Body: `{ email, otp }`
- Returns: success, message

### Register
- **POST** `/auth/register`
- Body: `{ name, email, phone, password, confirm_password, investor_type, interests }`
- Returns: success, message, user, token

### Check Email
- **GET** `/auth/check-email/{email}`
- Returns: available, message

## Common Issues

| Issue | Solution |
|-------|----------|
| OTP not sent | Check SendGrid/MSG91 keys in .env |
| Email goes to spam | Verify sender domain in SendGrid |
| SMS not received | Check MSG91 credits, verify Indian phone format |
| "Redis not available" | Normal - using in-memory storage fallback |
| Registration fails | Verify OTP was verified first |

## File Locations

```
Clarity/
├── backend/
│   ├── services/
│   │   ├── otp_service.py          ← OTP logic
│   │   ├── email_service.py        ← Email templates & sending
│   │   └── firestore_service.py    ← User management
│   ├── routes/
│   │   └── auth.py                 ← Registration endpoints
│   ├── models/
│   │   └── user.py                 ← Data models
│   ├── config.py                   ← Settings
│   └── main.py                     ← App setup
├── frontend/
│   └── app/register/
│       └── page.tsx                ← Registration UI
└── docs/
    └── OTP_EMAIL_SETUP.md          ← Full documentation
```

## What's Next?

After setup:

1. ✅ Users can register with OTP verification
2. ✅ Welcome emails sent automatically
3. Ready to add:
   - JWT authentication tokens
   - Password hashing (bcrypt)
   - Rate limiting
   - Admin panel to send update notifications
   - Email preferences/unsubscribe

## Send Update Notifications

Backend endpoint for sending updates to users:

```python
from services.email_service import email_service

# Send update to user
email_service.send_update_notification(
    email="user@example.com",
    title="Market Update",
    message="Key economic data released today. Check the news section for details.",
    action_url="https://clarity.ai/news"
)
```

Or via API (TODO - add endpoint):

```bash
curl -X POST http://localhost:8000/admin/send-notification \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "title": "Important Update",
    "message": "Check the latest market insights",
    "action_url": "https://clarity.ai"
  }'
```

## Support

See full documentation: `docs/OTP_EMAIL_SETUP.md`

