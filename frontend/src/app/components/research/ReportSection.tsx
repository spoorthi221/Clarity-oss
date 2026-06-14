import { useState } from 'react'
import { motion } from 'motion/react'
import { ChevronDown, ChevronUp } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'

type Props = {
  title: string
  icon: LucideIcon
  color: string
  children: React.ReactNode
  defaultOpen?: boolean
  index?: number
}

export default function ReportSection({ title, icon: Icon, color, children, defaultOpen = true, index = 0 }: Props) {
  const [open, setOpen] = useState(defaultOpen)

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, delay: 0.1 + index * 0.06, ease: [0.16, 1, 0.3, 1] }}
      className="rounded-xl overflow-hidden"
      style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}
    >
      <button
        onClick={() => setOpen(!open)}
        className="w-full flex items-center justify-between px-4 py-3.5"
      >
        <div className="flex items-center gap-3">
          <div
            className="w-8 h-8 rounded-lg flex items-center justify-center"
            style={{ backgroundColor: `${color}15` }}
          >
            <Icon className="w-4 h-4" style={{ color }} />
          </div>
          <p className="text-sm font-semibold" style={{ color: '#1C1917' }}>{title}</p>
        </div>
        {open ? (
          <ChevronUp className="w-4 h-4" style={{ color: '#78716C' }} />
        ) : (
          <ChevronDown className="w-4 h-4" style={{ color: '#78716C' }} />
        )}
      </button>
      {open && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="px-4 pb-4"
        >
          {children}
        </motion.div>
      )}
    </motion.div>
  )
}
