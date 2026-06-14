import { useState, useEffect, useRef, useCallback } from 'react'
import { motion, AnimatePresence } from 'motion/react'
import { Search, TrendingUp, TrendingDown, X } from 'lucide-react'
import { fetchMarketList, type MarketStock } from '../../../lib/api'

type Props = {
  onSelect: (symbol: string, name: string) => void
  placeholder?: string
  autoFocus?: boolean
}

export default function StockSearch({ onSelect, placeholder = 'Search any NSE/BSE stock...', autoFocus = false }: Props) {
  const [query, setQuery] = useState('')
  const [stocks, setStocks] = useState<MarketStock[]>([])
  const [filtered, setFiltered] = useState<MarketStock[]>([])
  const [open, setOpen] = useState(false)
  const [loading, setLoading] = useState(false)
  const inputRef = useRef<HTMLInputElement>(null)
  const wrapperRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    fetchMarketList()
      .then((res) => {
        if (!cancelled) setStocks(res.stocks || [])
      })
      .catch(() => {})
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [])

  useEffect(() => {
    if (!query.trim()) {
      setFiltered(stocks.slice(0, 8))
      return
    }
    const q = query.toLowerCase()
    setFiltered(
      stocks
        .filter((s) => s.ticker.toLowerCase().includes(q) || s.name.toLowerCase().includes(q))
        .slice(0, 10),
    )
  }, [query, stocks])

  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (wrapperRef.current && !wrapperRef.current.contains(e.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', handler)
    return () => document.removeEventListener('mousedown', handler)
  }, [])

  const handleSelect = useCallback(
    (stock: MarketStock) => {
      setQuery('')
      setOpen(false)
      onSelect(stock.ticker, stock.name)
    },
    [onSelect],
  )

  return (
    <div ref={wrapperRef} className="relative w-full">
      <div
        className="flex items-center gap-3 rounded-2xl px-5 py-3.5 transition-all duration-200"
        style={{
          backgroundColor: 'rgba(255,255,255,0.8)',
          backdropFilter: 'blur(12px)',
          border: open ? '1.5px solid #C8A96E' : '1.5px solid #E8E0D4',
          boxShadow: open ? '0 0 0 4px rgba(200,169,110,0.1)' : 'none',
        }}
      >
        <Search className="w-5 h-5 flex-shrink-0" style={{ color: '#C8A96E' }} />
        <input
          ref={inputRef}
          type="text"
          value={query}
          onChange={(e) => { setQuery(e.target.value); setOpen(true) }}
          onFocus={() => setOpen(true)}
          placeholder={placeholder}
          autoFocus={autoFocus}
          className="flex-1 bg-transparent outline-none text-sm"
          style={{ color: '#1C1917', fontFamily: "'Manrope', sans-serif" }}
        />
        {query && (
          <button onClick={() => { setQuery(''); inputRef.current?.focus() }} className="p-0.5">
            <X className="w-4 h-4" style={{ color: '#78716C' }} />
          </button>
        )}
      </div>

      <AnimatePresence>
        {open && filtered.length > 0 && (
          <motion.div
            initial={{ opacity: 0, y: -8, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -8, scale: 0.98 }}
            transition={{ duration: 0.2, ease: [0.16, 1, 0.3, 1] }}
            className="absolute z-50 left-0 right-0 mt-2 rounded-xl overflow-hidden"
            style={{
              backgroundColor: '#FFFFFF',
              border: '1px solid #E8E0D4',
              boxShadow: '0 12px 40px rgba(0,0,0,0.1)',
              maxHeight: 360,
              overflowY: 'auto',
            }}
          >
            {!query.trim() && (
              <div className="px-4 pt-3 pb-1.5">
                <p className="text-[10px] font-medium uppercase" style={{ color: '#78716C', letterSpacing: '0.2em' }}>
                  Popular Stocks
                </p>
              </div>
            )}
            {filtered.map((stock, i) => {
              const up = stock.changePercent >= 0
              return (
                <motion.button
                  key={stock.ticker}
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  transition={{ delay: i * 0.02 }}
                  onClick={() => handleSelect(stock)}
                  className="w-full flex items-center justify-between px-4 py-3 transition-colors"
                  style={{ borderBottom: '1px solid #F5F0E8' }}
                  onMouseEnter={(e) => { (e.currentTarget as HTMLElement).style.backgroundColor = '#FAF8F5' }}
                  onMouseLeave={(e) => { (e.currentTarget as HTMLElement).style.backgroundColor = 'transparent' }}
                >
                  <div className="flex items-center gap-3">
                    <div
                      className="w-8 h-8 rounded-lg flex items-center justify-center text-[10px] font-bold"
                      style={{ backgroundColor: up ? 'rgba(107,143,113,0.1)' : 'rgba(184,92,56,0.1)', color: up ? '#2E7D5B' : '#B85C38' }}
                    >
                      {stock.ticker.slice(0, 2)}
                    </div>
                    <div className="text-left">
                      <p className="text-sm font-semibold" style={{ color: '#1C1917' }}>{stock.ticker}</p>
                      <p className="text-[11px]" style={{ color: '#78716C' }}>{stock.name}</p>
                    </div>
                  </div>
                  <div className="text-right flex items-center gap-2">
                    <div>
                      <p className="text-sm font-semibold" style={{ color: '#1C1917', fontFamily: "'Playfair Display', serif" }}>
                        {stock.price?.toLocaleString('en-IN', { maximumFractionDigits: 2 })}
                      </p>
                      <div className="flex items-center gap-0.5 justify-end">
                        {up ? <TrendingUp className="w-3 h-3" style={{ color: '#2E7D5B' }} /> : <TrendingDown className="w-3 h-3" style={{ color: '#B85C38' }} />}
                        <p className="text-[11px] font-medium" style={{ color: up ? '#2E7D5B' : '#B85C38' }}>
                          {up ? '+' : ''}{stock.changePercent?.toFixed(2)}%
                        </p>
                      </div>
                    </div>
                  </div>
                </motion.button>
              )
            })}
            {loading && (
              <div className="px-4 py-6 text-center">
                <p className="text-xs" style={{ color: '#78716C' }}>Loading stocks...</p>
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
