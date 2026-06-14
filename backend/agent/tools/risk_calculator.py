"""
Risk Calculator Tool
Calculates position sizing, max loss, and risk/reward for setups
"""

from langchain.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Optional, Type
import json
import logging
from datetime import datetime

logger = logging.getLogger(__name__)


class CalculateRiskInput(BaseModel):
    """Input for risk calculation"""
    entry_price: float = Field(description="Planned entry price")
    stop_loss: float = Field(description="Stop loss level")
    target: Optional[float] = Field(default=None, description="Target price (optional)")
    capital: Optional[float] = Field(default=100000, description="Total capital for position sizing (default: 1 lakh)")
    risk_percent: Optional[float] = Field(default=2.0, description="Max risk per trade as % of capital (default: 2%)")
    lot_size: Optional[int] = Field(default=None, description="Lot size for F&O (optional)")


class RiskCalculatorTool(BaseTool):
    """
    ⚠️ CALCULATE RISK
    
    What it does: Calculates position sizing and risk parameters for a trade setup.
    
    When to use:
    - After detect_setup and calculate_probability
    - When user wants to know "How much can I lose?"
    - When providing risk-defined scenarios
    
    Returns:
    - Max loss if SL hit
    - Position size recommendation
    - Risk/reward ratio
    - Shares/lots to trade
    """
    
    name: str = "calculate_risk"
    description: str = (
        "Position sizing and risk math given entry, stop-loss, and optional target. "
        "Returns max loss in rupees, quantity, and risk-reward ratio. "
        "Use after detect_setup or when user provides trade parameters."
    )
    
    args_schema: Type[BaseModel] = CalculateRiskInput
    
    def _run(
        self, 
        entry_price: float, 
        stop_loss: float,
        target: Optional[float] = None,
        capital: Optional[float] = 100000,
        risk_percent: Optional[float] = 2.0,
        lot_size: Optional[int] = None
    ) -> str:
        """Calculate risk parameters"""
        try:
            # Validate inputs
            if entry_price <= 0 or stop_loss <= 0:
                return json.dumps({
                    "error": "Entry and stop loss must be positive numbers"
                }, indent=2)
            
            if capital <= 0:
                capital = 100000  # Default 1 lakh
            
            if risk_percent <= 0 or risk_percent > 10:
                risk_percent = 2.0  # Cap at 10%
            
            # Calculate risk per share
            is_long = entry_price > stop_loss
            risk_per_share = abs(entry_price - stop_loss)
            risk_percent_move = (risk_per_share / entry_price) * 100
            
            # Calculate max risk amount
            max_risk_amount = capital * (risk_percent / 100)
            
            # Calculate position size
            shares_to_buy = int(max_risk_amount / risk_per_share)
            position_value = shares_to_buy * entry_price
            
            # If lot size provided (F&O), calculate lots
            if lot_size and lot_size > 0:
                lots = shares_to_buy // lot_size
                shares_to_buy = lots * lot_size
                position_value = shares_to_buy * entry_price
                max_loss_if_sl_hit = lots * lot_size * risk_per_share
                lot_info = {
                    "lots": lots,
                    "lot_size": lot_size,
                    "total_quantity": shares_to_buy
                }
            else:
                max_loss_if_sl_hit = shares_to_buy * risk_per_share
                lot_info = None
            
            # Calculate reward if target provided
            risk_reward = None
            potential_profit = None
            if target and target > 0:
                reward_per_share = abs(target - entry_price)
                potential_profit = shares_to_buy * reward_per_share
                risk_reward = round(reward_per_share / risk_per_share, 2) if risk_per_share > 0 else 0
            
            # Build result
            result = {
                "trade_type": "LONG" if is_long else "SHORT",
                "entry_price": entry_price,
                "stop_loss": stop_loss,
                "target": target if target else "Not specified",
                "risk_analysis": {
                    "risk_per_share": round(risk_per_share, 2),
                    "risk_percent_from_entry": f"{risk_percent_move:.2f}%",
                    "max_loss_if_sl_hit": f"₹{max_loss_if_sl_hit:,.2f}",
                    "risk_of_capital": f"{risk_percent}%"
                },
                "position_sizing": {
                    "capital_assumed": f"₹{capital:,.0f}",
                    "recommended_quantity": shares_to_buy,
                    "position_value": f"₹{position_value:,.2f}",
                    "position_as_percent_capital": f"{(position_value / capital * 100):.1f}%"
                },
                "risk_reward": {
                    "ratio": f"1:{risk_reward}" if risk_reward else "N/A (no target)",
                    "potential_profit": f"₹{potential_profit:,.2f}" if potential_profit else "N/A",
                    "potential_loss": f"₹{max_loss_if_sl_hit:,.2f}"
                },
                "disclaimer": "This is a risk-defined scenario, not trading advice. Use your own judgment."
            }
            
            if lot_info:
                result["lot_info"] = lot_info
            
            # Add warnings
            warnings = []
            if position_value > capital * 0.3:
                warnings.append("Position size exceeds 30% of capital - high concentration risk")
            if risk_percent > 2:
                warnings.append(f"Risk per trade ({risk_percent}%) is aggressive - consider reducing")
            if risk_reward and risk_reward < 1.5:
                warnings.append(f"Risk/reward of 1:{risk_reward} is low - typical minimum is 1:1.5")
            if risk_percent_move > 3:
                warnings.append(f"Stop loss ({risk_percent_move:.1f}% away) may be too wide for intraday")
            if risk_percent_move < 0.5:
                warnings.append(f"Stop loss ({risk_percent_move:.1f}% away) is very tight - may get stopped out easily")
            
            if warnings:
                result["warnings"] = warnings
            
            return json.dumps(result, indent=2)
            
        except Exception as e:
            logger.error(f"Risk calculation error: {e}")
            return json.dumps({
                "error": str(e)
            }, indent=2)
    
    async def _arun(
        self, 
        entry_price: float, 
        stop_loss: float,
        target: Optional[float] = None,
        capital: Optional[float] = 100000,
        risk_percent: Optional[float] = 2.0,
        lot_size: Optional[int] = None
    ) -> str:
        return self._run(entry_price, stop_loss, target, capital, risk_percent, lot_size)


# Export  
risk_calculator_tool = RiskCalculatorTool()
