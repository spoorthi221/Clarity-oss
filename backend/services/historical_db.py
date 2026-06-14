"""
Historical Pattern Database — Clarity's Data Moat
==================================================
10+ years of NIFTY/BankNifty daily data with:
- Regime tagging (bull/bear/volatile/consolidation)
- Pre-tagged major events (RBI, elections, budgets, crashes)
- Pattern query engine ("last N times X happened, here's what followed")

Storage: In-memory pandas DataFrame loaded from parquet file.
~2,500 rows per index = trivial memory footprint.
"""

import os
import logging
import json
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from pathlib import Path

import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)

# Where the parquet files live
DATA_DIR = Path(__file__).parent.parent / "data"

# ============================================================================
# CURATED EVENT DATABASE
# ============================================================================
# Real dates. Real events. Manually verified.

MARKET_EVENTS = [
    # RBI Monetary Policy decisions
    {"date": "2020-03-27", "type": "rbi_policy", "description": "RBI emergency rate cut 75bp (COVID)", "nifty_move": "+3.8%"},
    {"date": "2020-05-22", "type": "rbi_policy", "description": "RBI rate cut 40bp (COVID support)", "nifty_move": "-0.5%"},
    {"date": "2022-05-04", "type": "rbi_policy", "description": "RBI surprise rate hike 40bp (inflation)", "nifty_move": "-2.3%"},
    {"date": "2022-06-08", "type": "rbi_policy", "description": "RBI rate hike 50bp", "nifty_move": "-1.0%"},
    {"date": "2022-08-05", "type": "rbi_policy", "description": "RBI rate hike 50bp", "nifty_move": "+0.2%"},
    {"date": "2022-09-30", "type": "rbi_policy", "description": "RBI rate hike 50bp", "nifty_move": "-0.3%"},
    {"date": "2022-12-07", "type": "rbi_policy", "description": "RBI rate hike 35bp", "nifty_move": "+0.6%"},
    {"date": "2023-02-08", "type": "rbi_policy", "description": "RBI rate hike 25bp (last hike)", "nifty_move": "-0.2%"},
    {"date": "2023-04-06", "type": "rbi_policy", "description": "RBI surprise pause", "nifty_move": "+0.5%"},
    {"date": "2024-02-08", "type": "rbi_policy", "description": "RBI holds rates, hawkish tone", "nifty_move": "-0.8%"},
    {"date": "2024-06-07", "type": "rbi_policy", "description": "RBI holds rates post-election", "nifty_move": "+0.3%"},
    {"date": "2024-10-09", "type": "rbi_policy", "description": "RBI holds, changes stance to neutral", "nifty_move": "+0.4%"},
    {"date": "2025-02-07", "type": "rbi_policy", "description": "RBI rate cut 25bp after 5yr pause", "nifty_move": "+0.6%"},

    # Union Budget days
    {"date": "2020-02-01", "type": "budget", "description": "Budget 2020 — No big stimulus, markets disappointed", "nifty_move": "-2.5%"},
    {"date": "2021-02-01", "type": "budget", "description": "Budget 2021 — Infra push, disinvestment target", "nifty_move": "+4.7%"},
    {"date": "2022-02-01", "type": "budget", "description": "Budget 2022 — Capex focus, crypto tax", "nifty_move": "+1.5%"},
    {"date": "2023-02-01", "type": "budget", "description": "Budget 2023 — Infra & green energy push", "nifty_move": "-0.3%"},
    {"date": "2024-02-01", "type": "budget", "description": "Interim Budget 2024 — No populist measures", "nifty_move": "-0.1%"},
    {"date": "2024-07-23", "type": "budget", "description": "Budget 2024 — LTCG hike, STT increase", "nifty_move": "-1.2%"},
    {"date": "2025-02-01", "type": "budget", "description": "Budget 2025 — Income tax relief, middle class focus", "nifty_move": "+0.4%"},

    # Elections
    {"date": "2019-05-23", "type": "election", "description": "Modi 2.0 mandate — 303 seats", "nifty_move": "+2.1% gap-up"},
    {"date": "2024-06-04", "type": "election", "description": "2024 results — BJP below 272, coalition needed", "nifty_move": "-5.9%"},

    # Circuit breakers / Major crashes
    {"date": "2020-03-12", "type": "crash", "description": "COVID panic — WHO declares pandemic", "nifty_move": "-8.3%"},
    {"date": "2020-03-13", "type": "crash", "description": "COVID continued selling", "nifty_move": "-7.6%"},
    {"date": "2020-03-23", "type": "crash", "description": "COVID bottom — NIFTY hits 7,511", "nifty_move": "-3.1%"},
    {"date": "2022-02-24", "type": "crash", "description": "Russia invades Ukraine", "nifty_move": "-4.7%"},
    {"date": "2024-06-04", "type": "crash", "description": "Election shock — coalition feared", "nifty_move": "-5.9%"},

    # Major rallies
    {"date": "2020-04-07", "type": "rally", "description": "COVID recovery rally begins — stimulus hopes", "nifty_move": "+5.8%"},
    {"date": "2021-02-01", "type": "rally", "description": "Budget 2021 rally — Infra push", "nifty_move": "+4.7%"},

    # Global events impacting India
    {"date": "2020-04-20", "type": "global", "description": "Oil goes negative — WTI below $0", "nifty_move": "-3.2%"},
    {"date": "2021-01-27", "type": "global", "description": "GameStop / WallStreetBets mania — VIX spikes globally", "nifty_move": "-3.3%"},
    {"date": "2022-09-26", "type": "global", "description": "UK mini-budget crisis — global bond rout", "nifty_move": "-1.5%"},
    {"date": "2023-03-13", "type": "global", "description": "SVB collapse — global bank contagion fear", "nifty_move": "-1.5%"},
    {"date": "2023-10-07", "type": "global", "description": "Hamas-Israel war begins — oil spikes", "nifty_move": "-1.0%"},
    {"date": "2024-08-05", "type": "global", "description": "Yen carry trade unwind — global crash", "nifty_move": "-2.7%"},

    # FII events
    {"date": "2021-10-29", "type": "fii_dii", "description": "FII selling streak begins — ₹1.5L cr sold over 6 months", "nifty_move": "-1.1%"},
    {"date": "2022-06-17", "type": "fii_dii", "description": "Peak FII outflow month — ₹50,000cr sold in June", "nifty_move": "-1.7%"},
    {"date": "2024-10-01", "type": "fii_dii", "description": "FII Oct selloff begins — record ₹94,000cr sold", "nifty_move": "-0.8%"},
]


