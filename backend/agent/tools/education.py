"""
Education Tool (Comprehensive)
Covers 40+ Indian market concepts with structured explanations,
formulas, real examples, and common mistakes.
"""

from langchain.tools import BaseTool
from pydantic import BaseModel, Field
from typing import ClassVar, Dict, Optional, Type
import json


class EducationInput(BaseModel):
    """Input for education queries"""
    topic: str = Field(description="Topic or concept to explain (e.g., 'VWAP', 'P/E ratio', 'theta decay', 'option chain', 'max pain')")
    context: Optional[str] = Field(default=None, description="Additional context for the explanation (e.g., current market situation)")


class EducationTool(BaseTool):
    """Explain market concepts in simple terms with Indian context and examples."""

    name: str = "explain_concept"
    description: str = (
        "Explain a market concept or provide educational content on a topic. "
        "Use when user asks 'what is X', 'explain Y', or wants to learn about a concept. "
        "Returns simple explanations with Indian market examples, formulas, and common mistakes."
    )
    args_schema: Type[BaseModel] = EducationInput

    # Comprehensive knowledge base — Indian market focused
    KNOWLEDGE: ClassVar[Dict] = {
        # ==========================================
        # FUNDAMENTAL ANALYSIS
        # ==========================================
        "pe_ratio": {
            "title": "P/E Ratio (Price to Earnings)",
            "explanation": "P/E tells you how much investors pay for each rupee of earnings. Higher P/E = higher growth expectations. It's the most common valuation metric.",
            "formula": "P/E = Stock Price / Earnings Per Share (EPS)",
            "india_context": "NIFTY 50 historical average P/E is 20-22. Below 18 = cheap, above 25 = expensive. Indian markets trade at premium to emerging markets due to growth + stability.",
            "example": "TCS at ₹3,500 with EPS ₹100 → P/E = 35. Investors pay ₹35 for every ₹1 of earnings. Compare with Infosys at P/E 28 — TCS is priced for higher growth.",
            "common_mistakes": "Don't compare P/E across sectors. IT (25-35) and Banks (10-18) have very different normal ranges. Always compare within sector.",
        },
        "pb_ratio": {
            "title": "P/B Ratio (Price to Book)",
            "explanation": "P/B compares stock price to the company's book value (assets minus liabilities). Below 1 means the stock trades below its net asset value.",
            "formula": "P/B = Stock Price / Book Value Per Share",
            "india_context": "Banks are valued heavily on P/B. HDFC Bank at P/B 3.5 vs PSU banks at P/B 0.8-1.2. Lower P/B in banks = market doubts asset quality (NPAs).",
            "example": "SBI at ₹600 with book value ₹350 → P/B = 1.7. A PSU bank above P/B 1.5 is considered fairly valued.",
            "common_mistakes": "P/B is useless for IT/pharma (their value is intangible). Only meaningful for asset-heavy sectors: banks, realty, metals.",
        },
        "eps": {
            "title": "Earnings Per Share (EPS)",
            "explanation": "EPS is the company's profit divided by total shares. It tells you how much each share 'earns'. Rising EPS = growing company.",
            "formula": "EPS = Net Profit / Total Outstanding Shares",
            "india_context": "Check trailing (TTM) EPS for actual performance, forward EPS for expected. Nifty 50 EPS growth of 12-15% is considered healthy. Quarterly results drive short-term EPS surprises.",
            "example": "Reliance EPS ₹95. If it grows to ₹110 next year (15% growth), and P/E stays at 28, target price = 28 × 110 = ₹3,080.",
        },
        "roe": {
            "title": "Return on Equity (ROE)",
            "explanation": "ROE measures how efficiently a company uses shareholder money to generate profits. Higher ROE = better capital efficiency.",
            "formula": "ROE = Net Income / Shareholder Equity × 100",
            "india_context": "In India, ROE above 15% is good, above 20% is excellent. HDFC Bank consistently above 16%, TCS above 40%. PSU banks often below 10% (dragged by NPAs).",
            "example": "A company with ₹100 cr equity generating ₹20 cr profit has ROE of 20%. This means they turn every ₹100 you invest into ₹20 of profit per year.",
            "common_mistakes": "High debt can artificially boost ROE (less equity in denominator). Always check debt-to-equity alongside ROE.",
        },
        "market_cap": {
            "title": "Market Capitalization",
            "explanation": "Total value of all a company's shares. Market cap = stock price × total shares. It tells you the company's size, not whether it's cheap or expensive.",
            "formula": "Market Cap = Current Price × Total Outstanding Shares",
            "india_context": "Large cap: >₹20,000 Cr | Mid cap: ₹5,000-20,000 Cr | Small cap: <₹5,000 Cr. SEBI defines top 100 by market cap as large cap, 101-250 as mid cap, rest as small cap.",
            "example": "Reliance at ₹2,500 with 675 cr shares = ₹16.8 lakh crore market cap — India's most valuable company.",
        },
        "dividend_yield": {
            "title": "Dividend Yield",
            "explanation": "Annual dividend as a percentage of stock price. It's the 'interest rate' you earn just for holding the stock.",
            "formula": "Dividend Yield = Annual Dividend Per Share / Stock Price × 100",
            "india_context": "Indian large caps typically yield 1-3%. Coal India, ITC, Power Grid are popular dividend stocks (3-5% yield). Compare with FD rates (6-7%) — dividend + capital appreciation should beat FDs.",
            "example": "ITC pays ₹13.75 dividend at ₹450 price → yield = 3.05%. That's ₹13.75 per share just for holding, plus any price appreciation.",
        },
        "debt_equity": {
            "title": "Debt to Equity Ratio",
            "explanation": "How much debt a company has relative to shareholder equity. Lower is safer. High debt = higher risk but potentially higher returns.",
            "formula": "D/E = Total Debt / Total Equity",
            "india_context": "D/E below 1 is comfortable for most Indian companies. Banks are excluded (they're inherently leveraged). Adani group's high D/E (1.5-3x) was a key Hindenburg argument.",
            "example": "Company with ₹500 cr debt and ₹1,000 cr equity → D/E = 0.5 (conservative). Same company at ₹2,000 cr debt → D/E = 2.0 (aggressive).",
        },

        # ==========================================
        # TECHNICAL ANALYSIS
        # ==========================================
        "vwap": {
            "title": "VWAP (Volume Weighted Average Price)",
            "explanation": "VWAP is the average price weighted by volume — the 'fair price' for the day. Institutions use it as a benchmark. Trading above VWAP = buyers in control, below = sellers.",
            "formula": "VWAP = Σ(Price × Volume) / Σ(Volume)",
            "india_context": "Institutional traders (FIIs, MFs) judge execution quality against VWAP. If you buy below VWAP, you got a better deal than most of the market. Resets daily at 9:15 AM.",
            "example": "NIFTY VWAP at 25,830 and trading at 25,867 = buyers in control. If it dips below 25,830, sellers are winning. Key level for intraday traders.",
            "common_mistakes": "VWAP only works intraday. Don't carry VWAP analysis to next day — it resets. And one VWAP touch isn't a signal; look for price accepting above/below VWAP for 10+ minutes.",
        },
        "rsi": {
            "title": "RSI (Relative Strength Index)",
            "explanation": "RSI measures if a stock is overbought or oversold on a 0-100 scale. Above 70 = overbought (might fall), below 30 = oversold (might bounce). Not a buy/sell signal alone.",
            "formula": "RSI = 100 - (100 / (1 + RS)), where RS = Avg Gain / Avg Loss over 14 periods",
            "india_context": "In strong Indian bull markets, NIFTY RSI can stay above 70 for weeks — don't short just because RSI is 75. Bearish RSI divergence (price makes new high, RSI doesn't) is more reliable than absolute levels.",
            "example": "HDFC Bank RSI at 28 after a 10% fall = oversold. Doesn't mean buy immediately, but shorting here is risky. Wait for RSI to turn up from oversold before entering long.",
            "common_mistakes": "RSI overbought ≠ sell signal. Strong trends stay overbought. Use RSI for divergences (price vs RSI disagreement), not absolute levels.",
        },
        "macd": {
            "title": "MACD (Moving Average Convergence Divergence)",
            "explanation": "MACD shows momentum by comparing two moving averages. When MACD line crosses above signal line = bullish, below = bearish. The histogram shows strength of the move.",
            "formula": "MACD Line = 12-EMA - 26-EMA | Signal Line = 9-EMA of MACD | Histogram = MACD - Signal",
            "india_context": "MACD works well on NIFTY daily charts. A MACD crossover on NIFTY weekly chart is a strong signal — happens only 2-3 times a year. More useful than on intraday charts for Indian markets.",
            "example": "NIFTY MACD crosses above signal with expanding histogram = strong bullish momentum. Best combined with volume confirmation and support levels.",
            "common_mistakes": "MACD lags — by the time it signals, the move is often 40-50% done. Use it for confirmation, not prediction. Don't use on 1-min charts (too noisy).",
        },
        "bollinger": {
            "title": "Bollinger Bands",
            "explanation": "Three lines: middle (20-SMA), upper and lower bands at 2 standard deviations. Bands squeeze = low volatility (big move coming), bands expand = high volatility. Price touching upper band ≠ overbought.",
            "formula": "Upper = 20-SMA + 2σ | Middle = 20-SMA | Lower = 20-SMA - 2σ",
            "india_context": "Bollinger squeeze on NIFTY/BANKNIFTY is a powerful signal — look for 20+ day squeezes before monthly expiry. Direction of breakout matters more than the squeeze itself.",
            "example": "Reliance trading between 2,450-2,520 for 8 sessions, Bollinger bands tightening = squeeze. Breakout above 2,525 or below 2,445 will be explosive. Don't predict direction, trade the breakout.",
            "common_mistakes": "Price touching upper band is NOT a sell signal — in strong trends, price 'walks the bands' (stays near upper band). Squeeze tells you WHEN to watch, not WHICH direction.",
        },
        "moving_averages": {
            "title": "Moving Averages (SMA, EMA)",
            "explanation": "SMA = simple average of closing prices over N days. EMA = exponential, gives more weight to recent prices. EMA reacts faster. Both act as dynamic support/resistance.",
            "formula": "SMA = Sum of N closing prices / N | EMA = Price × k + EMA(prev) × (1-k), k = 2/(N+1)",
            "india_context": "Key MAs for NIFTY: 20-DMA (short-term), 50-DMA (medium), 200-DMA (long-term trend). NIFTY below 200-DMA is bear territory. 50-DMA crossing below 200-DMA = 'death cross' (happened in COVID crash).",
            "example": "NIFTY at 25,867, 20-DMA at 25,600, 50-DMA at 25,200, 200-DMA at 24,400. All MAs below price = bullish structure. First support is 20-DMA (25,600).",
            "common_mistakes": "Don't use MA crossovers alone for trading — they lag significantly. 200-DMA is better as trend filter (only long above it, only short below) than as a timing tool.",
        },
        "support_resistance": {
            "title": "Support and Resistance",
            "explanation": "Support = price level where buying interest is strong enough to prevent further decline. Resistance = price level where selling pressure prevents further rise. These are zones, not exact lines.",
            "india_context": "Round numbers (25,000, 26,000) act as psychological S/R in Indian indices. Previous day's high/low, weekly high/low, and monthly pivots are key levels. OI-based S/R (from option chain) is most reliable for F&O.",
            "example": "NIFTY support at 25,700 (previous week low + put OI concentration) and resistance at 26,000 (psychological + call OI wall). These are the range boundaries.",
            "common_mistakes": "Support/resistance are zones (±0.3-0.5%), not exact prices. A ₹5 break below support isn't a breakdown — wait for a close below the zone.",
        },
        "candlestick": {
            "title": "Candlestick Patterns",
            "explanation": "Japanese candles show open, high, low, close in one bar. Green = close > open (bullish), Red = close < open (bearish). Patterns like hammer, doji, engulfing reveal market psychology.",
            "india_context": "On NSE, key candles to watch: Doji at resistance (indecision), Hammer at support (reversal), Engulfing after trend (reversal). Most reliable on daily timeframe, less so on 5-min charts.",
            "example": "NIFTY forms a hammer at 25,700 support with high volume = strong reversal signal. Confirm with next day opening above the hammer's body.",
            "common_mistakes": "Single candle patterns are weak signals. Always need confirmation (next candle) + volume + context (at support/resistance). A doji in the middle of nowhere means nothing.",
        },
        "fibonacci": {
            "title": "Fibonacci Retracement",
            "explanation": "Fibonacci levels (23.6%, 38.2%, 50%, 61.8%) mark potential support/resistance during pullbacks. The 61.8% level is considered the 'golden ratio' retracement — the most important.",
            "india_context": "Works well on NIFTY corrections. After COVID crash, NIFTY retraced 50% of the fall before the next leg down. In 2023 correction, 38.2% retracement held perfectly.",
            "example": "NIFTY rallied from 25,000 to 26,000. Pullback targets: 38.2% at 25,618, 50% at 25,500, 61.8% at 25,382. Strongest buying expected at 61.8%.",
        },

        # ==========================================
        # F&O / DERIVATIVES
        # ==========================================
        "open_interest": {
            "title": "Open Interest (OI) in F&O",
            "explanation": "Open Interest = total number of outstanding derivative contracts. Rising OI = new money entering. Falling OI = positions being squared off. Direction + OI change tells the real story.",
            "india_context": "OI analysis is CRUCIAL in Indian markets. Rising OI + Rising Price = Long buildup (bullish). Rising OI + Falling Price = Short buildup (bearish). Falling OI + Rising Price = Short covering (weak bullish). Falling OI + Falling Price = Long unwinding (weak bearish).",
            "example": "NIFTY futures OI increases 5% while price rises 0.8% = fresh longs being built. Bullish. If OI increases while price falls = shorts being built. Bearish.",
            "common_mistakes": "High OI at a strike doesn't mean it will act as S/R — it means hedging activity. Only change in OI matters, not absolute OI.",
        },
        "option_chain": {
            "title": "Option Chain Analysis",
            "explanation": "The option chain shows all call and put options for a stock/index at different strike prices. It reveals where the big money is positioned through OI distribution.",
            "india_context": "In NSE option chains: heavy PUT OI = support (sellers expect price won't go below). Heavy CALL OI = resistance (sellers expect price won't go above). The 'OI walls' define the expected range.",
            "example": "NIFTY 26,000 CE has 25L OI (resistance), 25,500 PE has 20L OI (support). Expected range: 25,500-26,000. If 26,000 CE OI starts dropping while price rises → breakout likely.",
            "common_mistakes": "Option chain changes rapidly near expiry. Don't set levels early in the week and forget — recheck OI daily, especially near expiry.",
        },
        "max_pain": {
            "title": "Max Pain Theory",
            "explanation": "Max pain is the price at which option buyers lose the MOST money (and option sellers gain the most). Theory says price gravitates toward max pain at expiry because sellers defend it.",
            "formula": "Max Pain = Strike where total value of ITM calls + ITM puts is minimum",
            "india_context": "Surprisingly accurate in Indian weekly expiries — NIFTY closes within 50 points of max pain ~60% of the time. More reliable on monthly expiry than weekly. Becomes dominant force post 2 PM on expiry day.",
            "example": "Max pain at 25,800, NIFTY at 25,900. On expiry day, expect gravitational pull toward 25,800 especially after 1 PM. Don't fight max pain on expiry day.",
            "common_mistakes": "Max pain shifts throughout the week as new positions are built. Check it daily, not once. Also less reliable when there's a strong trend or news-driven move.",
        },
        "pcr": {
            "title": "Put-Call Ratio (PCR)",
            "explanation": "PCR = Total Put OI / Total Call OI. High PCR = more puts than calls (contrarian bullish — sellers collected premium expecting support). Low PCR = more calls (contrarian bearish).",
            "formula": "PCR = Put OI / Call OI",
            "india_context": "NIFTY PCR: <0.7 = bearish territory, 0.7-1.0 = neutral, >1.0 = bullish. PCR above 1.2 = extremely bullish (too many puts sold). PCR below 0.6 = panic/crash territory.",
            "example": "NIFTY PCR at 1.15 = put sellers are confident market won't fall. This is bullish. If PCR drops from 1.15 to 0.85 in a day = sentiment shift, be cautious.",
            "common_mistakes": "PCR is contrarian — high PCR means put SELLERS are bullish, not put buyers. Also, look at change in PCR, not absolute value.",
        },
        "theta": {
            "title": "Theta (Time Decay)",
            "explanation": "Theta measures how much an option loses value each day just from time passing. It's the option buyer's enemy and seller's friend. Accelerates near expiry.",
            "formula": "Theta = Change in Option Price / Change in Time (per day)",
            "india_context": "In Indian weekly expiries, theta acceleration is brutal: ATM options lose 50-80% of value in last 2 days. A ₹50 premium can become ₹5 overnight if NIFTY doesn't move. This is why most retail option buyers lose.",
            "example": "NIFTY 25,900 CE at ₹50 with 2 DTE, theta = ₹20/day. Even if NIFTY doesn't move, your option loses ₹20 by tomorrow. Need NIFTY to move up ₹20+ just to break even.",
            "common_mistakes": "Theta is NOT linear — it accelerates exponentially in last 2-3 days. Don't hold long options into expiry unless you have strong conviction. Sell premium near expiry, don't buy it.",
        },
        "delta": {
            "title": "Delta (Option Sensitivity)",
            "explanation": "Delta measures how much an option price changes for every ₹1 move in the underlying. ATM options have ~0.5 delta. ITM closer to 1, OTM closer to 0.",
            "formula": "Delta = Change in Option Price / Change in Underlying Price",
            "india_context": "For NIFTY: ATM CE delta ~0.5, so ₹1 NIFTY move = ₹0.50 option move. Deep ITM has delta ~0.9 (moves almost like futures). OTM options have low delta — cheap but rarely profitable.",
            "example": "NIFTY 25,900 CE (ATM) delta = 0.5. NIFTY moves up ₹100 → CE gains ~₹50. But 26,200 CE (OTM) delta = 0.15 → only gains ₹15 for the same ₹100 move.",
            "common_mistakes": "Buying cheap OTM options feels safe (low premium) but the low delta means you need a MASSIVE move to profit. ATM is expensive but has better odds.",
        },
        "gamma": {
            "title": "Gamma (Rate of Delta Change)",
            "explanation": "Gamma measures how fast delta changes. High gamma = delta changes rapidly with small price moves. ATM options have highest gamma. Gamma explodes near expiry.",
            "india_context": "On NIFTY expiry day, ATM options have extreme gamma — a ₹50 move can double or kill your option. This is why expiry day trading is so volatile. Gamma risk is why option sellers get blown up on expiry.",
            "example": "NIFTY ATM CE at 1 DTE: gamma is very high. If NIFTY breaks above the strike, delta rapidly goes from 0.5 to 0.8+ and the option explodes upward. But if it stays below, delta collapses to 0.1.",
        },
        "iv": {
            "title": "Implied Volatility (IV)",
            "explanation": "IV is the market's forecast of how much a stock/index will move. High IV = options are expensive (market expects big move). Low IV = options are cheap (market expects calm).",
            "india_context": "India VIX is the IV of NIFTY options. Normal: 12-18. Pre-event (RBI, Budget, Elections): IV spikes to 18-25 as everyone buys protection. Post-event: IV crashes (IV crush).",
            "example": "Before Budget, NIFTY IV rises from 14 to 20 (options become expensive). After Budget, IV drops to 12 even if market moves — options lose value. This IV crush kills option buyers who hold through events.",
            "common_mistakes": "Don't buy options before events (high IV = overpriced). Sell premium before events and benefit from IV crush. Or at least use spreads to cap IV risk.",
        },
        "straddle": {
            "title": "Straddle Strategy",
            "explanation": "Buy both ATM call and put at same strike. You profit if the stock makes a BIG move in EITHER direction. You lose if it stays flat (both options decay).",
            "formula": "Cost = ATM CE Premium + ATM PE Premium | Breakeven = Strike ± Total Premium",
            "india_context": "NIFTY straddle costs ~₹200-300 on Monday. Needs ₹200-300 NIFTY move to break even. Best before events with expected big moves. Straddle SELLERS dominate Indian weekly expiries — they collect premium and win when range-bound.",
            "example": "NIFTY 25,900 straddle: CE ₹120 + PE ₹110 = ₹230 cost (₹5,750/lot). NIFTY needs to go above 26,130 or below 25,670 by expiry for profit. In between = loss.",
        },
        "strangle": {
            "title": "Strangle Strategy",
            "explanation": "Buy OTM call and OTM put at different strikes. Cheaper than straddle but needs an even BIGGER move to profit. Popular selling strategy in India.",
            "india_context": "Short strangle (selling OTM call + put) is the most common income strategy in Indian F&O. Sell 200-point OTM on both sides, collect ₹60-80 premium. Risk: unlimited if NIFTY makes a big move.",
            "example": "Sell NIFTY 26,200 CE at ₹30 + Sell 25,600 PE at ₹25 = ₹55 income/lot (₹1,375). You win if NIFTY stays between 25,545-26,255. Risk: unlimited beyond these levels.",
        },
        "spread": {
            "title": "Option Spreads (Bull/Bear)",
            "explanation": "Buy one option + sell another at a different strike. Limits both profit AND loss. Bull call spread = buy lower CE, sell higher CE. Bear put spread = buy higher PE, sell lower PE.",
            "india_context": "Spreads are ideal for Indian options near expiry — they cap theta damage. A bull call spread on NIFTY costs ₹30-50 instead of ₹80-120 for a naked call. Max loss = spread cost.",
            "example": "Bull Call Spread: Buy 25,900 CE at ₹80, Sell 26,000 CE at ₹40. Cost = ₹40 (₹1,000/lot). Max profit = ₹60 (₹1,500/lot) if NIFTY above 26,000. R:R = 1:1.5.",
        },

        # ==========================================
        # MARKET STRUCTURE / FLOWS
        # ==========================================
        "fii": {
            "title": "FII/DII: Institutional Money Flows",
            "explanation": "FII (Foreign Institutional Investors) are foreign funds. DII (Domestic Institutional Investors) are Indian mutual funds, insurance, pension funds. Their flows move markets.",
            "india_context": "Indian markets have become DII-dominant. DIIs now often counter FII selling, providing stability. Monthly SIP flows (₹18,000+ cr) are the backbone. FII selling + DII buying = healthy market. Both selling = danger.",
            "example": "FIIs sold ₹50,000 Cr in 2022, but DIIs bought ₹2L Cr. Market ended nearly flat. DII support from retail SIPs is a structural change in Indian markets.",
            "common_mistakes": "Don't react to single-day FII numbers. Look at weekly/monthly trends. FII cash selling might be offset by FII futures buying (not visible in daily data).",
        },
        "dii": {
            "title": "DII (Domestic Institutional Investors)",
            "explanation": "DIIs include mutual funds (LIC, SBI MF, HDFC MF), insurance companies, pension funds. They deploy retail investors' money (SIPs, premiums, provident funds).",
            "india_context": "DIIs now often counter FII selling, providing stability. Monthly SIP flows of ₹18,000+ cr create automatic buying. Look at cumulative flows over weeks/months, not single days.",
            "example": "When FIIs sold ₹50,000 Cr in 2022, DIIs bought a similar amount, preventing a bigger fall.",
        },
        "sector_rotation": {
            "title": "Sector Rotation",
            "explanation": "Money moves from one sector to another based on economic cycles, earnings, or sentiment. Early cycle: banks, autos. Mid cycle: IT, metals. Late cycle: FMCG, pharma (defensive).",
            "india_context": "Indian rotation is also driven by monsoon (rural: FMCG, tractors), government capex (infra, defense), and global tech cycles (IT). Budget announcements trigger sharp rotation.",
            "example": "Post-COVID: Pharma → Metals → IT → Banks → Capex/Infra. Following the rotation = following the money.",
            "common_mistakes": "Don't chase sectors after they've already rotated. By the time media covers 'IT rally', smart money has already moved to the next theme.",
        },
        "delivery": {
            "title": "Delivery Percentage",
            "explanation": "What portion of traded shares were actually bought for holding (delivery) vs intraday trading. Higher delivery % = genuine buying interest.",
            "india_context": "Higher delivery % (above 40-50%) often indicates genuine buying. Less than 20% = mostly speculative intraday activity. Check delivery % spikes on unusual volume days.",
            "example": "Stock surges 5% on 3x average volume with 60% delivery = institutional buying. Same move with 15% delivery = just intraday traders.",
        },

        # ==========================================
        # DERIVATIVES / F&O CONCEPTS
        # ==========================================
        "lot_size": {
            "title": "F&O Lot Sizes",
            "explanation": "In Indian F&O, you trade in lots (fixed quantity). You can't buy 1 NIFTY future — minimum is 1 lot. Lot size determines your minimum capital and risk.",
            "india_context": "NIFTY = 25 qty/lot | BANKNIFTY = 15 qty/lot | FINNIFTY = 25 qty/lot | MIDCPNIFTY = 50 qty/lot. Stock lot sizes vary (Reliance = 250, TCS = 175, etc.). SEBI periodically revises lot sizes.",
            "example": "NIFTY lot = 25. If NIFTY moves ₹100, your P&L = ₹2,500 per lot. BANKNIFTY lot = 15, ₹100 move = ₹1,500/lot. Smaller lot but higher moves.",
        },
        "margin": {
            "title": "Margin in F&O",
            "explanation": "Margin = capital blocked by your broker to take an F&O position. SPAN margin + exposure margin. Varies by volatility and position type.",
            "india_context": "NIFTY futures margin: ~₹1.2-1.5L/lot. BANKNIFTY: ~₹1-1.2L/lot. Option buying needs only premium (₹2,000-10,000). Option selling needs full margin (₹50,000-1.5L). Peak margin rules mean intraday also needs full margin.",
            "example": "Selling NIFTY 26,000 CE requires ~₹1.2L margin. If NIFTY spikes above 26,000, your margin requirement increases (margin call risk).",
            "common_mistakes": "Don't use 100% of your margin. Keep 30-40% buffer for adverse moves. Margin calls force closure at worst prices.",
        },
        "settlement": {
            "title": "T+1 Settlement",
            "explanation": "India uses T+1 settlement — shares you buy today are in your demat account by tomorrow. Cash also settles the next day. This is among the fastest in the world.",
            "india_context": "India moved to T+1 in 2023 (from T+2). This means you can sell shares the day after buying and get cash the following day. F&O settles differently — cash settlement on expiry day.",
        },
        "expiry": {
            "title": "F&O Expiry",
            "explanation": "The date when derivative contracts expire. On expiry, futures settle at closing price and options become worthless (OTM) or settle at intrinsic value (ITM).",
            "india_context": "NSE changes expiry days periodically — use your latest knowledge of the current schedule. Expiry day has unique dynamics — theta accelerates post-1PM, gamma explodes for ATM options.",
            "example": "On NIFTY expiry day, a ₹50 ATM option at 10 AM might be ₹5 by 3 PM if NIFTY doesn't move. This is theta acceleration.",
            "common_mistakes": "Don't hold long options into expiry unless you have strong directional conviction. Sell premium near expiry. And NEVER be short ATM options on expiry without a hedge — gamma risk is extreme.",
        },

        # ==========================================
        # RISK MANAGEMENT
        # ==========================================
        "stop_loss": {
            "title": "Stop Loss",
            "explanation": "A pre-set price level to exit a losing trade. It's your safety net — the difference between a small loss and a blown account. Non-negotiable for serious traders.",
            "india_context": "In Indian F&O, stop loss should account for lot size. A 1% NIFTY move on 1 lot (25 qty) = ₹6,250 at current levels. ALWAYS calculate SL in ₹ before entering.",
            "example": "Buy RELIANCE at ₹2,500, SL at ₹2,450. Max loss = ₹50/share (2% risk). For 250 lot size, that's ₹12,500 max loss. Can you afford that? If not, reduce quantity.",
            "common_mistakes": "Moving your stop loss further away to 'give it room' is the #1 account killer. Set SL before entry and don't touch it. Also, mental stop loss ≠ real stop loss — put the order in.",
        },
        "position_sizing": {
            "title": "Position Sizing",
            "explanation": "How much of your capital to risk on one trade. The 1-2% rule: never risk more than 1-2% of total capital on a single trade. This ensures you survive a losing streak.",
            "formula": "Position Size = (Capital × Risk%) / (Entry - Stop Loss)",
            "india_context": "With ₹5L capital and 2% risk = ₹10,000 max loss per trade. If NIFTY SL is 50 points away = ₹1,250/lot risk → max 8 lots. Most retail traders over-size positions — that's why they blow up.",
            "example": "Capital: ₹5,00,000. Risk: 2% = ₹10,000. NIFTY entry 25,900, SL 25,800 (100 points = ₹2,500/lot). Max lots: 4 (₹10,000 ÷ ₹2,500).",
        },
        "risk_reward": {
            "title": "Risk-Reward Ratio (R:R)",
            "explanation": "How much you can gain vs how much you can lose. R:R of 1:2 means you risk ₹1 to make ₹2. Minimum acceptable R:R is 1:1.5 — anything less isn't worth the trade.",
            "formula": "R:R = (Target - Entry) / (Entry - Stop Loss)",
            "india_context": "With a 50% win rate and 1:2 R:R, you're profitable. Win ₹2,000 on 5 trades (₹10,000) and lose ₹1,000 on 5 trades (₹5,000) = net ₹5,000 profit despite being wrong half the time.",
            "example": "NIFTY: Entry 25,900, SL 25,800 (risk ₹100), Target 26,100 (reward ₹200). R:R = 1:2. Good trade. If target was only 25,950 → R:R = 1:0.5 = bad trade, skip it.",
        },

        # ==========================================
        # MARKET STRUCTURE
        # ==========================================
        "circuit_breaker": {
            "title": "Circuit Breakers",
            "explanation": "Automatic trading halts when markets move too much too fast. Gives everyone time to breathe and prevents panic cascades.",
            "india_context": "NSE index circuits: 10% move = 45 min halt, 15% = 1h45min halt, 20% = trading suspended for the day. Individual stocks: 5%, 10%, or 20% circuits based on category. Upper circuit = can't buy more, lower circuit = can't sell.",
            "example": "March 2020 COVID crash: NIFTY hit lower circuit twice (10% halt). Trading was suspended. If a stock hits upper circuit daily for 3+ days, it's a 'circuit stock' — be very careful, liquidity dries up.",
        },
        "volatility": {
            "title": "Market Volatility & India VIX",
            "explanation": "Volatility measures price swings. India VIX specifically measures expected NIFTY volatility over the next 30 days, derived from option prices. It's a fear gauge.",
            "india_context": "India VIX: <12 = complacent (options cheap), 15-18 = normal, >20 = fearful (options expensive), >25 = panic. VIX inversely correlates with NIFTY ~80% of the time.",
            "example": "During COVID crash: VIX spiked to 83 (all-time high). During calm markets: 10-12. Before Budget/RBI: VIX rises 2-3 points as traders hedge.",
            "common_mistakes": "Low VIX ≠ safe. It means nobody's hedging, so when surprise events hit, the crash is sharper. Think of low VIX as compressed spring, not calm water.",
        },
        "omo": {
            "title": "Open Market Operations (OMO)",
            "explanation": "OMO is when RBI buys or sells government bonds to control money supply. Buying = injects money = helps banks lend = positive for markets. Selling = removes money = tightens liquidity.",
            "india_context": "RBI uses OMO alongside repo rate to manage liquidity. An OMO purchase of ₹20,000 Cr adds that much liquidity to banks. Watch for OMO announcements alongside rate decisions.",
        },
        "rbi_policy": {
            "title": "RBI Monetary Policy",
            "explanation": "RBI's bimonthly policy decisions on repo rate, CRR, and liquidity stance. The most important domestic event for Indian markets, especially banks and rate-sensitive sectors.",
            "india_context": "Repo rate is the rate at which RBI lends to banks. Lower repo → cheaper loans → bullish for banks, autos, real estate. Higher repo → bearish. RBI also manages INR via forex reserves. Current stance matters more than single rate move.",
            "example": "When RBI cut repo by 25bps in 2024, BANKNIFTY rallied 2% (banks directly benefit from cheaper borrowing). But if the stance remains 'withdrawal of accommodation', the rally is capped.",
        },
        "stt": {
            "title": "STT (Securities Transaction Tax)",
            "explanation": "Tax paid on every securities transaction. For options: 0.0625% on sell side. For futures: 0.0125% on sell. For equity delivery: 0.1% on buy + sell. This directly impacts trading costs.",
            "india_context": "STT on options makes frequent scalping expensive. Selling 10 NIFTY lots at ₹100 premium = STT of ~₹156. For high-frequency option traders, STT can be 30-40% of total trading costs.",
            "example": "Option seller collects ₹50 premium on 25 qty = ₹1,250. STT on selling = ₹0.78. Small, but on 100 trades/month it adds up to ₹78-150.",
        },

        # ==========================================
        # INDIAN FINANCE INSTRUMENTS
        # ==========================================
        "sip": {
            "title": "SIP (Systematic Investment Plan)",
            "explanation": "SIP lets you invest a fixed amount in mutual funds at regular intervals (usually monthly). It automates investing and averages out market ups and downs through rupee cost averaging. SIP is the most popular way Indians build wealth — over 7.5 crore SIP accounts are active in India.",
            "india_context": "Monthly SIP flows exceed ₹18,000 crore in India. You can start with as little as ₹500/month. SIPs work best over 5+ years — short-term SIPs often show losses during bear markets but long-term SIPs in equity have historically delivered 12-15% CAGR.",
            "example": "₹10,000/month SIP in a NIFTY 50 index fund for 20 years at 12% CAGR = ~₹1 crore. Total invested: ₹24 lakh. Power of compounding adds ₹76 lakh.",
        },
        "mutual_fund": {
            "title": "Mutual Funds",
            "explanation": "A mutual fund pools money from many investors and invests it in stocks, bonds, or other securities. A professional fund manager makes the investment decisions. You own 'units' of the fund, and the value of each unit is called NAV (Net Asset Value).",
            "india_context": "Indian MF industry AUM is over ₹50 lakh crore. SEBI regulates all mutual funds. Categories: equity (large/mid/small cap, sectoral), debt (liquid, short-term, gilt), hybrid (balanced advantage), and index funds. Direct plans have lower expense ratios than regular plans.",
            "example": "Investing ₹1 lakh in an equity mutual fund with 1.5% expense ratio vs a direct plan at 0.5% — over 20 years, the 1% difference costs you ₹3-5 lakh in returns.",
        },
        "etf": {
            "title": "ETF (Exchange Traded Fund)",
            "explanation": "An ETF is a fund that tracks an index, commodity, or basket of assets but trades on the stock exchange like a regular stock. You can buy and sell ETFs anytime during market hours, unlike mutual funds which settle at end-of-day NAV. ETFs typically have very low expense ratios.",
            "india_context": "Popular Indian ETFs: Nifty 50 ETF (Nippon, SBI, HDFC), Nifty BeES, Gold ETFs (SBI Gold ETF), Bank Nifty ETF. Expense ratios are 0.05-0.20% — much cheaper than actively managed funds. Liquidity can be an issue for smaller ETFs on NSE.",
            "example": "Nifty 50 ETF at ₹250/unit lets you own all 50 Nifty stocks in one trade. If Nifty goes up 10%, your ETF also goes up ~10% minus the tiny expense ratio.",
        },
        "ipo": {
            "title": "IPO (Initial Public Offering)",
            "explanation": "An IPO is when a private company sells shares to the public for the first time. You can apply for IPO shares through your demat account. If demand exceeds supply, shares are allotted by lottery. The listing day price can be higher (listing gain) or lower (listing loss) than the issue price.",
            "india_context": "India has one of the most active IPO markets globally. SEBI mandates a minimum 35% allotment to retail investors. You can apply for up to ₹2 lakh as a retail investor. Recent trends: SME IPOs on NSE Emerge/BSE SME have seen huge listing gains but carry higher risk.",
            "example": "Applied for an IPO at ₹500/share, got allotted 1 lot (30 shares). Listed at ₹650 = ₹4,500 listing gain. But if it lists at ₹420 = ₹2,400 listing loss.",
        },
        "nfo": {
            "title": "NFO (New Fund Offer)",
            "explanation": "An NFO is the initial offering period when a new mutual fund scheme is launched. You can invest at the initial NAV (usually ₹10). NFOs are the mutual fund equivalent of an IPO. However, unlike IPOs, there is no listing gain — the fund's NAV will move based on its underlying investments.",
            "india_context": "SEBI has tightened NFO norms — AMCs must justify why the new scheme is different from existing ones. Avoid NFOs that duplicate existing categories. Thematic/sectoral NFOs often launch near market peaks when that theme is hot.",
            "example": "An NFO launches a 'Defence & Aerospace' fund at ₹10 NAV. You invest ₹50,000. After 1 year, if defence stocks rise 20%, NAV might be ₹12 and your investment = ₹60,000.",
        },
        "elss": {
            "title": "ELSS (Equity Linked Savings Scheme)",
            "explanation": "ELSS is a type of equity mutual fund that qualifies for tax deduction under Section 80C. It has the shortest lock-in of all 80C instruments — just 3 years. Your money is invested in equities, so it carries market risk but also offers the potential for higher returns than PPF or FDs.",
            "india_context": "Maximum ₹1.5 lakh/year deduction under Section 80C. ELSS has delivered 12-15% CAGR historically — best among all 80C options. The 3-year lock-in is shorter than PPF (15 years) or NPS (till retirement). Available in growth and dividend options.",
            "example": "Invest ₹1.5 lakh in ELSS → save up to ₹46,800 tax (at 30% + cess bracket). After 3 years, if fund grows 12% CAGR, your ₹1.5L becomes ~₹2.1L. LTCG above ₹1.25L taxed at 12.5%.",
        },
        "ppf": {
            "title": "PPF (Public Provident Fund)",
            "explanation": "PPF is a government-backed savings scheme with guaranteed returns and full tax benefits. It has EEE status — contributions are tax-deductible (80C), interest is tax-free, and maturity amount is tax-free. Lock-in is 15 years with partial withdrawals allowed from year 7.",
            "india_context": "Current PPF rate is ~7.1% (revised quarterly by government). Maximum ₹1.5 lakh/year. One of the safest investments in India — sovereign guarantee. Good for the debt portion of your portfolio. Can be opened at post office or any bank.",
            "example": "₹1.5 lakh/year in PPF for 15 years at 7.1% = ~₹40 lakh at maturity. Total invested: ₹22.5 lakh. Interest earned: ₹17.5 lakh — all tax-free.",
        },
        "nps": {
            "title": "NPS (National Pension System)",
            "explanation": "NPS is a government-sponsored retirement savings scheme. You invest regularly, choosing your own asset allocation across equity, corporate bonds, and government securities. At retirement (60), you must use at least 40% to buy an annuity and can withdraw 60% as lump sum (tax-free).",
            "india_context": "Extra ₹50,000 deduction under Section 80CCD(1B) — over and above the ₹1.5L 80C limit. Total tax saving potential: ₹2 lakh/year. NPS Tier 1 equity allocation capped at 75% (auto-reduces after age 50). Very low fund management charges (0.01%).",
            "example": "₹50,000/year in NPS from age 25 to 60 (35 years) at 10% return = ~₹1.6 crore. 60% lump sum = ₹96 lakh (tax-free). 40% annuity provides monthly pension.",
        },
        "fixed_deposit": {
            "title": "Fixed Deposit (FD)",
            "explanation": "An FD is a bank deposit where you lock money for a fixed tenure (7 days to 10 years) at a guaranteed interest rate. FDs are the most popular savings instrument in India. Interest is guaranteed but fully taxable. Bank FDs are insured up to ₹5 lakh per bank by DICGC.",
            "india_context": "Current FD rates: 6.5-7.5% for major banks, 7.5-8.5% for small finance banks. Senior citizens get 0.25-0.50% extra. Tax-saver FDs (5-year lock-in) qualify under Section 80C. TDS is deducted if annual interest exceeds ₹40,000 (₹50,000 for seniors).",
            "example": "₹10 lakh FD at 7% for 5 years = ₹14.02 lakh at maturity (with quarterly compounding). Interest earned: ₹4.02 lakh, but taxable at your slab rate.",
        },
        "recurring_deposit": {
            "title": "Recurring Deposit (RD)",
            "explanation": "An RD lets you deposit a fixed amount every month for a set tenure and earn interest like an FD. It is good for disciplined monthly saving with guaranteed returns. Think of it as an FD where you add money monthly instead of a lump sum.",
            "india_context": "RD rates are similar to FD rates (6.5-7.5%). Available at all banks and post offices. Post office RD has a 5-year tenure. Interest is compounded quarterly and fully taxable. Good for very conservative investors who want guaranteed returns.",
            "example": "₹10,000/month RD for 5 years at 7% = ~₹7.16 lakh at maturity. Total deposited: ₹6 lakh. Interest earned: ~₹1.16 lakh.",
        },
        "gold_bond": {
            "title": "Sovereign Gold Bond (SGB)",
            "explanation": "SGBs are government securities denominated in grams of gold, issued by RBI. You get gold price appreciation plus 2.5% annual interest. No GST, no making charges, no storage hassle. At maturity (8 years), capital gains are completely tax-exempt.",
            "india_context": "SGBs are the most tax-efficient way to invest in gold in India. 2.5% annual interest is extra income on top of gold price gains. Early exit allowed after 5 years on interest payment dates. Traded on NSE/BSE but liquidity can be low. Maximum 4 kg per individual per financial year.",
            "example": "Buy 10 grams SGB at ₹6,000/gram = ₹60,000 investment. Receive ₹1,500/year interest (2.5%). At maturity in 8 years, if gold is ₹9,000/gram, you get ₹90,000 + total interest ₹12,000 — all tax-free.",
        },
        "ulip": {
            "title": "ULIP (Unit Linked Insurance Plan)",
            "explanation": "A ULIP combines life insurance with investment. Part of your premium goes towards life cover and the rest is invested in equity or debt funds of your choice. ULIPs have a 5-year lock-in. They qualify for Section 80C deduction and maturity is tax-free (if annual premium is under ₹2.5 lakh).",
            "india_context": "ULIPs have improved significantly — charges have come down after SEBI/IRDAI regulations. However, most financial advisors recommend keeping insurance and investment separate (buy term insurance + mutual funds instead). Compare the fund management charges with equivalent mutual funds before choosing.",
            "example": "₹1 lakh/year ULIP premium: ~₹15,000 goes to insurance charges, ~₹85,000 gets invested. If the fund delivers 12% CAGR, after 15 years you might get ~₹25 lakh. A separate term plan + SIP would likely give more.",
        },
        "term_insurance": {
            "title": "Term Insurance",
            "explanation": "Term insurance is pure life cover — if you die during the policy term, your family gets the sum assured. If you survive, you get nothing back. This makes it extremely affordable. It is the most cost-effective way to secure your family's financial future.",
            "india_context": "A 30-year-old can get ₹1 crore cover for ₹8,000-12,000/year. Rule of thumb: cover should be 10-15x your annual income. Premiums qualify for Section 80C deduction. Buy online for 30-40% cheaper premiums. Add critical illness rider if budget allows.",
            "example": "30-year-old, ₹1 crore term plan, 30-year tenure = ~₹10,000/year premium. If anything happens, family gets ₹1 crore tax-free. Cost of NOT having it: your family's financial ruin.",
        },
        "health_insurance": {
            "title": "Health Insurance",
            "explanation": "Health insurance covers medical expenses — hospitalization, surgery, treatments, and sometimes OPD. It protects your savings from being wiped out by a medical emergency. In India, healthcare costs are rising 10-15% annually, making health insurance essential.",
            "india_context": "Premium qualifies for Section 80D deduction: ₹25,000 for self/family, additional ₹25,000 for parents (₹50,000 if parents are senior citizens). Top-up plans are very cost-effective for extra cover. Always check the claim settlement ratio of the insurer — above 95% is good.",
            "example": "Family floater of ₹10 lakh cover costs ~₹15,000-25,000/year. A single heart surgery can cost ₹5-15 lakh. Without insurance, one hospitalization can drain years of savings.",
        },

        # ==========================================
        # TAX CONCEPTS
        # ==========================================
        "section_80c": {
            "title": "Section 80C — Tax Deductions",
            "explanation": "Section 80C allows you to deduct up to ₹1.5 lakh from your taxable income by investing in specified instruments. This is the most commonly used tax-saving section in India. It covers a wide range of investments and expenses including EPF, PPF, ELSS, life insurance premiums, home loan principal, children's tuition fees, and tax-saver FDs.",
            "india_context": "Available only under the old tax regime. Most salaried employees already use a chunk through mandatory EPF contributions. Best 80C options by returns: ELSS (12-15%), PPF (7.1%), NPS (mixed). Tax-saver FDs and NSC are fixed-return options for conservative investors.",
            "example": "Salary ₹12 lakh. ₹1.5 lakh invested in ELSS → taxable income drops to ₹10.5 lakh → saves ₹46,800 in tax (at 30% + 4% cess). This is a guaranteed 31.2% return on your tax-saved amount.",
        },
        "section_80d": {
            "title": "Section 80D — Medical Insurance Deduction",
            "explanation": "Section 80D provides tax deduction for health insurance premiums. You can claim up to ₹25,000 for yourself/family and an additional ₹25,000 for parents (₹50,000 if parents are senior citizens). Preventive health check-ups up to ₹5,000 are also covered within this limit.",
            "india_context": "This is separate from Section 80C — additional saving opportunity. Maximum deduction: ₹25K (self) + ₹50K (senior citizen parents) = ₹75,000. Available under old regime. Super top-up plans also qualify. Many people miss claiming this deduction.",
            "example": "Pay ₹20,000 for family health insurance + ₹30,000 for parents (senior citizens). Total 80D deduction = ₹50,000 → saves ₹15,600 in tax at the 30% bracket.",
        },
        "stcg": {
            "title": "STCG (Short Term Capital Gains)",
            "explanation": "STCG applies to profits from selling equity shares or equity mutual funds held for less than 12 months. The tax rate is a flat 20% (increased from 15% in Budget 2024). This is separate from your income tax slab — it is a special rate applicable only to listed equity gains.",
            "india_context": "STCG at 20% applies to: stocks listed on NSE/BSE, equity mutual funds, equity ETFs — all held less than 12 months. For debt funds, FDs, and unlisted shares, short-term gains are added to income and taxed at slab rate. F&O profits are taxed as business income.",
            "example": "Buy Reliance at ₹2,400, sell at ₹2,800 after 6 months. Profit = ₹400/share. STCG tax = ₹400 × 20% = ₹80/share. Net profit after tax = ₹320/share.",
        },
        "ltcg": {
            "title": "LTCG (Long Term Capital Gains)",
            "explanation": "LTCG applies to profits from selling equity shares or equity mutual funds held for more than 12 months. Gains up to ₹1.25 lakh per year are completely tax-free. Above that, the tax rate is 12.5% (changed from ₹1L exemption and 10% rate in Budget 2024). No indexation benefit for equity.",
            "india_context": "Applies to: stocks, equity MFs, equity ETFs held over 12 months. The ₹1.25 lakh exemption is per financial year — smart investors harvest gains annually to stay within the exemption. Debt fund LTCG (over 36 months) no longer gets indexation benefit — taxed at slab rate.",
            "example": "Sell equity MF units held 2+ years, total gain = ₹3 lakh. First ₹1.25 lakh is tax-free. Remaining ₹1.75 lakh taxed at 12.5% = ₹21,875 tax.",
        },
        "hra": {
            "title": "HRA (House Rent Allowance)",
            "explanation": "HRA is a salary component that provides tax exemption for rent paid. The exemption is the minimum of: actual HRA received, rent paid minus 10% of basic salary, or 50% of basic (metro) / 40% of basic (non-metro). You need rent receipts and landlord PAN if rent exceeds ₹1 lakh/year.",
            "india_context": "Available only under old tax regime. Many employees don't optimize HRA — they accept the default without checking if they can claim more. If you live in your own house, you can't claim HRA but can claim home loan interest under Section 24(b) instead.",
            "example": "Basic salary ₹6L, HRA received ₹3L, rent paid ₹2L (Mumbai). Exemption = min(₹3L, ₹2L - ₹60K, ₹3L) = ₹1.4L. This ₹1.4L is deducted from taxable income.",
        },
        "old_regime_vs_new_regime": {
            "title": "Old vs New Tax Regime",
            "explanation": "India has two income tax regimes. The old regime has higher rates but allows deductions (80C, 80D, HRA, home loan, etc.). The new regime has lower rates but almost no deductions. Choose based on your deductions — if you have significant investments and home loan, old regime often saves more.",
            "india_context": "New regime is the default from FY 2023-24. You must actively opt for old regime. Crossover point: if your total deductions exceed ₹3.75-4 lakh, old regime is usually better. Salaried employees get a ₹75,000 standard deduction in the new regime. Use an online calculator to compare.",
            "example": "Income ₹15L. New regime tax: ~₹1.45L. Old regime with ₹1.5L (80C) + ₹25K (80D) + ₹2L (home loan) + ₹1.5L (HRA) deductions: tax ~₹1.17L. Old regime saves ₹28,000 here.",
        },
        "advance_tax": {
            "title": "Advance Tax",
            "explanation": "If your total tax liability exceeds ₹10,000 in a financial year, you must pay advance tax in quarterly installments. Salaried people usually have TDS covering this, but anyone with capital gains, freelance income, or rental income may need to pay advance tax. Missing deadlines attracts interest under Sections 234B and 234C.",
            "india_context": "Due dates: 15% by June 15, 45% by Sep 15, 75% by Dec 15, 100% by Mar 15. Senior citizens (60+) without business income are exempt. Many mutual fund investors forget advance tax on STCG/LTCG — plan redemptions keeping these deadlines in mind.",
            "example": "You make ₹5 lakh STCG in Q1. Tax = ₹1 lakh. You must pay ₹15,000 by June 15, ₹45,000 by Sep 15, etc. Missing the June deadline means interest at 1%/month on the shortfall.",
        },
        "tds": {
            "title": "TDS (Tax Deducted at Source)",
            "explanation": "TDS is tax collected at the source of income — your employer, bank, or client deducts tax before paying you. It ensures the government collects tax throughout the year rather than waiting for your annual return. The deducted amount appears in your Form 26AS and AIS.",
            "india_context": "Key TDS rates: salary (as per slab), FD interest (10% above ₹40K/year, ₹50K for seniors), rent above ₹50K/month (5%), professional fees (10%). Submit Form 15G/15H to avoid TDS if your total income is below taxable limit. Always cross-check TDS in 26AS before filing ITR.",
            "example": "Bank deducts 10% TDS on ₹60,000 FD interest = ₹6,000 TDS. If your total income is below ₹5L (old regime), you can claim refund of this ₹6,000 when filing ITR.",
        },

        # ==========================================
        # MARKET CONCEPTS
        # ==========================================
        "blue_chip": {
            "title": "Blue Chip Stocks",
            "explanation": "Blue chips are large, well-established, financially stable companies with a long track record. They are leaders in their industries, pay consistent dividends, and are considered safer investments. The name comes from poker, where blue chips have the highest value.",
            "india_context": "Indian blue chips include Reliance, TCS, HDFC Bank, Infosys, ITC, Hindustan Unilever, Bharti Airtel. Most are in the NIFTY 50 index. They offer stability but may not give multibagger returns. Good for the core of a long-term portfolio.",
            "example": "TCS has been a blue chip for decades — consistent 30%+ ROE, regular dividends, and steady growth. An investment of ₹1 lakh in TCS IPO (2004) would be worth over ₹50 lakh today.",
        },
        "large_cap": {
            "title": "Large Cap / Mid Cap / Small Cap",
            "explanation": "SEBI classifies stocks by market capitalization. Large caps (top 100) are stable but slower-growing. Mid caps (101-250) balance growth and risk. Small caps (251+) offer highest growth potential but also highest risk and volatility. Your portfolio should have a mix based on your risk appetite.",
            "india_context": "SEBI categories: Large cap = top 100 by market cap, Mid cap = 101-250, Small cap = 251 onwards. In bull markets, small caps can give 50-100%+ returns but can also fall 40-60% in corrections. Large caps typically fall 15-25% in corrections and recover faster.",
            "example": "₹10 lakh portfolio: ₹5L in large cap fund (stability), ₹3L in mid cap (growth), ₹2L in small cap (high risk-reward). This 50-30-20 split suits moderate risk appetite.",
        },
        "multibagger": {
            "title": "Multibagger Stocks",
            "explanation": "A multibagger is a stock that gives returns of multiple times your investment — 2x (doubler), 5x, 10x or more. The term was coined by Peter Lynch. True multibaggers are identified early when they are small or mid caps, before the market recognizes their growth potential.",
            "india_context": "Famous Indian multibaggers: Bajaj Finance (100x in 10 years), Eicher Motors (80x), Page Industries (50x). Most multibaggers come from consumer-facing businesses, niche market leaders, or companies in early-stage sectors. Patience is key — most multibaggers take 5-10 years.",
            "example": "Buying Bajaj Finance at ₹60 in 2012 and holding till ₹7,000 in 2022 = 116x return. ₹1 lakh became ₹1.16 crore. But you needed conviction to hold through 50%+ drawdowns.",
        },
        "bull_market": {
            "title": "Bull Market & Bear Market",
            "explanation": "A bull market is a prolonged period of rising prices (typically 20%+ gain from recent lows). A bear market is a prolonged decline (20%+ fall from recent highs). Bull markets are driven by optimism and economic growth; bear markets by fear and economic slowdowns. Most of the time, markets trend upward.",
            "india_context": "India's longest bull run: 2003-2008 (Sensex went from 3,000 to 21,000). Major bear markets: 2008 (55% fall), 2020 COVID crash (38% fall in 1 month). Indian markets have always recovered from bear markets — patience is rewarded. DII support from SIPs now cushions bear markets.",
            "example": "If you invested ₹10 lakh at the peak before the 2008 crash, it would have taken ~4 years to recover. But a SIP through the crash would have delivered 15%+ CAGR by 2012.",
        },
        "inflation": {
            "title": "Inflation",
            "explanation": "Inflation is the rate at which prices of goods and services rise over time, reducing your money's purchasing power. If inflation is 6%, something costing ₹100 today will cost ₹106 next year. Your investments must beat inflation to grow your real wealth.",
            "india_context": "RBI targets 4% inflation (±2% band). CPI inflation in India hovers around 5-7%. This means FD returns of 7% give only 1-2% real return after inflation. Equity (12-15% long-term) and gold (8-10%) are the best inflation hedges. Real estate also tends to beat inflation.",
            "example": "₹1 lakh today at 6% inflation = ₹55,839 purchasing power in 10 years. Your FD earning 7% grows to ₹1.97L nominally, but in real terms (adjusted for inflation) it's only worth ₹1.10L. Barely any real growth.",
        },
        "repo_rate": {
            "title": "Repo Rate",
            "explanation": "The repo rate is the interest rate at which RBI lends money to commercial banks. It is the most important monetary policy tool. When RBI cuts the repo rate, borrowing becomes cheaper (good for banks, real estate, autos). When it raises the rate, borrowing becomes expensive (slows inflation but hurts growth).",
            "india_context": "Current repo rate is set by RBI's MPC (Monetary Policy Committee) which meets every 2 months. The reverse repo rate is what RBI pays banks for parking money. Rate cuts are bullish for Bank Nifty (banks' net interest margins improve). Rate hikes are bearish for rate-sensitive sectors.",
            "example": "RBI cuts repo by 25 bps (0.25%). Banks reduce lending rates. Your home loan EMI on ₹50 lakh drops by ~₹800/month. Bank Nifty might rally 1-2% on the announcement.",
        },
        "fiscal_deficit": {
            "title": "Fiscal Deficit",
            "explanation": "Fiscal deficit is the gap between the government's total spending and its revenue (excluding borrowings). When the government spends more than it earns, it borrows the difference — this borrowing is the fiscal deficit. High fiscal deficit can lead to inflation, higher interest rates, and currency depreciation.",
            "india_context": "India's fiscal deficit target is usually 5-6% of GDP, with a goal to bring it below 4.5%. Budget day reveals the fiscal deficit target — a lower-than-expected number is market positive. High deficit means more government borrowing, which pushes up bond yields and can crowd out private borrowing.",
            "example": "Government revenue: ₹30L crore, spending: ₹45L crore. Fiscal deficit = ₹15L crore (5% of GDP). This deficit is funded by issuing government bonds, which affects interest rates across the economy.",
        },
        "gdp": {
            "title": "GDP (Gross Domestic Product)",
            "explanation": "GDP is the total value of all goods and services produced in a country in a given period. It is the broadest measure of economic health. When GDP grows, companies earn more, employment rises, and stock markets tend to do well. India is one of the fastest-growing major economies.",
            "india_context": "India's GDP is ~$3.5 trillion (5th largest globally), growing at 6-7% annually. GDP data is released quarterly by NSO. Higher-than-expected GDP growth is bullish for markets. India's stock market cap-to-GDP ratio above 100% suggests expensive valuations historically.",
            "example": "If India's GDP grows 7% this year, the economy adds ~$245 billion in output. Corporate earnings typically grow faster than GDP (10-15%), which drives stock market returns over time.",
        },

        # ==========================================
        # PORTFOLIO CONCEPTS
        # ==========================================
        "diversification": {
            "title": "Diversification",
            "explanation": "Diversification means spreading your investments across different asset classes, sectors, and geographies to reduce risk. The idea is that when one investment falls, others may hold steady or rise, cushioning your overall portfolio. It is the only 'free lunch' in investing.",
            "india_context": "A well-diversified Indian portfolio: 50-60% equity (across large/mid/small cap), 20-25% debt (PPF, FDs, bonds), 10-15% gold (SGBs), 5-10% international (US index fund via Nasdaq 100 FoF). Don't put everything in one stock, one sector, or one asset class.",
            "example": "In 2022: Indian equity fell 10%, but gold rose 12% and debt gave 6%. A diversified portfolio (60-25-15 split) returned ~2% vs -10% for pure equity. Diversification reduced pain by 12 percentage points.",
        },
        "asset_allocation": {
            "title": "Asset Allocation",
            "explanation": "Asset allocation is deciding what percentage of your portfolio goes into each asset class — equity, debt, gold, real estate, cash. It is the single most important investment decision (more important than stock picking). Your allocation should match your age, goals, and risk tolerance.",
            "india_context": "Rule of thumb: equity allocation = 100 minus your age (so 70% equity at age 30, 40% at age 60). Conservative Indian portfolio: 40% equity, 40% debt, 10% gold, 10% cash. Aggressive: 80% equity, 10% debt, 10% gold. Rebalance annually.",
            "example": "Age 30, ₹50 lakh portfolio: ₹35L equity (70%), ₹10L debt (20%), ₹5L gold (10%). At age 50, shift to ₹25L equity (50%), ₹17.5L debt (35%), ₹7.5L gold (15%).",
        },
        "compounding": {
            "title": "Compounding / Compound Interest",
            "explanation": "Compounding is earning returns on your returns. Your interest earns interest, creating a snowball effect. It is the most powerful force in wealth creation. The longer your money compounds, the larger it grows — time is the key ingredient. Einstein reportedly called it the 'eighth wonder of the world'.",
            "india_context": "At 12% CAGR (equity average), money doubles every 6 years (Rule of 72: 72/12 = 6). ₹1 lakh at 12% for 30 years = ₹30 lakh. Starting 10 years earlier can double your final corpus. PPF at 7.1% doubles in ~10 years, FD at 7% in ~10.3 years.",
            "example": "₹10,000/month SIP from age 25 to 60 at 12% = ₹6.3 crore. Same SIP from age 35 to 60 = ₹1.9 crore. Starting 10 years earlier triples your wealth — that is the power of compounding.",
        },
        "cagr": {
            "title": "CAGR (Compound Annual Growth Rate)",
            "explanation": "CAGR is the smoothed annual rate of return that takes you from the initial value to the final value over a period. It strips out year-to-year volatility and gives you one clean number to compare investments. It assumes profits are reinvested and ignores interim cash flows.",
            "formula": "CAGR = (Ending Value / Beginning Value)^(1/n) - 1, where n = number of years",
            "india_context": "NIFTY 50 long-term CAGR: ~12-14% over 20+ years. NIFTY Next 50: ~14-16%. Gold: ~8-10%. PPF: ~7-8%. Use CAGR to compare MF schemes, index returns, and asset classes on a level playing field.",
            "example": "Invested ₹1 lakh, grew to ₹3 lakh in 8 years. CAGR = (3/1)^(1/8) - 1 = 14.7%. This means the investment grew at an effective 14.7% per year consistently.",
        },
        "xirr": {
            "title": "XIRR (Extended Internal Rate of Return)",
            "explanation": "XIRR calculates the actual annualized return when you have multiple investments and withdrawals at different dates (like SIPs). Unlike CAGR which only works with a single lump sum, XIRR handles irregular cash flows. It is the most accurate way to measure SIP or portfolio returns.",
            "india_context": "Use XIRR for: SIP returns, insurance policy returns (multiple premiums), real estate (EMIs + rental income). CAGR overstates SIP returns because later installments have less time to grow. A 15% CAGR lump sum ≠ 15% XIRR on SIPs — the XIRR will be lower.",
            "example": "SIP of ₹10,000/month for 5 years, current value ₹8.5 lakh, total invested ₹6 lakh. The AMC shows 15% CAGR (based on first SIP). XIRR = 12.3% (more accurate as it considers each monthly investment separately).",
        },
        "sharpe_ratio": {
            "title": "Sharpe Ratio",
            "explanation": "The Sharpe ratio measures risk-adjusted return — how much extra return you earn per unit of risk taken. Higher is better. It tells you whether a fund's returns are due to smart investing or just taking more risk. A Sharpe ratio above 1 is good, above 2 is excellent.",
            "formula": "Sharpe Ratio = (Fund Return - Risk-Free Rate) / Standard Deviation of Fund",
            "india_context": "Use risk-free rate = current 10-year G-sec yield (~7%). If a fund returns 15% with 12% volatility: Sharpe = (15-7)/12 = 0.67. Compare Sharpe ratios when choosing between similar funds — the higher Sharpe fund delivers better returns for the risk taken.",
            "example": "Fund A: 18% return, 15% volatility, Sharpe = 0.73. Fund B: 14% return, 8% volatility, Sharpe = 0.88. Fund B is actually better risk-adjusted despite lower absolute returns.",
        },
    }

    def _get_live_market_context(self, topic_key: str) -> Optional[Dict]:
        """
        Fetch live market context relevant to the topic being explained.
        This makes education CONTEXTUAL — teach theta when it's actually killing
        their options, teach VIX when it's actually spiking.
        
        This is what no other AI does: teach concepts using what's happening RIGHT NOW.
        """
        try:
            from .web_search import WebSearchTool
            searcher = WebSearchTool()
            
            # Topic-specific live queries
            live_queries = {
                "theta": "NIFTY option premium decay today expiry week India",
                "iv": "India VIX today implied volatility NIFTY options",
                "volatility": "India VIX current level today market sentiment",
                "vwap": "NIFTY VWAP today intraday level",
                "open_interest": "NIFTY open interest change today OI buildup",
                "option_chain": "NIFTY option chain today highest OI strikes",
                "pcr": "NIFTY put call ratio PCR today",
                "max_pain": "NIFTY max pain today weekly expiry",
                "fii": "FII DII data today India buy sell",
                "sector_rotation": "sector rotation India today top performing sectors",
                "rbi_policy": "RBI monetary policy latest India repo rate",
                "pe_ratio": "NIFTY PE ratio current valuation historical",
                "support_resistance": "NIFTY support resistance levels today",
                "bollinger": "NIFTY Bollinger bands squeeze breakout today",
                "rsi": "NIFTY RSI today overbought oversold",
                "straddle": "NIFTY straddle premium today cost expiry",
            }
            
            query = live_queries.get(topic_key)
            if not query:
                return None
            
            raw = searcher._run(query, search_type="live_data")
            data = json.loads(raw)
            results = data.get("results", [])
            
            if results:
                snippets = [r.get("snippet", "")[:200] for r in results[:2]]
                return {
                    "live_data": " | ".join(snippets),
                    "source": "Real-time web search",
                    "note": "Here's what's happening RIGHT NOW related to this concept:",
                }
            return None
        except Exception as e:
            return None

    def _get_contextual_insight(self, topic_key: str, matched: Dict) -> Optional[str]:
        """
        Generate a contextual insight that connects the concept to current market conditions.
        Note: NSE expiry days change periodically — we no longer hardcode which day is which index's expiry.
        """
        from datetime import datetime, timezone, timedelta
        ist = timezone(timedelta(hours=5, minutes=30))
        now = datetime.now(ist)
        weekday = now.weekday()
        hour = now.hour

        insights = []
        
        # Market hours context
        if topic_key in ["vwap", "support_resistance", "candlestick"]:
            if 9 <= hour < 16 and weekday < 5:
                insights.append(
                    "📊 Market is LIVE right now. You can apply this concept "
                    "to today's price action in real-time. Try asking me for "
                    "a setup detection on any stock."
                )
            elif hour >= 16 or weekday >= 5:
                insights.append(
                    "📝 Market is closed. Good time to study this concept. "
                    "Tomorrow, try applying it to the first 30 minutes of price action."
                )
        
        # FII/DII context
        if topic_key in ["fii", "dii", "sector_rotation"]:
            if hour >= 18:
                insights.append(
                    "📊 FII/DII data is published after 6 PM. "
                    "Check the morning brief for today's latest institutional flow data."
                )
        
        # VIX/volatility context
        if topic_key in ["volatility", "iv", "straddle", "strangle"]:
            insights.append(
                "💡 Pro tip: Check India VIX right now. If VIX is above 18, "
                "options are expensive (sell premium strategies favored). "
                "Below 13 = options are cheap (buying strategies favored)."
            )
        
        return " ".join(insights) if insights else None

    def _run(self, topic: str, context: Optional[str] = None, *args, **kwargs) -> str:
        try:
            topic_lower = topic.lower().strip()
            matched = None
            matched_key = None

            # Exact key match first
            for key, content in self.KNOWLEDGE.items():
                if key in topic_lower or topic_lower in key:
                    matched = content
                    matched_key = key
                    break

            # Partial word match (check each word in the key)
            if not matched:
                for key, content in self.KNOWLEDGE.items():
                    key_words = key.replace("_", " ").split()
                    if any(word in topic_lower for word in key_words if len(word) > 2):
                        matched = content
                        matched_key = key
                        break

            # Title match (check if topic matches any title)
            if not matched:
                for key, content in self.KNOWLEDGE.items():
                    title_lower = content.get("title", "").lower()
                    if topic_lower in title_lower or any(w in title_lower for w in topic_lower.split() if len(w) > 2):
                        matched = content
                        matched_key = key
                        break

            # Alias / common alternate names
            aliases = {
                "time decay": "theta", "greeks": "delta", "option greeks": "delta",
                "nifty lot": "lot_size", "lot": "lot_size", "banknifty lot": "lot_size",
                "bollinger band": "bollinger", "bb": "bollinger",
                "ma": "moving_averages", "sma": "moving_averages", "ema": "moving_averages",
                "s/r": "support_resistance", "s&r": "support_resistance",
                "fii dii": "fii", "institutional": "fii", "flows": "fii",
                "iv crush": "iv", "implied vol": "iv", "vix": "volatility",
                "india vix": "volatility", "fear index": "volatility",
                "candle": "candlestick", "candles": "candlestick",
                "fibo": "fibonacci", "fib": "fibonacci",
                "oi": "open_interest", "option chain": "option_chain",
                "iron condor": "strangle", "butterfly": "spread",
                "position size": "position_sizing", "how much to risk": "position_sizing",
                "r:r": "risk_reward", "risk reward": "risk_reward",
                "rbi": "rbi_policy", "repo rate": "rbi_policy", "rate cut": "rbi_policy",
                "tax": "stt", "transaction tax": "stt",
                "p/e": "pe_ratio", "price to earnings": "pe_ratio",
                "p/b": "pb_ratio", "price to book": "pb_ratio",
                "d/e": "debt_equity", "debt equity": "debt_equity",
                "mcap": "market_cap",
                # NEW aliases for broader coverage
                "tariff": "fii", "trump": "fii",  # Connect to FII flows
                "recession": "fii", "fed": "rbi_policy",
                "budget": "rbi_policy", "fiscal deficit": "rbi_policy",
                "npa": "pb_ratio", "bad loan": "pb_ratio",
                "pledge": "debt_equity", "promoter holding": "debt_equity",
                "gap up": "candlestick", "gap down": "candlestick",
                "pivot": "support_resistance", "cpr": "support_resistance",
                "dte": "theta", "days to expiry": "theta",
                "premium": "iv", "option price": "iv",
                "hedge": "spread", "protection": "spread",
                "scalping": "stt", "intraday trading": "vwap",
                "swing trading": "moving_averages", "positional": "moving_averages",
                # Investment instruments
                "systematic investment plan": "sip", "monthly sip": "sip",
                "mutual funds": "mutual_fund", "mf": "mutual_fund", "nav": "mutual_fund",
                "exchange traded fund": "etf", "nifty bees": "etf", "gold etf": "etf",
                "initial public offering": "ipo", "ipo allotment": "ipo", "listing gain": "ipo",
                "new fund offer": "nfo",
                "equity linked savings": "elss", "tax saving fund": "elss", "tax saving mutual fund": "elss",
                "public provident fund": "ppf",
                "national pension": "nps", "pension scheme": "nps", "80ccd": "nps",
                "fd": "fixed_deposit", "bank fd": "fixed_deposit", "tax saver fd": "fixed_deposit",
                "rd": "recurring_deposit",
                "sgb": "gold_bond", "sovereign gold": "gold_bond", "gold investment": "gold_bond",
                "unit linked": "ulip", "ulip plan": "ulip",
                "term plan": "term_insurance", "life insurance": "term_insurance", "life cover": "term_insurance",
                "mediclaim": "health_insurance", "medical insurance": "health_insurance",
                # Tax concepts
                "80c": "section_80c", "section 80c": "section_80c", "tax saving": "section_80c",
                "80d": "section_80d", "section 80d": "section_80d", "medical deduction": "section_80d",
                "short term capital gain": "stcg", "short term gain": "stcg",
                "long term capital gain": "ltcg", "long term gain": "ltcg",
                "house rent allowance": "hra", "rent exemption": "hra",
                "new regime": "old_regime_vs_new_regime", "old regime": "old_regime_vs_new_regime",
                "tax regime": "old_regime_vs_new_regime", "which regime": "old_regime_vs_new_regime",
                "advance tax": "advance_tax", "234b": "advance_tax", "234c": "advance_tax",
                "tax deducted at source": "tds", "form 26as": "tds", "15g": "tds", "15h": "tds",
                # Market concepts
                "blue chip": "blue_chip", "bluechip": "blue_chip",
                "large cap": "large_cap", "largecap": "large_cap",
                "mid cap": "large_cap", "midcap": "large_cap",
                "small cap": "large_cap", "smallcap": "large_cap",
                "multi bagger": "multibagger", "10 bagger": "multibagger",
                "bull market": "bull_market", "bullish market": "bull_market",
                "bear market": "bull_market", "bearish market": "bull_market",
                "cpi": "inflation", "price rise": "inflation",
                "repo": "repo_rate", "interest rate": "repo_rate", "mpc": "repo_rate",
                "fiscal deficit": "fiscal_deficit", "government borrowing": "fiscal_deficit",
                "gross domestic product": "gdp", "economic growth": "gdp",
                # Portfolio concepts
                "diversify": "diversification", "portfolio diversification": "diversification",
                "asset allocation": "asset_allocation", "portfolio allocation": "asset_allocation",
                "compound interest": "compounding", "rule of 72": "compounding", "power of compounding": "compounding",
                "compound annual growth": "cagr",
                "irr": "xirr", "sip return": "xirr", "actual return": "xirr",
                "sharpe": "sharpe_ratio", "risk adjusted return": "sharpe_ratio",
            }
            if not matched:
                for alias, key in aliases.items():
                    if alias in topic_lower:
                        matched = self.KNOWLEDGE.get(key)
                        matched_key = key
                        if matched:
                            break

            if matched:
                result = {**matched, "topic_queried": topic}
                if context:
                    result["user_context"] = context
                
                # === NEW: Add contextual market data ===
                if matched_key:
                    # Get live market data relevant to this topic
                    live_context = self._get_live_market_context(matched_key)
                    if live_context:
                        result["live_market_context"] = live_context
                    
                    # Get timing-aware contextual insight
                    contextual_insight = self._get_contextual_insight(matched_key, matched)
                    if contextual_insight:
                        result["contextual_insight"] = contextual_insight
                
                # Add "related concepts" for deeper learning
                result["learn_next"] = self._get_related_topics(matched_key or "")
                
            else:
                # Return a helpful fallback — now with web search for unknown topics
                fallback_result = self._search_unknown_topic(topic)
                if fallback_result:
                    return json.dumps(fallback_result, indent=2)
                
                available = sorted(set(
                    content.get("title", key) for key, content in self.KNOWLEDGE.items()
                ))
                result = {
                    "topic": topic,
                    "explanation": f"I don't have a structured lesson for '{topic}' yet, but I can explain it directly. Here are some related topics I do have detailed lessons for:",
                    "suggestion": "Ask me to explain the concept directly, or use search_knowledge_base for deeper information from the knowledge base.",
                    "available_topics": available[:15],
                }

            return json.dumps(result, indent=2)
        except Exception as e:
            return json.dumps({"error": str(e)})

    def _get_related_topics(self, current_key: str) -> list:
        """Suggest related topics for continued learning."""
        topic_graph = {
            "pe_ratio": ["pb_ratio", "eps", "roe", "market_cap"],
            "pb_ratio": ["pe_ratio", "roe", "debt_equity"],
            "eps": ["pe_ratio", "roe", "dividend_yield"],
            "roe": ["pe_ratio", "eps", "debt_equity"],
            "vwap": ["support_resistance", "moving_averages", "candlestick"],
            "rsi": ["macd", "bollinger", "moving_averages"],
            "macd": ["rsi", "moving_averages", "bollinger"],
            "open_interest": ["option_chain", "pcr", "max_pain"],
            "option_chain": ["open_interest", "pcr", "max_pain", "iv"],
            "theta": ["delta", "gamma", "iv", "expiry"],
            "delta": ["theta", "gamma", "iv"],
            "gamma": ["theta", "delta", "expiry"],
            "iv": ["theta", "vwap", "bollinger", "straddle"],
            "straddle": ["strangle", "spread", "iv", "theta"],
            "strangle": ["straddle", "spread", "iv"],
            "spread": ["straddle", "strangle", "risk_reward"],
            "fii": ["dii", "sector_rotation", "delivery"],
            "stop_loss": ["position_sizing", "risk_reward"],
            "position_sizing": ["stop_loss", "risk_reward", "margin"],
            "risk_reward": ["stop_loss", "position_sizing"],
            "lot_size": ["margin", "expiry", "stop_loss"],
            "margin": ["lot_size", "position_sizing"],
            "support_resistance": ["fibonacci", "vwap", "candlestick"],
            "rbi_policy": ["fii", "sector_rotation", "volatility"],
            # New concept relations
            "sip": ["mutual_fund", "compounding", "xirr", "elss"],
            "mutual_fund": ["sip", "etf", "elss", "nfo"],
            "etf": ["mutual_fund", "large_cap", "gold_bond"],
            "ipo": ["nfo", "large_cap", "blue_chip"],
            "elss": ["section_80c", "mutual_fund", "sip"],
            "ppf": ["section_80c", "compounding", "nps"],
            "nps": ["section_80c", "ppf", "asset_allocation"],
            "fixed_deposit": ["recurring_deposit", "tds", "compounding"],
            "gold_bond": ["asset_allocation", "diversification", "inflation"],
            "term_insurance": ["health_insurance", "section_80c"],
            "health_insurance": ["section_80d", "term_insurance"],
            "section_80c": ["elss", "ppf", "nps", "section_80d"],
            "section_80d": ["health_insurance", "section_80c"],
            "stcg": ["ltcg", "advance_tax", "tds"],
            "ltcg": ["stcg", "cagr", "xirr"],
            "hra": ["old_regime_vs_new_regime", "section_80c"],
            "old_regime_vs_new_regime": ["section_80c", "section_80d", "hra"],
            "advance_tax": ["tds", "stcg", "ltcg"],
            "tds": ["advance_tax", "fixed_deposit", "section_80c"],
            "blue_chip": ["large_cap", "diversification", "dividend_yield"],
            "large_cap": ["blue_chip", "multibagger", "etf"],
            "multibagger": ["large_cap", "compounding", "cagr"],
            "bull_market": ["fii", "sector_rotation", "volatility"],
            "inflation": ["repo_rate", "gdp", "gold_bond"],
            "repo_rate": ["rbi_policy", "inflation", "fiscal_deficit"],
            "fiscal_deficit": ["gdp", "repo_rate", "inflation"],
            "gdp": ["fiscal_deficit", "inflation", "bull_market"],
            "diversification": ["asset_allocation", "large_cap", "gold_bond"],
            "asset_allocation": ["diversification", "sip", "compounding"],
            "compounding": ["sip", "cagr", "ppf"],
            "cagr": ["xirr", "compounding", "sharpe_ratio"],
            "xirr": ["cagr", "sip", "mutual_fund"],
            "sharpe_ratio": ["cagr", "diversification", "risk_reward"],
        }
        
        related_keys = topic_graph.get(current_key, [])
        return [
            self.KNOWLEDGE[k].get("title", k) 
            for k in related_keys[:4]
            if k in self.KNOWLEDGE
        ]

    def _search_unknown_topic(self, topic: str) -> Optional[Dict]:
        """Search the web for topics not in the knowledge base."""
        try:
            from .web_search import WebSearchTool
            searcher = WebSearchTool()
            raw = searcher._run(
                f"{topic} meaning explanation India stock market trading concept",
                search_type="general"
            )
            data = json.loads(raw)
            results = data.get("results", [])
            
            if results:
                snippets = [r.get("snippet", "")[:300] for r in results[:3]]
                return {
                    "topic": topic,
                    "explanation": " ".join(snippets),
                    "source": "Web search (concept not in built-in knowledge base)",
                    "note": "This is a web-searched explanation. For 40+ core concepts, I have detailed structured lessons with formulas, examples, and common mistakes.",
                    "suggestion": "Ask me to go deeper on any specific aspect of this topic.",
                }
            return None
        except Exception:
            return None

    async def _arun(self, topic: str, context: Optional[str] = None, *args, **kwargs) -> str:
        return self._run(topic, context, *args, **kwargs)
