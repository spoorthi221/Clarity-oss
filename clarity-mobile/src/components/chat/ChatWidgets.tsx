import React from 'react';
import { Text, View, TouchableOpacity, ScrollView, StyleSheet } from 'react-native';
import Markdown from 'react-native-markdown-display';
import { TrendingUp, TrendingDown, CheckCircle2, XCircle, ExternalLink } from 'lucide-react-native';
import Svg, { Path } from 'react-native-svg';
import { AppText } from '../ui/AppText';
import { ErrorState } from '../ui/ErrorState';
import { colors } from '@/src/theme/tokens';
import { fontFamilies } from '@/src/theme/typography';

// Content-aware column-width computation for markdown tables. RN has
// no equivalent of HTML's table-layout algorithm — Yoga only knows
// about flex containers, and `react-native-markdown-display` renders
// each `tr` as an independent `flexDirection:'row'` View. Without a
// shared per-column width, headers and body rows compute their own
// cell sizes from intrinsic content and drift apart whenever cell
// content lengths differ.
//
// To replicate the browser's table-layout behavior we walk the table's
// AST once on first cell render, find the longest text in each column
// across header + all body rows, and use that to set a shared width
// for every cell at that column index. The widths are cached per
// table node in a WeakMap so subsequent cells in the same table reuse
// the result. Last column flexes to absorb any leftover bubble width.

// Per-table cache. Keyed by AST node (object identity) so re-renders
// with the same parsed AST hit the cache; new parses produce new node
// identities and trigger a fresh computation.
const tableColumnWidthsCache = new WeakMap<object, number[]>();

// Recursively extract plain text from an AST node and its descendants.
// `react-native-markdown-display` builds every AST node with BOTH a
// `content` field (always set, often "") and a `children` array (also
// always set, often []). Structural nodes — th, td, inline, textgroup,
// paragraph, code_inline, strong — carry their text in nested children;
// only leaf text nodes carry it in `content`. So we must traverse
// children FIRST and only fall back to `content` when there are no
// children, otherwise we'd read the structural node's empty content
// and never reach the text leaves below it (which would collapse every
// column to the 32pt floor — exactly the symptom that produced the
// "FIL\nE", "EM\nPL\nOY\nER" character-per-line wrapping in the
// Form 16 / Vault Summary / Salary Slips screenshots).
function extractCellText(node: any): string {
  if (!node) return '';
  if (Array.isArray(node.children) && node.children.length > 0) {
    return node.children.map(extractCellText).join('');
  }
  if (typeof node.content === 'string') return node.content;
  return '';
}

// Approximate the visual pixel width of a text string at body font
// size. 8pt/char is a slight overestimate for Manrope sans-serif at
// fontSize 14, which leaves headroom for `code_inline` chip padding
// (filenames in the FILE column are wrapped in inline-code chips that
// add ~12pt of horizontal padding the AST scan can't see otherwise).
// +20pt for cell padding (10pt × 2). Floor 32pt so single-char or
// empty cells don't collapse below the visual rhythm of a "#" column;
// cap 240pt so an 80-char description doesn't blow the table out
// horizontally — content beyond 240pt wraps inside its cell instead.
function estimateTextWidth(text: string): number {
  const w = text.length * 8 + 20;
  return Math.max(32, Math.min(240, w));
}

// Walk all rows of a table AST node and produce a per-column array of
// pixel widths. Called once per table, cached in `tableColumnWidthsCache`.
function computeTableColumnWidths(tableNode: any): number[] {
  if (!tableNode || !Array.isArray(tableNode.children)) return [];

  const allRows: any[] = [];
  for (const section of tableNode.children) {
    if (
      (section?.type === 'thead' || section?.type === 'tbody') &&
      Array.isArray(section.children)
    ) {
      allRows.push(...section.children);
    }
  }
  if (allRows.length === 0) return [];

  const colCount = allRows.reduce(
    (max, r) => Math.max(max, Array.isArray(r?.children) ? r.children.length : 0),
    0,
  );

  const widths: number[] = [];
  for (let c = 0; c < colCount; c++) {
    let maxText = '';
    for (const row of allRows) {
      const cell = row?.children?.[c];
      const text = extractCellText(cell);
      if (text.length > maxText.length) maxText = text;
    }
    widths.push(estimateTextWidth(maxText));
  }
  return widths;
}

// Find the nearest enclosing `table` AST node by linear-scanning the
// parent stack. The library orders parents inner→outer (parent[0] is
// the immediate `tr`, last entry is the document root), so this scan
// finds the table without depending on its depth in the tree.
function findTableNode(parent: readonly any[]): any | null {
  for (const p of parent) {
    if (p?.type === 'table') return p;
  }
  return null;
}

