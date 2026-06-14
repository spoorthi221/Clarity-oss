# OTP & Email Setup Guide - Clarity

## Overview

This guide covers the complete setup of OTP (One-Time Password) verification and email notifications for Clarity. The system sends OTPs via both email and SMS (MSG91), and sends welcome emails + important update notifications.

## Features Implemented

### 1. OTP Generation & Verification
- 6-digit OTP generation
- Configurable expiry (default: 10 minutes)
- Redis-backed storage (with in-memory fallback)
- Support for email + SMS delivery

### 2. Email Service
- Multi-provider support (SendGrid or SMTP)
- Beautiful HTML email templates
- OTP emails
- Welcome emails
- Update notification emails

### 3. SMS Service
- MSG91 integration for SMS OTP delivery
- Indian phone number validation
- Async delivery

### 4. Registration Flow
- Email verification via OTP
- Phone number verification via OTP
- User profile completion
- Welcome email on successful registration

## Environment Configuration

### Add to `.env`

```bash
# Email Configuration
EMAIL_PROVIDER=sendgrid  # or 'smtp'
SENDGRID_API_KEY=your_sendgrid_api_key_here
SENDER_EMAIL=noreply@clarity.ai
SENDER_NAME=Clarity

# For SMTP (if using SMTP instead of SendGrid)
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=your_email@gmail.com
SMTP_PASSWORD=your_app_password

# MSG91 SMS Configuration
MSG91_API_KEY=your_msg91_api_key_here
MSG91_ROUTE=4  # Transactional route

# OTP Configuration
OTP_EXPIRY_MINUTES=10
OTP_LENGTH=6

# Redis (for OTP storage)
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_DB=0
```

## Installation

### 1. Install Dependencies

```bash
cd backend
pip install -r requirements.txt
```

New dependencies added:
- `python-jose[cryptography]` - For JWT tokens (future use)
- `email-validator` - Email validation
- `sendgrid` - SendGrid email service
- `twilio` - SMS service (optional)

### 2. Setup SendGrid (Recommended)

1. Create a SendGrid account: https://sendgrid.com
2. Verify your sender email
3. Create an API key
4. Add to `.env` as `SENDGRID_API_KEY`

**Advantages:**
- Free tier: 100 emails/day
- High deliverability
- Excellent analytics
- Easy setup

### 3. Setup MSG91 for SMS

1. Create MSG91 account: https://msg91.com
2. Get your API key from dashboard
3. Add to `.env` as `MSG91_API_KEY`
4. Ensure your Indian phone number is verified

**Advantages:**
- SMS delivery to Indian numbers
- Pay per SMS model
- Real-time delivery
- High success rate in India

### 4. Setup Redis (Optional but Recommended)

For production, use Redis for OTP storage instead of in-memory:

```bash
# Using Docker
docker run -d -p 6379:6379 redis:latest

# Or install locally
brew install redis  # macOS
sudo apt-get install redis-server  # Linux
```

## API Endpoints

### 1. Send OTP

**POST** `/auth/send-otp`

Sends OTP to email and phone number.

```json
{
  "email": "user@example.com",
  "phone": "9876543210"
}
```

**Response:**
```json
{
  "success": true,
  "message": "OTP sent to your email and phone number",
  "otp_valid_until": "2026-02-03T10:50:00Z"
}
```

### 2. Verify OTP

**POST** `/auth/verify-otp`

Verifies the OTP entered by user.

```json
{
  "email": "user@example.com",
  "otp": "123456"
}
```

**Response:**
```json
{
  "success": true,
  "message": "OTP verified successfully"
}
```

### 3. Complete Registration

**POST** `/auth/register`

Creates user account after OTP verification.

```json
{
  "name": "John Doe",
  "email": "john@example.com",
  "phone": "9876543210",
  "password": "SecurePassword123",
  "confirm_password": "SecurePassword123",
  "investor_type": "beginner",
  "interests": ["Large Cap Stocks", "Mutual Funds"]
}
```

**Response:**
```json
{
  "success": true,
  "message": "Registration successful! Welcome to Clarity 🎉",
  "user": {
    "id": "user_123",
    "name": "John Doe",
    "email": "john@example.com",
    "phone": "9876543210",
    "investor_type": "beginner",
    "interests": ["Large Cap Stocks", "Mutual Funds"],
    "created_at": "2026-02-03T10:30:00Z",
    "is_verified": true
  },
  "token": null
}
```

### 4. Check Email Availability

**GET** `/auth/check-email/{email}`

Checks if email is already registered.

## Frontend Integration

### Registration Flow

The new registration page (`frontend/app/register/page.tsx`) implements a 4-step process:

1. **Step 1: Email & Phone** - User enters email and phone number, triggers OTP send
2. **Step 1b: OTP Verification** - User enters 6-digit OTP from email/SMS
3. **Step 2: Profile Info** - User enters name, password, and investor type
4. **Step 3: Interests** - User selects investment interests

