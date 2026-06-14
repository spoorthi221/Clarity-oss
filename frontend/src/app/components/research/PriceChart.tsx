import { useState, useEffect } from 'react'
import { motion } from 'motion/react'
import { AreaChart, Area, Tooltip, ResponsiveContainer, YAxis } from 'recharts'
import { fetchStockHistory, type PricePoint } from '../../../lib/api'

type Props = {
  symbol: string
  height?: number
}

const PERIODS = ['1M', '3M', '6M', '1Y', '5Y'] as const
const PERIOD_MAP: Record<string, string> = { '1M': '1mo', '3M': '3mo', '6M': '6mo', '1Y': '1y', '5Y': '5y' }

export default function PriceChart({ symbol, height = 200 }: Props) {
  const [period, setPeriod] = useState<string>('1Y')
  const [data, setData] = useState<PricePoint[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    fetchStockHistory(symbol, PERIOD_MAP[period] || '1y', '1d')
      .then((res) => { if (!cancelled) setData(res.data || []) })
      .catch(() => { if (!cancelled) setData([]) })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [symbol, period])

  const isUp = data.length >= 2 && data[data.length - 1].close >= data[0].close
  const strokeColor = isUp ? '#6B8F71' : '#B85C38'

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, ease: [0.16, 1, 0.3, 1] }}
      className="rounded-xl p-4"
      style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}
    >
      <div className="flex items-center justify-between mb-3">
        <p className="text-[10px] font-medium uppercase" style={{ color: '#78716C', letterSpacing: '0.15em' }}>
          Price History
        </p>
        <div className="flex gap-1">
          {PERIODS.map((p) => (
            <button
              key={p}
              onClick={() => setPeriod(p)}
              className="px-2.5 py-1 rounded-lg text-[11px] font-medium transition-all duration-150"
              style={{
                backgroundColor: period === p ? 'rgba(200,169,110,0.12)' : 'transparent',
                color: period === p ? '#C8A96E' : '#78716C',
              }}
            >
              {p}
            </button>
          ))}
        </div>
      </div>

      {loading ? (
        <div style={{ height }} className="flex items-center justify-center">
          <div className="w-5 h-5 border-2 border-t-transparent rounded-full animate-spin" style={{ borderColor: '#E8E0D4', borderTopColor: 'transparent' }} />
        </div>
      ) : data.length === 0 ? (
        <div style={{ height }} className="flex items-center justify-center">
          <p className="text-xs" style={{ color: '#78716C' }}>No price data available</p>
        </div>
      ) : (
        <ResponsiveContainer width="100%" height={height}>
          <AreaChart data={data} margin={{ top: 4, right: 0, left: 0, bottom: 0 }}>
            <defs>
              <linearGradient id={`gradient-${symbol}`} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={strokeColor} stopOpacity={0.2} />
                <stop offset="100%" stopColor={strokeColor} stopOpacity={0} />
              </linearGradient>
            </defs>
            <YAxis domain={['auto', 'auto']} hide />
            <Tooltip
              contentStyle={{
                backgroundColor: '#FFFFFF',
                border: '1px solid #E8E0D4',
                borderRadius: 10,
                boxShadow: '0 4px 12px rgba(0,0,0,0.08)',
                fontSize: 12,
                fontFamily: "'Manrope', sans-serif",
              }}
              labelStyle={{ color: '#78716C', fontSize: 11 }}
              formatter={(value: number) => [`₹${value.toLocaleString('en-IN', { maximumFractionDigits: 2 })}`, 'Price']}
              labelFormatter={(label: string) => {
                try {
                  return new Date(label).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })
                } catch { return label }
              }}
            />
            <Area
              type="monotone"
              dataKey="close"
              stroke={strokeColor}
              strokeWidth={2}
              fill={`url(#gradient-${symbol})`}
              dot={false}
              activeDot={{ r: 4, fill: strokeColor, stroke: '#FFFFFF', strokeWidth: 2 }}
            />
          </AreaChart>
        </ResponsiveContainer>
      )}
    </motion.div>
  )
}
