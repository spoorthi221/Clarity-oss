# Clarity: Product-First Strategy Roadmap
## Build for UX, Not Data Depth
**Timeline: 12-18 months → Acquisition at ₹50-100 Crores**

---

## 📌 STRATEGY OVERVIEW

**Don't compete on data. Compete on delight.**

Instead of spending 18 months building a data moat, spend 12 months becoming the most **intuitive, beautiful, India-focused financial explainer** in the market.

### Why Product-First Makes Sense Now

- ✅ Your data pipeline already works (167 NSE stocks)
- ✅ Your AI layer is thoughtful (Clarity v5.2 prompts are excellent)
- ✅ You don't have product-market fit yet (time = money)
- ✅ Retail market is fragmented (no market leader)
- ✅ Faster path to acquisition: fintech platforms, brokers want your UX

### Acquirers for Product-First
- **Zerodha/Coin**: Add "Clarity explanations" to portfolio tracking
- **Groww**: Replace their market news with Clarity's editorial
- **Angel Broking**: Bundle with mobile trading app
- **Neobanks (CRED, Yap)**: Financial literacy angle
- **Google Finance India**: Real-time Indian market context
- **Valuation**: ₹50-100 Crores (product acquisition, not data acquisition)

---

## 🎯 PHASE 1: FOUNDATION (Weeks 1-8)

### Goal: Ship a Single, Beautiful Feature

**Pick ONE of these to nail:**

#### Option A: "Morning Brief for Indians" (Recommended)
**What users get**: Every morning, 30-second summary of yesterday's market + today's risks

**UI Flow**:
```
Morning Brief → "Yesterday: Sensex +0.5%, News: RBI kept rates steady"
              → "Today's Risk: Auto earnings start, watch Maruti/Bajaj"
              → "One Thing: Why did banks rally?"
```

**Engineering**: 
- [ ] Create `morning_brief_generator.py` (aggregate yesterday's price + today's calendar)
- [ ] Build Figma design (email + in-app + SMS)
- [ ] Wire to backend (existing `/routes/morning_brief` is scaffolded)
- [ ] Send 8am daily
- **Effort**: 3-4 weeks | **Impact**: High (daily habit-forming)

---

#### Option B: "Sector Wakeup" (Easier)
**What users get**: Detect which sectors moved > 1%, explain why in 2 sentences

**UI Flow**:
```
Auto stocks down 2% today
↓
Clarity: "Auto OEMs worried about export demand following Trump tariffs.
Maruti, Bajaj both broke below support. Watch for earnings in March."
↓
[Chart] [Historical Context] [Earnings Dates] [Expert Takes]
```

**Engineering**:
- [ ] Sector-level price aggregation (NSE Nifty sector indices)
- [ ] Simple anomaly detection (2σ moves = "newsworthy")
- [ ] Fetch top news for sector (NewsAPI + DuckDuckGo)
- [ ] Prompt engineering: short, punchy, actionable
- **Effort**: 2-3 weeks | **Impact**: Medium (daily check-in)

---

#### Option C: "Stocks That Beat Yesterday" (Quickest)
**What users get**: Today's biggest gainers/losers with 1-sentence explanation

**UI Flow**:
```
🔴 VEDANTA down 3.2%    → "Zinc prices crashed on China demand worry"
🔴 MARUTI down 2.1%     → "Auto sector weakness (see sector analysis)"
🟢 IRFC up 4.5%         → "Upgrade from SBI Securities, dividend yield attractive"
```

**Engineering**:
- [ ] Screener logic (top gainers/losers)
- [ ] Map to news (NewsAPI)
- [ ] Generate 1-liner per stock
- [ ] Cache results (30-min update)
- **Effort**: 1-2 weeks | **Impact**: Immediate (no user behavior change needed)

---

### Decision Framework

| Feature | Build Time | Habit Formation | Network Effect | Revenue Potential |
|---------|-----------|-----------------|----------------|-------------------|
| Morning Brief | 3-4 wks | 🟢🟢🟢 Very High | Medium | Email sponsorship, premium tier |
| Sector Wakeup | 2-3 wks | 🟢🟢 Medium | Medium | Sector-specific analysis |
| Stocks That Beat | 1-2 wks | 🟢 Low | Low | Ad placements, sponsorships |

