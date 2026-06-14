import { useState, useEffect, useCallback } from 'react'
import { motion } from 'motion/react'
import {
  ArrowLeft, TrendingUp, TrendingDown, FileText, Loader2,
  Newspaper, ExternalLink, MessageCircle,
} from 'lucide-react'
import { useNavigate } from 'react-router'
import MetricsGrid from './MetricsGrid'
import PriceChart from './PriceChart'
import ShareholdingChart from './ShareholdingChart'
import InsiderTable from './InsiderTable'
import CompareView from './CompareView'
import ReportViewer from './ReportViewer'
import {
  fetchStockFundamentals, fetchStockShareholding, fetchStockNews,
  type StockFundamentals, type ShareholdingPattern, type StockNewsItem,
} from '../../../lib/api'
import { SEBIDisclaimer } from '../ui/SEBIDisclaimer'

type Props = {
  symbol: string
  companyName: string
  onBack: () => void
}

const TABS = ['Overview', 'Financials', 'Ownership', 'News', 'Compare'] as const
type Tab = typeof TABS[number]

export default function StockProfile({ symbol, companyName, onBack }: Props) {
  const [tab, setTab] = useState<Tab>('Overview')
  const [fundamentals, setFundamentals] = useState<StockFundamentals | null>(null)
  const [shareholding, setShareholding] = useState<ShareholdingPattern | null>(null)
  const [news, setNews] = useState<StockNewsItem[]>([])
  const [loadingFund, setLoadingFund] = useState(true)
  const [loadingSH, setLoadingSH] = useState(true)
  const [loadingNews, setLoadingNews] = useState(true)
  const [showReport, setShowReport] = useState(false)

  useEffect(() => {
    let c = false
    setLoadingFund(true)
    fetchStockFundamentals(symbol)
      .then((res) => { if (!c) setFundamentals(res) })
      .catch(() => {})
      .finally(() => { if (!c) setLoadingFund(false) })
    return () => { c = true }
  }, [symbol])

  useEffect(() => {
    if (tab !== 'Ownership') return
    let c = false
    setLoadingSH(true)
    fetchStockShareholding(symbol)
      .then((res) => { if (!c) setShareholding(res) })
      .catch(() => {})
      .finally(() => { if (!c) setLoadingSH(false) })
    return () => { c = true }
  }, [symbol, tab])

  useEffect(() => {
    if (tab !== 'News') return
    let c = false
    setLoadingNews(true)
    fetchStockNews(symbol)
      .then((res) => { if (!c) setNews(res.news || []) })
      .catch(() => {})
      .finally(() => { if (!c) setLoadingNews(false) })
    return () => { c = true }
  }, [symbol, tab])

  if (showReport) {
    return <ReportViewer symbol={symbol} companyName={companyName} onBack={() => setShowReport(false)} />
  }

  const f = fundamentals
  const up = f ? (f.current_price - f.previous_close) >= 0 : true
  const change = f ? f.current_price - f.previous_close : 0
  const changePct = f && f.previous_close ? (change / f.previous_close) * 100 : 0
  const displayName = f?.company_name || companyName

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex items-start justify-between">
        <div>
          <button onClick={onBack} className="flex items-center gap-1.5 text-xs font-medium mb-2" style={{ color: '#78716C' }}>
            <ArrowLeft className="w-3.5 h-3.5" /> Research
          </button>
          <h1 className="text-2xl font-bold" style={{ color: '#1C1917', fontFamily: "'Playfair Display', serif" }}>
            {symbol}
          </h1>
          <p className="text-sm mt-0.5" style={{ color: '#78716C' }}>{displayName}</p>
          {f && (
            <div className="flex items-baseline gap-2 mt-2">
              <p className="text-3xl font-bold" style={{ color: '#1C1917', fontFamily: "'Playfair Display', serif" }}>
                ₹{f.current_price?.toLocaleString('en-IN', { maximumFractionDigits: 2 })}
              </p>
              <div className="flex items-center gap-1">
                {up ? <TrendingUp className="w-4 h-4" style={{ color: '#2E7D5B' }} /> : <TrendingDown className="w-4 h-4" style={{ color: '#B85C38' }} />}
                <p className="text-sm font-semibold" style={{ color: up ? '#2E7D5B' : '#B85C38' }}>
                  {up ? '+' : ''}{change.toFixed(2)} ({up ? '+' : ''}{changePct.toFixed(2)}%)
                </p>
              </div>
            </div>
          )}
        </div>
        <motion.button
          whileHover={{ scale: 1.03 }}
          whileTap={{ scale: 0.97 }}
          onClick={() => setShowReport(true)}
          className="flex items-center gap-2 px-4 py-2.5 rounded-xl text-sm font-semibold text-white mt-4"
          style={{ background: 'linear-gradient(135deg, #C8A96F 0%, #B89A5E 100%)', boxShadow: '0 2px 8px rgba(200,169,110,0.3)' }}
        >
          <FileText className="w-4 h-4" />
          Full Report
        </motion.button>
      </div>

      {/* Tab Bar */}
      <div className="flex gap-1 rounded-xl p-1" style={{ backgroundColor: '#F5F0E8' }}>
        {TABS.map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className="relative flex-1 py-2 px-2 rounded-lg text-xs font-medium text-center transition-colors"
            style={{ color: tab === t ? '#C8A96E' : '#78716C' }}
          >
            {tab === t && (
              <motion.div
                layoutId="stock-tab"
                className="absolute inset-0 rounded-lg"
                style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4', boxShadow: '0 1px 3px rgba(0,0,0,0.06)' }}
                transition={{ type: 'spring', stiffness: 500, damping: 35 }}
              />
            )}
            <span className="relative z-10">{t}</span>
          </button>
        ))}
      </div>

      {/* Tab Content */}
      {tab === 'Overview' && (
        <motion.div key="overview" initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="space-y-4">
          {loadingFund ? (
            <div className="space-y-3">
              {[0, 1, 2].map((i) => (
                <div key={i} className="rounded-xl h-24 animate-pulse" style={{ backgroundColor: '#F5F0E8' }} />
              ))}
            </div>
          ) : f ? (
            <>
              {/* Range Bars */}
              <div className="rounded-xl p-4 space-y-3" style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}>
                <RangeBar label="Day Range" low={f.day_low} high={f.day_high} current={f.current_price} />
                <RangeBar label="52W Range" low={f.fifty_two_week_low} high={f.fifty_two_week_high} current={f.current_price} />
                <div className="flex justify-between text-xs pt-1" style={{ borderTop: '1px solid #F5F0E8' }}>
                  <span style={{ color: '#78716C' }}>Volume</span>
                  <span className="font-semibold" style={{ color: '#1C1917' }}>{f.volume?.toLocaleString('en-IN')}</span>
                </div>
              </div>

              <MetricsGrid data={f} />
              <PriceChart symbol={symbol} />
            </>
          ) : (
            <div className="rounded-xl p-8 text-center" style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}>
              <p className="text-sm" style={{ color: '#78716C' }}>Could not load fundamentals</p>
            </div>
          )}
        </motion.div>
      )}

      {tab === 'Financials' && (
        <motion.div key="financials" initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="space-y-4">
          {loadingFund ? (
            <div className="space-y-3">
              {[0, 1].map((i) => <div key={i} className="rounded-xl h-32 animate-pulse" style={{ backgroundColor: '#F5F0E8' }} />)}
            </div>
          ) : f ? (
            <>
              <div className="rounded-xl p-4 space-y-2.5" style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}>
                <p className="text-[10px] font-medium uppercase" style={{ color: '#78716C', letterSpacing: '0.15em' }}>Key Financials</p>
                <FinRow label="Revenue" value={fmtCr(f.revenue)} />
                <FinRow label="EPS" value={`₹${f.earnings_per_share?.toFixed(2)}`} />
                <FinRow label="Book Value" value={`₹${f.book_value?.toFixed(2)}`} />
                <FinRow label="Free Cash Flow" value={fmtCr(f.free_cash_flow)} />
              </div>
              <div className="rounded-xl p-4 space-y-2.5" style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}>
                <p className="text-[10px] font-medium uppercase" style={{ color: '#78716C', letterSpacing: '0.15em' }}>Growth</p>
                <FinRow label="Revenue Growth" value={fmtPctSafe(f.revenue_growth)} color={f.revenue_growth >= 0 ? '#2E7D5B' : '#B85C38'} />
                <FinRow label="Earnings Growth" value={fmtPctSafe(f.earnings_growth)} color={f.earnings_growth >= 0 ? '#2E7D5B' : '#B85C38'} />
                <FinRow label="Operating Margin" value={fmtPctSafe(f.operating_margin)} />
                <FinRow label="Net Margin" value={fmtPctSafe(f.net_profit_margin)} />
              </div>
              <div className="rounded-xl p-4 space-y-2.5" style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}>
                <p className="text-[10px] font-medium uppercase" style={{ color: '#78716C', letterSpacing: '0.15em' }}>Balance Sheet</p>
                <FinRow label="Debt / Equity" value={f.debt_to_equity?.toFixed(2)} />
                <FinRow label="Current Ratio" value={f.current_ratio?.toFixed(2)} />
                <FinRow label="Total Debt" value={fmtCr(f.total_debt as number)} />
                <FinRow label="Cash" value={fmtCr(f.total_cash as number)} />
              </div>
            </>
          ) : null}
        </motion.div>
      )}

      {tab === 'Ownership' && (
        <motion.div key="ownership" initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="space-y-4">
          <ShareholdingChart data={shareholding} loading={loadingSH} />
          <InsiderTable symbol={symbol} />
        </motion.div>
      )}

      {tab === 'News' && (
        <motion.div key="news" initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="space-y-2.5">
          {loadingNews ? (
            [0, 1, 2, 3].map((i) => (
              <div key={i} className="rounded-xl h-20 animate-pulse" style={{ backgroundColor: '#F5F0E8' }} />
            ))
          ) : news.length === 0 ? (
            <div className="rounded-xl p-8 text-center" style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}>
              <Newspaper className="w-8 h-8 mx-auto mb-2" style={{ color: '#78716C' }} />
              <p className="text-sm font-semibold" style={{ color: '#1C1917' }}>No Recent News</p>
            </div>
          ) : (
            news.map((n, i) => (
              <motion.a
                key={i}
                href={n.url}
                target="_blank"
                rel="noopener noreferrer"
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: i * 0.04 }}
                className="block rounded-xl p-4 transition-shadow hover:shadow-md"
                style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-1">
                      {n.source && (
                        <span className="text-[10px] font-semibold px-1.5 py-0.5 rounded" style={{ backgroundColor: '#F5F0E8', color: '#78716C' }}>
                          {n.source}
                        </span>
                      )}
                      <span className="text-[10px]" style={{ color: '#A8A29E' }}>
                        {n.published_date ? new Date(n.published_date).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' }) : ''}
                      </span>
                    </div>
                    <p className="text-sm font-semibold leading-snug" style={{ color: '#1C1917' }}>{n.title}</p>
                    {n.snippet && <p className="text-xs mt-1 line-clamp-2" style={{ color: '#78716C' }}>{n.snippet}</p>}
                  </div>
                  <ExternalLink className="w-4 h-4 flex-shrink-0 mt-1" style={{ color: '#C8A96E' }} />
                </div>
              </motion.a>
            ))
          )}
        </motion.div>
      )}

      {tab === 'Compare' && (
        <motion.div key="compare" initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
          <CompareView currentSymbol={symbol} currentName={displayName} />
        </motion.div>
      )}

      {/* SEBI Disclaimer — Required by SEBI RA Regulations 2014 */}
      <SEBIDisclaimer variant="banner" className="mt-2" />

      {/* Ask Clarity AI — floating CTA matching Stitch */}
      <AskClarityButton symbol={symbol} />
    </div>
  )
}

