# 🚀 IMMEDIATE ACTION PLAN: Start This Week
## Your First 2 Weeks (Product-First Strategy)

---

## 📋 THIS WEEK (Feb 17-21): Validation + Design

### Day 1 (Monday): Validate the Idea
**Time: 2 hours**

**Call/Message 5 traders/investors:**
```
"Hi, quick question. Do you check market news first thing in the morning?
Would a 30-second AI-written summary of yesterday + today's risks be useful?"

Track responses:
☐ YES, definitely use it
☐ Maybe, if it's really good
☐ No, too much noise
```

**If 3+ say YES → Commit to build Morning Brief**
**If mixed → Do Sector Wins instead (easier feature)**

### Day 1 Afternoon: Competitive Audit
**Time: 1 hour**

Open these in browser tabs, take 10-min notes on each:
- Moneycontrol Pro app (UI/UX, does it have morning briefing?)
- Finviz Elite (market snapshots)
- Yahoo Finance India (layout)
- Kite by Zerodha (mobile UX)
- ET Markets app (news + market combo)

**Steal these ideas:**
- What feels fast/slow?
- What makes you want to open it daily?
- What's cluttered?

### Day 2-3 (Tue-Wed): Design Sprint

**No code. Just Figma.**

Open Figma. Create 3 mockups:

**Mockup 1: Email Version** (15 min)
```
Subject: "☀️ Morning Brief: Sensex +0.5%, Watch Maruti earnings"

Body:
─────────────────────────────
YESTERDAY
Sensex: +0.5% (58,234)
Nifty: -0.2% (17,685)

TOP MOVERS
🟢 RELIANCE +2.1%
🟢 HDFC +1.8%
🔴 INFY -1.2%

CLARITY: WATCH TODAY
"Maruti earnings today. Street expects margin expansion. 
Auto sector watch 👀"

[View Analysis] [Settings] [Unsubscribe]
─────────────────────────────
```

**Mockup 2: In-App View** (15 min)
```
[Screenshot layout from PRODUCT_FIRST_ROADMAP.md]
```

**Mockup 3: Mobile Card** (15 min)
```
┌─────────────────────────────┐
│ ☀️  MORNING BRIEF            │
│ Friday, Feb 16              │
├─────────────────────────────┤
│ Sensex +0.5%               │
│ Nifty  -0.2%               │
├─────────────────────────────┤
│ 🟢 RELIANCE +2.1%           │
│ 🟢 HDFC +1.8%              │
│ 🔴 INFY -1.2%              │
├─────────────────────────────┤
│ Maruti earnings today.      │
│ Watch for margin guidance.  │
│ [Learn] [Alert]             │
└─────────────────────────────┘
```

Share with 2 beta users → Get feedback → Iterate

### Day 4-5 (Thu-Fri): Technical Spike

**Question: Can you build this in 4 weeks?**

**Time: 2 hours**

Run these experiments:

#### Experiment 1: Get Yesterday's Market Data
```bash
# Can you fetch NSE Sensex/Nifty yesterday's close?
# Try: yfinance, manual NSE CSV, or your existing data

import yfinance as yf
nifty = yf.download('^NSEI', period='5d')  # ← Takes 10 sec
sensex = yf.download('^BSESN', period='5d')

# Expected output: DataFrame with OHLCV data
# If this works in <1 second, you can ship fast.
```

#### Experiment 2: Format Data for Prompt
```python
# Can you convert market data into text for Claude?

market_summary = {
    'date': 'Feb 15, 2026',
    'sensex': {'close': 58234, 'change': +0.5},
    'nifty': {'close': 17685, 'change': -0.2},
    'top_gainers': [
        ('RELIANCE', +2.1),
        ('HDFC', +1.8),
    ],
    'top_losers': [
        ('INFY', -1.2),
    ]
}

# Convert to readable text ✓
# This should take <5 min to code
```

#### Experiment 3: Call Claude to Generate Brief
```python
from anthropic import Anthropic

prompt = f"""
You are a morning market briefing writer. 
Summarize this market data in 2-3 sentences for retail investors.

Market Data:
{market_summary}

Output: Brief, punchy, actionable. Use ₹.
"""

response = anthropic.message(prompt)
print(response)  # ← Should be 30-50 words
```

**Exit Criteria:**
- ✅ You can fetch market data in <1 sec
- ✅ You can format it in <30 sec
- ✅ You can call Claude in <5 sec
- ✅ Total response time: <10 sec

If all 4 work → **You're ready to build. Commit.**

---

## 🏗️ NEXT WEEK (Feb 24-28): Build Phase 1

### Week 2 Goal: Working API

**By Friday 5pm, this endpoint works:**

```
GET /api/morning-brief

Response:
{
  "date": "2026-02-20",
  "market_yesterday": {
    "sensex": {"value": 58234, "change": 0.5},
    "nifty": {"value": 17685, "change": -0.2}
  },
  "top_gainers": [...],
  "top_losers": [...],
  "clarity_brief": "Maruti earnings today. Street expects margin expansion...",
  "today_risks": ["Earnings", "RBI policy"]
}
```

