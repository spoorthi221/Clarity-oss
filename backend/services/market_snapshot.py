"""
Market Snapshot Service
Fetches NSE/BSE market data and formats for Morning Brief generation
"""

import yfinance as yf
from datetime import datetime, timedelta
import pytz
import logging

logger = logging.getLogger(__name__)


class MarketSnapshot:
    """Fetch and format market data for Claude Morning Brief"""
    
    def __init__(self):
        self.tz = pytz.timezone('Asia/Kolkata')
    
    def get_yesterday_summary(self):
        """
        Fetch yesterday's Sensex and Nifty close + change percentage
        
        Returns:
            dict: {
                'sensex': {'value': float, 'change': float},
                'nifty': {'value': float, 'change': float},
                'timestamp': str (ISO format)
            }
        """
        try:
            logger.info("Fetching yesterday's market data...")
            
            # Get last 2 days of data
            nifty = yf.download('^NSEI', period='2d', progress=False)
            sensex = yf.download('^BSESN', period='2d', progress=False)
            
            # Yesterday's close (second to last row is yesterday)
            nifty_yesterday_close = nifty['Close'].iloc[-2]
            nifty_today_close = nifty['Close'].iloc[-1]
            nifty_change = ((nifty_today_close - nifty_yesterday_close) / nifty_yesterday_close) * 100
            
            sensex_yesterday_close = sensex['Close'].iloc[-2]
            sensex_today_close = sensex['Close'].iloc[-1]
            sensex_change = ((sensex_today_close - sensex_yesterday_close) / sensex_yesterday_close) * 100
            
            result = {
                'sensex': {
                    'value': round(sensex_today_close, 2),
                    'change': round(sensex_change, 2)
                },
                'nifty': {
                    'value': round(nifty_today_close, 2),
                    'change': round(nifty_change, 2)
                },
                'timestamp': datetime.now(self.tz).isoformat()
            }
            
            logger.info(f"Market data: Sensex {result['sensex']['change']:+.1f}%, Nifty {result['nifty']['change']:+.1f}%")
            return result
            
        except Exception as e:
            logger.error(f"Error fetching market data: {e}")
            return {
                'sensex': {'value': None, 'change': None},
                'nifty': {'value': None, 'change': None},
                'data_available': False,
                'error': f'Market data fetch failed: {str(e)}'
            }
    
    def get_top_movers(self):
        """
        Get top gainers and losers from your NSE data pipeline
        Uses your existing processed chunks from /data/embeddings/
        
        Returns:
            dict: {'gainers': [...], 'losers': [...]}
        """
        try:
            logger.info("Fetching top movers from NSE data...")
            
            # List of top 50 NSE stocks
            nifty_50_stocks = [
                'RELIANCE', 'TCS', 'INFY', 'HDFC', 'WIPRO', 'BAJAJ_AUTO', 
                'MARUTI', 'AXIS_BANK', 'HDFCBANK', 'ICICIBANK', 'SBIN',
                'LTHEALTHCARE', 'ASIANPAINT', 'DMART', 'BHARTIARTL', 'NESTLEIND',
                'SUNPHARMA', 'KOTAKBANK', 'BAJAJFINSV', 'LT', 'APOLLOHOSP',
                'POWERGRID', 'ONGC', 'ADANIGREEN', 'ADANIPORTS', 'ADANIPOWER',
                'BAJAJFINANCE', 'DIVISLAB', 'HCLTECH', 'TECHM', 'ULTRACEMCO',
                'SHRIRAMFIN', 'PERSISTENT', 'JSWSTEEL', 'HINDALCO', 'INDIGO',
                'PIDILITIND', 'BPCL', 'IOC', 'NTPC', 'TATASTEEL',
                'EICHERMOT', 'BAJAJHLDNG', 'MRF', 'HEROMOTOCO', 'SBICARD',
                'ICICIPRULI', 'BRITANNIA', 'CHANDIMOBIL', 'GODREJCP', 'GRASIM'
            ]
            
            # Fetch data for all top 50
            movers_data = []
            
            for ticker in nifty_50_stocks:
                try:
                    # Get last 2 days of data
                    data = yf.download(f"{ticker}.NS", period='2d', progress=False)
                    
                    if len(data) < 2:
                        continue
                    
                    yesterday_close = data['Close'].iloc[-2]
                    today_close = data['Close'].iloc[-1]
                    change = ((today_close - yesterday_close) / yesterday_close) * 100
                    
                    movers_data.append({
                        'ticker': ticker,
                        'change': round(change, 2),
                        'price': round(today_close, 2),
                        'volume': int(data['Volume'].iloc[-1])
                    })
                    
                except Exception as e:
                    logger.debug(f"Error fetching {ticker}: {e}")
                    continue
            
            # Sort by change
            movers_data.sort(key=lambda x: x['change'], reverse=True)
            
            # Top 5 gainers, top 5 losers
            gainers = movers_data[:5]
            losers = movers_data[-5:]
            losers.reverse()  # Show biggest losers first
            
            logger.info(f"✓ Got {len(gainers)} gainers and {len(losers)} losers")
            
            return {
                'gainers': gainers,
                'losers': losers
            }
            
        except Exception as e:
            logger.error(f"Error fetching top movers: {e}")
            raise
    
    def get_indices_with_bank_nifty(self):
        """
        Fetch Sensex, Nifty 50, and Bank Nifty with current value and day change %.
        Returns list of dicts: [{"id", "name", "value", "change", "changePercent"}, ...]
        """
        try:
            summary = self.get_yesterday_summary()
            indices = [
                {
                    "id": "sensex",
                    "name": "SENSEX",
                    "value": summary["sensex"]["value"],
                    "change": summary["sensex"]["change"],
                    "changePercent": summary["sensex"]["change"],
                },
                {
                    "id": "nifty",
                    "name": "NIFTY 50",
                    "value": summary["nifty"]["value"],
                    "change": summary["nifty"]["change"],
                    "changePercent": summary["nifty"]["change"],
                },
            ]
            # Bank Nifty
            bank_nifty = yf.download("^NSEBANK", period="2d", progress=False)
            if bank_nifty is not None and len(bank_nifty) >= 2:
                prev_close = bank_nifty["Close"].iloc[-2]
                curr_close = bank_nifty["Close"].iloc[-1]
                chg = round(((curr_close - prev_close) / prev_close) * 100, 2)
                indices.append({
                    "id": "bank_nifty",
                    "name": "BANK NIFTY",
                    "value": round(curr_close, 2),
                    "change": chg,
                    "changePercent": chg,
                })
            return indices
        except Exception as e:
            logger.error(f"Error fetching indices: {e}")
            return [
                {"id": "sensex", "name": "SENSEX", "value": None, "change": None, "changePercent": None, "data_available": False},
                {"id": "nifty", "name": "NIFTY 50", "value": None, "change": None, "changePercent": None, "data_available": False},
                {"id": "bank_nifty", "name": "BANK NIFTY", "value": None, "change": None, "changePercent": None, "data_available": False},
            ]

    def get_today_calendar(self):
        """
        Get today's important market events
        Returns macro calendar, earnings dates, and other market events
        
        For production: Replace with real calendar API (NSE, BSE announcements)
        
        Returns:
            dict: {
                'earnings': [list of companies],
                'macro': [list of events],
                'risk_level': 'high'|'medium'|'low'
            }
        """
        try:
            logger.info("Fetching today's calendar...")
            
            # TODO: Connect to real data source:
            # Option 1: NSE API (https://www.nseindia.com/)
            # Option 2: Zerodha (if you have access)
            # Option 3: Moneycontrol scraper
            # Option 4: Your own earnings calendar
            
            # For now, return empty (users will see "no earnings today" which is fine)
            # Better to show nothing than false data
            
            calendar = {
                'earnings': [],  # Will populate from real API
                'macro': [],     # Will populate from real API
                'risk_level': 'medium'
            }
            
            # Note: In production, you'd do something like:
            # calendar = {
            #     'earnings': fetch_earnings_from_moneycontrol(),
            #     'macro': fetch_macro_calendar_from_nse(),
            #     'risk_level': calculate_risk_from_vix()
            # }
            
            return calendar
            
        except Exception as e:
            logger.error(f"Error fetching calendar: {e}")
            raise
    
    def format_for_prompt(self):
        """
        Format all market data into readable text for Claude
        
        Returns:
            str: Formatted market summary
        """
        yesterday = self.get_yesterday_summary()
        movers = self.get_top_movers()
        calendar = self.get_today_calendar()

        # Handle case where market data is unavailable
        if yesterday.get('data_available') is False or yesterday['sensex']['value'] is None:
            sensex_line = "Sensex: Data unavailable"
            nifty_line = "Nifty 50: Data unavailable"
        else:
            sensex_line = f"Sensex: {yesterday['sensex']['value']} ({yesterday['sensex']['change']:+.1f}%)"
            nifty_line = f"Nifty 50: {yesterday['nifty']['value']} ({yesterday['nifty']['change']:+.1f}%)"

        # Build readable text
        text = f"""
YESTERDAY'S MARKET
─────────────────
{sensex_line}
{nifty_line}

TOP MOVERS
──────────
Gainers:
{chr(10).join([f"  • {m['ticker']}: +{m['change']:.1f}% @ ₹{m['price']:.2f}" for m in movers['gainers']])}

Losers:
{chr(10).join([f"  • {m['ticker']}: {m['change']:.1f}% @ ₹{m['price']:.2f}" for m in movers['losers']])}

TODAY'S EVENTS
──────────────
Earnings:
{chr(10).join([f"  • {e['company']} at {e['time']}" for e in calendar['earnings']])}

Macro:
{chr(10).join([f"  • {m['event']} at {m['time']}" for m in calendar['macro']])}

Risk Level: {calendar['risk_level'].upper()}
"""
        
        return text


# Test the service
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    snapshot = MarketSnapshot()
    
    print("Testing MarketSnapshot...")
    print("\n1. Yesterday's Summary:")
    print(snapshot.get_yesterday_summary())
    
    print("\n2. Top Movers:")
    print(snapshot.get_top_movers())
    
    print("\n3. Today's Calendar:")
    print(snapshot.get_today_calendar())
    
    print("\n4. Formatted for Prompt:")
    print(snapshot.format_for_prompt())
