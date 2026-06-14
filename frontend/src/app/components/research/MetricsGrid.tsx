import { motion } from 'motion/react'
import type { StockFundamentals } from '../../../lib/api'

type Props = {
  data: StockFundamentals
}

const METRICS: { key: keyof StockFundamentals; label: string; format: (v: unknown) => string; color: string }[] = [
  { key: 'market_cap', label: 'Market Cap', format: (v) => formatCr(v as number), color: '#C8A96E' },
  { key: 'pe_ratio', label: 'P/E Ratio', format: (v) => fmtNum(v as number), color: '#6B8F71' },
  { key: 'pb_ratio', label: 'P/B Ratio', format: (v) => fmtNum(v as number), color: '#B85C38' },
  { key: 'ev_ebitda', label: 'EV/EBITDA', format: (v) => fmtNum(v as number), color: '#8B7355' },
  { key: 'dividend_yield', label: 'Div Yield', format: (v) => fmtPct(v as number), color: '#C8A96E' },
  { key: 'roe', label: 'ROE', format: (v) => fmtPct(v as number), color: '#6B8F71' },
  { key: 'net_profit_margin', label: 'Net Margin', format: (v) => fmtPct(v as number), color: '#B85C38' },
  { key: 'debt_to_equity', label: 'Debt/Equity', format: (v) => fmtNum(v as number), color: '#8B7355' },
]

function formatCr(v: number): string {
  if (v == null || isNaN(v)) return '—'
  if (v >= 1e12) return `₹${(v / 1e12).toFixed(2)}T`
  if (v >= 1e7) return `₹${(v / 1e7).toFixed(0)} Cr`
  if (v >= 1e5) return `₹${(v / 1e5).toFixed(1)} L`
  return `₹${v.toLocaleString('en-IN')}`
}

function fmtNum(v: number): string {
  if (v == null || isNaN(v)) return '—'
  return v.toFixed(2)
}

function fmtPct(v: number): string {
  if (v == null || isNaN(v)) return '—'
  return `${(v * (v < 1 ? 100 : 1)).toFixed(2)}%`
}

export default function MetricsGrid({ data }: Props) {
  return (
    <div className="grid grid-cols-2 gap-2.5">
      {METRICS.map((m, i) => (
        <motion.div
          key={m.key}
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3, delay: 0.06 + i * 0.04, ease: [0.16, 1, 0.3, 1] }}
          className="rounded-xl p-3.5"
          style={{
            backgroundColor: '#FFFFFF',
            border: '1px solid #E8E0D4',
            borderLeftWidth: 3,
            borderLeftColor: m.color,
          }}
        >
          <p className="text-[10px] font-medium uppercase mb-1" style={{ color: '#78716C', letterSpacing: '0.15em' }}>
            {m.label}
          </p>
          <p className="text-base font-bold" style={{ color: '#1C1917', fontFamily: "'Playfair Display', serif" }}>
            {m.format(data[m.key])}
          </p>
        </motion.div>
      ))}
    </div>
  )
}