### Day 1: Project Setup
```bash
# Create new file structure

/backend/services/market_snapshot.py
└─ class MarketSnapshot
   └─ get_yesterday_summary()
   └─ get_today_calendar()
   └─ generate_brief()

/backend/agent/prompts/morning_brief.py
└─ MORNING_BRIEF_PROMPT (system prompt)

/backend/routes/morning_brief.py  (already scaffolded, update it)
└─ GET /api/morning-brief
```

### Day 2-3: Data Layer
**Files to write:**

`/backend/services/market_snapshot.py` (100 lines)
```python
import yfinance as yf
from datetime import datetime, timedelta

class MarketSnapshot:
    
    def get_yesterday_summary(self):
        """Fetch yesterday's market summary"""
        
        # Get yesterday's data
        nifty = yf.download('^NSEI', period='1d', progress=False)
        sensex = yf.download('^BSESN', period='1d', progress=False)
        
        # Calculate changes
        nifty_close = nifty['Close'].iloc[-1]
        nifty_prev = nifty['Close'].iloc[-2] if len(nifty) > 1 else nifty_close
        nifty_change = ((nifty_close - nifty_prev) / nifty_prev) * 100
        
        # Same for Sensex...
        
        return {
            'sensex': {'value': round(sensex_close, 2), 'change': round(sensex_change, 2)},
            'nifty': {'value': round(nifty_close, 2), 'change': round(nifty_change, 2)},
            'timestamp': datetime.now().isoformat()
        }
    
    def get_today_calendar(self):
        """Get today's earnings + macro events"""
        
        # Hardcode for now, scrape later
        calendar = {
            'earnings': [
                {'company': 'MARUTI', 'time': '6:30pm', 'expectation': 'margin expansion'},
                # Add more...
            ],
            'macro': [
                {'event': 'RBI Policy', 'time': '2pm', 'impact': 'high'},
            ]
        }
        
        return calendar
```

### Day 4: Prompt Integration
**File**: `/backend/agent/prompts/morning_brief.py`

```python
MORNING_BRIEF_PROMPT = """
You are Clarity's morning briefing writer.

Given:
- Yesterday's Sensex/Nifty moves
- Top gainers and losers
- Today's calendar (earnings, macro events)

Write a 2-3 sentence morning brief for Indian retail investors.

REQUIREMENTS:
1. Start with yesterday's sentiment ("Rally", "Correction", "Sideways")
2. Highlight biggest mover + reason
3. Flag today's main risk or opportunity
4. Use ₹, reference NSE/BSE
5. No jargon; simple language

TONE: Like a smart friend at morning chai.

OUTPUT: Exactly 2-3 sentences. Nothing more.
"""
```

### Day 5: API Endpoint
**File**: `/backend/routes/morning_brief.py` (update existing)

```python
from fastapi import APIRouter
from services.market_snapshot import MarketSnapshot
from agent.prompts.morning_brief import MORNING_BRIEF_PROMPT
from anthropic import Anthropic

router = APIRouter(prefix="/api", tags=["morning_brief"])
snapshot = MarketSnapshot()
client = Anthropic()

@router.get("/morning-brief")
async def get_morning_brief():
    """
    Return today's morning brief: yesterday's summary + today's risks
    """
    
    # Get data
    yesterday = snapshot.get_yesterday_summary()
    today = snapshot.get_today_calendar()
    
    # Format for Claude
    market_text = f"""
    Yesterday:
    - Sensex: {yesterday['sensex']['value']} ({yesterday['sensex']['change']:+.1f}%)
    - Nifty: {yesterday['nifty']['value']} ({yesterday['nifty']['change']:+.1f}%)
    
    Today:
    - Earnings: {', '.join([e['company'] for e in today['earnings']])}
    - Macro: {', '.join([m['event'] for m in today['macro']])}
    """
    
    # Call Claude
    message = client.messages.create(
        model="claude-3-5-sonnet-20241022",
        max_tokens=100,
        system=MORNING_BRIEF_PROMPT,
        messages=[{"role": "user", "content": market_text}]
    )
    
    brief_text = message.content[0].text
    
    return {
        "date": datetime.now().date().isoformat(),
        "market_yesterday": yesterday,
        "today_calendar": today,
        "clarity_brief": brief_text,
        "timestamp": datetime.now().isoformat()
    }
```

### Test It
```bash
curl http://localhost:8000/api/morning-brief

# Expected output:
{
  "clarity_brief": "Yesterday was a mixed day—Sensex up 0.5%, Nifty flat. 
                    Watch Maruti earnings today for auto sector cues. 
                    RBI policy at 2pm could move rates.",
  ...
}
```

**If this works by Friday → You have Phase 1 MVP. Ship it.**

---

## 📧 WEEK 3: Email Delivery (Mar 3-7)

### Goal: Send morning brief daily at 8am IST

**Files:**

