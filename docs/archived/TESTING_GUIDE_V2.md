# 🧪 Stock Comparison V2 - Testing Guide

**Goal:** Verify that the enhanced comparison feature works correctly

---

## 🎯 Test Scenario 1: Basic Comparison (No AI)

### **Steps:**
1. Open http://localhost:3000/market/compare
2. Enter:
   - Stock 1: `RELIANCE`
   - Stock 2: `TCS`
3. **Uncheck** "AI Insights" checkbox
4. Click **"Compare"** button
5. Wait ~2 seconds

### **Expected Results:**

#### ✅ **Page Layout:**
```
╔═══════════════════════════════════════════════════════════╗
║ ← Stock Comparison V2          65+ metrics • AI-powered  ║
╠═══════════════════════════════════════════════════════════╣
║                                                           ║
║  [Stock 1: RELIANCE] ⚡ [Stock 2: TCS]  [✓ AI] [Compare] ║
║                                                           ║
╠═══════════════════════════════════════════════════════════╣
║  ┌─────────────────────────┐ ┌─────────────────────────┐║
║  │ Reliance Industries     │ │ Tata Consultancy        │║
║  │ Energy                  │ │ Technology              │║
║  │ ₹1,418.80               │ │ ₹2,662.80               │║
║  │ Market Cap: ₹1,920.0Cr  │ │ Market Cap: ₹963.4Cr    │║
║  └─────────────────────────┘ └─────────────────────────┘║
╠═══════════════════════════════════════════════════════════╣
║ [Overview][Valuation][Growth][Profitability][Safety]...  ║
╠═══════════════════════════════════════════════════════════╣
║                    OVERVIEW TAB CONTENT                   ║
║                                                           ║
║  Category Scores:                                         ║
║  Valuation  ███████████░░░░░░░░░ 2-2                     ║
║  Growth     ██████████████░░░░░░ 2-0                     ║
║  ...                                                      ║
║                                                           ║
║  [Radar Chart showing all categories]                    ║
║                                                           ║
║  Quick Comparison:                                        ║
║  Valuation Winner: TIE                                    ║
║  Growth Winner: RELIANCE                                  ║
║  ...                                                      ║
╚═══════════════════════════════════════════════════════════╝
```

#### ✅ **Tab Navigation:**
- Click each tab and verify content shows
- Tabs: Overview, Valuation, Growth, Profitability, Safety, Returns, Ownership, AI Insights
- Each tab should load with smooth animation

#### ✅ **Valuation Tab:**
```
Score: RELIANCE 2 - TCS 2

Metric          RELIANCE    TCS        Winner
────────────────────────────────────────────
P/E Ratio       23.08      20.19      [TCS]
P/B Ratio        2.19       8.49      [RELIANCE]
EV/EBITDA       13.33      13.59      [RELIANCE]
Dividend Yield   0.39%      2.35%     [TCS]
```

#### ✅ **Growth Tab:**
- Should show **bar chart** comparing growth metrics
- Chart should have emerald bars (RELIANCE) and blue bars (TCS)
- Below chart: detailed metrics table

#### ✅ **Returns Tab:**
- Should show **line chart** with historical returns
- Two lines: emerald (RELIANCE) and blue (TCS)
- Below chart: verdict box (green background)
- Detailed returns table

#### ✅ **AI Insights Tab:**
- Should show message: "AI insights not available"
- Text: "Enable 'AI Insights' and compare again"
- Brain icon (gray)

---

## 🎯 Test Scenario 2: With AI Insights

### **Steps:**
1. Same as above but **CHECK** "AI Insights" checkbox
2. Click **"Compare"** button
3. Wait ~7 seconds (AI generation time)

### **Expected Results:**

