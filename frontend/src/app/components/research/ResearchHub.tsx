import { useState, useEffect } from 'react'
import { motion } from 'motion/react'
import {
  FileText, BarChart3, Calculator, PieChart, Receipt,
  TrendingUp, TrendingDown, Clock, ChevronRight, Loader2,
  FileSearch, Presentation, Brain,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import StockSearch from './StockSearch'
import { fetchMarketList, fetchWorkflows, type MarketIndex, type WorkflowDefinition } from '../../../lib/api'
import { SEBIDisclaimer } from '../ui/SEBIDisclaimer'

type Props = {
  onSelectStock: (symbol: string, name: string) => void
  onStartWorkflow?: (workflowId: string) => void
  onBack?: () => void
}

const ICON_MAP: Record<string, LucideIcon> = {
  FileSearch, BarChart3, Calculator, Presentation, PieChart, FileText, Receipt,
}

const COLOR_MAP: Record<string, string> = {
  research_to_report: '#6B8F71',
  spreadsheet_analysis: '#C8A96E',
  financial_modeling: '#C8A96E',
  deal_materials: '#B85C38',
  portfolio_to_presentation: '#8B7355',
}

export default function ResearchHub({ onSelectStock, onStartWorkflow, onBack }: Props) {
  const [indices, setIndices] = useState<MarketIndex[]>([])
  const [workflows, setWorkflows] = useState<WorkflowDefinition[]>([])
  const [loadingIdx, setLoadingIdx] = useState(true)
  const [loadingWf, setLoadingWf] = useState(true)

  useEffect(() => {
    let c = false
    fetchMarketList()
      .then((res) => { if (!c) setIndices(res.indices || []) })
      .catch(() => {})
      .finally(() => { if (!c) setLoadingIdx(false) })
    fetchWorkflows()
      .then((res) => { if (!c) setWorkflows(res.workflows || []) })
      .catch(() => {})
      .finally(() => { if (!c) setLoadingWf(false) })
    return () => { c = true }
  }, [])

  return (
    <div className="space-y-6">
      {/* Header — matching Stitch */}
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4, ease: [0.16, 1, 0.3, 1] }}
        className="flex items-center justify-between"
      >
        <div>
          <h1 className="text-2xl font-bold" style={{ color: '#1C1917', fontFamily: "'Playfair Display', serif" }}>
            Research Lab
          </h1>
          <p className="text-xs mt-0.5" style={{ color: '#78716C' }}>
            AI-powered financial research workflows
          </p>
        </div>
        <div
          className="w-10 h-10 rounded-xl flex items-center justify-center"
          style={{ backgroundColor: 'rgba(200,169,110,0.08)', border: '1px solid rgba(200,169,110,0.15)' }}
        >
          <Brain className="w-5 h-5" style={{ color: '#C8A96E' }} />
        </div>
      </motion.div>

      {/* Search */}
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4, delay: 0.06, ease: [0.16, 1, 0.3, 1] }}
      >
        <StockSearch onSelect={onSelectStock} placeholder="Search any NSE/BSE stock..." />
      </motion.div>

      {/* START NEW RESEARCH — Workflow cards matching Stitch */}
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4, delay: 0.12, ease: [0.16, 1, 0.3, 1] }}
      >
        <p className="text-[10px] font-semibold uppercase mb-3" style={{ color: '#78716C', letterSpacing: '0.2em' }}>
          Start New Research
        </p>
        <div className="space-y-2.5">
          {loadingWf ? (
            [0, 1, 2].map((i) => (
              <div key={i} className="rounded-xl h-[88px] animate-pulse" style={{ backgroundColor: '#F5F0E8' }} />
            ))
          ) : (
            workflows.map((wf, i) => {
              const Icon = ICON_MAP[wf.icon] || FileText
              const accentColor = COLOR_MAP[wf.id] || '#C8A96E'
              return (
                <motion.button
                  key={wf.id}
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: 0.15 + i * 0.05, ease: [0.16, 1, 0.3, 1] }}
                  whileHover={{ scale: 1.01 }}
                  whileTap={{ scale: 0.99 }}
                  onClick={() => onStartWorkflow?.(wf.id)}
                  className="w-full rounded-xl p-4 flex items-center gap-3.5 text-left transition-shadow hover:shadow-md"
                  style={{
                    backgroundColor: '#FFFFFF',
                    border: '1px solid #E8E0D4',
                    borderLeftWidth: 4,
                    borderLeftColor: accentColor,
                  }}
                >
                  <div
                    className="w-11 h-11 rounded-xl flex items-center justify-center flex-shrink-0"
                    style={{ backgroundColor: `${accentColor}12` }}
                  >
                    <Icon className="w-5 h-5" style={{ color: accentColor }} />
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2">
                      <p className="text-sm font-semibold truncate" style={{ color: '#1C1917' }}>{wf.title}</p>
                      {wf.status === 'beta' && (
                        <span className="text-[9px] font-bold px-1.5 py-0.5 rounded-full" style={{ backgroundColor: 'rgba(184,92,56,0.08)', color: '#B85C38' }}>
                          BETA
                        </span>
                      )}
                    </div>
                    <p className="text-[11px] line-clamp-1 mt-0.5" style={{ color: '#78716C' }}>{wf.short_description}</p>
                    <div className="flex items-center gap-3 mt-1.5">
                      <span className="flex items-center gap-1 text-[10px]" style={{ color: '#A8A29E' }}>
                        <Clock className="w-3 h-3" />
                        {wf.estimated_duration}
                      </span>
                      <span className="text-[10px] font-medium" style={{ color: '#A8A29E' }}>
                        {wf.output_formats.map(f => f.toUpperCase()).join(' · ')}
                      </span>
                    </div>
                  </div>
                  <ChevronRight className="w-4 h-4 flex-shrink-0" style={{ color: '#D4D4D4' }} />
                </motion.button>
              )
            })
          )}
        </div>
      </motion.div>

      {/* Market Pulse */}
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4, delay: 0.3, ease: [0.16, 1, 0.3, 1] }}
      >
        <p className="text-[10px] font-semibold uppercase mb-2.5" style={{ color: '#78716C', letterSpacing: '0.2em' }}>
          Market Pulse
        </p>
        <div className="flex gap-2.5 overflow-x-auto pb-1 -mx-1 px-1" style={{ scrollbarWidth: 'none' }}>
          {loadingIdx
            ? [0, 1, 2, 3].map((i) => (
                <div key={i} className="min-w-[130px] h-[72px] rounded-xl animate-pulse" style={{ backgroundColor: '#F5F0E8' }} />
              ))
            : indices.map((idx, i) => {
                const up = idx.changePercent >= 0
                return (
                  <motion.div
                    key={idx.id || i}
                    initial={{ opacity: 0, x: 12 }}
                    animate={{ opacity: 1, x: 0 }}
                    transition={{ delay: 0.35 + i * 0.04 }}
                    className="min-w-[130px] flex-1 rounded-xl p-3"
                    style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}
                  >
                    <p className="text-[10px] font-medium truncate" style={{ color: '#78716C' }}>{idx.name}</p>
                    <p className="text-sm font-bold mt-0.5" style={{ color: '#1C1917', fontFamily: "'Playfair Display', serif" }}>
                      {idx.value?.toLocaleString('en-IN', { maximumFractionDigits: 0 })}
                    </p>
                    <div className="flex items-center gap-1 mt-0.5">
                      {up ? <TrendingUp className="w-3 h-3" style={{ color: '#2E7D5B' }} /> : <TrendingDown className="w-3 h-3" style={{ color: '#B85C38' }} />}
                      <p className="text-[10px] font-medium" style={{ color: up ? '#2E7D5B' : '#B85C38' }}>
                        {up ? '+' : ''}{idx.changePercent?.toFixed(2)}%
                      </p>
                    </div>
                  </motion.div>
                )
              })}
        </div>
      </motion.div>

      {/* Popular Stocks / Quick Explore */}
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4, delay: 0.4, ease: [0.16, 1, 0.3, 1] }}
      >
        <p className="text-[10px] font-semibold uppercase mb-2.5" style={{ color: '#78716C', letterSpacing: '0.2em' }}>
          Quick Explore
        </p>
        <div className="grid grid-cols-2 gap-2">
          {['RELIANCE', 'TCS', 'HDFCBANK', 'INFY', 'ICICIBANK', 'ITC'].map((ticker, i) => (
            <motion.button
              key={ticker}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.45 + i * 0.03 }}
              whileTap={{ scale: 0.98 }}
              onClick={() => onSelectStock(ticker, ticker)}
              className="rounded-xl p-2.5 flex items-center gap-2.5 text-left"
              style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}
            >
              <div
                className="w-8 h-8 rounded-lg flex items-center justify-center text-[9px] font-bold"
                style={{ backgroundColor: 'rgba(200,169,110,0.08)', color: '#C8A96E' }}
              >
                {ticker.slice(0, 2)}
              </div>
              <div>
                <p className="text-xs font-semibold" style={{ color: '#1C1917' }}>{ticker}</p>
                <p className="text-[9px]" style={{ color: '#C8A96E' }}>View analysis</p>
              </div>
            </motion.button>
          ))}
        </div>
      </motion.div>

      {/* SEBI Disclaimer — Required by SEBI RA Regulations 2014 */}
      <SEBIDisclaimer variant="banner" />
    </div>
  )
}