**Recommendation**: **Morning Brief** (highest habit formation = higher acquisition value)

---

## 🛠️ PHASE 1 DETAILED: Morning Brief Implementation

### Step 1: Data Layer (Week 1)
**File**: `/backend/services/market_snapshot.py`

```python
# Pseudo-code structure
class MarketSnapshot:
    def get_yesterday_summary(self):
        """Return: Sensex%, Nifty%, top movers, sectors"""
        return {
            'sensex': {'change': +0.5, 'volume': 'high'},
            'nifty': {'change': -0.2, 'volume': 'normal'},
            'top_gainers': [('RELIANCE', +2.1), ...],
            'sectors': {'auto': -1.5, 'bank': +1.2, ...}
        }
    
    def get_today_calendar(self):
        """Return: earnings, events, macro calendars"""
        return {
            'earnings': [('MARUTI', 'Q3 FY24'), ...],
            'macro': [('RBI Policy', '2pm IST'), ...],
            'macro_risk': 'high'  # or 'medium', 'low'
        }
    
    def generate_brief(self):
        """Combine both into coherent narrative"""
        yesterday = self.get_yesterday_summary()
        today = self.get_today_calendar()
        return self.format_brief(yesterday, today)
```

### Step 2: Prompt Layer (Week 1-2)
**File**: `/backend/agent/prompts/morning_brief.py`

```python
MORNING_BRIEF_PROMPT = """
You are a morning market briefing writer for Indian retail investors.
Your job: 30-second summary that answers "What happened yesterday? What should I watch today?"

INPUT:
- Yesterday's Sensex/Nifty moves
- Top movers and why (from Clarity knowledge base)
- Today's macro calendar
- Today's earnings

OUTPUT: 2-3 sentences max, structured as:
1. Market mood yesterday (1 sentence)
2. Today's main risk/opportunity (1 sentence)
3. Specific stock/sector to watch (1 sentence)

TONE: Like a smart friend, not a Bloomberg terminal.

CONSTRAINT: Use ₹ currency, reference Indian context, no jargon.
"""
```

### Step 3: UI Layer (Week 2-3)
**File**: `/frontend/components/MorningBrief.tsx`

```typescript
// Pseudo-code
export const MorningBrief = () => {
  return (
    <div className="morning-brief">
      <Header>Morning Brief</Header>
      
      {/* Yesterday's snapshot */}
      <Card>
        <Stat label="Sensex" value="+0.5%" color="green" />
        <Stat label="Nifty 50" value="-0.2%" color="red" />
        <TopMovers gainers={data.gainers} losers={data.losers} />
      </Card>
      
      {/* AI-generated narrative */}
      <Card className="clarity-brief">
        <p>{data.narrative}</p>
        <Link to="/learn">Explain this →</Link>
      </Card>
      
      {/* Today's risks */}
      <Card>
        <h3>Watch Today</h3>
        <Earnings />
        <MacroEvents />
      </Card>
      
      {/* CTA */}
      <Button onClick={subscribe}>
        Send me this every morning at 8am
      </Button>
    </div>
  );
};
```

### Step 4: Distribution (Week 3-4)
- [ ] Email (Firebase email trigger)
- [ ] In-app notification (at 8:05am IST)
- [ ] SMS option (paid tier: ₹99/month)
- [ ] Telegram bot (low-cost reach)
- [ ] Twitter thread (daily, auto-posted)

### Step 5: Metrics (Week 4)
**Track these to prove PMF:**
```
- Click-through rate: Target >30% (users opening morning brief)
- Share rate: Target >10% (WhatsApp/Twitter shares)
- Subscribe rate: Target >15% (users opting in)
- Retention: Target >60% (day-2 retention on email/SMS)
- Revenue: Target ₹10K+ MRR from SMS subscribers
```

---

## 📊 PHASE 2: PRODUCT EXPANSION (Weeks 9-16)

### Goal: 5 Interconnected Features (Not 1 Hero Feature)

Once Morning Brief is working, layer these adjacent features:

### Feature 2: "Stock Card" (Week 9-10)
**When user searches "Reliance":**

