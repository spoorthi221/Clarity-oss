"""
Financial Statements Tool
=========================
Fetches multi-year Income Statement, Balance Sheet, and Cash Flow data
for Indian NSE stocks via yfinance. Returns both formatted (INR Crores)
and raw numeric values for downstream Excel/model population.
"""

from langchain.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Optional, Type, Dict, Any
import json
import logging

logger = logging.getLogger(__name__)

# Simple in-memory cache: (symbol, statement_type, quarterly) -> (result, timestamp)
_cache: Dict[str, Any] = {}
_CACHE_TTL = 3600  # 1 hour


class FinancialStatementsInput(BaseModel):
    symbol: str = Field(
        description="NSE stock symbol (e.g., 'TCS', 'RELIANCE'). Do NOT include '.NS' suffix."
    )
    statement_type: str = Field(
        default="all",
        description="Which statement: 'income' (P&L), 'balance_sheet', 'cashflow', or 'all' (default: all three)"
    )
    quarterly: bool = Field(
        default=False,
        description="If True, return quarterly data instead of annual. Default: False (annual)."
    )


def _format_crores(value: float) -> str:
    """Convert raw value to formatted INR Crores string."""
    if value is None or (isinstance(value, float) and (value != value)):  # NaN check
        return "N/A"
    cr = value / 1e7
    if abs(cr) >= 100:
        return f"\u20b9{cr:,.0f} Cr"
    elif abs(cr) >= 1:
        return f"\u20b9{cr:,.2f} Cr"
    else:
        return f"\u20b9{cr:,.2f} Cr"


def _df_to_dict(df, label: str, quarterly: bool) -> Dict[str, Any]:
    """Convert a yfinance DataFrame to the structured output format."""
    if df is None or df.empty:
        return {"headers": [], "rows": [], "raw": {}, "note": f"No {label} data available"}

    # Columns are dates, rows are line items
    # Sort columns (dates) descending (most recent first)
    sorted_cols = sorted(df.columns, reverse=True)
    df = df[sorted_cols]

    # Build headers
    headers = ["Line Item"]
    for col in sorted_cols:
        date_str = col.strftime("%Y-%m-%d") if hasattr(col, "strftime") else str(col)
        if not quarterly:
            # Extract fiscal year label e.g. "FY24" from "2024-03-31"
            year = col.year if hasattr(col, "year") else None
            if year:
                # Indian FY ends March: FY24 = April 2023 - March 2024
                month = col.month if hasattr(col, "month") else 1
                fy = year if month >= 4 else year
                headers.append(f"FY{str(fy)[-2:]}")
            else:
                headers.append(date_str)
        else:
            if hasattr(col, "strftime"):
                headers.append(col.strftime("%b %Y"))
            else:
                headers.append(date_str)

    # Build rows (formatted) and raw dict
    rows = []
    raw = {}
    for line_item in df.index:
        row = [str(line_item)]
        raw_entry = {}
        for col in sorted_cols:
            val = df.loc[line_item, col]
            date_key = col.strftime("%Y-%m-%d") if hasattr(col, "strftime") else str(col)
            # Handle NaN / None
            if val is None or (isinstance(val, float) and val != val):
                row.append("N/A")
                raw_entry[date_key] = None
            else:
                row.append(_format_crores(float(val)))
                raw_entry[date_key] = float(val)
        rows.append(row)
        raw[str(line_item)] = raw_entry

    return {
        "headers": headers,
        "rows": rows,
        "raw": raw,
    }


class FinancialStatementsTool(BaseTool):
    """Get multi-year financial statements for Indian NSE stocks via yfinance."""

    name: str = "get_financial_statements"
    description: str = (
        "Get detailed multi-year financial statements (Income Statement, Balance Sheet, Cash Flow) "
        "for an Indian NSE stock. Returns line-item data across 4-5 fiscal years. "
        "Use this for building financial models, comp tables, and detailed analysis. "
        "Input: symbol (e.g., 'TCS'), statement_type ('income'/'balance_sheet'/'cashflow'/'all'), "
        "quarterly (True for quarterly data). All values in INR."
    )
    args_schema: Type[BaseModel] = FinancialStatementsInput

    def _run(
        self,
        symbol: str,
        statement_type: str = "all",
        quarterly: bool = False,
    ) -> str:
        import time

        symbol = symbol.strip().upper().replace(".NS", "").replace(".BO", "")
        st = statement_type.lower().strip()

        # Check cache
        cache_key = f"{symbol}:{st}:{quarterly}"
        if cache_key in _cache:
            cached_result, cached_time = _cache[cache_key]
            if time.time() - cached_time < _CACHE_TTL:
                logger.debug(f"[FinancialStatements] Cache hit for {cache_key}")
                return cached_result

        try:
            import yfinance as yf
            from services.indian_market_service import _normalize_yf_symbol

            ticker = yf.Ticker(_normalize_yf_symbol(symbol))
            result: Dict[str, Any] = {"symbol": symbol, "quarterly": quarterly}

            if st in ("income", "all"):
                df = ticker.quarterly_income_stmt if quarterly else ticker.income_stmt
                result["income_statement"] = _df_to_dict(df, "Income Statement", quarterly)

            if st in ("balance_sheet", "all"):
                df = ticker.quarterly_balance_sheet if quarterly else ticker.balance_sheet
                result["balance_sheet"] = _df_to_dict(df, "Balance Sheet", quarterly)

            if st in ("cashflow", "cash_flow", "all"):
                df = ticker.quarterly_cashflow if quarterly else ticker.cashflow
                result["cash_flow"] = _df_to_dict(df, "Cash Flow", quarterly)

            if st not in ("income", "balance_sheet", "cashflow", "cash_flow", "all"):
                return json.dumps({
                    "error": f"Invalid statement_type '{statement_type}'. "
                             "Use 'income', 'balance_sheet', 'cashflow', or 'all'."
                }, indent=2)

            # Check if we got any data at all
            has_data = False
            for key in ("income_statement", "balance_sheet", "cash_flow"):
                section = result.get(key, {})
                if section and section.get("rows"):
                    has_data = True
                    break

            if not has_data:
                return json.dumps({
                    "error": f"No financial statement data found for {symbol}.NS. "
                             "The stock may not be listed on NSE or yfinance may not have data for it.",
                    "symbol": symbol,
                }, indent=2)

            result["source"] = "yfinance"
            result["currency"] = "INR"
            result["note"] = "Formatted values in INR Crores. Raw values in absolute INR for calculations."

            output = json.dumps(result, indent=2, default=str)

            # Cache the result
            _cache[cache_key] = (output, time.time())

            return output

        except Exception as e:
            logger.error(f"[FinancialStatements] Error fetching {symbol}: {e}")
            return json.dumps({
                "error": str(e),
                "symbol": symbol,
                "hint": "Ensure the symbol is a valid NSE-listed stock (e.g., 'TCS', 'RELIANCE', 'INFY')."
            }, indent=2)

    async def _arun(
        self,
        symbol: str,
        statement_type: str = "all",
        quarterly: bool = False,
    ) -> str:
        return self._run(symbol, statement_type, quarterly)