`/backend/services/email_scheduler.py`
```python
from datetime import datetime
import pytz
from services.market_snapshot import MarketSnapshot
from firebase_admin import db

class EmailScheduler:
    
    async def send_morning_brief(self):
        """Send morning brief to all subscribers at 8am IST"""
        
        # Get subscribers from Firebase
        subscribers = db.child("users").child("email_subscribers").get().val()
        
        # Generate brief
        brief = await get_morning_brief()
        
        # Send emails
        for user in subscribers:
            email = user['email']
            send_email(
                to=email,
                subject="☀️ Morning Brief: Sensex +0.5%, Watch Maruti earnings",
                html=render_email_template(brief)
            )
```

**Wire to Cloud Tasks or APScheduler:**
```python
from apscheduler.schedulers.asyncio import AsyncIOScheduler

scheduler = AsyncIOScheduler(timezone='Asia/Kolkata')

# 8am IST every day
scheduler.add_job(
    send_morning_brief,
    'cron',
    hour=8,
    minute=0,
    timezone='Asia/Kolkata'
)

scheduler.start()
```

**By Friday**: 100 beta users get email at 8am IST ✓

---

## 🎯 SUCCESS METRICS (Week 4)

**By Feb 28, measure:**

| Metric | Target | If Met → Go | If Not → Pivot |
|--------|--------|-----------|----------------|
| API response time | <2 sec | ✓ Ship | ✗ Optimize |
| Email delivery | 95%+ | ✓ Scale | ✗ Fix email |
| Open rate | >40% | ✓ Continue | ✗ Rewrite brief |
| Click-through | >15% | ✓ Continue | ✗ Unclear CTA |
| Subscriber feedback | "Useful" | ✓ Expand | ✗ Pivot feature |

---

## 💪 YOUR COMMITMENT

**Print this. Put on wall.**

```
WEEK 1: Validate + Design
└─ Decision: Build Morning Brief or pivot

WEEK 2: Build MVP (API works)
└─ Decision: Email works or debug

WEEK 3: Email delivery
└─ Decision: Scale or redesign

WEEK 4: Measure + iterate
└─ Decision: Continue or pivot

By March 1: Core product works
By March 31: 500 active beta users
By June 30: 10K DAU
By Dec 31: 50K DAU + ₹5K MRR
```

**If you hit these targets, acquisition at ₹50-100 Cr is realistic.**

---

## 📞 Decision Points

### After Week 1: Go/No-Go on Morning Brief

**STOP if:**
- Traders say "not useful"
- You can't get market data easily
- The idea feels boring to build

**GO if:**
- 3+ people say "yes, I'd use this"
- Data fetching works in spike
- You're excited to build it

### After Week 2: API Works

**STOP if:**
- API response >5 sec (too slow)
- Claude refuses to generate brief (prompt broken)
- Can't get clean market data

**GO if:**
- Response <2 sec, consistently
- Brief is readable, useful
- You can send 100 emails

### After Week 3: Email Delivers

**STOP if:**
- <60% email delivery rate (infrastructure broken)
- >10% bounces (list quality issue)
- Gmail filters as spam (reputation issue)

**GO if:**
- >95% delivery, <2% bounces
- >30% open rate
- Users say "great, subscribed"

### After Week 4: PMF Signal

**STOP if:**
- <20% open rate (not sticky)
- <5% click-through (unclear value)
- Users unsubscribe after 2-3 days

**GO if:**
- >40% open rate (users expect it)
- >15% click-through (driving behavior)
- >60% retention week 1 (habit forming)

---

## 🎁 Bonus: Copy-Paste Prompts

### For recruiting engineers

**"Hi [Engineer name], we're building a market intelligence AI for Indian retail investors. First feature: daily 30-second market brief at 8am. Tech stack: FastAPI, React, Claude API, Firebase. Interested in joining?"**

### For beta users

**"Hey, we're building Clarity Morning Brief — a 30-second AI summary every morning at 8am. Yesterday's market mood + today's risks. Want to beta test? Free, no spam."**

### For investors later

**"Clarity reached 50K DAU in 6 months. Users open Morning Brief daily (40%+ open rate). Monetized via Premium tier ($99/mo, 5% conversion). Acquiring users at $0.50 CAC. Raising $500K for team + scale."**

---

## ✅ Your Checklist

- [ ] Interview 5 traders (validate idea)
- [ ] Competitive audit (steal ideas)
- [ ] 3 Figma mockups (design)
- [ ] Technical spike (yfinance + Claude works)
- [ ] API endpoint (morning-brief works)
- [ ] Email delivery (sends at 8am)
- [ ] Measure metrics (>40% open rate)
- [ ] Decide: Continue or pivot?

**This is your 4-week plan. Execute it.**

By March 1, you'll know if Morning Brief is a winner.

If yes → You have a 18-month roadmap to ₹50-100 Crores.

If no → You pivot to Sector Wins (easier feature) and try again.

**Either way, you're shipping something in 4 weeks.**

That's a win.

Go build. 🚀