#### ✅ **AI Insights Banner (Top):**
```
╔════════════════════════════════════════════════════════╗
║ 🧠 AI-Powered Analysis                                 ║
║                                                        ║
║ TCS offers superior profitability (ROE 42%) and       ║
║ stability, while RELIANCE provides faster growth      ║
║ (25% vs 9%). TCS for quality, RELIANCE for growth.    ║
║                                                        ║
║ Powered by Fundamental Analysis Specialist • 85%      ║
╚════════════════════════════════════════════════════════╝
```
- Purple gradient background
- Brain icon (purple)
- AI summary text (3-5 sentences)
- Specialist name + confidence %

#### ✅ **AI Insights Tab:**
```
╔════════════════════════════════════════════════════════╗
║ 🧠 AI-Powered Analysis                                 ║
║ Fundamental Analysis Specialist • Confidence: 85%      ║
║                                                        ║
║ [Full AI analysis text here]                          ║
║ - Key takeaway                                         ║
║ - Best for value investors                             ║
║ - Best for growth investors                            ║
║ - Key strengths of each                                ║
║ - Key risks of each                                    ║
║ - Verdict                                              ║
║                                                        ║
║ 💡 Pro Tip: AI insights are based on fundamental      ║
║ analysis. Always do your own research.                 ║
╚════════════════════════════════════════════════════════╝
```

---

## 🎯 Test Scenario 3: Different Stock Pairs

Test with various sectors to ensure data quality:

### **Financial Sector:**
```
Stock 1: HDFCBANK
Stock 2: ICICIBANK

Expected:
✓ Both in "Financial" sector
✓ Similar P/E ratios (15-20)
✓ High ROE (15-20%)
✓ Profitability scores should be high for both
```

### **Tech Sector:**
```
Stock 1: TCS
Stock 2: INFY

Expected:
✓ Both in "Technology" sector
✓ High profit margins (20%+)
✓ Low debt (good safety scores)
✓ Growth tab should show similar patterns
```

### **Consumer Sector:**
```
Stock 1: ITC
Stock 2: HINDUNILVR

Expected:
✓ Consumer sector
✓ High dividend yields
✓ Different growth profiles (ITC slower, HUL faster)
✓ Both should have strong safety metrics
```

---

## 🐛 What to Check for Bugs

### **Data Quality:**
- [ ] All stock names display correctly
- [ ] Prices are recent (within 1-2 days)
- [ ] Market caps are reasonable (in crores)
- [ ] No NaN or undefined values in tables
- [ ] Percentages show % symbol
- [ ] Currency values show ₹ symbol

### **Visual Issues:**
- [ ] Charts render without errors
- [ ] Color coding consistent (Emerald = Stock1, Blue = Stock2)
- [ ] Winner badges show correct stock symbol
- [ ] Tabs don't overflow on mobile
- [ ] Loading spinner shows during fetch
- [ ] Error messages display if stock not found

### **Functionality:**
- [ ] AI toggle checkbox works
- [ ] Tab navigation smooth
- [ ] Back button works
- [ ] Links to individual stock pages work
- [ ] Chart tooltips show on hover
- [ ] Responsive on mobile (test tab scroll)

### **Performance:**
- [ ] Without AI: Response in <3 seconds
- [ ] With AI: Response in <10 seconds
- [ ] No browser console errors
- [ ] Charts animate smoothly
- [ ] Tab switching instant

---

## 📱 Mobile Testing

Test on mobile viewport (resize browser to 375px width):

### **Expected Mobile Layout:**
```
╔═══════════════════════╗
║ ← Stock Comparison V2 ║
╠═══════════════════════╣
║ Stock 1: [RELIANCE]   ║
║ ⚡                     ║
║ Stock 2: [TCS]        ║
║ [ ] AI  [Compare]     ║
╠═══════════════════════╣
║ ┌───────────────────┐ ║
║ │ Reliance Ind.     │ ║
║ │ ₹1,418.80         │ ║
║ └───────────────────┘ ║
║ ┌───────────────────┐ ║
║ │ TCS               │ ║
║ │ ₹2,662.80         │ ║
║ └───────────────────┘ ║
╠═══════════════════════╣
║ ← → [Tabs scroll]     ║
║ [Overview]            ║
╠═══════════════════════╣
║ Content...            ║
╚═══════════════════════╝
```