function AskClarityButton({ symbol }: { symbol: string }) {
  const navigate = useNavigate()
  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: 0.5, ease: [0.16, 1, 0.3, 1] }}
      className="pt-2 pb-4"
    >
      <motion.button
        whileHover={{ scale: 1.01 }}
        whileTap={{ scale: 0.98 }}
        onClick={() => navigate(`/app/chat?q=Tell me about ${symbol}`)}
        className="w-full flex items-center justify-center gap-2.5 py-3.5 rounded-2xl text-sm font-semibold text-white"
        style={{ background: 'linear-gradient(135deg, #C8A96F 0%, #B89A5E 100%)', boxShadow: '0 4px 12px rgba(200,169,110,0.3)' }}
      >
        <MessageCircle className="w-4.5 h-4.5" />
        Ask Clarity AI
      </motion.button>
    </motion.div>
  )
}

function RangeBar({ label, low, high, current }: { label: string; low: number; high: number; current: number }) {
  const range = high - low
  const pct = range > 0 ? ((current - low) / range) * 100 : 50

  return (
    <div>
      <div className="flex justify-between text-[11px] mb-1">
        <span style={{ color: '#78716C' }}>{label}</span>
        <span className="font-medium" style={{ color: '#1C1917' }}>
          ₹{low?.toLocaleString('en-IN')} — ₹{high?.toLocaleString('en-IN')}
        </span>
      </div>
      <div className="relative h-1.5 rounded-full" style={{ backgroundColor: '#F5F0E8' }}>
        <div className="absolute inset-y-0 left-0 rounded-full" style={{ width: `${Math.min(100, Math.max(0, pct))}%`, backgroundColor: '#C8A96E' }} />
        <div
          className="absolute top-1/2 -translate-y-1/2 w-3 h-3 rounded-full border-2"
          style={{ left: `${Math.min(97, Math.max(3, pct))}%`, backgroundColor: '#C8A96E', borderColor: '#FFFFFF', boxShadow: '0 1px 3px rgba(0,0,0,0.2)' }}
        />
      </div>
    </div>
  )
}

function FinRow({ label, value, color }: { label: string; value: string | undefined; color?: string }) {
  return (
    <div className="flex justify-between items-center py-1" style={{ borderBottom: '1px solid #F5F0E8' }}>
      <span className="text-xs" style={{ color: '#78716C' }}>{label}</span>
      <span className="text-sm font-semibold" style={{ color: color || '#1C1917', fontFamily: "'Playfair Display', serif" }}>
        {value || '—'}
      </span>
    </div>
  )
}

function fmtCr(v: number): string {
  if (v == null || isNaN(v)) return '—'
  if (Math.abs(v) >= 1e12) return `₹${(v / 1e12).toFixed(1)}T`
  if (Math.abs(v) >= 1e7) return `₹${(v / 1e7).toFixed(0)} Cr`
  if (Math.abs(v) >= 1e5) return `₹${(v / 1e5).toFixed(1)} L`
  return `₹${v.toLocaleString('en-IN')}`
}

function fmtPctSafe(v: number): string {
  if (v == null || isNaN(v)) return '—'
  const val = v < 1 && v > -1 ? v * 100 : v
  return `${val >= 0 ? '+' : ''}${val.toFixed(2)}%`
}
