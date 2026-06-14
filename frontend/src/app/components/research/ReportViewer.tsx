import { useState, useEffect, useCallback } from 'react'
import { motion } from 'motion/react'
import {
  ArrowLeft, Download, FileText, Building2, BarChart3, Calculator,
  Newspaper, Users, AlertTriangle, Target, Sparkles, Loader2, CheckCircle2,
} from 'lucide-react'
import ReportSection from './ReportSection'
import { generateResearchReport, type ResearchReportResponse } from '../../../lib/api'
import { getCurrentUser } from '../../../lib/auth'

type Props = {
  symbol: string
  companyName: string
  onBack: () => void
}

const PHASES = ['Gathering market data...', 'Analyzing financials...', 'Running valuation models...', 'Building report...']

export default function ReportViewer({ symbol, companyName, onBack }: Props) {
  const [report, setReport] = useState<ResearchReportResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [phase, setPhase] = useState(0)
  const [error, setError] = useState('')
  const [downloading, setDownloading] = useState(false)

  useEffect(() => {
    let cancelled = false
    const user = getCurrentUser()
    const userId = user?.id

    // Animate phases
    const interval = setInterval(() => {
      setPhase((p) => (p < PHASES.length - 1 ? p + 1 : p))
    }, 8000)

    generateResearchReport(symbol, 'json', 'full', userId || undefined)
      .then((res) => { if (!cancelled) setReport(res) })
      .catch((err) => { if (!cancelled) setError(err instanceof Error ? err.message : 'Failed to generate report') })
      .finally(() => { if (!cancelled) { setLoading(false); clearInterval(interval) } })

    return () => { cancelled = true; clearInterval(interval) }
  }, [symbol])

  const handleDownloadPDF = useCallback(async () => {
    setDownloading(true)
    try {
      const user = getCurrentUser()
      const res = await generateResearchReport(symbol, 'pdf', 'full', user?.id || undefined)
      if (res.download_url) {
        window.open(res.download_url, '_blank')
      }
    } catch (err) {
      console.warn('PDF download failed:', err)
    } finally {
      setDownloading(false)
    }
  }, [symbol])

  if (loading) {
    return (
      <div className="space-y-6">
        <button onClick={onBack} className="flex items-center gap-2 text-sm font-medium" style={{ color: '#78716C' }}>
          <ArrowLeft className="w-4 h-4" /> Back to Profile
        </button>
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="rounded-2xl p-8 text-center"
          style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}
        >
          <div className="w-16 h-16 rounded-2xl mx-auto mb-4 flex items-center justify-center" style={{ backgroundColor: 'rgba(200,169,110,0.1)' }}>
            <Loader2 className="w-7 h-7 animate-spin" style={{ color: '#C8A96E' }} />
          </div>
          <p className="text-lg font-bold mb-1" style={{ color: '#1C1917', fontFamily: "'Playfair Display', serif" }}>
            Generating Research Report
          </p>
          <p className="text-sm mb-6" style={{ color: '#78716C' }}>{companyName} ({symbol})</p>
          <div className="max-w-xs mx-auto space-y-2">
            {PHASES.map((p, i) => (
              <motion.div
                key={p}
                initial={{ opacity: 0.4 }}
                animate={{ opacity: i <= phase ? 1 : 0.4 }}
                className="flex items-center gap-2"
              >
                {i < phase ? (
                  <CheckCircle2 className="w-4 h-4 flex-shrink-0" style={{ color: '#6B8F71' }} />
                ) : i === phase ? (
                  <Loader2 className="w-4 h-4 flex-shrink-0 animate-spin" style={{ color: '#C8A96E' }} />
                ) : (
                  <div className="w-4 h-4 rounded-full flex-shrink-0" style={{ backgroundColor: '#E8E0D4' }} />
                )}
                <p className="text-xs text-left" style={{ color: i <= phase ? '#1C1917' : '#78716C' }}>{p}</p>
              </motion.div>
            ))}
          </div>
          <p className="text-[11px] mt-6" style={{ color: '#A8A29E' }}>Usually takes 30–60 seconds</p>
        </motion.div>
      </div>
    )
  }

  if (error) {
    return (
      <div className="space-y-4">
        <button onClick={onBack} className="flex items-center gap-2 text-sm font-medium" style={{ color: '#78716C' }}>
          <ArrowLeft className="w-4 h-4" /> Back to Profile
        </button>
        <div className="rounded-xl p-6 text-center" style={{ backgroundColor: 'rgba(184,92,56,0.06)', border: '1px solid rgba(184,92,56,0.2)' }}>
          <p className="text-sm font-semibold mb-1" style={{ color: '#B85C38' }}>Report Generation Failed</p>
          <p className="text-xs" style={{ color: '#78716C' }}>{error}</p>
        </div>
      </div>
    )
  }

  const r = report?.report as Record<string, any> || {}
  const exec = r.executive_summary || {}
  const ratingColor = exec.rating === 'BUY' || exec.rating === 'ADD' ? '#2E7D5B'
    : exec.rating === 'SELL' || exec.rating === 'REDUCE' ? '#B85C38' : '#C8A96E'

  return (
    <div className="space-y-4">
      <button onClick={onBack} className="flex items-center gap-2 text-sm font-medium" style={{ color: '#78716C' }}>
        <ArrowLeft className="w-4 h-4" /> Back to Profile
      </button>

      {/* Rating Header */}
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        className="rounded-2xl p-5 text-center"
        style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}
      >
        <p className="text-[10px] font-medium uppercase mb-2" style={{ color: '#78716C', letterSpacing: '0.2em' }}>
          Research Report
        </p>
        <p className="text-xl font-bold mb-1" style={{ color: '#1C1917', fontFamily: "'Playfair Display', serif" }}>
          {companyName}
        </p>
        <div className="flex items-center justify-center gap-4 mt-3">
          <span
            className="px-4 py-1.5 rounded-full text-sm font-bold"
            style={{ backgroundColor: `${ratingColor}15`, color: ratingColor }}
          >
            {exec.rating || 'N/A'}
          </span>
          {exec.target_price && (
            <div>
              <p className="text-[10px]" style={{ color: '#78716C' }}>Target</p>
              <p className="text-lg font-bold" style={{ color: '#1C1917', fontFamily: "'Playfair Display', serif" }}>
                ₹{Number(exec.target_price).toLocaleString('en-IN')}
              </p>
            </div>
          )}
          {exec.upside_percent != null && (
            <div>
              <p className="text-[10px]" style={{ color: '#78716C' }}>Upside</p>
              <p className="text-lg font-bold" style={{ color: ratingColor, fontFamily: "'Playfair Display', serif" }}>
                {exec.upside_percent > 0 ? '+' : ''}{Number(exec.upside_percent).toFixed(1)}%
              </p>
            </div>
          )}
        </div>
        <p className="text-[11px] mt-3" style={{ color: '#A8A29E' }}>
          Generated {report?.generated_at ? new Date(report.generated_at).toLocaleDateString('en-IN') : 'just now'}
        </p>
      </motion.div>

      {/* Report Sections */}
      {exec.highlights && (
        <ReportSection title="Executive Summary" icon={Sparkles} color="#C8A96E" index={0}>
          <ul className="space-y-1.5">
            {exec.highlights.map((h: string, i: number) => (
              <li key={i} className="text-xs leading-relaxed flex items-start gap-2" style={{ color: '#1C1917' }}>
                <span style={{ color: '#C8A96E' }}>&#8226;</span> {h}
              </li>
            ))}
          </ul>
          {exec.thesis && <p className="text-xs leading-relaxed mt-3" style={{ color: '#78716C' }}>{exec.thesis}</p>}
        </ReportSection>
      )}

      {r.company_overview && (
        <ReportSection title="Company Overview" icon={Building2} color="#6B8F71" index={1}>
          <p className="text-xs leading-relaxed" style={{ color: '#1C1917' }}>{r.company_overview.description}</p>
          {r.company_overview.india_market_position && (
            <p className="text-xs leading-relaxed mt-2" style={{ color: '#78716C' }}>{r.company_overview.india_market_position}</p>
          )}
        </ReportSection>
      )}

      {r.financial_analysis && (
        <ReportSection title="Financial Analysis" icon={BarChart3} color="#B85C38" index={2}>
          {Object.entries(r.financial_analysis).map(([key, val]) => (
            <div key={key} className="mb-2">
              <p className="text-[11px] font-semibold uppercase mb-0.5" style={{ color: '#78716C', letterSpacing: '0.1em' }}>
                {key.replace(/_/g, ' ')}
              </p>
              <p className="text-xs leading-relaxed" style={{ color: '#1C1917' }}>{String(val)}</p>
            </div>
          ))}
        </ReportSection>
      )}

      {r.valuation_analysis && (
        <ReportSection title="Valuation" icon={Calculator} color="#8B7355" index={3}>
          {r.valuation_analysis.current_multiples && (
            <div className="grid grid-cols-3 gap-2 mb-3">
              {Object.entries(r.valuation_analysis.current_multiples).map(([k, v]) => (
                <div key={k} className="text-center p-2 rounded-lg" style={{ backgroundColor: '#F5F0E8' }}>
                  <p className="text-[10px] uppercase" style={{ color: '#78716C' }}>{k}</p>
                  <p className="text-sm font-bold" style={{ color: '#1C1917', fontFamily: "'Playfair Display', serif" }}>
                    {typeof v === 'number' ? v.toFixed(1) : String(v)}
                  </p>
                </div>
              ))}
            </div>
          )}
          {r.valuation_analysis.target_price_method && (
            <p className="text-xs" style={{ color: '#78716C' }}>{r.valuation_analysis.target_price_method}</p>
          )}
        </ReportSection>
      )}

      {r.news_sentiment && (
        <ReportSection title="News & Sentiment" icon={Newspaper} color="#C8A96E" index={4}>
          {r.news_sentiment.sentiment && (
            <span
              className="inline-block px-2 py-0.5 rounded text-[11px] font-semibold mb-2"
              style={{
                backgroundColor: r.news_sentiment.sentiment === 'Positive' ? 'rgba(107,143,113,0.12)' : r.news_sentiment.sentiment === 'Negative' ? 'rgba(184,92,56,0.12)' : 'rgba(200,169,110,0.12)',
                color: r.news_sentiment.sentiment === 'Positive' ? '#2E7D5B' : r.news_sentiment.sentiment === 'Negative' ? '#B85C38' : '#C8A96E',
              }}
            >
              {r.news_sentiment.sentiment}
            </span>
          )}
          {r.news_sentiment.developments?.map((d: string, i: number) => (
            <p key={i} className="text-xs leading-relaxed mb-1" style={{ color: '#1C1917' }}>&#8226; {d}</p>
          ))}
        </ReportSection>
      )}

      {r.peer_comparison?.peers && (
        <ReportSection title="Peer Comparison" icon={Users} color="#6B8F71" index={5}>
          <div className="overflow-x-auto">
            <table className="w-full text-[11px]">
              <thead>
                <tr style={{ borderBottom: '1px solid #E8E0D4' }}>
                  <th className="text-left py-1.5 font-semibold" style={{ color: '#78716C' }}>Stock</th>
                  <th className="text-right py-1.5 font-semibold" style={{ color: '#78716C' }}>PE</th>
                  <th className="text-right py-1.5 font-semibold" style={{ color: '#78716C' }}>EV/EBITDA</th>
                  <th className="text-right py-1.5 font-semibold" style={{ color: '#78716C' }}>ROCE</th>
                </tr>
              </thead>
              <tbody>
                {r.peer_comparison.peers.map((p: any, i: number) => (
                  <tr key={i} style={{ borderBottom: '1px solid #F5F0E8' }}>
                    <td className="py-1.5 font-medium" style={{ color: '#1C1917' }}>{p.symbol}</td>
                    <td className="py-1.5 text-right" style={{ color: '#1C1917', fontFamily: "'Playfair Display', serif" }}>{p.pe?.toFixed(1) || '—'}</td>
                    <td className="py-1.5 text-right" style={{ color: '#1C1917', fontFamily: "'Playfair Display', serif" }}>{p.ev_ebitda?.toFixed(1) || '—'}</td>
                    <td className="py-1.5 text-right" style={{ color: '#1C1917', fontFamily: "'Playfair Display', serif" }}>{p.roce?.toFixed(1) || '—'}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </ReportSection>
      )}

      {r.risk_factors && (
        <ReportSection title="Risk Factors" icon={AlertTriangle} color="#B85C38" index={6} defaultOpen={false}>
          {Object.entries(r.risk_factors).map(([cat, risks]) => (
            <div key={cat} className="mb-2">
              <p className="text-[11px] font-semibold uppercase mb-1" style={{ color: '#B85C38', letterSpacing: '0.1em' }}>
                {cat.replace(/_/g, ' ')}
              </p>
              {(risks as string[])?.map((risk, i) => (
                <p key={i} className="text-xs leading-relaxed mb-0.5" style={{ color: '#1C1917' }}>&#8226; {risk}</p>
              ))}
            </div>
          ))}
        </ReportSection>
      )}

      {r.investment_thesis && (
        <ReportSection title="Investment Thesis" icon={Target} color="#C8A96E" index={7}>
          <div className="grid grid-cols-1 gap-2">
            {r.investment_thesis.bull_case && (
              <div className="p-3 rounded-lg" style={{ backgroundColor: 'rgba(107,143,113,0.06)', border: '1px solid rgba(107,143,113,0.15)' }}>
                <p className="text-[10px] font-bold uppercase mb-1" style={{ color: '#2E7D5B' }}>Bull Case</p>
                {r.investment_thesis.bull_case.map((b: string, i: number) => (
                  <p key={i} className="text-xs leading-relaxed" style={{ color: '#1C1917' }}>&#8226; {b}</p>
                ))}
              </div>
            )}
            {r.investment_thesis.bear_case && (
              <div className="p-3 rounded-lg" style={{ backgroundColor: 'rgba(184,92,56,0.06)', border: '1px solid rgba(184,92,56,0.15)' }}>
                <p className="text-[10px] font-bold uppercase mb-1" style={{ color: '#B85C38' }}>Bear Case</p>
                {r.investment_thesis.bear_case.map((b: string, i: number) => (
                  <p key={i} className="text-xs leading-relaxed" style={{ color: '#1C1917' }}>&#8226; {b}</p>
                ))}
              </div>
            )}
            {r.investment_thesis.base_case && (
              <div className="p-3 rounded-lg" style={{ backgroundColor: 'rgba(200,169,110,0.06)', border: '1px solid rgba(200,169,110,0.15)' }}>
                <p className="text-[10px] font-bold uppercase mb-1" style={{ color: '#C8A96E' }}>Base Case</p>
                <p className="text-xs leading-relaxed" style={{ color: '#1C1917' }}>{r.investment_thesis.base_case}</p>
              </div>
            )}
          </div>
        </ReportSection>
      )}

      {/* Export Bar */}
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.6 }}
        className="rounded-xl p-4 flex items-center justify-between"
        style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}
      >
        <p className="text-xs font-medium" style={{ color: '#78716C' }}>Export this report</p>
        <button
          onClick={handleDownloadPDF}
          disabled={downloading}
          className="flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-semibold text-white"
          style={{ background: 'linear-gradient(135deg, #C8A96F 0%, #B89A5E 100%)', opacity: downloading ? 0.6 : 1 }}
        >
          {downloading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Download className="w-4 h-4" />}
          Download PDF
        </button>
      </motion.div>
    </div>
  )
}
