import { motion } from 'motion/react'
import { PieChart, Pie, Cell, ResponsiveContainer } from 'recharts'
import type { ShareholdingPattern } from '../../../lib/api'

type Props = {
  data: ShareholdingPattern | null
  loading?: boolean
}

const COLORS = ['#C8A96E', '#6B8F71', '#B85C38', '#8B7355']
const LABELS = ['Promoter', 'FII', 'DII', 'Public']

export default function ShareholdingChart({ data, loading }: Props) {
  if (loading) {
    return (
      <div className="rounded-xl p-4" style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}>
        <div className="h-[240px] flex items-center justify-center">
          <div className="w-5 h-5 border-2 border-t-transparent rounded-full animate-spin" style={{ borderColor: '#E8E0D4', borderTopColor: 'transparent' }} />
        </div>
      </div>
    )
  }

  const chartData = data
    ? [
        { name: 'Promoter', value: data.promoter_holding || 0 },
        { name: 'FII', value: data.fii_holding || 0 },
        { name: 'DII', value: data.dii_holding || 0 },
        { name: 'Public', value: data.public_holding || 0 },
      ].filter((d) => d.value > 0)
    : []

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, ease: [0.16, 1, 0.3, 1] }}
      className="rounded-xl p-4"
      style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}
    >
      <p className="text-[10px] font-medium uppercase mb-3" style={{ color: '#78716C', letterSpacing: '0.15em' }}>
        Shareholding Pattern
      </p>

      {chartData.length === 0 ? (
        <div className="h-[200px] flex items-center justify-center">
          <p className="text-xs" style={{ color: '#78716C' }}>No shareholding data available</p>
        </div>
      ) : (
        <>
          <ResponsiveContainer width="100%" height={180}>
            <PieChart>
              <Pie
                data={chartData}
                cx="50%"
                cy="50%"
                innerRadius={50}
                outerRadius={75}
                paddingAngle={3}
                dataKey="value"
                stroke="none"
              >
                {chartData.map((_, idx) => (
                  <Cell key={idx} fill={COLORS[idx % COLORS.length]} />
                ))}
              </Pie>
            </PieChart>
          </ResponsiveContainer>

          <div className="grid grid-cols-2 gap-2 mt-2">
            {chartData.map((d, i) => (
              <div key={d.name} className="flex items-center gap-2">
                <div className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: COLORS[i] }} />
                <span className="text-[11px]" style={{ color: '#78716C' }}>{d.name}</span>
                <span className="text-[11px] font-semibold ml-auto" style={{ color: '#1C1917' }}>
                  {d.value.toFixed(1)}%
                </span>
              </div>
            ))}
          </div>

          {data?.pledged_shares != null && data.pledged_shares > 0 && (
            <div
              className="mt-3 rounded-lg px-3 py-2 flex items-center gap-2"
              style={{ backgroundColor: 'rgba(200,169,110,0.08)', border: '1px solid rgba(200,169,110,0.2)' }}
            >
              <p className="text-[11px] font-medium" style={{ color: '#C8A96E' }}>
                Promoter Pledge: {data.pledged_shares.toFixed(1)}%
              </p>
            </div>
          )}
        </>
      )}
    </motion.div>
  )
}