```
┌─────────────────────────────────┐
│ RELIANCE                        │
│ 2,345.50 +1.2% today           │
├─────────────────────────────────┤
│ [1-day] [1-wk] [1-mo] [1-yr]   │
│ (Simple candlestick chart)      │
├─────────────────────────────────┤
│ CLARITY SNAPSHOT                │
│ "Reliance rose on energy boom   │
│ expectations and dividend yield │
│ at 3.5% attracting FIIs"        │
├─────────────────────────────────┤
│ [Add to watchlist] [Set alert]  │
│ [View analysis] [Earnings]      │
└─────────────────────────────────┘
```

**Engineering**:
- Call Clarity prompt with stock + chart context
- Cache 1-paragraph analysis (update 2x/day)
- Link to learning module ("What is dividend yield?")

---

### Feature 3: "Today's Bets" (Week 11-12)
**What users see**: "If you had ₹10K, here's what 3 traders would do today"

```
Tracker 1: Growth @ 2x (Aggressive)
  → Buy: NIFTY IT ETF (+2.5% if tech rally continues)
  → Avoid: Bank FDs (boring in bull market)

Tracker 2: Steady @ 1.2x (Balanced)
  → Watch: HDFC Bank (support at ₹1,800)
  → Dividend play: PFC (ex-date approaching)

Tracker 3: Safe @ 1.05x (Conservative)
  → Treasury ladder (5yr bonds yield 6.5%)
  → Gold (if INR weakens, hedge)
```

**Engineering**:
- Curate 3 "persona" investors
- Create decision framework (risk tolerance → allocation)
- Update daily based on market data + Clarity reasoning
- Track win rate (did their bets work? Publish scorecard)

---

### Feature 4: "Sector Deep Dive" (Week 13-14)
**When user taps "Auto" or "Banking":**

```
BANKING SECTOR TODAY
├─ Movement: +1.2%
├─ Movers: HDFC +2.1%, AXIS +1.5%, KOTAK -0.5%
├─ Catalyst: NPA data due Friday
├─ Clarity Analysis:
│  "Banks rallied on RBI pivot signals.
│   HDFC has best deposit growth.
│   AXIS faces NPA risk; watch Q3 results."
├─ Learn: "What is NPA?" [→ Article]
└─ Your watchlist: HDFC, AXIS
```

**Engineering**:
- Sector-level aggregation (already in Nifty indices)
- Per-stock summary (pull from Knowledge base)
- Link to educational content

---

### Feature 5: "Earnings Radar" (Week 15-16)
**Passive notification system:**

```
Monday 3pm: "Maruti earnings in 2 days. Street expects 15% margin.
            Watch for capex guidance."

Wednesday 5:30pm: "Maruti beat! Net profit +22%. Share rallied 2%.
                  Clarity: 'Margin beat on volume growth + cost cuts.'"

Friday 8am: "Ex-dividend date for MARUTI. Previous dividend: ₹25/share."
```