### Environment Variable

Add to `.env.local` (or configure in your deployment):

```bash
NEXT_PUBLIC_API_URL=http://localhost:8000
```

## Email Templates

### OTP Email
- Beautiful branded template
- Displays 6-digit OTP prominently
- Security warnings
- Expiry information
- Professional branding

### Welcome Email
- Personalized greeting
- Overview of features
- Quick start guide
- Pro tips
- Support contact

### Update Notification Email
- Flexible title and message
- Optional action button
- Professional formatting
- Branded footer

## Security Considerations

### For Production

1. **Hash Passwords**: Current implementation stores plain passwords. Implement bcrypt hashing:
```python
from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
hashed_password = pwd_context.hash(password)
```

2. **JWT Tokens**: Implement JWT for authentication:
```python
from datetime import datetime, timedelta
from jose import JWTError, jwt

SECRET_KEY = "your-secret-key"
ALGORITHM = "HS256"

def create_access_token(data: dict, expires_delta: timedelta = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(hours=24)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt
```

3. **Rate Limiting**: Implement to prevent OTP brute force:
```python
from fastapi_limiter import FastAPILimiter
from fastapi_limiter.util import get_remote_address

@app.post("/auth/verify-otp")
@limiter.limit("3/minute")
async def verify_otp(request: OTPVerificationRequest, request_obj: Request):
    # Verification logic
```

4. **HTTPS Only**: In production, ensure all endpoints use HTTPS

5. **Secrets Management**: Use environment variables or secret management services (AWS Secrets Manager, etc.)

## Customization

### Change OTP Length

In `config.py`:
```python
OTP_LENGTH=8  # Instead of 6
```

### Change OTP Expiry

In `config.py`:
```python
OTP_EXPIRY_MINUTES=5  # Shorter expiry
```

### Customize Email Templates

Edit templates in `services/email_service.py`:
- `send_otp_email()` - OTP email
- `send_welcome_email()` - Welcome email
- `send_update_notification()` - Update emails

## Troubleshooting

### OTP Not Received via Email

1. Check `SENDGRID_API_KEY` is set correctly
2. Verify sender email domain in SendGrid
3. Check spam/promotions folder
4. Verify email in `SENDER_EMAIL`

### OTP Not Received via SMS

1. Verify `MSG91_API_KEY` is correct
2. Check phone number format (should be 10 digits without +91)
3. Ensure your MSG91 account has credits
4. Verify phone number is registered in MSG91

### Redis Connection Issues

1. Check Redis is running: `redis-cli ping` should return "PONG"
2. Verify `REDIS_HOST` and `REDIS_PORT` in `.env`
3. Falls back to in-memory storage automatically if Redis unavailable

### Registration Fails

1. Check all required fields are provided
2. Verify OTP was verified before registration
3. Check email is not already registered
4. Verify password meets requirements (min 8 chars)

## Testing

### Manual Testing with cURL

```bash
# 1. Send OTP
curl -X POST http://localhost:8000/auth/send-otp \
  -H "Content-Type: application/json" \
  -d '{
    "email": "test@example.com",
    "phone": "9876543210"
  }'

# 2. Verify OTP (use code from email/SMS)
curl -X POST http://localhost:8000/auth/verify-otp \
  -H "Content-Type: application/json" \
  -d '{
    "email": "test@example.com",
    "otp": "123456"
  }'

# 3. Register
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Test User",
    "email": "test@example.com",
    "phone": "9876543210",
    "password": "SecurePassword123",
    "confirm_password": "SecurePassword123",
    "investor_type": "beginner",
    "interests": ["Large Cap Stocks"]
  }'
```

## Files Modified/Created

### Backend
- ✅ `backend/config.py` - Added email and OTP config
- ✅ `backend/services/otp_service.py` - OTP generation & verification
- ✅ `backend/services/email_service.py` - Email sending service
- ✅ `backend/models/user.py` - User data models
- ✅ `backend/routes/auth.py` - Authentication endpoints
- ✅ `backend/services/firestore_service.py` - Added user management
- ✅ `backend/main.py` - Registered auth router
- ✅ `backend/requirements.txt` - Added dependencies

### Frontend
- ✅ `frontend/app/register/page.tsx` - Updated registration flow

## Next Steps

1. **JWT Authentication**: Add JWT tokens to responses
2. **Password Hashing**: Implement bcrypt for password storage
3. **Rate Limiting**: Add rate limiting to prevent abuse
4. **Email Preferences**: Let users manage notification preferences
5. **SMS Gateway Backup**: Add secondary SMS provider as fallback
6. **Analytics**: Track OTP success/failure rates

## Support

For issues or questions:
- Check the troubleshooting section above
- Review service logs for detailed error messages
- Test endpoints with provided cURL examples
- Verify all environment variables are set correctly