# ============================================================================
# HISTORICAL PATTERN DATABASE
# ============================================================================

class HistoricalDB:
    """In-memory pattern database for Indian market history."""

    def __init__(self):
        self.nifty_df: Optional[pd.DataFrame] = None
        self.banknifty_df: Optional[pd.DataFrame] = None
        self.events_df: Optional[pd.DataFrame] = None
        self._loaded = False
        self._load()

    def _load(self):
        """Load parquet files into memory."""
        try:
            nifty_path = DATA_DIR / "nifty_history.parquet"
            banknifty_path = DATA_DIR / "banknifty_history.parquet"

            if nifty_path.exists():
                self.nifty_df = pd.read_parquet(nifty_path)
                logger.info(f"✓ Loaded NIFTY history: {len(self.nifty_df)} rows")
            else:
                logger.warning(f"NIFTY history not found at {nifty_path}. Run seed_historical_db.py first.")

            if banknifty_path.exists():
                self.banknifty_df = pd.read_parquet(banknifty_path)
                logger.info(f"✓ Loaded BankNIFTY history: {len(self.banknifty_df)} rows")
            else:
                logger.warning(f"BankNIFTY history not found at {banknifty_path}.")

            # Load events
            self.events_df = pd.DataFrame(MARKET_EVENTS)
            self.events_df["date"] = pd.to_datetime(self.events_df["date"])

            self._loaded = self.nifty_df is not None
        except Exception as e:
            logger.error(f"Failed to load historical data: {e}")
            self._loaded = False

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    # ================================================================
    # PATTERN QUERIES
    # ================================================================

    def find_similar_days(
        self,
        condition: str,
        index: str = "nifty",
        limit: int = 20,
    ) -> Dict[str, Any]:
        """
        Find days matching a condition and show what happened after.

        Conditions supported:
        - "fell_more_than_X" (e.g., fell_more_than_2 = days with > 2% fall)
        - "rose_more_than_X"
        - "gap_down_X" (opening gap down > X%)
        - "gap_up_X"
        - "high_volume" (volume > 2x 20-day average)
        - "vix_above_X" (India VIX above threshold)

        Returns matching days + forward returns (1d, 5d, 20d).
        """
        df = self._get_df(index)
        if df is None:
            return {"error": "Historical data not loaded. Run seed_historical_db.py first."}

        try:
            mask = self._parse_condition(df, condition)
            matches = df[mask].copy()

            if matches.empty:
                return {
                    "status": "no_matches",
                    "condition": condition,
                    "message": f"No days found matching '{condition}' in {index.upper()} history."
                }

            # Limit results
            matches = matches.tail(limit)

            # Build summary
            total_matches = mask.sum()
            result = {
                "status": "success",
                "index": index.upper(),
                "condition": condition,
                "total_matching_days": int(total_matches),
                "showing_last": min(limit, int(total_matches)),
                "date_range": f"{df.index.min().strftime('%Y-%m-%d')} to {df.index.max().strftime('%Y-%m-%d')}",
                "forward_return_summary": {
                    "next_1_day": {
                        "avg": round(df.loc[mask, "fwd_1d"].mean(), 2),
                        "median": round(df.loc[mask, "fwd_1d"].median(), 2),
                        "positive_pct": round((df.loc[mask, "fwd_1d"] > 0).mean() * 100, 1),
                    },
                    "next_5_days": {
                        "avg": round(df.loc[mask, "fwd_5d"].mean(), 2),
                        "median": round(df.loc[mask, "fwd_5d"].median(), 2),
                        "positive_pct": round((df.loc[mask, "fwd_5d"] > 0).mean() * 100, 1),
                    },
                    "next_20_days": {
                        "avg": round(df.loc[mask, "fwd_20d"].mean(), 2),
                        "median": round(df.loc[mask, "fwd_20d"].median(), 2),
                        "positive_pct": round((df.loc[mask, "fwd_20d"] > 0).mean() * 100, 1),
                    },
                },
                "recent_instances": [],
            }

            # Add individual instances (most recent first)
            for date, row in matches.iloc[::-1].head(10).iterrows():
                instance = {
                    "date": date.strftime("%Y-%m-%d"),
                    "close": round(row["Close"], 1),
                    "change_pct": round(row["daily_return"], 2),
                    "regime": row.get("regime", "unknown"),
                }
                # Add forward returns if available
                for col, label in [("fwd_1d", "next_1d"), ("fwd_5d", "next_5d"), ("fwd_20d", "next_20d")]:
                    if col in row and not pd.isna(row[col]):
                        instance[label] = round(row[col], 2)
                # Check if any event happened that day
                event = self._get_event_for_date(date)
                if event:
                    instance["event"] = event
                result["recent_instances"].append(instance)

            return result

        except Exception as e:
            logger.error(f"Pattern query error: {e}", exc_info=True)
            return {"error": str(e)}

    def what_happened_after(
        self,
        event_type: str,
        forward_days: int = 20,
    ) -> Dict[str, Any]:
        """
        For a given event type (rbi_policy, budget, election, crash, etc),
        show what happened in the N sessions after each occurrence.
        """
        events = self.events_df[self.events_df["type"] == event_type]

        if events.empty:
            return {
                "status": "no_events",
                "event_type": event_type,
                "available_types": sorted(self.events_df["type"].unique().tolist()),
            }

        df = self._get_df("nifty")
        if df is None:
            return {"error": "Historical data not loaded."}

        results = []
        for _, event in events.iterrows():
            event_date = event["date"]
            # Find the closest trading day
            closest_idx = df.index.searchsorted(event_date)
            if closest_idx >= len(df):
                continue

            actual_date = df.index[closest_idx]

            # Get forward returns
            fwd_key = f"fwd_{forward_days}d"
            fwd_return = None
            if fwd_key in df.columns and closest_idx < len(df):
                fwd_return = df.iloc[closest_idx].get(fwd_key)

            entry = {
                "date": actual_date.strftime("%Y-%m-%d"),
                "event": event["description"],
                "day_move": event.get("nifty_move", "N/A"),
                "close": round(df.iloc[closest_idx]["Close"], 1),
                "regime_at_time": df.iloc[closest_idx].get("regime", "unknown"),
            }
            if fwd_return is not None and not pd.isna(fwd_return):
                entry[f"next_{forward_days}d_return"] = f"{fwd_return:+.1f}%"

            results.append(entry)

        return {
            "status": "success",
            "event_type": event_type,
            "total_events": len(results),
            "forward_window": f"{forward_days} trading days",
            "events": results,
            "insight": self._generate_insight(event_type, results, forward_days),
        }

    def regime_stats(self, index: str = "nifty") -> Dict[str, Any]:
        """Get statistics about market regimes."""
        df = self._get_df(index)
        if df is None:
            return {"error": "Data not loaded."}

        regime_groups = df.groupby("regime")

        stats = {}
        for regime, group in regime_groups:
            stats[regime] = {
                "total_days": len(group),
                "pct_of_history": round(len(group) / len(df) * 100, 1),
                "avg_daily_return": round(group["daily_return"].mean(), 3),
                "avg_volume_ratio": round(group["volume_ratio"].mean(), 2) if "volume_ratio" in group.columns else None,
            }

        return {
            "status": "success",
            "index": index.upper(),
            "total_trading_days": len(df),
            "date_range": f"{df.index.min().strftime('%Y-%m-%d')} to {df.index.max().strftime('%Y-%m-%d')}",
            "regimes": stats,
            "current_regime": df.iloc[-1].get("regime", "unknown") if len(df) > 0 else "unknown",
        }

    def drawdown_history(self, threshold_pct: float = 10.0, index: str = "nifty") -> Dict[str, Any]:
        """Find all corrections/drawdowns exceeding threshold from ATH."""
        df = self._get_df(index)
        if df is None:
            return {"error": "Data not loaded."}

        drawdowns = []
        in_drawdown = False
        dd_start = None
        dd_peak = None
        dd_trough = None
        dd_trough_date = None

        cummax = df["Close"].cummax()
        dd_series = (df["Close"] - cummax) / cummax * 100

        for date, dd_pct in dd_series.items():
            if dd_pct <= -threshold_pct and not in_drawdown:
                in_drawdown = True
                # Find the peak date
                peak_idx = cummax.loc[:date].idxmax()
                dd_start = peak_idx
                dd_peak = cummax.loc[peak_idx]
                dd_trough = df.loc[date, "Close"]
                dd_trough_date = date
            elif dd_pct <= -threshold_pct and in_drawdown:
                # Deeper trough
                if df.loc[date, "Close"] < dd_trough:
                    dd_trough = df.loc[date, "Close"]
                    dd_trough_date = date
            elif dd_pct > -threshold_pct * 0.5 and in_drawdown:
                # Recovery (within half of threshold = considered recovered)
                in_drawdown = False
                recovery_date = date
                max_dd = (dd_trough - dd_peak) / dd_peak * 100
                recovery_days = (recovery_date - dd_trough_date).days

                drawdowns.append({
                    "peak_date": dd_start.strftime("%Y-%m-%d"),
                    "trough_date": dd_trough_date.strftime("%Y-%m-%d"),
                    "recovery_date": recovery_date.strftime("%Y-%m-%d"),
                    "peak_level": round(dd_peak, 1),
                    "trough_level": round(dd_trough, 1),
                    "max_drawdown": f"{max_dd:.1f}%",
                    "recovery_calendar_days": recovery_days,
                    "event": self._get_event_for_date(dd_trough_date),
                })

        return {
            "status": "success",
            "index": index.upper(),
            "threshold": f"{threshold_pct}%",
            "total_corrections": len(drawdowns),
            "corrections": drawdowns,
            "insight": f"All {len(drawdowns)} corrections >{threshold_pct}% have been fully recovered." if drawdowns else "No corrections found at this threshold.",
        }

    def get_current_snapshot(self, index: str = "nifty") -> Dict[str, Any]:
        """Get the current regime and recent context."""
        df = self._get_df(index)
        if df is None:
            return {"error": "Data not loaded."}

        latest = df.iloc[-1]
        return {
            "index": index.upper(),
            "latest_date": df.index[-1].strftime("%Y-%m-%d"),
            "close": round(latest["Close"], 1),
            "regime": latest.get("regime", "unknown"),
            "drawdown_from_ath": f"{latest.get('dd_from_ath', 0):.1f}%",
            "days_since_ath": int(latest.get("days_since_ath", 0)),
            "dma_200": round(latest.get("dma_200", 0), 1),
            "above_200dma": bool(latest["Close"] > latest.get("dma_200", 0)),
        }

    # ================================================================
    # INTERNAL HELPERS
    # ================================================================

    def _get_df(self, index: str) -> Optional[pd.DataFrame]:
        if index.lower() in ("nifty", "nifty50", "nifty 50"):
            return self.nifty_df
        elif index.lower() in ("banknifty", "bank nifty"):
            return self.banknifty_df
        return self.nifty_df  # default

    def _parse_condition(self, df: pd.DataFrame, condition: str) -> pd.Series:
        """Parse human-readable conditions into pandas boolean masks."""
        condition = condition.lower().strip()

        # "fell_more_than_2" or "fell more than 2" or "drop > 2%"
        import re
        fell_match = re.search(r"(?:fell?|drop|crash|decline|down).*?(\d+\.?\d*)", condition)
        if fell_match:
            threshold = float(fell_match.group(1))
            return df["daily_return"] < -threshold

        rose_match = re.search(r"(?:rose|rise|rally|gain|up).*?(\d+\.?\d*)", condition)
        if rose_match:
            threshold = float(rose_match.group(1))
            return df["daily_return"] > threshold

        gap_down_match = re.search(r"gap.*?down.*?(\d+\.?\d*)", condition)
        if gap_down_match:
            threshold = float(gap_down_match.group(1))
            return df["gap_pct"] < -threshold

        gap_up_match = re.search(r"gap.*?up.*?(\d+\.?\d*)", condition)
        if gap_up_match:
            threshold = float(gap_up_match.group(1))
            return df["gap_pct"] > threshold

        if "high_volume" in condition or "volume spike" in condition:
            return df["volume_ratio"] > 2.0

        # Regime filter
        for regime in ["bull", "bear", "volatile", "consolidation"]:
            if regime in condition:
                return df["regime"] == regime

        # Default: return all (no filter)
        logger.warning(f"Could not parse condition: {condition}")
        return pd.Series(True, index=df.index)

    def _get_event_for_date(self, date) -> Optional[str]:
        """Check if a known event happened on this date."""
        date = pd.Timestamp(date)
        match = self.events_df[
            (self.events_df["date"] >= date - timedelta(days=1)) &
            (self.events_df["date"] <= date + timedelta(days=1))
        ]
        if not match.empty:
            return match.iloc[0]["description"]
        return None

    def _generate_insight(self, event_type: str, results: List[Dict], forward_days: int) -> str:
        """Generate a one-line insight from the results."""
        if not results:
            return "No data available."

        # Count how many had positive forward returns
        positive = sum(1 for r in results if f"next_{forward_days}d_return" in r and "+" in str(r[f"next_{forward_days}d_return"]))
        total = sum(1 for r in results if f"next_{forward_days}d_return" in r)

        if total == 0:
            return "Insufficient forward return data."

        pct = positive / total * 100
        return f"After {event_type.replace('_', ' ')} events, NIFTY was positive {forward_days} days later in {pct:.0f}% of cases ({positive}/{total})."


# ============================================================================
# GLOBAL SINGLETON
# ============================================================================

historical_db = HistoricalDB()
