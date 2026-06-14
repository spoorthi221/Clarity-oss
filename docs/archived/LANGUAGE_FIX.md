# Clarity v6 — Language Preference Fix

**Issue**: Prompt was defaulting to Hindi in examples, making Clarity respond in Hindi even for English queries.

**Root Cause**: 
- The frontend doesn't send a `language_preference` in the chat request
- The backend looks for it but it's always `None`
- The **examples in the prompt** were all in Hindi/Hinglish, so the model was pattern-matching to Hindi responses

**Solution**: Update all calibration examples to be **English-first, naturally Hinglish where appropriate**

---

## Changes Made

### File: `clarity_v6_examples.py`

#### CASUAL Example
**Before**:
```
User: "NIFTY kya lagta hai aaj?"
Clarity: "NIFTY 25,867 +0.4% 🟢 Gap-up open hua GIFT Nifty cues pe..."
```

**After**:
```
User: "What's NIFTY looking like today?"
Clarity: "NIFTY 25,867 +0.4% 🟢 Gap-up based on GIFT cues, but volume's 20% below yesterday..."
```

#### SIDEWAYS Example
**Before**:
```
User: "Aaj market kyun gira bhai? -0.2% ho gaya"
Clarity: "NIFTY -0.18%, BANKNIFTY -0.22%. Koi specific trigger nahi hai..."
```

**After**:
```
User: "Why is the market flat today? Seems boring"
Clarity: "NIFTY -0.18%, BANKNIFTY -0.22%. No specific trigger — I checked the news..."
```

#### PRECISION Example
**Before**:
```
User: "BANKNIFTY 54000 PE lena chahiye kya? Kal expiry hai"
Clarity: "Yes/no toh nahi bolunga, but numbers interesting hain — aur probably tujhe rokenge."
```

**After**:
```
User: "Should I buy BANKNIFTY 54000 PE? Expiry tomorrow"
Clarity: "Won't give you a yes/no, but numbers are interesting — and they probably say no."
```

---

## How It Works Now

1. **User sends message in English** → Model reads English examples → Responds in English
2. **User sends message in Hindi** → Model mirrors the language → Responds in Hindi
3. **User sends mixed (Hinglish)** → Model naturally flows between both → Hinglish response

**No hardcoding. No language picker. Just: Mirror the user's language (as the prompt says).**

---

## Next Step (Optional)

If you want users to explicitly choose language:

```javascript
// Add to frontend chat form
<select onChange={(e) => setLanguage(e.target.value)}>
  <option value="en">English</option>
  <option value="hi">Hindi</option>
  <option value="hinglish">Hinglish</option>
</select>

// Send with request
body: JSON.stringify({
  message: input,
  language_preference: language,
  user_id: userId,
  session_id: sessionId,
})
```

But honestly, **just mirroring the user's input is cleaner and more intuitive**.

---

## Verification

✅ Examples now English-first  
✅ Model will mirror user's language naturally  
✅ No hardcoded Hindi defaults  
✅ Hinglish flows naturally where appropriate  