// Compute the layout style for a single cell. Looks up (or computes
// and caches) the table's per-column widths, finds this cell's column
// index in its `tr`, and returns either a fixed `width` (non-last
// columns — keeps every cell at the same column index aligned) or a
// flex style (last column — absorbs trailing bubble whitespace so the
// table fills its container instead of leaving a gap on the right).
// Falls back to a safe flex style if the tree shape is unexpected so
// a malformed row never hard-crashes the bubble.
function getCellStyle(
  node: { key: string },
  parent: readonly any[],
): {
  width?: number;
  minWidth?: number;
  flexGrow?: number;
  flexShrink?: number;
  flexBasis?: number | 'auto';
} {
  const tableNode = findTableNode(parent);
  const tr = parent[0];
  if (!tableNode || !tr || !Array.isArray(tr.children)) {
    return { flexGrow: 1, flexShrink: 0, flexBasis: 80, minWidth: 80 };
  }

  const idx = tr.children.findIndex((c: any) => c?.key === node.key);
  if (idx < 0) return { flexGrow: 1, flexShrink: 0, flexBasis: 80, minWidth: 80 };

  let widths = tableColumnWidthsCache.get(tableNode);
  if (!widths) {
    widths = computeTableColumnWidths(tableNode);
    tableColumnWidthsCache.set(tableNode, widths);
  }

  const w = widths[idx] ?? 80;
  const isLast = idx === tr.children.length - 1;

  // Last column: must contribute its computed width to the bubble's
  // intrinsic-measurement pass, otherwise short tables (e.g. 2-col
  // "# | FILE") collapse. The previous shape `{flex: 1, minWidth: w}`
  // expanded to flexBasis:0 — Yoga measured the cell's natural size as
  // 0pt, the table's intrinsic = sum of children = 0, so the bubble
  // (whose width comes from the widest child's intrinsic content) had
  // nothing to size against and shrank to whatever surrounding text
  // dictated. With a narrow bubble, the cell ended up ~30pt wide and
  // the inline-code chip wrapped character-by-character ("Cib"/"licy").
  // Setting flexBasis to `w` explicitly tells Yoga "this cell's natural
  // size is w" — measurement now reports the real table width, the
  // bubble expands to contain it, and flexGrow:1 stretches the cell to
  // absorb any leftover bubble space. flexShrink:0 prevents the cell
  // from being squeezed below its computed width by sibling cells.
  if (isLast) {
    return { flexGrow: 1, flexShrink: 0, flexBasis: w, minWidth: w };
  }
  // Non-last: fixed width. The library's default `td: {flex: 1}` is
  // cancelled explicitly via flexGrow:0/flexShrink:0/flexBasis:'auto'
  // so the `width` value takes effect deterministically — without this,
  // some Yoga code paths still treat width as a hint while flexBasis:0
  // (from default flex:1) drives the actual layout, producing cells
  // that don't match their declared width.
  return {
    width: w,
    flexGrow: 0,
    flexShrink: 0,
    flexBasis: 'auto' as const,
  };
}

// Custom rule overrides for `react-native-markdown-display`. The library
// renders markdown via per-tag renderers; passing `rules` here replaces
// the defaults for the listed tags. Each rule's signature is:
//   (node, children, parent, styles, inheritedStyles?)
// where `styles` is the style object passed to <Markdown>, merged at
// render time. We keep that pipeline intact so the existing typography
// in MarkdownSegment's `style` prop still applies.
const MARKDOWN_RULES = {
  // Text — adds `selectable` so users can long-press to copy any AI
  // response text on iOS and Android.
  text: (
    node: { key: string; content: string },
    _children: unknown,
    _parent: unknown,
    styles: { text?: object },
    inheritedStyles: object = {},
  ) => (
    <Text key={node.key} selectable style={[inheritedStyles, styles.text]}>
      {node.content}
    </Text>
  ),
  // Table — wraps the rendered table in a horizontal ScrollView so wide
  // tables (e.g. salary slips with filenames + multiple numeric columns)
  // scroll instead of forcing every cell to wrap character-by-character
  // inside the bubble's max-width. Mirrors the web frontend's
  // `overflow-x-auto` div wrapper. `showsHorizontalScrollIndicator`
  // is left to the OS — iOS / Android show the indicator briefly during
  // an active scroll then auto-hide, which matches the web behavior.
  // `minWidth: '100%'` makes narrow tables fill the bubble (no awkward
  // gap on the right); wide tables expand past 100% and scroll.
  // `accessibilityLabel` tells screen-reader users this region is
  // horizontally scrollable so they don't miss off-screen columns.
  table: (
    node: { key: string },
    children: React.ReactNode,
    _parent: unknown,
    styles: { table?: object },
  ) => (
    <ScrollView
      key={node.key}
      horizontal
      showsHorizontalScrollIndicator={false}
      contentContainerStyle={{ minWidth: '100%' }}
      accessibilityLabel="Table, scroll horizontally to see more"
    >
      <View style={styles.table}>{children}</View>
    </ScrollView>
  ),
  // Row container — explicit override of the library default so the
  // `flexDirection:'row'` layout is deterministic and survives any
  // future library updates that might change default tr styling. Also
  // anchors the column-index resolution in `th`/`td`: those rules walk
  // up to this node via the `parent` stack and read its `children`
  // array order to figure out which column they belong to.
  tr: (
    node: { key: string },
    children: React.ReactNode,
  ) => (
    <View key={node.key} style={{ flexDirection: 'row' }}>
      {children}
    </View>
  ),
  // Header cell — width is resolved by `getCellStyle`, which scans the
  // entire table AST once to find the longest text per column and
  // applies that width identically to every `th` and `td` at the same
  // column index. This replicates the browser's table-layout algorithm
  // (which the web frontend gets for free via the native `<table>`
  // element) so headers always line up with the data below them.
  // `accessibilityRole="header"` distinguishes header cells from data
  // cells in screen-reader navigation.
  th: (
    node: { key: string },
    children: React.ReactNode,
    parent: readonly any[],
    styles: { th?: object },
  ) => (
    <View
      key={node.key}
      style={[styles.th, getCellStyle(node, parent)]}
      accessibilityRole="header"
    >
      {children}
    </View>
  ),
  // Data cell — same `getCellStyle` lookup as `th` so cells at the
  // same column index across all rows share an identical width. The
  // last column always flexes so the table fills bubble width without
  // leaving trailing whitespace; the wrapping horizontal ScrollView
  // absorbs overflow when computed widths sum to more than fits.
  td: (
    node: { key: string },
    children: React.ReactNode,
    parent: readonly any[],
    styles: { td?: object },
  ) => (
    <View
      key={node.key}
      style={[styles.td, getCellStyle(node, parent)]}
      accessibilityRole="text"
    >
      {children}
    </View>
  ),
};

