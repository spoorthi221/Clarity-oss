# OTP & Email System Architecture

## System Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                     CLARITY USER REGISTRATION                   │
└─────────────────────────────────────────────────────────────────┘

                              ┌──────────────────┐
                              │   User Browser   │
                              │  (Registration)  │
                              └────────┬─────────┘
                                       │
                    ┌──────────────────┼──────────────────┐
                    │                  │                  │
                    ▼                  ▼                  ▼
            ┌────────────────┐  ┌────────────────┐ ┌─────────────┐
            │ Step 1: Email  │  │ Step 2: OTP    │ │ Step 3-4:   │
            │ & Phone Input  │  │ Verification   │ │ Profile &   │
            │                │  │                │ │ Interests   │
            └────────┬───────┘  └────────┬───────┘ └─────┬───────┘
                     │                   │               │
                     └───────────────────┼───────────────┘
                                         │
                            ┌────────────▼───────────────┐
                            │     Frontend (React)      │
                            │   /app/register/page.tsx  │
                            └────────────┬──────────────┘
                                         │
                    ┌────────────────────┼────────────────────┐
                    │                    │                    │
        ┌───────────▼─────────┐  ┌───────▼──────────┐  ┌──────▼──────┐
        │ API Call            │  │ API Call         │  │ API Call    │
        │ /auth/send-otp      │  │ /auth/verify-otp │  │ /auth/reg..  │
        └───────────┬─────────┘  └───────┬──────────┘  └──────┬──────┘
                    │                    │                    │
                    └────────────────────┼────────────────────┘
                                         │
                    ┌────────────────────▼────────────────────┐
                    │      FastAPI Backend (Python)         │
                    │         main.py + routes/auth.py      │
                    └────────────┬─────────────────────────┘
                                 │
         ┌───────────────────────┼───────────────────────┐
         │                       │                       │
    ┌────▼─────────┐    ┌────────▼────────┐   ┌────────▼────────┐
    │ OTP Service  │    │ Email Service   │   │ User Management │
    │              │    │                 │   │ (Firestore)     │
    │ • Generate   │    │ • SendGrid API  │   │                 │
    │ • Store      │    │ • SMTP support  │   │ • Create user   │
    │ • Verify     │    │ • HTML template │   │ • Store profile │
    └────┬─────────┘    └────────┬────────┘   │ • Verify email  │
         │                       │            └─────────────────┘
         │                       │
    ┌────▼──────────────────────▼──────────┐
    │     MSG91 Service (SMS OTP)          │
    │  • Phone validation                  │
    │  • SMS delivery                      │
    └────┬──────────────────────────────────┘
         │
    ┌────▼──────────────┐
    │ Redis / Memory    │
    │ • OTP Storage     │
    │ • 10 min expiry   │
    └───────────────────┘

    ┌──────────────────────────────────────┐
    │    External Services (APIs)          │
    ├──────────────────────────────────────┤
    │ • SendGrid (Email)                   │
    │ • MSG91 (SMS)                        │
    │ • Firebase/Firestore (Database)      │
    │ • Redis (Cache/OTP Storage)          │
    └──────────────────────────────────────┘
```

## Data Flow

### 1. OTP Generation & Send

```
┌──────────────┐
│ Frontend:    │
│ Send OTP     │
│ Request      │
└──────┬───────┘
       │
       ▼
┌──────────────────────────┐
│ Backend: /auth/send-otp  │
├──────────────────────────┤
│ ✓ Validate email format  │
│ ✓ Validate phone format  │
│ ✓ Check user exists      │
└──────┬───────────────────┘
       │
       ▼
┌──────────────────────────┐
│ OTP Service              │
├──────────────────────────┤
│ • Generate 6-digit OTP   │
│ • Generate key: otp:{email}
│ • Store in Redis         │
│ • Set 10-min expiry      │
└──────┬───────────────────┘
       │
       ├─────────────────────┐
       │                     │
       ▼                     ▼
┌──────────────┐     ┌──────────────────────┐
│ Email Service│     │ MSG91 Service        │
├──────────────┤     ├──────────────────────┤
│ • SendGrid   │     │ • Validate phone     │
│ • HTML email │     │ • Format: 10 digits  │
│ • OTP shows  │     │ • Send SMS via API   │
│   prominently│     │ • Get confirmation   │
└──────┬───────┘     └──────┬───────────────┘
       │                    │
       └────────┬───────────┘
                │
                ▼
        ┌────────────────┐
        │ User Receives: │
        │ • Email + OTP  │
        │ • SMS + OTP    │
        └────────────────┘
```

### 2. OTP Verification

```
┌─────────────────┐
│ Frontend:       │
│ Enter OTP       │
│ + Click Verify  │
└────────┬────────┘
         │
         ▼
