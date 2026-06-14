# OTP & Email User Journey

## Complete User Experience Flow

```
┌─────────────────────────────────────────────────────────────────────┐
│                   CLARITY USER REGISTRATION JOURNEY                 │
└─────────────────────────────────────────────────────────────────────┘

[TIME: T0]
┌──────────────────────────────────────────────────────────────────┐
│ User lands on https://clarity.ai/register                        │
│                                                                  │
│ ┌────────────────────────────────────────────────────────────┐ │
│ │          ╔═══════════════════════════════════╗              │ │
│ │          ║  CREATE YOUR ACCOUNT              ║              │ │
│ │          ║  Start your journey to smarter    ║              │ │
│ │          ║  market insights                  ║              │ │
│ │          ╚═══════════════════════════════════╝              │ │
│ │                                                              │ │
│ │  📧 Email address                                           │ │
│ │  ┌──────────────────────────────────────────┐              │ │
│ │  │ user@example.com                         │              │ │
│ │  └──────────────────────────────────────────┘              │ │
│ │                                                              │ │
│ │  📱 Phone number (India)                                   │ │
│ │  ┌───┐ ┌─────────────────────────────────┐                │ │
│ │  │+91│ │ 9876543210                      │                │ │
│ │  └───┘ └─────────────────────────────────┘                │ │
│ │  We'll send OTP to this number                            │ │
│ │                                                              │ │
│ │              ┌──────────────────┐                          │ │
│ │              │   SEND OTP  →    │                          │ │
│ │              └──────────────────┘                          │ │
│ │                                                              │ │
│ └────────────────────────────────────────────────────────────┘ │
│                                                                  │
│ Progress: ■ ■ ■ ░ ░ ░ ░ ░ ░ ░                                   │
└──────────────────────────────────────────────────────────────────┘

                         ⏱️ <1 second

[T1] Backend Processes OTP Request
┌──────────────────────────────────────────────────────────────────┐
│ ✓ Validate email format (RFC 5322)                              │
│ ✓ Validate phone format (10 digits)                             │
│ ✓ Check email not already registered                            │
│ ✓ Generate random 6-digit OTP                                   │
│ ✓ Store in Redis (key: otp:user@example.com)                    │
│ ✓ Set 10-minute expiry                                          │
└──────────────────────────────────────────────────────────────────┘

                    ⏱️ 200-500ms (network + processing)

[T1+200ms] OTP Delivery Begins
┌─────────────────────────────────────┬──────────────────────────────┐
│ EMAIL (SendGrid)                    │ SMS (MSG91)                   │
├─────────────────────────────────────┼──────────────────────────────┤
│ To: user@example.com                │ To: +91-9876543210           │
│ From: noreply@clarity.ai            │                              │
│                                     │                              │
│ Subject: Your Clarity OTP           │ Message:                     │
│                                     │ "Your Clarity OTP is        │
│ [Beautiful HTML Email]              │ 123456. Valid for           │
│ ╔═══════════════════════════╗       │ 10 minutes."               │
│ ║  Your OTP is:             ║       │                              │
│ ║                           ║       │ [Delivered via HTTP]         │
│ ║     123456                ║       │                              │
│ ║                           ║       │ Status: ✓ Confirmed         │
│ ║ Expires: 10 minutes       ║       │                              │
│ ║                           ║       │                              │
│ ║ Never share this OTP      ║       │                              │
│ ╚═══════════════════════════╝       │                              │
│                                     │                              │
│ [Support Link] [Privacy Policy]     │                              │
└─────────────────────────────────────┴──────────────────────────────┘

                    ⏱️ 500ms-2s (both channels)

[T1+2s] Frontend Shows Success
┌──────────────────────────────────────────────────────────────────┐
│                                                                  │
│                    ✅ OTP SENT!                                 │
│                                                                  │
│  OTP has been sent to your email and phone number.              │
│  Check your inbox and SMS for the 6-digit code.                 │
│                                                                  │
│         Check spam/promotions folder if not found               │
│                                                                  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  STEP 2: VERIFY YOUR OTP                                │  │
│  │                                                          │  │
│  │  ┌──────────────────────────────┐                       │  │
│  │  │ 1 2 3 4 5 6  (Enter code)    │                       │  │
│  │  └──────────────────────────────┘                       │  │
│  │                                                          │  │
│  │  Check your email and SMS for the code               │  │
│  │                                                          │  │
│  │              ┌──────────────────┐                       │  │
│  │              │  VERIFY OTP  →   │                       │  │
│  │              └──────────────────┘                       │  │
│  │                                                          │  │
│  │  [← BACK]  Didn't receive? Send again                  │  │
│  └──────────────────────────────────────────────────────────┘  │
│                                                                  │
│ Progress: ■ ■ ░ ░ ░ ░ ░ ░ ░ ░                                   │
└──────────────────────────────────────────────────────────────────┘

[PARALLEL: T1+500ms]
┌─────────────────────────────────────┬──────────────────────────────┐
│ EMAIL INBOX                         │ SMS RECEIVED                  │
├─────────────────────────────────────┼──────────────────────────────┤
│ [New Mail]                          │ [New Message]                │
│                                     │                              │
│ From: Clarity <noreply@clarity.ai> │ From: Clarity (MSG91)        │
│ Subject: Your Clarity OTP           │ Text: Your Clarity OTP is    │
│ Date: Just now                      │ 123456. Valid for 10 mins.   │
│                                     │ Date: Just now               │
│ 1. Your Clarity OTP                 │                              │
│    ┌───────────────────┐            │ [Tap to copy: 123456]       │
│    │      123456       │            │                              │
│    └───────────────────┘            │                              │
│    Valid for 10 minutes             │                              │
│                                     │                              │
│ 2. Security Notice:                 │                              │
│    Never share this OTP.            │                              │
│    Clarity will never ask for it.   │                              │
│                                     │                              │
│ [View in browser]                   │                              │
│ [Forward] [Reply] [Spam]            │                              │
└─────────────────────────────────────┴──────────────────────────────┘

[T2] User Opens Email, Sees OTP: 123456
[T2+30s] User Enters OTP in Browser

┌──────────────────────────────────────────────────────────────────┐
│  ┌──────────────────────────────────────────────────────────┐   │
│  │  STEP 2: VERIFY YOUR OTP                                │   │
│  │                                                          │   │
│  │  ┌──────────────────────────────┐                       │   │
│  │  │ 1 2 3 4 5 6 (User enters)    │                       │   │
│  │  └──────────────────────────────┘                       │   │
│  │                                                          │   │
│  │  Check your email and SMS for the code               │   │
│  │                                                          │   │
│  │              ┌──────────────────────┐                   │   │
│  │              │  VERIFY OTP  →       │ [Loading]        │   │
│  │              └──────────────────────┘                   │   │
│  │                                                          │   │
│  │  [← BACK]  Didn't receive? Send again                  │   │
│  └──────────────────────────────────────────────────────────┘   │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘

                    ⏱️ 50-100ms (Redis check)

[T3] OTP Verified ✓
┌──────────────────────────────────────────────────────────────────┐
│                                                                  │
│              ✅ OTP VERIFIED!                                   │
│                                                                  │
│  Continue with your registration                                │
│                                                                  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  STEP 3: COMPLETE YOUR PROFILE                          │  │
│  │                                                          │  │
│  │  Full name                                              │  │
│  │  ┌──────────────────────────────┐                       │  │
│  │  │ John Doe                     │                       │  │
│  │  └──────────────────────────────┘                       │  │
│  │                                                          │  │
│  │  Password (min 8 characters)                            │  │
│  │  ┌──────────────────────────────┐                       │  │
│  │  │ ••••••••••••••••••           │                       │  │
│  │  └──────────────────────────────┘                       │  │
│  │                                                          │  │
│  │  Confirm password                                       │  │
│  │  ┌──────────────────────────────┐                       │  │
│  │  │ ••••••••••••••••••           │                       │  │
│  │  └──────────────────────────────┘                       │  │
│  │                                                          │  │
│  │  Experience level                                       │  │
│  │  ┌───────────────────────────────────────────────┐      │  │
│  │  │ ◉ Beginner      (New to investing)            │      │  │
│  │  │ ○ Intermediate  (Some experience)             │      │  │
│  │  │ ○ Advanced      (Experienced investor)         │      │  │
│  │  │ ○ Professional  (Finance professional)        │      │  │
│  │  └───────────────────────────────────────────────┘      │  │
│  │                                                          │  │
│  │              ┌──────────────────┐                       │  │
│  │              │   NEXT  →        │                       │  │
│  │              └──────────────────┘                       │  │
│  │                                                          │  │
│  │  [← BACK]                                              │  │
│  └──────────────────────────────────────────────────────────┘  │
│                                                                  │
│ Progress: ■ ■ ■ ░ ░ ░ ░ ░ ░ ░                                   │
└──────────────────────────────────────────────────────────────────┘

[T4] User Selects Investor Type & Fills Password

┌──────────────────────────────────────────────────────────────────┐
│  ┌──────────────────────────────────────────────────────────┐   │
│  │  STEP 4: SELECT YOUR INTERESTS                          │   │
│  │                                                          │   │
│  │  Select topics to personalize your feed                │   │
│  │                                                          │   │
│  │  [✓ Large Cap Stocks] [Mutual Funds] [ETFs]            │   │
│  │  [Small Cap Stocks] [✓ IPOs] [Commodities] [Forex]     │   │
│  │                                                          │   │
│  │                                                          │   │
│  │              ┌────────────────────────┐                 │   │
│  │              │  COMPLETE SETUP  →     │ [Loading]      │   │
│  │              └────────────────────────┘                 │   │
│  │                                                          │   │
│  │  [← BACK]                                              │   │
│  └──────────────────────────────────────────────────────────┘   │
│                                                                  │
│ Progress: ■ ■ ■ ■ ░ ░ ░ ░ ░ ░                                   │
└──────────────────────────────────────────────────────────────────┘

[T5] User Completes Registration

Backend Processing:
┌──────────────────────────────────────────────────────────────────┐
│ ✓ Validate all inputs                                           │
│ ✓ Check passwords match                                         │
│ ✓ Check email verified (OTP confirmed)                          │
│ ✓ Create user document in Firestore:                            │
│   {                                                              │
│     "id": "user_abc123",                                        │
│     "name": "John Doe",                                         │
│     "email": "user@example.com",                                │
│     "phone": "9876543210",                                      │
│     "investor_type": "beginner",                                │
│     "interests": ["Large Cap Stocks", "IPOs"],                  │
│     "is_verified": true,                                        │
│     "created_at": "2026-02-03T10:30:00Z"                       │
│   }                                                              │
│ ✓ Trigger welcome email                                        │
└──────────────────────────────────────────────────────────────────┘

                    ⏱️ 300-1000ms (Firestore write + email)

[T5+500ms] Welcome Email Sent
┌──────────────────────────────────────────────────────────────────┐
│ EMAIL: Welcome to Clarity!                                      │
│                                                                  │
│ ┌──────────────────────────────────────────────────────────┐   │
│ │              ╔════════════════════════╗                 │   │
│ │              ║  Welcome to Clarity!  ║                 │   │
│ │              ║  John Doe! 🎉         ║                 │   │
│ │              ╚════════════════════════╝                 │   │
│ │                                                          │   │
│ │  Your AI-powered market intelligence journey           │   │
│ │  starts now                                            │   │
│ │                                                          │   │
│ │  What you can do now:                                  │   │
│ │  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━      │   │
│ │                                                          │   │
│ │  🤖 Ask AI Questions                                   │   │
│ │     Get instant, AI-powered insights about the         │   │
│ │     Indian stock market                                │   │
│ │                                                          │   │
│ │  📊 Track Your Portfolio                               │   │
│ │     Monitor your investments with real-time data       │   │
│ │     from NSE & BSE                                     │   │
│ │                                                          │   │
│ │  🧠 Learn & Grow                                       │   │
│ │     Improve your financial knowledge with              │   │
│ │     educational explanations                           │   │
│ │                                                          │   │
│ │  👥 Join the Community                                 │   │
│ │     Connect with other investors and share insights    │   │
│ │                                                          │   │
│ │              ┌──────────────────┐                       │   │
│ │              │ GET STARTED →    │                       │   │
│ │              └──────────────────┘                       │   │
│ │                                                          │   │
│ │  💡 Pro Tips:                                          │   │
│ │  ✓ Our AI explains market events in simple terms      │   │
│ │  ✓ We focus on education, not trading advice          │   │
│ │  ✓ All insights are India-specific                    │   │
│ │  ✓ Check out our "Learn" section for beginner guides  │   │
│ │                                                          │   │
│ │  Questions? support@clarity.ai                         │   │
│ │                                                          │   │
│ │  © 2026 Clarity | Privacy Policy | Terms of Service   │   │
│ └──────────────────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────────────────┘

[T5+1000ms] Frontend Shows Success & Redirects
┌──────────────────────────────────────────────────────────────────┐
│                                                                  │
│                  🎉 WELCOME TO CLARITY! 🎉                      │
│                                                                  │
│              Redirecting to onboarding in 3s...                 │
│                                                                  │
│  Your account has been created successfully!                    │
│  Check your email for a welcome message.                        │
│                                                                  │
│  Account Details:                                               │
│  • Name: John Doe                                               │
│  • Email: user@example.com                                      │
│  • Investor Type: Beginner                                      │
│  • Interests: Large Cap Stocks, IPOs                            │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘

[T6] Redirect Complete - Onboarding Begins

User is now at /onboarding with:
✓ Account created
✓ Email verified
✓ Welcome email received
✓ Profile set up
✓ Interests configured
```

