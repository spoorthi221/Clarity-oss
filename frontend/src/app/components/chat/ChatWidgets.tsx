/**
 * ChatWidgets — Rich embedded cards for AI chat messages
 * ======================================================
 * Matches Stitch design EXACTLY — cream cards, gold/sage/terracotta borders,
 * Playfair Display serif numbers, SVG sparklines, colored status bars.
 *
 * Detects structured patterns in AI markdown and renders premium card widgets.
 * Also detects markdown tables with NIFTY/index OHLC data and renders as
 * market data cards instead of plain tables.
 */

import React from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { TrendingUp, TrendingDown, CheckCircle2, XCircle, ArrowRight, ExternalLink } from "lucide-react";

// ─── Render Options (passed from parent) ────────────────
export interface RenderWidgetOptions {
  /** Called when user clicks a widget card referencing a document type (e.g. "form_16", "form_26as") */
  onDocumentClick?: (docType: string) => void;
}

// ─── Widget Type Definitions ─────────────────────────────

interface TableData {
  headers: string[];
  rows: string[][];
}

interface WidgetSegment {
  type: "markdown" | "stock_comparison" | "market_data" | "market_ohlc" | "insider_trades" | "tds_reconciliation" | "tax_savings" | "total_summary";
  content: string;
  data?: TableData | Record<string, any>;
}

// ─── Pattern Detection ───────────────────────────────────

const STOCK_METRIC_KEYWORDS = /p\/e|pe ratio|roe|eps|market cap|dividend|book value|net profit|revenue|npa|price.*book|p\/b/i;
const INSIDER_KEYWORDS = /insider|promoter|buying|selling|acquisition|disposal|sast|pit/i;
const MARKET_INDEX_PATTERN = /\b(NIFTY\s*50|SENSEX|BANK\s*NIFTY|NIFTY\s*BANK|NIFTY\s*IT|NIFTY\s*PHARMA)\b/i;
const OHLC_KEYWORDS = /\b(open|close|high|low|prev\s*close|level|value|ltp|last\s*price)\b/i;
// Stricter TDS pattern: require "reconcil" keyword OR both forms with ₹ amounts (not just casual mentions)
const TDS_PATTERN = /tds\s*reconcil|(?:form\s*16[^]*?₹\s*[\d,]{3,}[^]*?form\s*26\s*as[^]*?₹\s*[\d,]{3,})|(?:form\s*26\s*as[^]*?₹\s*[\d,]{3,}[^]*?form\s*16[^]*?₹\s*[\d,]{3,})/i;
const TOTAL_SUMMARY_PATTERN = /total\s+(?:tds|tax|income|deduction|investment|savings|expense)[^₹\n]*₹\s*([\d,]+(?:\.\d+)?)/i;
const TAX_SECTION_PATTERN = /section\s*80[cCdDeE]\b/;

function parseMarkdownTable(tableBlock: string): TableData | null {
  const lines = tableBlock.trim().split("\n").filter((l) => l.trim());
  if (lines.length < 3) return null;

  const parseRow = (line: string) =>
    line.split("|").map((c) => c.trim()).filter((c) => c.length > 0);

  const headers = parseRow(lines[0]);
  if (headers.length < 2) return null;

  const rows: string[][] = [];
  for (let i = 1; i < lines.length; i++) {
    const line = lines[i].trim();
    if (/^[\s|:-]+$/.test(line)) continue;
    const cells = parseRow(line);
    if (cells.length >= 2) rows.push(cells);
  }

  return rows.length > 0 ? { headers, rows } : null;
}

function classifyTable(table: TableData): WidgetSegment["type"] {
  const headerStr = table.headers.join(" ").toLowerCase();
  const allText = [...table.headers, ...table.rows.flat()].join(" ").toLowerCase();

  // OHLC / market data table (Level/Value/Status or Open/High/Low/Close)
  if (OHLC_KEYWORDS.test(allText) && (allText.includes("nifty") || allText.includes("sensex") || allText.includes("banknifty") || /\d{4,5}/.test(allText))) {
    return "market_ohlc";
  }

  if (INSIDER_KEYWORDS.test(allText) && (allText.includes("₹") || allText.includes("cr") || allText.includes("lakh"))) {
    return "insider_trades";
  }
  if (STOCK_METRIC_KEYWORDS.test(headerStr) || STOCK_METRIC_KEYWORDS.test(allText)) {
    return "stock_comparison";
  }
  return "markdown";
}