┌────────────────────────────┐
│ Backend: /auth/verify-otp  │
├────────────────────────────┤
│ ✓ Validate OTP length (6)  │
│ ✓ Check email format       │
└────────┬───────────────────┘
         │
         ▼
┌────────────────────────────┐
│ OTP Service                │
├────────────────────────────┤
│ • Retrieve from Redis      │
│ • Key: otp:{email}         │
│ • Compare with input       │
│ • Check expiry             │
└────────┬───────────────────┘
         │
    ┌────┴───────┐
    │ Valid?      │ Invalid?
    ▼             ▼
┌─────────┐  ┌────────────┐
│ Delete  │  │ Return     │
│ OTP key │  │ Error: 400 │
│ from    │  │ Invalid OTP│
│ Redis   │  └────────────┘
└────┬────┘
     │
     ▼
Return Success
"OTP verified"
```

### 3. Registration & Account Creation

```
┌─────────────────────────────────┐
│ Frontend: Complete Registration │
│ • Name, Email, Phone            │
│ • Password                      │
│ • Investor Type                 │
│ • Interests                     │
└──────────┬──────────────────────┘
           │
           ▼
┌──────────────────────────────┐
│ Backend: /auth/register      │
├──────────────────────────────┤
│ ✓ Validate all fields        │
│ ✓ Check OTP was verified     │
│ ✓ Check email not in use     │
│ ✓ Check password strength    │
│ ✓ Passwords match            │
└──────────┬───────────────────┘
           │
           ▼
┌──────────────────────────────┐
│ Firestore Service            │
├──────────────────────────────┤
│ • Create user document       │
│ • Store: name, email, phone  │
│ • Store: investor_type       │
│ • Store: interests           │
│ • Set: is_verified = true    │
│ • Set: created_at timestamp  │
└──────────┬───────────────────┘
           │
           ▼
┌──────────────────────────────┐
│ Email Service                │
├──────────────────────────────┤
│ • Send Welcome Email         │
│ • Personalized greeting      │
│ • Feature highlights         │
│ • Quick tips                 │
│ • Support contact            │
└──────────┬───────────────────┘
           │
           ▼
┌──────────────────────────────┐
│ Frontend                     │
├──────────────────────────────┤
│ • Show success message       │
│ • Redirect to /onboarding   │
└──────────────────────────────┘
```

## Database Schema

### Firestore Collection: `users`

```json
{
  "id": "user_123",
  "name": "John Doe",
  "email": "john@example.com",
  "phone": "9876543210",
  "password": "hashed_password_here",  // Will be hashed in prod
  "investor_type": "beginner",
  "interests": [
    "Large Cap Stocks",
    "Mutual Funds"
  ],
  "is_verified": true,
  "created_at": "2026-02-03T10:30:00Z",
  "updated_at": "2026-02-03T10:30:00Z",
  "last_login": null,
  "email_verified_at": "2026-02-03T10:30:00Z"
}
```

### Redis: OTP Storage

```
Key: otp:{email}
Value: "123456"
TTL: 600 seconds (10 minutes)

Example:
Key: otp:john@example.com
Value: "123456"
TTL: 600
```

## Class & Function Breakdown

### OTPService (`backend/services/otp_service.py`)

```python
class OTPService:
    def __init__(self)
        # Initialize Redis client
        
    def _generate_otp() -> str
        # Generate random 6-digit code
        
    def _store_otp(key, otp, expiry_minutes) -> bool
        # Store in Redis with TTL
        
    def _get_otp(key) -> Optional[str]
        # Retrieve OTP from Redis
        
    def _delete_otp(key) -> bool
        # Delete after verification
        
    def generate_and_send_otp(email, phone) -> Tuple[bool, str]
        # Main: generate & send via email + SMS
        
    def _send_sms_otp(phone, otp) -> bool
        # Call MSG91 API
        
    def verify_otp(email, otp) -> Tuple[bool, str]
        # Verify & cleanup
        
    def is_otp_valid(email) -> bool
        # Check if OTP still exists
```

### EmailService (`backend/services/email_service.py`)

```python
class EmailService:
    def __init__(self)
        # Initialize SendGrid or SMTP
        
    def _init_sendgrid(self) -> None
        # Setup SendGrid client
        
    def _init_smtp(self) -> None
        # Setup SMTP config
        
    def send_otp_email(email, otp) -> bool
        # Send OTP with template
        
    def send_welcome_email(email, name) -> bool
        # Send welcome after registration
        
    def send_update_notification(email, title, msg, url) -> bool
        # Send update to users
        
    def _send_email(to_email, subject, html) -> bool
        # Internal: dispatch via provider
        
    def _send_via_sendgrid(...) -> bool
        # SendGrid implementation
        
    def _send_via_smtp(...) -> bool
        # SMTP implementation