## Timeline Summary

```
T0 ─────────────────────────── User starts registration
    ↓
    └─ <1s ────────────────── Form loaded & visible

T0.5 ─────────────────────── User enters email & phone, clicks "Send OTP"
    ↓
    └─ <1s ────────────────── Validation complete

T1 ───────────────────────── OTP generated & stored (Redis)
    ├─ 200-500ms ────────────── SendGrid processes email
    ├─ 200-500ms ────────────── MSG91 sends SMS
    └─ <1s ────────────────── Frontend shows success

T1.5 to T4 ─────────────── User checks email/SMS, enters OTP (5-60 sec)
    ↓
    └─ 30-60s ─────────────── User reads both email and SMS

T4 ─────────────────────────── User enters OTP, clicks "Verify"
    ↓
    └─ 50-100ms ────────────── Redis verification complete

T4.5 ────────────────────── User fills profile (name, password, type)
    ↓
    └─ 30-60s ─────────────── User entering data

T5 ──────────────────────────── User selects interests, clicks "Complete"
    ├─ 50-100ms ────────────── Form validation
    ├─ 100-200ms ───────────── Firestore write
    ├─ 100-200ms ───────────── SendGrid welcome email
    └─ <1s ────────────────── Frontend shows success & redirects

T5.5 ────────────────────── Welcome email delivered
    ↓
    └─ Welcome email in user's inbox

T6 ──────────────────────────── User at /onboarding
    ↓ 
    └─ Registration complete! ✓
```