### **Mobile Checklist:**
- [ ] Tabs scroll horizontally
- [ ] Stock cards stack vertically
- [ ] Charts are responsive
- [ ] Text doesn't overflow
- [ ] Buttons are tappable (44px min)
- [ ] Bottom nav visible

---

## 🔍 API Testing (Optional)

Test the backend directly:

```bash
# Test without AI (fast)
curl "http://localhost:8000/api/market/compare/v2?stock1=RELIANCE&stock2=TCS&ai_insights=false" | python3 -m json.tool | head -50

# Expected output structure:
{
  "symbol1": "RELIANCE",
  "symbol2": "TCS",
  "stock1": {...},
  "stock2": {...},
  "valuation": {
    "metrics": [...],
    "score": {"RELIANCE": 2, "TCS": 2}
  },
  "growth": {...},
  ...
}

# Test with AI (slow)
curl "http://localhost:8000/api/market/compare/v2?stock1=RELIANCE&stock2=TCS&ai_insights=true" | python3 -m json.tool | grep -A 5 "ai_insights"

# Expected:
"ai_insights": {
  "summary": "...",
  "specialist": "Fundamental Analysis Specialist",
  "confidence": 0.85
}
```

---

## ✅ Success Criteria

### **Must Have (P0):**
- [✅] API endpoint returns 200 OK
- [✅] Frontend loads without errors
- [✅] All 8 tabs render
- [✅] Charts display correctly
- [✅] Stock data shows (names, prices, sectors)
- [✅] Winner indicators work
- [✅] AI toggle works

### **Should Have (P1):**
- [ ] 52W high/low shows (currently null)
- [ ] All metric fields populated (some show null)
- [ ] AI insights comprehensive (tested manually)
- [ ] Mobile responsive

### **Nice to Have (P2):**
- [ ] Fast loading (<2s without AI)
- [ ] Smooth animations
- [ ] Error states polished
- [ ] Share feature

---

## 🚨 Known Issues to Ignore (For Now)

1. **52-Week High/Low showing null**
   - Not critical, will fix in Phase 3

2. **Some Screener.in fields showing 0**
   - Low priority, quarterly data works

3. **Overall scores showing "not yet implemented"**
   - Placeholder, will implement in Phase 3

4. **NSE API warnings in backend logs**
   - Expected, we use Yahoo Finance fallback

---

## 📊 Test Results Template

```markdown
### Test Date: [DATE]
### Tester: [NAME]

**Browser:** Chrome / Safari / Firefox
**Device:** Desktop / Mobile / Tablet

| Test Case | Pass/Fail | Notes |
|-----------|-----------|-------|
| Basic Comparison (no AI) | ✅ / ❌ | |
| AI Insights enabled | ✅ / ❌ | |
| All 8 tabs render | ✅ / ❌ | |
| Charts display | ✅ / ❌ | |
| Winner badges correct | ✅ / ❌ | |
| Mobile responsive | ✅ / ❌ | |
| Error handling | ✅ / ❌ | |

**Bugs Found:**
1. [Description]
2. [Description]

**Performance:**
- Without AI: [X] seconds
- With AI: [X] seconds

**Overall:** Ready for Production / Needs Fixes
```

---

## 🎯 Quick Test Commands

```bash
# Open comparison page in browser
open http://localhost:3000/market/compare

# Or with pre-filled stocks
open "http://localhost:3000/market/compare?stock1=RELIANCE"

# Test API directly
curl "http://localhost:8000/api/market/compare/v2?stock1=RELIANCE&stock2=TCS&ai_insights=false"

# Check backend logs
tail -f /tmp/backend.log

# Check frontend logs (in browser)
# Open DevTools (F12) → Console tab
```

---

**Ready to test!** 🚀 Open the comparison page and try comparing RELIANCE vs TCS!