export interface RenderWidgetOptions {
  onDocumentClick?: (docType: string) => void;
}

interface TableData {
  headers: string[];
  rows: string[][];
}

interface WidgetParseError {
  widgetType: string;
  reason: string;
  rawSnippet: string;
}

interface WidgetSegment {
  type: "markdown" | "stock_comparison" | "market_data" | "market_ohlc" | "insider_trades" | "tds_reconciliation" | "tax_savings" | "total_summary";
  content: string;
  data?: TableData | Record<string, any>;
  parseError?: WidgetParseError;
}

function recordParseFailure(widgetType: string, reason: string, raw: string): WidgetParseError {
  const rawSnippet = raw.length > 200 ? `${raw.slice(0, 200)}…` : raw;
  // In production, console.warn is wired to Sentry on both iOS and Android
  // via the RN console transport — this gives us visibility without crashing.
  console.warn(`[ChatWidgets] failed to parse ${widgetType}`, { reason, rawSnippet });
  return { widgetType, reason, rawSnippet };
}

const STOCK_METRIC_KEYWORDS = /p\/e|pe ratio|roe|eps|market cap|dividend|book value|net profit|revenue|npa|price.*book|p\/b/i;
const INSIDER_KEYWORDS = /insider|promoter|buying|selling|acquisition|disposal|sast|pit/i;
const MARKET_INDEX_PATTERN = /\b(NIFTY\s*50|SENSEX|BANK\s*NIFTY|NIFTY\s*BANK|NIFTY\s*IT|NIFTY\s*PHARMA)\b/i;
const OHLC_KEYWORDS = /\b(open|close|high|low|prev\s*close|level|value|ltp|last\s*price)\b/i;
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

    const status = (row[2] || "").trim();
    if (status && /[+-]?\d/.test(status)) data.change = status;
  }
  return data;
}