**Engineering**:
- Calendar of earnings dates (scrape from BSE/NSE)
- Pre-earnings preview (manage expectations)
- Post-earnings summary (Clarity's take)
- Automated alerts (Firebase)

---

## 💰 PHASE 3: MONETIZATION (Weeks 17-20)

### Go from Free → Paid

**Tier 1: Free**
```
- Morning Brief (email, in-app)
- Stock card (Reliance, TCS, INFY only)
- Basic charts
- Ads (NSE sponsorship, broker affiliates)
```

**Tier 2: Premium** (₹99-199/month)
```
- All stocks searchable (167 NSE stocks)
- SMS alerts (earnings, macro events)
- Custom watchlist alerts
- Sector deep dives (all 20 sectors)
- No ads
- ← Converts 5-10% of users
```

**Tier 3: Pro** (₹499-999/month)
```
- Everything in Premium
- Export watchlist (CSV)
- Email reports (weekly deep dive)
- API access (for traders building bots)
- Priority support
- ← Converts 1-2% of users
```

### Revenue Math (18-month horizon)

```
Month 6: 10K DAU → 3% free → $0 (building)
Month 12: 50K DAU → 5% Premium ($4.5K MRR) + Ads ($2K MRR) = $6.5K MRR
Month 18: 200K DAU → 8% Premium ($12K MRR) + 1% Pro ($4K MRR) + Ads ($5K MRR) = $21K MRR

→ Annual Revenue by Month 18: ~₹25 Lakhs ($30K)
→ Valuation at acquisition: ₹50-100 Crores (10-20x revenue multiple for fintech)
```

---

## 🎨 DESIGN PRINCIPLES (The UX Moat)

Your product-first strategy lives or dies by UX. Here are non-negotiables:

### 1. **Speed**
- Morning Brief loads in <1 second (cache everything)
- Stock search: type "Rel" → autocomplete "RELIANCE" (<100ms)
- Chart render: <500ms (lazy-load, virtualize)

### 2. **Clarity (pun intended)**
- No financial jargon in headline
- Every number has context ("up 2% is good? vs. what?")
- Learn links on hover (explain terms without leaving page)

### 3. **Habit Formation**
- Morning Brief at 8am (daily anchor)
- Earnings alerts (predictable calendar)
- Sector rankings (see winners/losers)

### 4. **Mobile First**
- App should work offline (cache market data)
- Thumb-friendly navigation (everything reachable bottom 2/3)
- Dark mode (traders love dark)

### 5. **Indian Context**
- Use ₹ currency everywhere
- Reference NSE/BSE, not NYSE
- Holidays: Auto-hide on Indian market holidays
- Language: English default, Hindi option (week 8)

---

## 📱 WEEK-BY-WEEK SPRINT PLAN (Phases 1-2)

```
PHASE 1: FOUNDATION (Weeks 1-8)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Week 1: Market snapshot + data layer
Week 2: Prompt engineering + API
Week 3: UI design + frontend
Week 4: Integration + testing
Week 5: Email/SMS delivery setup
Week 6: Beta launch (100 users)
Week 7: Iterate on feedback
Week 8: Public launch + viral loop

PHASE 2: EXPANSION (Weeks 9-16)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Week 9-10: Stock Card feature
Week 11-12: Today's Bets
Week 13-14: Sector Deep Dive
Week 15-16: Earnings Radar

PHASE 3: POLISH (Weeks 17-20)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Week 17: Paywall + Premium tier
Week 18: Marketing campaign
Week 19: B2B outreach (brokers)
Week 20: Investor readiness
```

---

## 👥 TEAM REQUIRED

**Minimum 4 people (18 months)**

| Role | Effort | Hire When |
|------|--------|-----------|
| Backend (you?) | 100% | Now (Weeks 1-8 on Morning Brief, then 50%) |
| Frontend | 100% | Week 1 (UI is everything for product-first) |
| Designer | 100% | Week 1 (design before code) |
| Growth/Product | 50% | Week 9 (after beta launch) |

**Budget**: ₹40-60 Lakhs/year (engineer salary in India)

---

## 📈 METRICS THAT MATTER (Product-First)

**Don't track**: "vectors uploaded", "chunks processed"

**Do track**:
```
Acquisition Metrics:
├─ DAU (Daily Active Users) - Target: 50K by Month 12
├─ Signup growth rate - Target: 20% WoW
└─ Viral coefficient - Target: 0.3 (each user brings 0.3 more)

Engagement Metrics:
├─ Morning Brief open rate - Target: >40%
├─ Session length - Target: >3 min
├─ Feature discovery - Target: >60% find earnings radar
└─ Retention day 7 - Target: >50%

Monetization Metrics:
├─ Conversion to Premium - Target: 5-8%
├─ Churn rate - Target: <5% monthly
├─ ARPU (Average Revenue Per User) - Target: ₹50/user/month
└─ LTV:CAC - Target: >3:1
```

---

## 🎯 GO/NO-GO DECISION POINTS

### Month 3 Checkpoint
**Launch Morning Brief to 500 beta users**
- GO if: >40% open rate, >20% share rate
- NO if: <20% open rate (core idea isn't sticky)

### Month 6 Checkpoint
**Public launch, 10K DAU**
- GO if: 50%+ day-2 retention, 20%+ refer a friend
- NO if: <30% retention (product isn't compelling)

### Month 12 Checkpoint
**50K DAU, Premium subscribers**
- GO if: 5%+ conversion to paid, >₹5K MRR
- NO if: <2% conversion (monetization issue; pivot to B2B)

### Month 18 Checkpoint
**200K DAU, ₹20K+ MRR, acquisition interest**
- GO to acquisition if: Multiple acquirer LOIs
- NO if: Growth plateauing (<10% MoM growth)

---

## 🎁 QUICK WINS (This Week)

Start here to validate product-first:

1. **Interview 5 traders**: "Would a daily morning brief change how you trade?"
   - YES (3+ people) → Commit to Morning Brief build
   - MAYBE → Do sector wins first (easier)

2. **Competitor audit**: 
   - Moneycontrol Pro UI (what's good?)
   - Finviz UI (what's bad?)
   - TradingView UX (what works?)

3. **Design sprint**: Figma mockup of Morning Brief in 1 day
   - Test with 2-3 users
   - Get feedback on wording, layout

4. **Tech spike**: Can you pull NSE yesterday's data + format in 2 hours?
   - If YES → You're ready to build
   - If NO → Dependencies might block you

---

## 💡 FINAL PHILOSOPHY

**Data-first asks**: "What should I ingest?"
**Product-first asks**: "What should I remove?"

Your goal: Ship a feature so delightful, so useful, so frictionless that users can't ignore it. Not build the most comprehensive dataset.

**Morning Brief at 8am** is that feature.

Your 18-month roadmap:
1. **Months 1-4**: Morning Brief (nail the habit)
2. **Months 5-8**: 4 adjacent features (create ecosystem)
3. **Months 9-12**: Monetization (validate unit economics)
4. **Months 13-18**: Scale + acquisition conversations

**By Month 18, you'll have:**
- 200K+ DAU
- ₹20-30K MRR (₹2-4 Crores ARR)
- 3-5 acquirer LOIs
- Valuation: ₹50-100 Crores

**Then you sell. Simple.**

The data moat takes 3 years. Product excellence takes 1.5 years.

Pick your timeline.

---

## 📚 APPENDIX: Design Specs (Figma-Ready)

### Morning Brief Design
```
┌─ Email Version ────────────────────┐
│                                    │
│ ☀️ MORNING BRIEF                   │
│ Friday, Feb 16, 2026               │
│                                    │
│ Yesterday's Market                 │
│ Sensex  → +0.5% (58,234)          │
│ Nifty   → -0.2% (17,685)          │
│                                    │
│ Top Movers                         │
│ 🟢 RELIANCE +2.1%                 │
│ 🟢 HDFC +1.8%                     │
│ 🔴 INFY -1.2%                     │
│                                    │
│ Clarity: Watch Today              │
│ "Maruti earnings today. Street    │
│ expects margin expansion. Auto    │
│ sector watch 👀"                   │
│                                    │
│ [View Full Analysis] [Settings]   │
│                                    │
└────────────────────────────────────┘

┌─ In-App Version ───────────────────┐
│ ☀️  Morning Brief                  │
│                                    │
│ Sensex    +0.5% (58,234) 📈       │
│ Nifty     -0.2% (17,685) 📉       │
│                                    │
│ [Yesterday] [Today] [This Week]   │
│                                    │
│ Top Movers   [See All >]           │
│ ┌──────────────────────────────┐  │
│ │ RELIANCE  2,345 +2.1%   📈   │  │
│ │ HDFC      1,650 +1.8%   📈   │  │
│ │ INFY      2,110 -1.2%   📉   │  │
│ └──────────────────────────────┘  │
│                                    │
│ ⭐ Clarity Snapshot                │
│ ┌──────────────────────────────┐  │
│ │ Maruti earnings today.       │  │
│ │ Street expects margin        │  │
│ │ expansion. Auto sector       │  │
│ │ watch 👀                      │  │
│ │                              │  │
│ │ [Learn: What is margin?]     │  │
│ └──────────────────────────────┘  │
│                                    │
│ 📅 Today's Calendar               │
│ • Maruti earnings (2pm)            │
│ • RBI policy (decided 3pm)         │
│                                    │
│ [Set Alerts] [Add to Watchlist]   │
│                                    │
└────────────────────────────────────┘
```

---

## 🚀 THIS IS YOUR ROADMAP

Print this. Share with team. Execute.

**Weeks 1-8**: Morning Brief (get one thing perfect)
**Weeks 9-16**: 4 more features (build ecosystem)
**Weeks 17-20**: Monetize (prove unit economics)
**Months 6-18**: Scale (get to 50-200K DAU)

By Month 18: You're acquisition-ready at ₹50-100 Crores.

**You don't need a data moat to win. You need a product moat.**

Go ship something users love.

