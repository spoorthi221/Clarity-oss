import { useState, useEffect } from 'react'
import { motion } from 'motion/react'
import { ArrowUpRight, ArrowDownRight, Users } from 'lucide-react'
import { fetchStockInsiders, type InsiderTrade } from '../../../lib/api'

type Props = {
  symbol: string
}

export default function InsiderTable({ symbol }: Props) {
  const [trades, setTrades] = useState<InsiderTrade[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    fetchStockInsiders(symbol, 6)
      .then((res) => { if (!cancelled) setTrades(res.trades || []) })
      .catch(() => { if (!cancelled) setTrades([]) })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [symbol])

  if (loading) {
    return (
      <div className="space-y-2">
        {[0, 1, 2].map((i) => (
          <div key={i} className="rounded-xl p-4 animate-pulse" style={{ backgroundColor: '#F5F0E8', height: 72 }} />
        ))}
      </div>
    )
  }

  if (trades.length === 0) {
    return (
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        className="rounded-xl p-8 text-center"
        style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}
      >
        <div className="w-12 h-12 rounded-2xl mx-auto mb-3 flex items-center justify-center" style={{ backgroundColor: '#F5F0E8' }}>
          <Users className="w-5 h-5" style={{ color: '#78716C' }} />
        </div>
        <p className="text-sm font-semibold mb-1" style={{ color: '#1C1917' }}>No Recent Insider Trades</p>
        <p className="text-xs" style={{ color: '#78716C' }}>No SEBI PIT filings found in the last 6 months</p>
      </motion.div>
    )
  }

  return (
    <div className="space-y-2">
      {trades.slice(0, 10).map((trade, i) => {
        const isBuy = trade.transaction === 'BUY'
        return (
          <motion.div
            key={`${trade.insider_name}-${trade.date}-${i}`}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.3, delay: i * 0.04, ease: [0.16, 1, 0.3, 1] }}
            className="rounded-xl p-3.5 flex items-center justify-between"
            style={{
              backgroundColor: '#FFFFFF',
              border: '1px solid #E8E0D4',
              borderLeftWidth: 3,
              borderLeftColor: isBuy ? '#6B8F71' : '#B85C38',
            }}
          >
            <div className="flex-1 min-w-0">
              <p className="text-sm font-medium truncate" style={{ color: '#1C1917' }}>{trade.insider_name}</p>
              <div className="flex items-center gap-2 mt-0.5">
                <span
                  className="inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded text-[10px] font-bold uppercase"
                  style={{
                    backgroundColor: isBuy ? 'rgba(107,143,113,0.12)' : 'rgba(184,92,56,0.12)',
                    color: isBuy ? '#2E7D5B' : '#B85C38',
                  }}
                >
                  {isBuy ? <ArrowUpRight className="w-3 h-3" /> : <ArrowDownRight className="w-3 h-3" />}
                  {trade.transaction}
                </span>
                <span className="text-[11px]" style={{ color: '#78716C' }}>
                  {trade.date ? new Date(trade.date).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' }) : '—'}
                </span>
              </div>
            </div>
            <div className="text-right">
              <p className="text-sm font-semibold" style={{ color: '#1C1917', fontFamily: "'Playfair Display', serif" }}>
                {trade.shares?.toLocaleString('en-IN')}
              </p>
              <p className="text-[11px]" style={{ color: '#78716C' }}>
                ₹{trade.value >= 1e7 ? `${(trade.value / 1e7).toFixed(1)} Cr` : trade.value?.toLocaleString('en-IN')}
              </p>
            </div>
          </motion.div>
        )
      })}
    </div>
  )
}