```

### Auth Routes (`backend/routes/auth.py`)

```python
@router.post("/auth/send-otp")
async def send_otp(request: SendOTPRequest) -> OTPResponse
    # Validate & generate OTP

@router.post("/auth/verify-otp")
async def verify_otp(request: OTPVerificationRequest) -> OTPResponse
    # Verify OTP code

@router.post("/auth/register")
async def register(request: UserRegisterRequest) -> AuthResponse
    # Create user, send welcome email

@router.get("/auth/check-email/{email}")
async def check_email_availability(email: EmailStr)
    # Check if email available
```

## Error Handling

### OTP Errors

```
Error: OTP expired
→ Response: 400 Bad Request "OTP expired or invalid"

Error: Incorrect OTP
→ Response: 400 Bad Request "Incorrect OTP"

Error: Invalid phone format
→ Response: 400 Bad Request "Phone must be 10 digits"

Error: Email already registered
→ Response: 409 Conflict "Email already registered"
```

### Email Errors

```
Error: SendGrid API key missing
→ Logs warning, returns False
→ Email service unavailable

Error: SMTP connection failed
→ Logs error, falls back to other provider

Error: Invalid email format
→ Response: 422 Unprocessable Entity
```

## Security Flow

```
User Input
    ↓
Validation (Email, Phone format)
    ↓
Sanitization
    ↓
Database check (no duplicates)
    ↓
OTP Generation (random + secure)
    ↓
Redis storage (encrypted, TTL)
    ↓
Delivery (SendGrid + MSG91)
    ↓
Verification (exact match + TTL check)
    ↓
Cleanup (OTP deleted after use)
    ↓
User Creation (Firestore)
```

## Integration Points

### Frontend ↔ Backend

```
Browser (Next.js/React)
    ↓
HTTP/REST API (FastAPI)
    ├─ /auth/send-otp
    ├─ /auth/verify-otp
    ├─ /auth/register
    └─ /auth/check-email/{email}
    ↓
Backend Services
    ├─ OTP Service
    ├─ Email Service
    ├─ Firestore Service
    └─ User Models
```

### Backend ↔ External Services

```
FastAPI Backend
    ├─ SendGrid API (HTTPS)
    │   └─ Send emails
    ├─ MSG91 API (HTTPS)
    │   └─ Send SMS
    ├─ Redis
    │   └─ Store OTP (with TTL)
    └─ Firestore
        └─ Store user data
```

## Deployment Architecture

```
┌──────────────────────────────────────────────────┐
│         Production Environment                  │
├──────────────────────────────────────────────────┤
│                                                  │
│  ┌─────────────────────────────────────────┐    │
│  │ Frontend (Vercel/Netlify)              │    │
│  │ • Next.js app                          │    │
│  │ • TLS/HTTPS enabled                    │    │
│  └──────────────┬──────────────────────────┘    │
│                 │                                │
│                 ▼                                │
│  ┌─────────────────────────────────────────┐    │
│  │ Backend (Heroku/AWS/GCP)                │    │
│  │ • FastAPI server                        │    │
│  │ • TLS/HTTPS enabled                     │    │
│  │ • Environment variables (.env)          │    │
│  └──────────────┬──────────────────────────┘    │
│                 │                                │
│  ┌──────────────┴───────────┬─────────────────┐ │
│  │                          │                 │ │
│  ▼                          ▼                 ▼ │
│  SendGrid               MSG91              Firebase
│  (Email API)            (SMS API)          (DB)
│                                                  │
│  ┌────────────────────────────────────────────┐ │
│  │ Redis Cloud (OTP storage)                │ │
│  └────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────┘
```

## Performance Metrics

### Expected Response Times

```
Send OTP:       200-500ms (depends on email/SMS API)
Verify OTP:     50-100ms (local Redis check)
Register:       300-1000ms (Firestore write + email send)
Check Email:    100-200ms (Firestore query)
```

### Load Capacity

- **SendGrid**: 30 msgs/second (free tier: 100/day)
- **MSG91**: Limited by credits
- **Redis**: 10k+ ops/second
- **Firestore**: 60k writes/minute (with indexing)

## Monitoring & Logging

```
Metrics to Track:
├─ OTP generation success rate
├─ OTP delivery rate (email + SMS)
├─ OTP verification success rate
├─ Registration completion rate
├─ Email open rate
├─ API response times
└─ Error rates

Logs to Monitor:
├─ OTP generation/verification
├─ Email send success/failure
├─ SMS delivery status
├─ User creation status
├─ API errors
└─ Service health checks
```

---

This architecture enables secure, reliable user registration with multi-channel OTP verification and personalized email communication.