## Parallel Process: Email & SMS Delivery

While user is filling out profile (Step 3-4), the system is:
1. Storing user preferences
2. Logging registration event
3. Preparing welcome email
4. Getting ready for next steps

When user completes registration:
1. User document created in Firestore
2. Welcome email triggered immediately
3. Both emails exist side-by-side:
   - ✉️ OTP Email (from Step 1)
   - 💌 Welcome Email (from Step 5)

## User Experience Highlights

### Email Experience
- **Instant Delivery** - Usually arrives in <1 second
- **Professional Design** - HTML, not plain text
- **Mobile Responsive** - Looks great on any device
- **Clear Call-to-Action** - Prominent buttons
- **Security Focused** - Warnings about sharing OTP
- **Branded** - Clarity logo and colors

### SMS Experience
- **Real-time** - Arrives instantly
- **Direct** - Right to phone lock screen
- **Secure** - Shows expiry time
- **Concise** - All info in one message
- **Searchable** - User can tap to copy OTP

### Overall Experience
- **Fast** - Total time: 5-10 minutes (mostly user waiting time)
- **Intuitive** - Clear step-by-step process
- **Secure** - Dual verification (email + SMS)
- **Professional** - Beautiful UI and emails
- **Reliable** - Multiple delivery channels

## Success Indicators

```
✅ OTP Sent
   - Email delivered
   - SMS delivered
   - Stored in Redis with 10-min TTL

✅ OTP Verified
   - Code matches
   - Not expired
   - Automatically deleted

✅ Account Created
   - User document in Firestore
   - All data saved
   - Status: verified

✅ Welcome Email Sent
   - Email queued by SendGrid
   - Usually delivered <1 min
   - Personalized with name

✅ User Onboarded
   - Redirected to next step
   - Account ready to use
   - Can start using Clarity
```

---

This journey represents the complete, end-to-end user experience from visiting the registration page to having a fully verified, personalized account ready to use Clarity!

