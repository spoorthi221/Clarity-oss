import { useState, useCallback } from 'react'
import { motion } from 'motion/react'
import { ArrowRight, Sparkles, Loader2, Trophy } from 'lucide-react'
import StockSearch from './StockSearch'
import { compareStocks, type StockComparisonResponse } from '../../../lib/api'

type Props = {
  currentSymbol: string
  currentName: string
}

export default function CompareView({ currentSymbol, currentName }: Props) {
  const [compareSymbol, setCompareSymbol] = useState('')
  const [compareName, setCompareName] = useState('')
  const [data, setData] = useState<StockComparisonResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [showInsights, setShowInsights] = useState(false)

  const handleCompare = useCallback(
    async (symbol: string, name: string) => {
      setCompareSymbol(symbol)
      setCompareName(name)
      setLoading(true)
      setError('')
      try {
        const res = await compareStocks(currentSymbol, symbol, true)
        setData(res)
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Comparison failed')
      } finally {
        setLoading(false)
      }
    },
    [currentSymbol],
  )

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="rounded-xl p-4" style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}>
        <p className="text-[10px] font-medium uppercase mb-3" style={{ color: '#78716C', letterSpacing: '0.15em' }}>
          Compare With
        </p>
        <div className="flex items-center gap-3">
          <div className="flex-1 px-3 py-2.5 rounded-lg" style={{ backgroundColor: '#F5F0E8' }}>
            <p className="text-xs font-semibold" style={{ color: '#1C1917' }}>{currentSymbol}</p>
            <p className="text-[10px]" style={{ color: '#78716C' }}>{currentName}</p>
          </div>
          <ArrowRight className="w-4 h-4 flex-shrink-0" style={{ color: '#C8A96E' }} />
          <div className="flex-1">
            <StockSearch
              onSelect={handleCompare}
              placeholder="Pick a stock..."
            />
          </div>
        </div>
      </div>

      {loading && (
        <div className="rounded-xl p-12 text-center" style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}>
          <Loader2 className="w-6 h-6 mx-auto mb-2 animate-spin" style={{ color: '#C8A96E' }} />
          <p className="text-sm" style={{ color: '#78716C' }}>Comparing {currentSymbol} vs {compareSymbol}...</p>
        </div>
      )}

      {error && (
        <div className="rounded-xl p-4" style={{ backgroundColor: 'rgba(184,92,56,0.06)', border: '1px solid rgba(184,92,56,0.2)' }}>
          <p className="text-sm" style={{ color: '#B85C38' }}>{error}</p>
        </div>
      )}

      {data && !loading && (
        <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} className="space-y-3">
          {/* Category comparisons */}
          {data.comparison_categories &&
            Object.entries(data.comparison_categories).map(([category, metrics], ci) => (
              <motion.div
                key={category}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: ci * 0.06 }}
                className="rounded-xl overflow-hidden"
                style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}
              >
                <div className="px-4 py-2.5" style={{ backgroundColor: '#F5F0E8' }}>
                  <p className="text-[11px] font-semibold uppercase" style={{ color: '#78716C', letterSpacing: '0.1em' }}>
                    {category.replace(/_/g, ' ')}
                  </p>
                </div>
                <div>
                  {(metrics as any[]).map((m: any, mi: number) => {
                    const isWinner1 = m.winner === 'stock1' || m.winner === currentSymbol
                    const isWinner2 = m.winner === 'stock2' || m.winner === compareSymbol
                    return (
                      <div
                        key={mi}
                        className="flex items-center px-4 py-2.5"
                        style={{ borderBottom: mi < (metrics as any[]).length - 1 ? '1px solid #F5F0E8' : 'none' }}
                      >
                        <div className="flex-1 text-left">
                          <p
                            className="text-sm font-semibold"
                            style={{
                              color: isWinner1 ? '#2E7D5B' : '#1C1917',
                              fontFamily: "'Playfair Display', serif",
                            }}
                          >
                            {formatValue(m.stock1_value)}
                            {isWinner1 && <Trophy className="w-3 h-3 inline ml-1" style={{ color: '#C8A96E' }} />}
                          </p>
                        </div>
                        <div className="flex-1 text-center">
                          <p className="text-[11px] font-medium" style={{ color: '#78716C' }}>
                            {m.metric || m.name}
                          </p>
                        </div>
                        <div className="flex-1 text-right">
                          <p
                            className="text-sm font-semibold"
                            style={{
                              color: isWinner2 ? '#2E7D5B' : '#1C1917',
                              fontFamily: "'Playfair Display', serif",
                            }}
                          >
                            {isWinner2 && <Trophy className="w-3 h-3 inline mr-1" style={{ color: '#C8A96E' }} />}
                            {formatValue(m.stock2_value)}
                          </p>
                        </div>
                      </div>
                    )
                  })}
                </div>
              </motion.div>
            ))}

          {/* AI Insights */}
          {data.ai_insights && Object.keys(data.ai_insights).length > 0 && (
            <div className="rounded-xl overflow-hidden" style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}>
              <button
                onClick={() => setShowInsights(!showInsights)}
                className="w-full flex items-center justify-between px-4 py-3"
                style={{ backgroundColor: 'rgba(200,169,110,0.06)' }}
              >
                <div className="flex items-center gap-2">
                  <Sparkles className="w-4 h-4" style={{ color: '#C8A96E' }} />
                  <p className="text-sm font-semibold" style={{ color: '#1C1917' }}>AI Analysis</p>
                </div>
                <p className="text-xs" style={{ color: '#C8A96E' }}>{showInsights ? 'Hide' : 'Show'}</p>
              </button>
              {showInsights && (
                <motion.div
                  initial={{ height: 0, opacity: 0 }}
                  animate={{ height: 'auto', opacity: 1 }}
                  className="px-4 py-3 space-y-3"
                >
                  {Object.entries(data.ai_insights).map(([key, value]) => (
                    <div key={key}>
                      <p className="text-[11px] font-semibold uppercase mb-1" style={{ color: '#C8A96E', letterSpacing: '0.1em' }}>
                        {key.replace(/_/g, ' ')}
                      </p>
                      <p className="text-xs leading-relaxed" style={{ color: '#1C1917' }}>{value}</p>
                    </div>
                  ))}
                </motion.div>
              )}
            </div>
          )}
        </motion.div>
      )}
    </div>
  )
}

function formatValue(v: unknown): string {
  if (v == null) return '—'
  if (typeof v === 'number') {
    if (v >= 1e12) return `₹${(v / 1e12).toFixed(1)}T`
    if (v >= 1e7) return `₹${(v / 1e7).toFixed(0)} Cr`
    return v.toLocaleString('en-IN', { maximumFractionDigits: 2 })
  }
  return String(v)
}
