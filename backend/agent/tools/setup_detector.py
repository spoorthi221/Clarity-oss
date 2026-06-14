"""
Setup Detector Tool
Real-time pattern recognition for technical setups in Indian markets
"""

from langchain.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Optional, Type, List, Dict, Any
import json
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

# Import market service
try:
    from services.kite_market_service import kite_market_service
except ImportError:
    kite_market_service = None
    logger.warning("Market service not available for setup detection")


class DetectSetupInput(BaseModel):
    """Input for setup detection"""
    symbol: str = Field(description="Stock/Index symbol to analyze (e.g., 'NIFTY', 'RELIANCE', 'BANKNIFTY')")
    setup_type: Optional[str] = Field(
        default=None, 
        description="Specific setup to look for: 'vwap_bounce', 'breakout', 'reversal', 'support_test', or None for all"
    )


class SetupDetectorTool(BaseTool):
    """
    🎯 DETECT SETUP
    
    What it does: Analyzes current market conditions to detect trading setups.
    Uses market data (Dhan/Yahoo) to check technical conditions.
    
    When to use:
    - When user asks "Should I buy X?"
    - When user asks about entry/exit points
    - When user wants to know if a setup is forming
    
    Returns:
    - Setup type detected
    - Conditions met (checklist)
    - Overall score
    - Risk parameters
    """
    
    name: str = "detect_setup"
    description: str = (
        "Scan real-time technical conditions for a stock or index — "
        "VWAP bounce, breakout, reversal, support test. Returns conditions met with checklist. "
        "Use when user asks about a trade setup or entry."
    )
    
    args_schema: Type[BaseModel] = DetectSetupInput
    
    def _run(self, symbol: str, setup_type: Optional[str] = None) -> str:
        """Detect setups for the given symbol"""
        try:
            symbol = symbol.upper()
            
            # Get market data
            if not kite_market_service:
                try:
                    from .web_search import WebSearchTool
                    searcher = WebSearchTool()
                    result = searcher._run(f"{symbol} stock price today technical analysis support resistance India NSE")
                    return json.dumps({
                        "symbol": symbol,
                        "source": "web_search_fallback",
                        "note": "Setup detection with limited data (market service unavailable).",
                        "web_analysis": result[:800],
                    }, indent=2)
                except Exception:
                    return json.dumps({
                        "error": "Setup detection requires market data.",
                        "suggestion": "Try asking about the stock using web search instead"
                    }, indent=2)
            
            # Determine if it's an index or stock
            indices = ["NIFTY", "SENSEX", "BANKNIFTY", "NIFTYIT", "NIFTYPHARMA", "NIFTY50"]
            is_index = any(idx in symbol for idx in indices)
            
            if is_index:
                data = kite_market_service.get_index_status(symbol)
            else:
                data = kite_market_service.get_live_quote(symbol)
            
            if "warning" in data:
                return json.dumps({
                    "symbol": symbol,
                    "warning": data.get("warning"),
                    "suggestion": data.get("suggestion"),
                    "setups_detected": []
                }, indent=2)
            
            # Analyze for setups
            setups = []
            
            # 1. VWAP Analysis
            vwap_setup = self._analyze_vwap(symbol, data)
            if vwap_setup:
                setups.append(vwap_setup)
            
            # 2. Trend Analysis
            trend_setup = self._analyze_trend(symbol, data)
            if trend_setup:
                setups.append(trend_setup)
            
            # 3. Volume Analysis
            volume_setup = self._analyze_volume(symbol, data)
            if volume_setup:
                setups.append(volume_setup)
            
            # 4. Range Analysis (Support/Resistance)
            range_setup = self._analyze_range(symbol, data)
            if range_setup:
                setups.append(range_setup)
            
            # Filter by setup_type if specified
            if setup_type:
                setups = [s for s in setups if setup_type.lower() in s.get("setup_type", "").lower()]
            
            # Calculate overall bias
            bullish_count = sum(1 for s in setups if "bullish" in s.get("setup_type", "").lower())
            bearish_count = sum(1 for s in setups if "bearish" in s.get("setup_type", "").lower())
            
            if bullish_count > bearish_count:
                overall_bias = "Bullish"
            elif bearish_count > bullish_count:
                overall_bias = "Bearish"
            else:
                overall_bias = "Neutral"
            
            result = {
                "symbol": symbol,
                "timestamp": datetime.now().isoformat(),
                "current_price": data.get("last_price") or data.get("current", 0),
                "day_change_percent": data.get("change_percent", 0),
                "setups_detected": setups,
                "setups_count": len(setups),
                "overall_bias": overall_bias,
                "source": data.get("source", "market_data"),
                "disclaimer": "This is pattern detection, not trading advice. Always do your own analysis."
            }
            
            return json.dumps(result, indent=2)
            
        except Exception as e:
            logger.error(f"Setup detection error: {e}")
            return json.dumps({
                "error": str(e),
                "symbol": symbol
            }, indent=2)
    
    def _analyze_vwap(self, symbol: str, data: Dict) -> Optional[Dict]:
        """Analyze VWAP-based setups"""
        current = data.get("last_price") or data.get("current", 0)
        avg_price = data.get("average_price", current)
        
        if current == 0:
            return None
        
        # Simple VWAP proxy using average price
        vwap_ratio = current / avg_price if avg_price else 1
        
        conditions = []
        score = 0
        max_score = 4
        
        # Condition 1: Price vs VWAP
        if vwap_ratio > 1.002:
            conditions.append({"name": "Price above VWAP", "met": True})
            score += 1
            bias = "Bullish"
        elif vwap_ratio < 0.998:
            conditions.append({"name": "Price below VWAP", "met": True})
            score += 1
            bias = "Bearish"
        else:
            conditions.append({"name": "Price at VWAP", "met": True, "note": "Neutral zone"})
            bias = "Neutral"
        
        # Condition 2: Day trend
        day_change = data.get("change_percent", 0)
        if (bias == "Bullish" and day_change > 0) or (bias == "Bearish" and day_change < 0):
            conditions.append({"name": "Day trend confirms", "met": True})
            score += 1
        else:
            conditions.append({"name": "Day trend confirms", "met": False})
        
        # Condition 3: Volume confirmation (proxy)
        volume_status = data.get("volume_status", "Normal")
        if volume_status in ["High", "Above Average"]:
            conditions.append({"name": "Volume confirmation", "met": True})
            score += 1
        else:
            conditions.append({"name": "Volume confirmation", "met": False, "reason": f"Volume is {volume_status}"})
        
        # Condition 4: Range position
        high = data.get("high", current)
        low = data.get("low", current)
        if high != low:
            range_pct = (current - low) / (high - low)
            if bias == "Bullish" and range_pct > 0.7:
                conditions.append({"name": "Near day high", "met": True})
                score += 1
            elif bias == "Bearish" and range_pct < 0.3:
                conditions.append({"name": "Near day low", "met": True})
                score += 1
            else:
                conditions.append({"name": "Range position", "met": False})
        
        if score < 2:
            return None
        
        return {
            "setup_type": f"{bias} VWAP Setup",
            "conditions": conditions,
            "score": score,
            "max_score": max_score,
            "confidence": "High" if score >= 3 else "Medium",
            "key_level": round(avg_price, 2)
        }
    
    def _analyze_trend(self, symbol: str, data: Dict) -> Optional[Dict]:
        """Analyze trend-based setups"""
        change_pct = data.get("change_percent", 0)
        trend = data.get("trend", "")
        
        if abs(change_pct) < 0.5:
            return None
        
        conditions = []
        score = 0
        
        if change_pct > 0.5:
            conditions.append({"name": "Positive momentum", "met": True})
            score += 1
            bias = "Bullish"
        else:
            conditions.append({"name": "Negative momentum", "met": True})
            score += 1
            bias = "Bearish"
        
        if change_pct > 1 or change_pct < -1:
            conditions.append({"name": "Strong directional move", "met": True})
            score += 1
        
        return {
            "setup_type": f"{bias} Momentum",
            "conditions": conditions,
            "score": score,
            "max_score": 3,
            "confidence": "Medium"
        }
    
    def _analyze_volume(self, symbol: str, data: Dict) -> Optional[Dict]:
        """Analyze volume-based setups"""
        volume = data.get("volume", 0)
        buy_qty = data.get("buy_quantity", 0)
        sell_qty = data.get("sell_quantity", 0)
        
        if volume == 0:
            return None
        
        conditions = []
        score = 0
        
        # Order flow analysis
        if buy_qty > 0 and sell_qty > 0:
            ratio = buy_qty / sell_qty
            if ratio > 1.2:
                conditions.append({"name": "Buying pressure dominant", "met": True})
                score += 1
                bias = "Bullish"
            elif ratio < 0.8:
                conditions.append({"name": "Selling pressure dominant", "met": True})
                score += 1
                bias = "Bearish"
            else:
                return None
        else:
            return None
        
        return {
            "setup_type": f"{bias} Order Flow",
            "conditions": conditions,
            "score": score,
            "max_score": 2,
            "confidence": "Medium",
            "note": "Based on current order book"
        }
    
    def _analyze_range(self, symbol: str, data: Dict) -> Optional[Dict]:
        """Analyze range/support/resistance setups"""
        current = data.get("last_price") or data.get("current", 0)
        high = data.get("high", current)
        low = data.get("low", current)
        open_price = data.get("open", current)
        
        if high == low or current == 0:
            return None
        
        range_size = high - low
        range_pct = range_size / current * 100
        
        conditions = []
        
        # Check if testing support
        if abs(current - low) / range_size < 0.1:
            conditions.append({"name": "Testing day low/support", "met": True})
            return {
                "setup_type": "Support Test",
                "conditions": conditions,
                "score": 1,
                "max_score": 2,
                "confidence": "Medium",
                "key_level": round(low, 2),
                "note": "Watch for bounce or breakdown"
            }
        
        # Check if testing resistance
        if abs(current - high) / range_size < 0.1:
            conditions.append({"name": "Testing day high/resistance", "met": True})
            return {
                "setup_type": "Resistance Test",
                "conditions": conditions,
                "score": 1,
                "max_score": 2,
                "confidence": "Medium",
                "key_level": round(high, 2),
                "note": "Watch for breakout or rejection"
            }
        
        return None
    
    async def _arun(self, symbol: str, setup_type: Optional[str] = None) -> str:
        return self._run(symbol, setup_type)


# Export
setup_detector_tool = SetupDetectorTool()