/** Extract OHLC data from a table */
function extractOHLC(table: TableData): Record<string, any> {
  const data: Record<string, string> = {};
  for (const row of table.rows) {
    const label = (row[0] || "").toLowerCase().replace(/[*_]/g, "").trim();
    const value = (row[1] || "").replace(/[*_]/g, "").trim();
    if (label.includes("close") && !label.includes("prev")) data.close = value;
    else if (label.includes("open")) data.open = value;
    else if (label.includes("high")) data.high = value;
    else if (label.includes("low")) data.low = value;
    else if (label.includes("prev")) data.prevClose = value;
    else if (label.includes("ltp") || label.includes("last")) data.close = value;
    // Also check status column for change info
    const status = (row[2] || "").trim();
    if (status && /[+-]?\d/.test(status)) data.change = status;
  }
  return data;
}

/**
 * Split AI message content into segments — plain markdown + detected widgets.
 */
export function detectWidgets(content: string): WidgetSegment[] {
  if (!content || content.length < 20) return [{ type: "markdown", content }];

  const segments: WidgetSegment[] = [];
  let remaining = content;

  // 0. Total summary card (TOTAL TDS ₹X, TOTAL TAX ₹X, etc.)
  const totalMatch = remaining.match(TOTAL_SUMMARY_PATTERN);
  if (totalMatch) {
    const totalAmt = totalMatch[1];
    const labelMatch = remaining.match(/total\s+(tds|tax|income|deduction|investment|savings|expense)/i);
    const label = labelMatch ? `TOTAL ${labelMatch[1].toUpperCase()}` : "TOTAL";

    // Find breakdown items: lines like "Employer (Form 16)    ₹2,42,000"
    const breakdowns: Array<{ name: string; amount: string; percentage: number; color: string }> = [];
    const breakdownPattern = /(?:^|\n)\s*[-•*]?\s*(.+?)\s+₹\s*([\d,]+(?:\.\d+)?)/gm;
    let bMatch;
    const totalNum = parseFloat(totalAmt.replace(/,/g, "")) || 1;
    const colors = ["#6B8F71", "#C8A96E", "#B85C38", "#8B7355"];
    let bIdx = 0;
    while ((bMatch = breakdownPattern.exec(remaining)) !== null) {
      const itemName = bMatch[1].replace(/[*_]/g, "").trim();
      const itemAmt = bMatch[2];
      if (itemName.toLowerCase().includes("total")) continue;
      const itemNum = parseFloat(itemAmt.replace(/,/g, "")) || 0;
      breakdowns.push({
        name: itemName,
        amount: itemAmt,
        percentage: (itemNum / totalNum) * 100,
        color: colors[bIdx % colors.length],
      });
      bIdx++;
    }

    if (breakdowns.length > 0) {
      segments.push({
        type: "total_summary",
        content: remaining,
        data: { total: totalAmt, label, breakdowns },
      });
      remaining = "";
    }
  }

  // 1. TDS reconciliation — require ₹ symbol and amounts >= 100 to avoid false positives
  if (TDS_PATTERN.test(remaining)) {
    const form16Match = remaining.match(/form\s*16[^₹\n]{0,80}₹\s*([\d,]{3,}(?:\.\d+)?)/i);
    const form26Match = remaining.match(/form\s*26\s*as[^₹\n]{0,80}₹\s*([\d,]{3,}(?:\.\d+)?)/i);
    if (form16Match && form26Match) {
      const form16Amt = form16Match[1];
      const form26Amt = form26Match[1];
      // Validate amounts are realistic TDS values (>= 100)
      const f16Num = parseFloat(form16Amt.replace(/,/g, "")) || 0;
      const f26Num = parseFloat(form26Amt.replace(/,/g, "")) || 0;
      if (f16Num < 100 || f26Num < 100) {
        // Not real TDS amounts — skip card, render as markdown
        segments.push({ type: "markdown", content: remaining });
        remaining = "";
      } else {
      const matched = form16Amt.replace(/,/g, "") === form26Amt.replace(/,/g, "");

      const tdsStart = remaining.search(TDS_PATTERN);
      const before = remaining.slice(0, Math.max(0, tdsStart - 50));
      const afterStart = tdsStart;
      const nextBlock = remaining.indexOf("\n\n", afterStart + 20);
      const tdsEnd = nextBlock > 0 ? nextBlock : Math.min(afterStart + 300, remaining.length);
      const tdsBlock = remaining.slice(afterStart, tdsEnd);
      const after = remaining.slice(tdsEnd);

      if (before.trim()) segments.push({ type: "markdown", content: before });
      segments.push({
        type: "tds_reconciliation",
        content: tdsBlock,
        data: { form16: form16Amt, form26as: form26Amt, matched },
      });
      remaining = after;
      } // close else (amounts >= 100)
    }
  }

  // 2. Extract markdown tables and classify
  const tableRegex = /(\|[^\n]+\|\n\|[\s:-]+\|\n(?:\|[^\n]+\|\n?)+)/g;
  let lastIdx = 0;
  let match;
  const tempSegments: WidgetSegment[] = [];

  while ((match = tableRegex.exec(remaining)) !== null) {
    const beforeTable = remaining.slice(lastIdx, match.index);
    if (beforeTable.trim()) tempSegments.push({ type: "markdown", content: beforeTable });

    const tableText = match[1];
    const parsed = parseMarkdownTable(tableText);
    if (parsed) {
      const widgetType = classifyTable(parsed);
      if (widgetType === "market_ohlc") {
        const ohlcData = extractOHLC(parsed);
        tempSegments.push({ type: "market_ohlc", content: tableText, data: ohlcData });
      } else {
        tempSegments.push({ type: widgetType, content: tableText, data: parsed });
      }
    } else {
      tempSegments.push({ type: "markdown", content: tableText });
    }
    lastIdx = match.index + match[0].length;
  }

  const afterTables = remaining.slice(lastIdx);
  if (afterTables.trim()) tempSegments.push({ type: "markdown", content: afterTables });

  // 3. Scan non-table segments for inline widgets
  for (const seg of tempSegments) {
    if (seg.type !== "markdown") {
      segments.push(seg);
      continue;
    }

    let text = seg.content;

    // Market data detection (inline)
    const marketMatch = text.match(
      /\b(NIFTY\s*50|SENSEX|BANK\s*NIFTY|NIFTY\s*BANK)\b[:\s]*([\d,]+\.?\d*)\s*(?:[(\[]?\s*([+-]?\d+[\d,.]*)\s*(?:pts?|points?)?\s*[(\[]?\s*([+-]?\d+\.?\d*)\s*%?\s*[)\]]?)?/i
    );
    if (marketMatch) {
      const mStart = text.indexOf(marketMatch[0]);
      const lineStart = text.lastIndexOf("\n", mStart) + 1;
      const lineEnd = text.indexOf("\n", mStart + marketMatch[0].length);
      const fullLine = text.slice(lineStart, lineEnd > 0 ? lineEnd : undefined);

      const before = text.slice(0, lineStart);
      const after = text.slice(lineEnd > 0 ? lineEnd : text.length);

      if (before.trim()) segments.push({ type: "markdown", content: before });
      segments.push({
        type: "market_data",
        content: fullLine,
        data: {
          index: marketMatch[1],
          value: marketMatch[2],
          change: marketMatch[3] || null,
          changePct: marketMatch[4] || null,
        },
      });
      text = after;
    }

    // Tax savings detection
    const taxMatches = [...text.matchAll(/section\s*80([cCdDeE])\b[^₹\n]*₹?\s*([\d,]+(?:\.\d+)?)/gi)];
    if (taxMatches.length >= 1) {
      const taxStart = text.indexOf(taxMatches[0][0]);
      const blockStart = text.lastIndexOf("\n\n", taxStart);
      const blockEnd = text.indexOf("\n\n", taxStart + 20);
      const taxBlock = text.slice(
        blockStart > 0 ? blockStart : taxStart,
        blockEnd > 0 ? blockEnd : text.length
      );
      const before = text.slice(0, blockStart > 0 ? blockStart : taxStart);
      const after = text.slice(blockEnd > 0 ? blockEnd : text.length);

      const sections = taxMatches.map((m) => ({
        section: `80${m[1].toUpperCase()}`,
        amount: m[2],
      }));

      if (before.trim()) segments.push({ type: "markdown", content: before });
      segments.push({
        type: "tax_savings",
        content: taxBlock,
        data: { sections },
      });
      text = after;
    }

    if (text.trim()) segments.push({ type: "markdown", content: text });
  }

  return segments.length > 0 ? segments : [{ type: "markdown", content }];
}

// ─── Widget Components (MATCHING STITCH HTML EXACTLY) ────

/** Stock Comparison — side-by-side metrics card */
function StockComparisonWidget({ data }: { data: TableData }) {
  const { headers, rows } = data;
  return (
    <div className="my-3 rounded-xl overflow-hidden shadow-sm" style={{ background: "#F5F0E8" }}>
      <div className="h-[2px] w-full" style={{ background: "linear-gradient(135deg, #6B8F71 0%, #C8A96E 100%)" }} />
      <div className="p-4">
        <div className="flex items-center justify-between mb-3">
          <h3 className="font-bold text-xs uppercase tracking-wide" style={{ color: "#1C1917" }}>
            {headers.length > 2 ? `${headers[1]} vs ${headers[2]}` : headers[0] || "Comparison"}
          </h3>
        </div>
        <div className="grid grid-cols-2 gap-4">
          {headers.slice(1).map((stockName, colIdx) => (
            <div key={colIdx} className={colIdx > 0 ? "border-l pl-4" : ""} style={{ borderColor: "rgba(200,169,111,0.15)" }}>
              <p className="text-[10px] uppercase font-bold mb-2" style={{ color: "#78716C" }}>{stockName}</p>
              {rows.map((row, rowIdx) => (
                <div key={rowIdx} className="flex justify-between items-center py-1.5">
                  <span className="text-[11px]" style={{ color: "#78716C" }}>{row[0]}</span>
                  <span className="text-sm font-bold" style={{ fontFamily: "'Playfair Display', serif", color: "#1C1917" }}>
                    {row[colIdx + 1] || "—"}
                  </span>
                </div>
              ))}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

/** Market OHLC Card — for NIFTY/SENSEX OHLC tables */
function MarketOHLCWidget({ data }: { data: Record<string, any> }) {
  const close = data.close || "—";
  const open = data.open || "—";
  const high = data.high || "—";
  const low = data.low || "—";
  const prevClose = data.prevClose || "—";
  const changeStr = data.change || "";

  // Parse change
  const isNegative = changeStr.includes("-") || changeStr.includes("🔴");
  const isPositive = !isNegative && (changeStr.includes("+") || changeStr.includes("🟢"));
  const borderColor = isNegative ? "#DC6B5A" : "#6B8F71";

  return (
    <div className="my-3 rounded-xl overflow-hidden shadow-sm" style={{ background: "#F5F0E8" }}>
      <div className="h-[2px] w-full" style={{ backgroundColor: borderColor }} />
      <div className="p-4">
        <div className="flex justify-between items-start mb-2">
          <p className="text-xs font-bold uppercase tracking-wide" style={{ color: "#78716C" }}>
            NIFTY 50 — End of Day
          </p>
          {isNegative ? (
            <TrendingDown className="w-5 h-5" style={{ color: "#DC6B5A" }} />
          ) : (
            <TrendingUp className="w-5 h-5" style={{ color: "#6B8F71" }} />
          )}
        </div>

        {/* Large close price */}
        <div className="flex items-baseline gap-3 mb-3">
          <h4 className="text-3xl font-bold" style={{ fontFamily: "'Playfair Display', serif", color: "#1C1917" }}>
            {close}
          </h4>
          {changeStr && (
            <span className="text-sm font-bold" style={{ color: isNegative ? "#DC6B5A" : "#6B8F71" }}>
              {changeStr.replace(/🔴|🟢/g, "").trim()}
            </span>
          )}
        </div>

        {/* OHLC grid */}
        <div className="grid grid-cols-2 gap-x-4 gap-y-2">
          {[
            { label: "Open", val: open },
            { label: "High", val: high },
            { label: "Low", val: low },
            { label: "Prev Close", val: prevClose },
          ].map((item) => (
            <div key={item.label} className="flex justify-between items-center py-1 border-b" style={{ borderColor: "rgba(200,169,111,0.12)" }}>
              <span className="text-[11px] font-medium" style={{ color: "#78716C" }}>{item.label}</span>
              <span className="text-sm font-bold" style={{ fontFamily: "'Playfair Display', serif", color: "#1C1917" }}>
                {item.val}
              </span>
            </div>
          ))}
        </div>

        {/* Mini sparkline area */}
        <div className="mt-3 h-8 w-full rounded relative overflow-hidden" style={{ background: isNegative ? "rgba(220,107,90,0.08)" : "rgba(107,143,113,0.08)" }}>
          <svg className="absolute bottom-0 w-full h-full" preserveAspectRatio="none" viewBox="0 0 100 20">
            <path
              d={isNegative ? "M0,3 L15,5 L30,4 L50,10 L70,12 L85,16 L100,18 L100,20 L0,20 Z" : "M0,18 L15,15 L30,16 L50,10 L70,8 L85,5 L100,3 L100,20 L0,20 Z"}
              fill={isNegative ? "#DC6B5A" : "#6B8F71"}
              opacity="0.35"
            />
          </svg>
        </div>
      </div>
    </div>
  );
}

/** Market Data (inline detection) — index + change badge + sparkline */
function MarketDataWidget({ data }: { data: Record<string, any> }) {
  const isPositive = data.change ? !data.change.startsWith("-") : true;
  const accentColor = isPositive ? "#6B8F71" : "#DC6B5A";

  return (
    <div className="my-3 rounded-xl overflow-hidden shadow-sm" style={{ background: "white" }}>
      <div className="h-[2px] w-full" style={{ backgroundColor: accentColor }} />
      <div className="p-4">
        <div className="flex justify-between items-start mb-2">
          <p className="text-xs font-bold uppercase tracking-wide" style={{ color: "#78716C" }}>
            {data.index} Index
          </p>
          {isPositive ? (
            <TrendingUp className="w-5 h-5" style={{ color: accentColor }} />
          ) : (
            <TrendingDown className="w-5 h-5" style={{ color: accentColor }} />
          )}
        </div>
        <div className="flex items-baseline gap-2">
          <h4 className="text-2xl font-bold" style={{ fontFamily: "'Playfair Display', serif", color: "#1C1917" }}>
            {data.value}
          </h4>
          {data.change && (
            <span className="text-xs font-bold" style={{ color: accentColor }}>
              {data.change} pts {data.changePct ? `(${data.changePct}%)` : ""}
            </span>
          )}
        </div>

        {/* Sparkline */}
        <div className="mt-3 h-8 w-full rounded relative overflow-hidden" style={{ background: `${accentColor}08` }}>
          <svg className="absolute bottom-0 w-full h-full" preserveAspectRatio="none" viewBox="0 0 100 20">
            <path
              d={isPositive ? "M0,20 L10,15 L25,18 L40,10 L60,12 L80,5 L100,2 L100,20 Z" : "M0,3 L15,6 L30,5 L50,12 L70,14 L85,17 L100,19 L100,20 L0,20 Z"}
              fill={accentColor}
              opacity="0.35"
            />
          </svg>
        </div>
      </div>
    </div>
  );
}

/** Insider Trades — timeline card with amount badges */
function InsiderTradesWidget({ data }: { data: TableData }) {
  const { rows } = data;
  return (
    <div className="my-3 rounded-xl overflow-hidden shadow-sm" style={{ background: "#F5F0E8" }}>
      <div className="h-[2px] w-full" style={{ background: "linear-gradient(135deg, #B85C38 0%, #C8A96E 100%)" }} />
      <div className="p-4">
        <h3 className="font-bold text-xs uppercase tracking-wide mb-3" style={{ color: "#1C1917" }}>
          Recent Insider Trades
        </h3>
        <div className="space-y-2">
          {rows.map((row, i) => (
            <div key={i} className="flex items-center justify-between p-3 rounded-lg bg-white/70 border" style={{ borderColor: "rgba(200,169,111,0.12)" }}>
              <div className="min-w-0 flex-1">
                <p className="text-sm font-bold truncate" style={{ color: "#1C1917" }}>{row[0]}</p>
                <p className="text-[11px]" style={{ color: "#78716C" }}>
                  {row.slice(1, -1).join(" · ")}
                </p>
              </div>
              <span className="text-sm font-bold ml-2 shrink-0" style={{ fontFamily: "'Playfair Display', serif", color: "#1C1917" }}>
                {row[row.length - 1]}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

/** Total Summary Card — large number + breakdown rows with progress bars (STITCH EXACT) */
function TotalSummaryWidget({ data }: { data: Record<string, any> }) {
  const total = data.total || "0";
  const label = data.label || "TOTAL";
  const breakdowns: Array<{ name: string; amount: string; percentage: number; color: string }> = data.breakdowns || [];

  return (
    <div className="my-3 rounded-xl overflow-hidden shadow-sm" style={{ background: "#F5F0E8" }}>
      <div className="p-5">
        <p className="text-[10px] font-bold uppercase" style={{ color: "#78716C", letterSpacing: "0.15em" }}>
          {label}
        </p>
        <p className="text-3xl font-bold mt-1" style={{ fontFamily: "'Playfair Display', serif", color: "#C8A96E" }}>
          ₹{total}
        </p>

        {breakdowns.length > 0 && (
          <div className="mt-4 space-y-3">
            <div className="h-px w-full" style={{ backgroundColor: "rgba(200,169,111,0.15)" }} />
            {breakdowns.map((b, i) => (
              <div key={i}>
                <div className="flex justify-between items-center mb-1">
                  <span className="text-sm" style={{ color: "#1C1917" }}>{b.name}</span>
                  <span className="text-sm font-bold" style={{ color: "#1C1917" }}>₹{b.amount}</span>
                </div>
                <div className="h-2 w-full rounded-full overflow-hidden" style={{ backgroundColor: "rgba(200,169,111,0.1)" }}>
                  <div
                    className="h-full rounded-full transition-all duration-700"
                    style={{
                      width: `${Math.min(100, b.percentage)}%`,
                      backgroundColor: b.color || "#6B8F71",
                    }}
                  />
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

/** TDS Reconciliation — two columns + matched/mismatch bar, clickable to navigate to docs */
function TDSReconciliationWidget({ data, options }: { data: Record<string, any>; options?: RenderWidgetOptions }) {
  const handleClick = (docType: string) => {
    options?.onDocumentClick?.(docType);
  };

  return (
    <div className="my-3 rounded-xl overflow-hidden shadow-sm transition-shadow hover:shadow-md" style={{ background: "#F5F0E8" }}>
      <div className="h-[2px] w-full" style={{ backgroundColor: "#C8A96E" }} />
      <div className="p-4">
        <div className="flex items-center justify-between mb-3">
          <h3 className="font-bold text-sm uppercase tracking-wide" style={{ color: "#1C1917", letterSpacing: "0.08em" }}>
            TDS Reconciliation
          </h3>
          {data.matched ? (
            <CheckCircle2 className="w-4 h-4" style={{ color: "#6B8F71" }} />
          ) : (
            <XCircle className="w-4 h-4" style={{ color: "#DC6B5A" }} />
          )}
        </div>
        <div className="grid grid-cols-2 gap-4">
          <button
            type="button"
            onClick={() => handleClick("form_16")}
            className="space-y-1 text-left rounded-lg p-2 -m-2 transition-colors hover:bg-white/60 group"
          >
            <p className="text-[10px] uppercase font-bold flex items-center gap-1" style={{ color: "#78716C" }}>
              Form 16
              <ExternalLink className="w-3 h-3 opacity-0 group-hover:opacity-60 transition-opacity" />
            </p>
            <p className="text-lg tabular-nums" style={{ fontFamily: "'Playfair Display', serif", color: "#1C1917" }}>
              ₹{data.form16}
            </p>
          </button>
          <button
            type="button"
            onClick={() => handleClick("form_26as")}
            className="space-y-1 text-left border-l pl-4 rounded-r-lg p-2 -m-2 transition-colors hover:bg-white/60 group"
            style={{ borderColor: "rgba(200,169,111,0.15)" }}
          >
            <p className="text-[10px] uppercase font-bold flex items-center gap-1" style={{ color: "#78716C" }}>
              Form 26AS
              <ExternalLink className="w-3 h-3 opacity-0 group-hover:opacity-60 transition-opacity" />
            </p>
            <p className="text-lg tabular-nums" style={{ fontFamily: "'Playfair Display', serif", color: "#1C1917" }}>
              ₹{data.form26as}
            </p>
          </button>
        </div>
      </div>
      {/* Full-width status bar */}
      <div
        className="py-1.5 px-4 text-center"
        style={{ backgroundColor: data.matched ? "#6B8F71" : "#DC6B5A" }}
      >
        <span className="text-[10px] font-bold text-white uppercase tracking-widest">
          {data.matched ? "Matched" : "Mismatch"}
        </span>
      </div>
    </div>
  );
}

/** Tax Savings — gold bullet dots + section list + CTA (STITCH EXACT) */
function TaxSavingsWidget({ data }: { data: Record<string, any> }) {
  const sections = data.sections || [];
  return (
    <div className="my-3 rounded-xl overflow-hidden shadow-sm" style={{ background: "white" }}>
      <div className="h-[2px] w-full" style={{ backgroundColor: "#B85C38" }} />
      <div className="p-4">
        <h4 className="text-xs font-bold uppercase mb-3" style={{ color: "#1C1917" }}>
          Tax Saving Opportunities
        </h4>
        {data.totalSavings && (
          <p className="text-xs mb-4" style={{ color: "#78716C" }}>
            Based on your documents, you can save{" "}
            <span className="font-bold" style={{ color: "#1C1917" }}>₹{data.totalSavings}</span> more under:
          </p>
        )}
        <ul className="space-y-3">
          {sections.map((s: any, i: number) => (
            <li key={i} className="flex items-start gap-2">
              <div className="w-1.5 h-1.5 rounded-full mt-1.5 shrink-0" style={{ backgroundColor: "#C8A96E" }} />
              <div>
                <p className="text-xs font-bold" style={{ color: "#1C1917" }}>Section {s.section}</p>
                <p className="text-[11px]" style={{ color: "#78716C" }}>
                  ₹{s.amount} {s.via || "remaining"}
                </p>
              </div>
            </li>
          ))}
        </ul>
        <button
          className="w-full mt-4 text-center py-2 text-xs font-bold rounded-lg border transition-colors hover:opacity-80"
          style={{ color: "#C8A96E", borderColor: "rgba(200,169,111,0.2)" }}
        >
          See Full Tax Plan →
        </button>
      </div>
    </div>
  );
}

// ─── Markdown Renderer ───────────────────────────────────

const MARKDOWN_COMPONENTS = {
  a: ({ node, ref, ...props }: any) => (
    <a className="text-primary font-medium hover:underline transition-colors" {...props} />
  ),
  ul: ({ node, ref, ...props }: any) => (
    <ul className="list-disc pl-4 space-y-0.5 my-1.5" {...props} />
  ),
  ol: ({ node, ref, ...props }: any) => (
    <ol className="list-decimal pl-4 space-y-0.5 my-1.5" {...props} />
  ),
  li: ({ node, ref, ...props }: any) => (
    <li className="text-sm leading-relaxed" style={{ color: "#3D3830" }} {...props} />
  ),
  p: ({ node, ref, ...props }: any) => (
    <p className="text-sm leading-relaxed my-1.5" style={{ color: "#3D3830" }} {...props} />
  ),
  h1: ({ node, ref, ...props }: any) => (
    <h1 className="text-base font-bold mt-4 mb-1.5" style={{ color: "#1C1917", letterSpacing: "-0.01em" }} {...props} />
  ),
  h2: ({ node, ref, ...props }: any) => (
    <h2 className="text-[15px] font-bold mt-3 mb-1.5" style={{ color: "#1C1917", letterSpacing: "-0.01em" }} {...props} />
  ),
  h3: ({ node, ref, ...props }: any) => (
    <h3 className="text-sm font-semibold mt-2.5 mb-1" style={{ color: "#1C1917" }} {...props} />
  ),
  table: ({ node, ref, ...props }: any) => (
    <div className="overflow-x-auto my-3 rounded-lg border" style={{ borderColor: "rgba(200,169,111,0.15)" }}>
      <table className="w-full text-left border-collapse text-sm" {...props} />
    </div>
  ),
  th: ({ node, ref, ...props }: any) => (
    <th className="border-b p-2.5 text-xs font-bold uppercase tracking-wide" style={{ borderColor: "rgba(200,169,111,0.15)", color: "#78716C", backgroundColor: "rgba(245,240,232,0.5)" }} {...props} />
  ),
  td: ({ node, ref, ...props }: any) => (
    <td className="border-b p-2.5 tabular-nums" style={{ borderColor: "rgba(200,169,111,0.08)", color: "#3D3830" }} {...props} />
  ),
  strong: ({ node, ref, ...props }: any) => (
    <strong className="font-semibold" style={{ color: "#1C1917" }} {...props} />
  ),
  code: ({ node, ref, inline, ...props }: any) =>
    inline ? (
      <code className="text-xs font-mono px-1.5 py-0.5 rounded" style={{ backgroundColor: "rgba(200,169,111,0.1)", color: "#735B28" }} {...props} />
    ) : (
      <code {...props} />
    ),
  blockquote: ({ node, ref, ...props }: any) => (
    <blockquote className="border-l-2 pl-3 my-2 italic text-sm" style={{ borderColor: "#C8A96E", color: "#78716C" }} {...props} />
  ),
} as any;

function MarkdownSegment({ content }: { content: string }) {
  return (
    <ReactMarkdown remarkPlugins={[remarkGfm]} components={MARKDOWN_COMPONENTS}>
      {content}
    </ReactMarkdown>
  );
}

// ─── Main Export ─────────────────────────────────────────

export function renderWithWidgets(content: string, options?: RenderWidgetOptions): React.ReactNode {
  if (!content) return null;

  const segments = detectWidgets(content);

  if (segments.length === 1 && segments[0].type === "markdown") {
    return <MarkdownSegment content={content} />;
  }

  return (
    <>
      {segments.map((seg, i) => {
        switch (seg.type) {
          case "stock_comparison":
            return <StockComparisonWidget key={i} data={seg.data as TableData} />;
          case "market_data":
            return <MarketDataWidget key={i} data={seg.data as Record<string, any>} />;
          case "market_ohlc":
            return <MarketOHLCWidget key={i} data={seg.data as Record<string, any>} />;
          case "insider_trades":
            return <InsiderTradesWidget key={i} data={seg.data as TableData} />;
          case "total_summary":
            return <TotalSummaryWidget key={i} data={seg.data as Record<string, any>} />;
          case "tds_reconciliation":
            return <TDSReconciliationWidget key={i} data={seg.data as Record<string, any>} options={options} />;
          case "tax_savings":
            return <TaxSavingsWidget key={i} data={seg.data as Record<string, any>} />;
          case "markdown":
          default:
            return <MarkdownSegment key={i} content={seg.content} />;
        }
      })}
    </>
  );
}
