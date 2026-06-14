"""
Clarity Backtest Engine "Time Machine"
======================================
Runs the Clarity Agent against historical data to measure performance.
Disables live news/events to prevent data leakage.
"""

import sys
import os
import asyncio
import random
import logging
from datetime import datetime, timedelta
import pandas as pd
from typing import List, Dict, Any

# Add backend to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backtest.mock_market_service import MockMarketService
# We need to patch the agent's dependencies BEFORE importing the agent class if possible,
# or patch the module after import.
import agent.react_agent as agent_module
from agent.react_agent import ClarityAgent
import services.live_event_monitor as event_monitor_module
import services.kite_market_service as kite_service_module
import agent.tools.market_data as market_data_module

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("backtest")

class BacktestEngine:
    def __init__(self, samples: int = 5):
        self.samples = samples
        self.results = []
        self.mock_market = None

    def setup_mocks(self, date: datetime):
        """
        Inject mock services into the agent module.
        """
        # 1. Initialize Mock Market with specific date
        if not self.mock_market:
            # Preload data once
            self.mock_market = MockMarketService(reference_date=date)
        else:
            self.mock_market.set_date(date)

        # 2. Monkeypatch the market service in the agent module
        agent_module._market_service = self.mock_market
        
        # 3. Monkeypatch market service (used by MarketDataTool)
        kite_service_module.kite_market_service = self.mock_market
        market_data_module.kite_market_service = self.mock_market
        
        # 4. Monkeypatch Live Event Monitor to be silent (no future news)
        # We create a dummy monitor that returns empty context
        class SilentMonitor:
            def get_agent_context(self):
                return "" # No news is better than future news
            def needs_refresh(self):
                return False
            def get_latest_events(self, limit=5, **kwargs):
                return []
            def get_critical_alerts(self):
                return []
            def get_event_summary_for_brief(self):
                return {"total_events": 0, "critical_count": 0, "by_category": {}, "top_events": []}
            
        agent_module.live_event_monitor = SilentMonitor()
        # Also patch the module variable directly if it exists
        if hasattr(event_monitor_module, "live_event_monitor"):
            event_monitor_module.live_event_monitor = SilentMonitor()

    def get_random_dates(self) -> List[datetime]:
        """Get 'samples' random trading dates from last 10 years."""
        end_date = datetime.now() - timedelta(days=30) # Leave room for 30-day forward result
        start_date = end_date - timedelta(days=365 * 10)
        
        dates = []
        for _ in range(self.samples):
            random_days = random.randint(0, (end_date - start_date).days)
            date = start_date + timedelta(days=random_days)
            # Adjust to weekday (simple approx, market service handles weekends gracefully-ish)
            if date.weekday() > 4: 
                date -= timedelta(days=date.weekday() - 4)
            dates.append(date)
        
        return sorted(dates)

    def calculate_outcome(self, date: datetime, days_forward: int = 5) -> float:
        """
        Calculate the actual return of NIFTY 50 over the next N days.
        Returns percentage change.
        """
        # We can use the mock market's cached data for this!
        # It has the full 10-year history loaded.
        
        try:
            df = self.mock_market._data_cache["^NSEI"]
            start_price = df.loc[pd.Timestamp(date.date())]["Close"]
            
            # Find price N days later
            # We need to find the actual trading day N days later
            target_date = date + timedelta(days=days_forward)
            target_ts = pd.Timestamp(target_date.date())
            
            # Use asof or nearest to find valid trading day
            future_slice = df.loc[target_ts:]
            if future_slice.empty:
                return 0.0
                
            end_price = future_slice.iloc[0]["Close"]
            
            return ((end_price - start_price) / start_price) * 100
            
        except KeyError:
            # If exact date missing, try nearest
            return 0.0
        except Exception as e:
            logger.error(f"Error calculating outcome: {e}")
            return 0.0

    async def run(self):
        print(f"--- Starting Time Machine Backtest ({self.samples} samples) ---")
        
        dates = self.get_random_dates()
        
        # Initialize the mock service once to preload data
        logger.info("Initializing data...")
        self.mock_market = MockMarketService(reference_date=dates[0]) 

        for i, date in enumerate(dates):
            print(f"\n[{i+1}/{self.samples}] Traveling to {date.date()}...")
            
            # 1. Setup Environment
            self.setup_mocks(date)
            
            # 2. Initialize Agent
            # The agent will pick up the monkeypatched services
            agent = ClarityAgent() 
            
            # 3. Ask Agent
            query = "Analyze the NIFTY 50 chart and market structure. Are we bullish, bearish, or neutral today? Give a concise verdict."
            print(f"  Agent analyzing market on {date.date()}...")
            
            try:
                response = await agent.chat(query)
                text = response.get("response", "")
                
                # 4. Extract Verdict (Simple keyword matching for MVP)
                verdict = "NEUTRAL"
                if "bullish" in text.lower() and "bearish" not in text.lower():
                    verdict = "BULLISH"
                elif "bearish" in text.lower() and "bullish" not in text.lower():
                    verdict = "BEARISH"
                
                # 5. Measure Outcome (5-day return)
                actual_return = self.calculate_outcome(date, 5)
                
                # 6. Score
                # Bullish win if return > 0.5%
                # Bearish win if return < -0.5%
                # Neutral win if return between -0.5% and 0.5%
                result = "LOSS"
                if verdict == "BULLISH" and actual_return > 0.5: result = "WIN"
                elif verdict == "BEARISH" and actual_return < -0.5: result = "WIN"
                elif verdict == "NEUTRAL" and -0.5 <= actual_return <= 0.5: result = "WIN"
                
                print(f"  > Verdict: {verdict}")
                print(f"  > Actual 5-Day Return: {actual_return:.2f}%")
                print(f"  > Result: {result}")
                print(f"  > Reasoning: {text}")
                
                self.results.append({
                    "date": date.date(),
                    "verdict": verdict,
                    "return": actual_return,
                    "result": result,
                    "reasoning": text
                })
                
            except Exception as e:
                print(f"  Error running agent: {e}")

        self.print_summary()

    def print_summary(self):
        print("\n=== Backtest Summary ===")
        total = len(self.results)
        wins = len([r for r in self.results if r["result"] == "WIN"])
        win_rate = (wins / total * 100) if total > 0 else 0
        
        print(f"Total Trades: {total}")
        print(f"Wins: {wins}")
        print(f"Win Rate: {win_rate:.1f}%")
        
        # Add basic PnL simulation (assuming 1% target/stop)
        # Simple/Native implementation, just for fun
        print("\nDetailed Log:")
        for r in self.results:
            print(f"{r['date']}: {r['verdict']} -> {r['return']:.2f}% ({r['result']})")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=3, help="Number of dates to test")
    args = parser.parse_args()
    
    engine = BacktestEngine(samples=args.samples)
    asyncio.run(engine.run())