export function detectWidgets(content: string): WidgetSegment[] {
  if (!content || content.length < 20) return [{ type: "markdown", content }];

  const segments: WidgetSegment[] = [];
  let remaining = content;

  // 0. Total summary card
  const totalMatch = remaining.match(TOTAL_SUMMARY_PATTERN);
  if (totalMatch) {
    const totalAmt = totalMatch[1];
    const labelMatch = remaining.match(/total\s+(tds|tax|income|deduction|investment|savings|expense)/i);
    const label = labelMatch ? `TOTAL ${labelMatch[1].toUpperCase()}` : "TOTAL";

    const breakdowns: { name: string; amount: string; percentage: number; color: string }[] = [];
    const breakdownPattern = /(?:^|\n)\s*[-•*]?\s*(.+?)\s+₹\s*([\d,]+(?:\.\d+)?)/gm;
    let bMatch;
    const totalNum = parseFloat(totalAmt.replace(/,/g, "")) || 1;
    const breakdownColors = [colors.accent, colors.primary, colors.secondary, colors.chart5];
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
        color: breakdownColors[bIdx % breakdownColors.length],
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

  // 1. TDS reconciliation
  if (remaining && TDS_PATTERN.test(remaining)) {
    const form16Match = remaining.match(/form\s*16[^₹\n]{0,80}₹\s*([\d,]{3,}(?:\.\d+)?)/i);
    const form26Match = remaining.match(/form\s*26\s*as[^₹\n]{0,80}₹\s*([\d,]{3,}(?:\.\d+)?)/i);
    if (form16Match && form26Match) {
      const form16Amt = form16Match[1];
      const form26Amt = form26Match[1];

      const f16Num = parseFloat(form16Amt.replace(/,/g, "")) || 0;
      const f26Num = parseFloat(form26Amt.replace(/,/g, "")) || 0;
      if (f16Num < 100 || f26Num < 100) {
        segments.push({
          type: "markdown",
          content: remaining,
          parseError: recordParseFailure(
            "tds_reconciliation",
            `amounts below sanity threshold (form16=${f16Num}, form26as=${f26Num})`,
            remaining,
          ),
        });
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
      }
    }
  }

  // 2. Tables and classification
  const tableRegex = /(\|[^\n]+\|\n\|[\s:-]+\|\n(?:\|[^\n]+\|\n?)+)/g;
  let lastIdx = 0;
  let match;
  const tempSegments: WidgetSegment[] = [];

  while (remaining && (match = tableRegex.exec(remaining)) !== null) {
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
      tempSegments.push({
        type: "markdown",
        content: tableText,
        parseError: recordParseFailure(
          "table",
          "parseMarkdownTable returned null (headers < 2 cells or no valid rows)",
          tableText,
        ),
      });
    }
    lastIdx = match.index + match[0].length;
  }

  const afterTables = remaining ? remaining.slice(lastIdx) : "";
  if (afterTables.trim()) tempSegments.push({ type: "markdown", content: afterTables });

  // 3. Scan inline
  for (const seg of tempSegments) {
    if (seg.type !== "markdown") {
      segments.push(seg);
      continue;
    }

    let text = seg.content;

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

function MarkdownSegment({ content }: { content: string }) {
  return (
    <Markdown
      rules={MARKDOWN_RULES}
      style={{
        // Body color now sourced from the new `markdownBody` token (#3D3830).
        // Slightly cooler than `chatText`; mirrors the frontend's web copy.
        // Margins/sizes here cascade to `paragraph`, `listItem`, etc. via
        // the library's inheritedStyles pipeline.
        body: {
          color: colors.markdownBody,
          fontSize: 14,
          lineHeight: 22,
          fontFamily: fontFamilies.sansRegular,
          flexShrink: 1,
          minWidth: 0,
        },
        // Heading sizes brought in line with the frontend (16/15/14 vs the
        // previous 20/18/16). Asymmetric mt/mb mirrors the frontend's
        // `mt-N mb-N` Tailwind values — tighter top spacing keeps the
        // bubble feeling like one continuous block of copy.
        heading1: {
          fontSize: 16, fontWeight: 'bold', marginTop: 16, marginBottom: 6,
          color: colors.foreground, fontFamily: fontFamilies.sansBold, flexShrink: 1,
          // Negative letter-spacing matches frontend's `-0.01em` for h1 —
          // tightens display headings a hair. RN uses absolute pt, so
          // -0.01em × 16pt ≈ -0.16pt.
          letterSpacing: -0.16,
        },
        heading2: {
          fontSize: 15, fontWeight: 'bold', marginTop: 12, marginBottom: 6,
          color: colors.foreground, fontFamily: fontFamilies.sansBold, flexShrink: 1,
          // Same -0.01em treatment as h1; -0.01em × 15pt ≈ -0.15pt.
          letterSpacing: -0.15,
        },
        heading3: {
          // Frontend uses `font-semibold` for h3 (vs full bold for h1/h2);
          // mirror that with sansSemi + fontWeight '600'.
          fontSize: 14, fontWeight: '600', marginTop: 10, marginBottom: 4,
          color: colors.foreground, fontFamily: fontFamilies.sansSemi, flexShrink: 1,
        },
        paragraph: { marginVertical: 6, flexShrink: 1, minWidth: 0 },
        // List item gap matches the frontend's `space-y-0.5` (2pt between
        // items). Using `marginBottom` only — `marginVertical: 2` doubled
        // the inter-item gap because adjacent items added top + bottom.
        listItem: { marginBottom: 2, flexShrink: 1, minWidth: 0 },
        // List wrapper gets `my-1.5` (6pt) parity with frontend so lists
        // sit in their own vertical block instead of crowding paragraphs.
        bullet_list: { marginVertical: 6, flexShrink: 1 },
        ordered_list: { marginVertical: 6, flexShrink: 1 },
        // Horizontal rule (markdown `---`). Frontend renders this via
        // Tailwind's `prose` default: single 1px gray-200 line. Mobile
        // mirrors with a 1pt cream-bordered line (matches table border
        // tone) and ~12pt vertical breathing room. Visible but soft —
        // a section separator, not a hard divider.
        hr: {
          height: 1,
          backgroundColor: colors.border,
          marginVertical: 12,
        },
        // Inline code now sits on the canonical 12% gold tint with the
        // semantic `codeText` token — matches the frontend's
        // `bg-primary/10` + `#735B28` color combination.
        code_inline: {
          backgroundColor: colors.primaryTint12,
          color: colors.codeText,
          paddingHorizontal: 6,
          paddingVertical: 2,
          borderRadius: 4,
          fontFamily: fontFamilies.monoRegular,
          fontSize: 12,
        },
        code_block: {
          backgroundColor: colors.background,
          padding: 12,
          borderRadius: 8,
          fontFamily: fontFamilies.monoRegular,
          fontSize: 12,
          borderWidth: 1,
          borderColor: colors.border,
        },
        fence: {
          backgroundColor: colors.background,
          padding: 12,
          borderRadius: 8,
          fontFamily: fontFamilies.monoRegular,
          fontSize: 12,
          borderWidth: 1,
          borderColor: colors.border,
        },
        // Links: explicit fontWeight '500' matches frontend's `font-medium`,
        // and `textDecorationLine: 'underline'` is the mobile-appropriate
        // equivalent of frontend's `hover:underline` — there's no hover
        // state on touch devices, so the link must be visually distinct
        // from body text without relying on color alone (WCAG 1.4.1).
        link: { color: colors.primary, fontWeight: '500', textDecorationLine: 'underline' },
        // New: bold/strong inline emphasis matches the frontend's
        // `font-semibold` (600) + foreground color — slightly darker than
        // body so emphasis reads as deliberate, not random.
        strong: { fontWeight: '600', color: colors.foreground },
        // Blockquote dimensions matched to frontend's `border-l-2 pl-3 my-2`:
        // 2pt left rail (was 3), 12pt left padding (was 10), 8pt vertical
        // margin (was 6). Right padding stays at 10 — frontend has no
        // explicit right padding so prose inherits; 10pt is a sensible
        // mobile floor that prevents text from butting against the edge.
        blockquote: {
          borderLeftWidth: 2,
          borderLeftColor: colors.primary,
          paddingVertical: 6,
          paddingLeft: 12,
          paddingRight: 10,
          marginVertical: 8,
          fontStyle: 'italic',
          color: colors.mutedForeground,
        },
        // Border tinted gold (12% primary) instead of the cream `border`
        // token — matches the frontend's `rgba(200,169,111,0.15)` so the
        // table edge reads as a soft brand accent rather than a hard
        // cream/gray rectangle. `overflow: 'hidden'` is required for the
        // 8pt corner radius to actually CLIP the th's surface1 background
        // — without it the corners visually "square off" at the top.
        // Note (Android): overflow:hidden here is on a static View with
        // no shadow / elevation / Pressable ripple attached, so it can't
        // clip any of those — purely a child-rendering clip.
        table: {
          borderWidth: 1,
          borderColor: colors.primaryTint12,
          borderRadius: 8,
          marginVertical: 8,
          overflow: 'hidden',
        },
        // Header cell: fontSize/family/letter-spacing/textTransform are
        // Text-safe properties that the library forwards via inheritedStyles
        // to the cell's text. If textTransform doesn't propagate cleanly
        // on a given platform, fall back to a toUpperCase() pass in the
        // `th` rule override above. Keep `padding` and `backgroundColor`
        // here — those are View-safe and apply to the th wrapper.
        // Padding 10 (was 8) matches the frontend's `p-2.5` for parity.
        th: {
          padding: 10,
          backgroundColor: colors.surface1,
          fontFamily: fontFamilies.sansBold,
          fontSize: 12,
          textTransform: 'uppercase',
          letterSpacing: 0.5,
          color: colors.mutedForeground,
          // Force left-alignment regardless of markdown source. markdown-it
          // emits `style="text-align:right"` (or center) on th/td tokens
          // whenever the column separator uses `---:` / `:---:` syntax,
          // and `react-native-markdown-display` cascades that onto the
          // cell's text via inheritedStyles (AstRenderer.js #116–128).
          // Without this override, an AI-emitted right-aligned column
          // pushes its text to the cell's right edge, leaving large
          // visible whitespace between sibling cells. The web frontend
          // sidesteps this entirely with Tailwind's `text-left` on
          // `<table>` — this is the mobile equivalent.
          textAlign: 'left' as const,
        },
        // Data cell: hairline row separator gives the table a "rows"
        // feel without heavy lines. Color tracks the bubble's gold tint
        // language for visual coherence. Padding 10 mirrors frontend.
        td: {
          padding: 10,
          borderBottomWidth: StyleSheet.hairlineWidth,
          borderBottomColor: colors.primaryTint12,
          // Same left-alignment override as `th` — keeps body content
          // (numbers, filenames in code chips, etc.) flush to the cell's
          // start edge so it sits visually adjacent to the previous
          // column's content instead of drifting to the right side.
          textAlign: 'left' as const,
        },
      }}
    >
      {content}
    </Markdown>
  );
}

function StockComparisonWidget({ data }: { data: TableData }) {
  const { headers, rows } = data;
  const stockCount = headers.length - 1;
  const scrollable = stockCount > 2;
  const columnsRow = (
    <View style={{ flexDirection: 'row', marginTop: 12 }}>
      {headers.slice(1).map((stockName, colIdx) => (
        <View
          key={colIdx}
          style={[
            scrollable ? { width: 160 } : { flex: 1, minWidth: 0 },
            colIdx > 0 && styles.borderLeft,
            colIdx > 0 && scrollable ? { paddingLeft: 12 } : null,
          ]}
        >
          <AppText style={styles.stockColName}>{stockName}</AppText>
          {rows.map((row, rowIdx) => (
            <View key={rowIdx} style={styles.rowBetween}>
              <AppText style={styles.rowLabel}>{row[0]}</AppText>
              <AppText style={styles.rowValue}>{row[colIdx + 1] || "—"}</AppText>
            </View>
          ))}
        </View>
      ))}
    </View>
  );
  return (
    <View style={[styles.card, { backgroundColor: colors.surface1 }]}>
      <View style={styles.gradientBarTop} />
      <View style={styles.p4}>
        <AppText style={styles.widgetSubTitle}>
          {headers.length > 2 ? `${headers[1]} vs ${headers[2]}` : headers[0] || "Comparison"}
        </AppText>
        {scrollable ? (
          <ScrollView horizontal showsHorizontalScrollIndicator={false}>
            {columnsRow}
          </ScrollView>
        ) : (
          columnsRow
        )}
      </View>
    </View>
  );
}

function MarketOHLCWidget({ data }: { data: Record<string, any> }) {
  const close = data.close || "—";
  const open = data.open || "—";
  const high = data.high || "—";
  const low = data.low || "—";
  const prevClose = data.prevClose || "—";
  const changeStr = data.change || "";

  const isNegative = changeStr.includes("-") || changeStr.includes("🔴");
  const borderColor = isNegative ? colors.error : colors.accent;

  const pathNegative = "M0,3 L15,5 L30,4 L50,10 L70,12 L85,16 L100,18 L100,20 L0,20 Z";
  const pathPositive = "M0,18 L15,15 L30,16 L50,10 L70,8 L85,5 L100,3 L100,20 L0,20 Z";

  return (
    <View style={[styles.card, { backgroundColor: colors.surface1 }]}>
      <View style={[styles.solidBarTop, { backgroundColor: borderColor }]} />
      <View style={styles.p4}>
        <View style={styles.rowBetween}>
          <AppText style={styles.widgetSubTitle}>NIFTY 50 — End of Day</AppText>
          {isNegative ? <TrendingDown size={20} color={colors.error} /> : <TrendingUp size={20} color={colors.accent} />}
        </View>

        <View style={[styles.rowItemsEnd, { marginTop: 8, marginBottom: 16 }]}>
          <AppText style={styles.largeValue}>{close}</AppText>
          {changeStr ? (
            <AppText style={[styles.changeText, { color: isNegative ? colors.error : colors.accent }]}>
              {changeStr.replace(/🔴|🟢/g, "").trim()}
            </AppText>
          ) : null}
        </View>

        <View style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between' }}>
          {[
            { label: "Open", val: open },
            { label: "High", val: high },
            { label: "Low", val: low },
            { label: "Prev Close", val: prevClose },
          ].map((item, idx) => (
            <View key={item.label} style={[styles.rowBetween, styles.borderBottom, { width: '47%', paddingVertical: 6 }]}>
              <AppText style={styles.rowLabel}>{item.label}</AppText>
              <AppText style={styles.rowValue}>{item.val}</AppText>
            </View>
          ))}
        </View>

        <View style={[styles.sparklineContainer, { backgroundColor: isNegative ? "rgba(220,107,90,0.08)" : "rgba(107,143,113,0.08)" }]}>
          <Svg width="100%" height="100%" viewBox="0 0 100 20" preserveAspectRatio="none" style={StyleSheet.absoluteFill as any}>
            <Path d={isNegative ? pathNegative : pathPositive} fill={borderColor} opacity="0.35" />
          </Svg>
        </View>
      </View>
    </View>
  );
}

function MarketDataWidget({ data }: { data: Record<string, any> }) {
  const isPositive = data.change ? !data.change.startsWith("-") : true;
  const accentColor = isPositive ? colors.accent : colors.error;

  const pathPositive = "M0,20 L10,15 L25,18 L40,10 L60,12 L80,5 L100,2 L100,20 Z";
  const pathNegative = "M0,3 L15,6 L30,5 L50,12 L70,14 L85,17 L100,19 L100,20 L0,20 Z";

  return (
    <View style={[styles.card, { backgroundColor: colors.inverseText }]}>
      <View style={[styles.solidBarTop, { backgroundColor: accentColor }]} />
      <View style={styles.p4}>
        <View style={styles.rowBetween}>
          <AppText style={styles.widgetSubTitle}>{data.index} Index</AppText>
          {isPositive ? <TrendingUp size={20} color={accentColor} /> : <TrendingDown size={20} color={accentColor} />}
        </View>
        <View style={[styles.rowItemsEnd, { marginTop: 8 }]}>
          <AppText style={[styles.largeValue, { fontSize: 24 }]}>{data.value}</AppText>
          {data.change ? (
             <AppText style={[styles.changeText, { color: accentColor }]}>
               {data.change} pts {data.changePct ? `(${data.changePct}%)` : ""}
             </AppText>
          ) : null}
        </View>

        <View style={[styles.sparklineContainer, { backgroundColor: `${accentColor}08`, marginTop: 16 }]}>
          <Svg width="100%" height="100%" viewBox="0 0 100 20" preserveAspectRatio="none" style={StyleSheet.absoluteFill as any}>
             <Path d={isPositive ? pathPositive : pathNegative} fill={accentColor} opacity="0.35" />
          </Svg>
        </View>
      </View>
    </View>
  );
}

function InsiderTradesWidget({ data }: { data: TableData }) {
  const { rows } = data;
  return (
    <View style={[styles.card, { backgroundColor: colors.surface1 }]}>
      <View style={[styles.solidBarTop, { backgroundColor: colors.secondary }]} />
      <View style={styles.p4}>
        <AppText style={[styles.widgetSubTitle, { marginBottom: 12 }]}>Recent Insider Trades</AppText>
        {rows.map((row, i) => (
          <View key={i} style={styles.insiderTradeBox}>
            <View style={{ flex: 1, paddingRight: 8 }}>
              <AppText style={styles.insiderTradeName} numberOfLines={1}>{row[0]}</AppText>
              <AppText style={styles.insiderTradeDesc}>{row.slice(1, -1).join(" · ")}</AppText>
            </View>
            <AppText style={styles.insiderTradeValue}>{row[row.length - 1]}</AppText>
          </View>
        ))}
      </View>
    </View>
  );
}

function TotalSummaryWidget({ data }: { data: Record<string, any> }) {
  const total = data.total || "0";
  const label = data.label || "TOTAL";
  const breakdowns: { name: string; amount: string; percentage: number; color: string }[] = data.breakdowns || [];

  return (
    <View style={[styles.card, { backgroundColor: colors.surface1 }]}>
      <View style={[styles.p4, { paddingVertical: 20 }]}>
        <AppText style={[styles.widgetSubTitle, { letterSpacing: 1.5 }]}>{label}</AppText>
        <AppText style={[styles.largeValue, { color: colors.primary, marginTop: 4 }]}>₹{total}</AppText>

        {breakdowns.length > 0 && (
          <View style={{ marginTop: 16 }}>
             <View style={{ height: 1, backgroundColor: colors.primaryGlow, marginBottom: 12 }} />
             {breakdowns.map((b, i) => (
                <View key={i} style={{ marginBottom: 12 }}>
                  <View style={[styles.rowBetween, { marginBottom: 6 }]}>
                    <AppText style={{ fontSize: 14, color: colors.foreground }}>{b.name}</AppText>
                    <AppText style={{ fontSize: 14, fontWeight: '700', color: colors.foreground }}>₹{b.amount}</AppText>
                  </View>
                  <View style={styles.progressBarBg}>
                    <View style={[styles.progressBarFill, { width: `${Math.min(100, b.percentage)}%`, backgroundColor: b.color || colors.accent }]} />
                  </View>
                </View>
             ))}
          </View>
        )}
      </View>
    </View>
  );
}

function TDSReconciliationWidget({ data, options }: { data: Record<string, any>; options?: RenderWidgetOptions }) {
  return (
    <View style={[styles.card, { backgroundColor: colors.surface1 }]}>
      <View style={[styles.solidBarTop, { backgroundColor: colors.primary }]} />
      <View style={styles.p4}>
        <View style={[styles.rowBetween, { marginBottom: 16 }]}>
          <AppText style={[styles.widgetSubTitle, { letterSpacing: 1 }]}>TDS Reconciliation</AppText>
          {data.matched ? <CheckCircle2 size={16} color={colors.accent} /> : <XCircle size={16} color={colors.error} />}
        </View>
        <View style={{ flexDirection: 'row' }}>
           <TouchableOpacity onPress={() => options?.onDocumentClick?.("form_16")} style={{ flex: 1, paddingRight: 8 }}>
              <View style={{ flexDirection: 'row', alignItems: 'center', marginBottom: 4 }}>
                 <AppText style={styles.stockColName}>Form 16</AppText>
                 <ExternalLink size={12} color={colors.mutedForeground} style={{ marginLeft: 4 }} />
              </View>
              <AppText style={styles.rowValue}>₹{data.form16}</AppText>
           </TouchableOpacity>
           <View style={[styles.borderLeft, { flex: 1, paddingLeft: 16 }]}>
              <TouchableOpacity onPress={() => options?.onDocumentClick?.("form_26as")}>
                 <View style={{ flexDirection: 'row', alignItems: 'center', marginBottom: 4 }}>
                   <AppText style={styles.stockColName}>Form 26AS</AppText>
                   <ExternalLink size={12} color={colors.mutedForeground} style={{ marginLeft: 4 }} />
                 </View>
                 <AppText style={styles.rowValue}>₹{data.form26as}</AppText>
              </TouchableOpacity>
           </View>
        </View>
      </View>
      <View style={[styles.statusBanner, { backgroundColor: data.matched ? colors.accent : colors.error }]}>
         <AppText style={styles.statusBannerText}>{data.matched ? "MATCHED" : "MISMATCH"}</AppText>
      </View>
    </View>
  );
}

function TaxSavingsWidget({ data }: { data: Record<string, any> }) {
  const sections = data.sections || [];
  return (
    <View style={[styles.card, { backgroundColor: colors.inverseText }]}>
      <View style={[styles.solidBarTop, { backgroundColor: colors.secondary }]} />
      <View style={styles.p4}>
         <AppText style={[styles.widgetSubTitle, { marginBottom: 12, color: colors.foreground }]}>Tax Saving Opportunities</AppText>
         {data.totalSavings ? (
            <AppText style={{ fontSize: 12, color: colors.mutedForeground, marginBottom: 16 }}>
              Based on your documents, you can save <AppText style={{ fontWeight: '700', color: colors.foreground }}>₹{data.totalSavings}</AppText> more under:
            </AppText>
         ) : null}
         <View style={{ marginBottom: 16 }}>
           {sections.map((s: any, i: number) => (
             <View key={i} style={{ flexDirection: 'row', alignItems: 'flex-start', marginBottom: 12 }}>
                <View style={{ width: 6, height: 6, borderRadius: 3, backgroundColor: colors.primary, marginTop: 6, marginRight: 8 }} />
                <View>
                   <AppText style={{ fontSize: 12, fontWeight: '700', color: colors.foreground }}>Section {s.section}</AppText>
                   <AppText style={{ fontSize: 11, color: colors.mutedForeground, marginTop: 2 }}>₹{s.amount} {s.via || "remaining"}</AppText>
                </View>
             </View>
           ))}
         </View>
         <TouchableOpacity style={styles.ctaButton}>
            <AppText style={styles.ctaButtonText}>See Full Tax Plan →</AppText>
         </TouchableOpacity>
      </View>
    </View>
  );
}

export function renderWithWidgets(content: string, options?: RenderWidgetOptions): React.ReactNode {
  if (!content) return null;

  const segments = detectWidgets(content);

  if (segments.length === 1 && segments[0].type === "markdown") {
    return <MarkdownSegment content={content} />;
  }

  return (
    <View style={{ width: '100%', flexShrink: 1, minWidth: 0 }}>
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
            return (
              <View key={i} style={{ marginVertical: 4 }}>
                <MarkdownSegment content={seg.content} />
                {seg.parseError ? (
                  <ErrorState
                    variant="inline"
                    title="Widget unavailable"
                    subtitle={`Couldn't render ${seg.parseError.widgetType} — showing text instead`}
                    error={`${seg.parseError.reason}: ${seg.parseError.rawSnippet}`}
                    style={{ marginTop: 6 }}
                  />
                ) : null}
              </View>
            );
        }
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    marginVertical: 12,
    borderRadius: 12,
    overflow: 'hidden',
    shadowColor: 'rgba(0,0,0,0.05)',
    shadowOffset: { width: 0, height: 1 },
    shadowOpacity: 1,
    shadowRadius: 2,
    elevation: 1,
    borderWidth: 1,
    borderColor: 'rgba(200,169,110,0.1)',
  },
  gradientBarTop: {
    height: 2,
    width: '100%',
    backgroundColor: colors.accent,
  },
  solidBarTop: {
    height: 2,
    width: '100%',
  },
  p4: {
    padding: 16,
  },
  widgetSubTitle: {
    fontSize: 10,
    fontWeight: '700',
    color: colors.mutedForeground,
    textTransform: 'uppercase',
  },
  borderLeft: {
    borderLeftWidth: 1,
    borderColor: colors.primaryGlow,
    paddingLeft: 16,
  },
  borderBottom: {
    borderBottomWidth: 1,
    borderColor: 'rgba(200,169,110,0.12)',
  },
  stockColName: {
    fontSize: 10,
    fontWeight: '700',
    color: colors.mutedForeground,
    textTransform: 'uppercase',
    marginBottom: 8,
  },
  rowBetween: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingVertical: 4,
  },
  rowLabel: {
    fontSize: 11,
    color: colors.mutedForeground,
    fontWeight: '500',
  },
  rowValue: {
    fontSize: 14,
    fontWeight: '700',
    color: colors.foreground,
    fontFamily: fontFamilies.displayBold,
  },
  rowItemsEnd: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    gap: 12,
  },
  largeValue: {
    fontSize: 32,
    fontWeight: '700',
    color: colors.foreground,
    fontFamily: fontFamilies.displayBold,
  },
  changeText: {
    fontSize: 14,
    fontWeight: '700',
    marginBottom: 4,
  },
  sparklineContainer: {
    marginTop: 12,
    height: 32,
    width: '100%',
    borderRadius: 4,
    overflow: 'hidden',
    position: 'relative',
  },
  insiderTradeBox: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    padding: 12,
    borderRadius: 8,
    backgroundColor: 'rgba(255,255,255,0.7)',
    borderWidth: 1,
    borderColor: 'rgba(200,169,110,0.12)',
    marginBottom: 8,
  },
  insiderTradeName: {
    fontSize: 14,
    fontWeight: '700',
    color: colors.foreground,
    marginBottom: 2,
  },
  insiderTradeDesc: {
    fontSize: 11,
    color: colors.mutedForeground,
  },
  insiderTradeValue: {
    fontSize: 14,
    fontWeight: '700',
    color: colors.foreground,
    fontFamily: fontFamilies.displayBold,
  },
  progressBarBg: {
    height: 8,
    width: '100%',
    backgroundColor: 'rgba(200,169,110,0.1)',
    borderRadius: 4,
    overflow: 'hidden',
  },
  progressBarFill: {
    height: '100%',
    borderRadius: 4,
  },
  statusBanner: {
    paddingVertical: 6,
    paddingHorizontal: 16,
    alignItems: 'center',
  },
  statusBannerText: {
    fontSize: 10,
    fontWeight: '700',
    color: colors.inverseText,
    letterSpacing: 1.5,
  },
  ctaButton: {
    width: '100%',
    paddingVertical: 10,
    alignItems: 'center',
    borderRadius: 8,
    borderWidth: 1,
    borderColor: 'rgba(200,169,110,0.2)',
  },
  ctaButtonText: {
    fontSize: 12,
    fontWeight: '700',
    color: colors.primary,
  }
});
