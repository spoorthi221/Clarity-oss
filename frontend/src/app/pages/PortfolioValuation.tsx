import { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router';
import { motion } from 'motion/react';
import { PieChart, Pie, Cell } from 'recharts';
import {
  Briefcase,
  TrendingUp,
  Landmark,
  FileText,
  ScrollText,
  CircleDollarSign,
  Home,
  CreditCard,
  Shield,
  HeartPulse,
  ArrowRight
} from 'lucide-react';
import { HeroSkeleton, CardSkeleton, TextSkeleton } from '../components/LoadingSkeleton';
import { UploadModal } from '../components/data-infrastructure/UploadModal';

import { getCurrentUser } from '../../lib/auth';
import { getPortfolioValuation } from '../../lib/api';

// Types derived from backend schema
type AssetCategory = { key: string; label: string; value: number; docCount: number; sourceLabel: string; };
type LiabilityItem = { key: string; label: string; value: number; provider: string; sourceLabel: string; };
type InsurancePolicyLite = { type: string; label: string; provider: string; sumAssured: number; expiryDate: string; status: string; docId: string };
type PortfolioData = {
  netWorth: number;
  totalAssets: number;
  totalLiabilities: number;
  assetCategories: AssetCategory[];
  liabilities: LiabilityItem[];
  insurance: { policies: InsurancePolicyLite[] };
  totalDocuments: number;
};

const CHART_COLORS = ['#735b29', '#9a4523', '#44664b', '#c8a96f', '#d0c5b5', '#1f1b17'];

const CATEGORY_ICONS: Record<string, React.ElementType> = {
  "Mutual Funds": Briefcase,
  "Stocks": TrendingUp,
  "Bank": Landmark,
  "FDs": FileText,
  "EPF/NPS": ScrollText,
  "Other": CircleDollarSign,
  "Home Loan": Home,
  "Credit Card": CreditCard,
  "Life Cover": Shield,
  "Health Cover": HeartPulse
};

// --- FORMATTERS ---
function fmtINR(n: number) {
  return new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 }).format(n);
}

function fmtINRCompact(n: number) {
  if (n >= 10000000) return `${(n / 10000000).toFixed(2)} Cr`;
  if (n >= 100000) return `${(n / 100000).toFixed(2)}L`;
  if (n >= 1000) return `${(n / 1000).toFixed(1)}K`;
  return fmtINR(n);
}

const containerVariants = {
  hidden: { opacity: 0 },
  show: {
    opacity: 1,
    transition: { staggerChildren: 0.05 }
  }
};

const itemVariants = {
  hidden: { opacity: 0, y: 15 },
  show: { opacity: 1, y: 0, transition: { duration: 0.4 } }
};

function EmptyState({ title, message, ctaText, onAction }: { title: string, message: string, ctaText: string, onAction: () => void }) {
  return (
    <motion.div
      variants={itemVariants}
      className="p-8 rounded-xl flex flex-col items-center justify-center text-center shadow-sm"
      style={{ backgroundColor: '#f6ece6', border: '1px dashed rgba(127, 118, 104, 0.3)' }}
    >
      <div className="w-12 h-12 rounded-full mb-4 flex items-center justify-center" style={{ backgroundColor: 'rgba(127, 118, 104, 0.1)' }}>
        <FileText className="w-6 h-6" style={{ color: '#735b29' }} />
      </div>
      <h4 className="font-bold text-lg mb-2" style={{ color: '#1f1b17' }}>{title}</h4>
      <p className="text-sm mb-6 max-w-sm" style={{ color: '#4d463a' }}>{message}</p>
      <button
        onClick={onAction}
        className="px-6 py-2.5 rounded-lg font-bold text-sm transition-opacity hover:opacity-80"
        style={{ backgroundColor: '#1f1b17', color: '#ffffff' }}
      >
        {ctaText}
      </button>
    </motion.div>
  );
}

export function PortfolioValuation() {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(true);
  const [portfolioData, setPortfolioData] = useState<PortfolioData | null>(null);
  const [uploadModalOpen, setUploadModalOpen] = useState(false);

  const loadValuation = useCallback(async () => {
    try {
      const user = getCurrentUser();
      if (!user) throw new Error("Unauthenticated");
      const res = await getPortfolioValuation(user.id);
      setPortfolioData(res.data);
    } catch (err) {
      console.error("Failed to fetch portfolio valuation:", err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadValuation();
  }, [loadValuation]);

  if (loading) {
    return (
      <div className="max-w-screen-md mx-auto px-6 space-y-10 mt-6 pb-24" style={{ backgroundColor: '#fff8f5' }}>
        <HeroSkeleton className="h-[260px] !p-8" />

        <div className="flex flex-col items-center">
            <TextSkeleton height="h-6" className="w-48 mb-8" />
            <div className="w-64 h-64 mb-10 shimmer rounded-full border-[10px] border-[#eae1da]" />
            <div className="grid grid-cols-2 md:grid-cols-3 gap-y-4 gap-x-8 w-full max-w-lg">
                {[1,2,3,4,5,6].map(i => <div key={i} className="flex gap-2"><TextSkeleton className="w-4 h-4 !rounded-full" /><TextSkeleton className="h-4 w-20" /></div>)}
            </div>
        </div>

        <div>
            <TextSkeleton height="h-6" className="w-40 mb-6" />
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {[1,2,3,4,5,6].map(i => <CardSkeleton key={i} className="h-[160px] shimmer" />)}
            </div>
        </div>
      </div>
    );
  }

  if (!portfolioData) {
    return (
      <div className="max-w-screen-md mx-auto px-6 py-24 text-center">
        <h2 className="text-xl font-semibold opacity-80" style={{ color: '#1f1b17' }}>Could not load your portfolio.</h2>
      </div>
    );
  }

  // Centralized conditions and filtering
  const activeAssetCategories = portfolioData.assetCategories.filter(cat => cat.value > 0);
  const hasAssets = activeAssetCategories.length > 0;
  const hasLiabilities = portfolioData.liabilities.length > 0;
  const hasInsurance = portfolioData.insurance.policies.length > 0;
  const hasAnyData = hasAssets || hasLiabilities || hasInsurance || portfolioData.netWorth > 0;

  if (!hasAnyData) {
    return (
      <>
      <motion.main
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        className="max-w-screen-md mx-auto px-6 space-y-10 mt-6 pb-20"
        style={{ color: '#1f1b17', minHeight: '100vh', fontFamily: "'Manrope', sans-serif" }}
        role="main"
      >
        <div className="flex flex-col items-center justify-center text-center py-24 px-6 relative overflow-hidden rounded-xl shadow-sm" style={{ backgroundColor: '#f6ece6' }}>
            <div className="absolute top-0 right-0 w-32 h-32 rounded-bl-full -mr-8 -mt-8" style={{ backgroundColor: 'rgba(200, 169, 111, 0.1)' }} aria-hidden="true"></div>
            <div className="w-20 h-20 mb-6 rounded-full flex items-center justify-center relative z-10" style={{ backgroundColor: 'rgba(200, 169, 111, 0.2)' }}>
                <Briefcase className="w-10 h-10" style={{ color: '#735b29' }} />
            </div>
            <h2 className="text-3xl font-bold mb-4 relative z-10" style={{ fontFamily: "'Newsreader', serif", color: '#1f1b17' }}>Your financial dashboard is empty</h2>
            <p className="mb-8 max-w-sm text-sm relative z-10" style={{ color: '#4d463a' }}>
                Upload your financial documents to the vault to automatically generate your complete portfolio valuation.
            </p>
            <button
              onClick={() => setUploadModalOpen(true)}
              className="px-8 py-3 rounded-lg font-bold transition-opacity hover:opacity-80 relative z-10 shadow-sm"
              style={{ backgroundColor: '#1f1b17', color: '#ffffff' }}
            >
              Upload Documents
            </button>
        </div>
      </motion.main>
      <UploadModal
        isOpen={uploadModalOpen}
        onClose={() => setUploadModalOpen(false)}
        onUploadComplete={() => {
          setLoading(true);
          loadValuation();
        }}
        onNavigate={(path) => {
          window.location.href = path;
        }}
      />
      </>
    );
  }

  return (
    <>
    <motion.main
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      className="max-w-screen-md mx-auto px-6 space-y-10 mt-6"
      style={{ color: '#1f1b17', minHeight: '100vh', fontFamily: "'Manrope', sans-serif" }}
      role="main"
      aria-label="Portfolio Valuation Dashboard"
    >
      {/* NET WORTH CARD */}
      <motion.section
        initial={{ y: 20, opacity: 0 }}
        animate={{ y: 0, opacity: 1 }}
        transition={{ duration: 0.6, ease: [0.16, 1, 0.3, 1] }}
        className="relative overflow-hidden rounded-xl p-8 shadow-sm"
        style={{ backgroundColor: '#f6ece6' }}
        aria-labelledby="net-worth-heading"
      >
        <div className="absolute top-0 right-0 w-32 h-32 rounded-bl-full -mr-8 -mt-8" style={{ backgroundColor: 'rgba(200, 169, 111, 0.1)' }} aria-hidden="true"></div>
        <div className="text-center relative z-10">
          <span className="uppercase tracking-widest text-xs font-bold opacity-60" style={{ color: '#4d463a' }}>NET WORTH</span>
          <h2 id="net-worth-heading" className="text-5xl font-bold mt-2" style={{ fontFamily: "'Newsreader', serif", color: '#1f1b17' }}>
            ₹{fmtINR(portfolioData.netWorth)}
          </h2>
          <p className="text-sm mt-3 italic opacity-80" style={{ color: '#4d463a' }}>
            Extracted from {portfolioData.totalDocuments} document{portfolioData.totalDocuments !== 1 ? 's' : ''}
          </p>
        </div>
        <div className="h-[1px] w-full my-8" style={{ backgroundColor: 'rgba(127, 118, 104, 0.15)' }}></div>
        <div className="flex justify-between items-center">
          <div className="flex flex-col gap-1">
            <span className="text-[10px] font-bold uppercase tracking-wider" style={{ color: 'rgba(77, 70, 58, 0.7)' }}>ASSETS</span>
            <span className="font-bold text-lg" style={{ color: '#44664b' }}>₹{fmtINR(portfolioData.totalAssets)}</span>
          </div>
          <div className="flex flex-col items-end gap-1">
            <span className="text-[10px] font-bold uppercase tracking-wider" style={{ color: 'rgba(77, 70, 58, 0.7)' }}>LIABILITIES</span>
            <span className="font-bold text-lg" style={{ color: '#9a4523' }}>₹{fmtINR(portfolioData.totalLiabilities)}</span>
          </div>
        </div>
      </motion.section>

      {/* ASSETS SECTION */}
      {hasAssets ? (
        <>
          {/* ASSET DISTRIBUTION */}
          <motion.section
            variants={containerVariants}
            initial="hidden"
            animate="show"
            className="flex flex-col items-center"
            aria-labelledby="asset-dist-heading"
          >
            <h3 id="asset-dist-heading" className="text-2xl font-semibold mb-8 text-center" style={{ fontFamily: "'Newsreader', serif" }}>What You Own</h3>

            <div className="relative w-64 h-64 mb-10" aria-hidden="true">
              <PieChart width={256} height={256}>
                  <Pie
                    data={activeAssetCategories}
                    innerRadius={90}
                    outerRadius={115}
                    paddingAngle={2}
                    dataKey="value"
                    stroke="none"
                    cornerRadius={4}
                    isAnimationActive={false}
                  >
                    {activeAssetCategories.map((_, index) => (
                      <Cell key={`cell-${index}`} fill={CHART_COLORS[index % CHART_COLORS.length]} />
                    ))}
                  </Pie>
                </PieChart>
              <div className="absolute inset-0 flex flex-col items-center justify-center text-center pointer-events-none">
                <span className="text-xs font-bold uppercase tracking-widest" style={{ color: '#4d463a' }}>{activeAssetCategories.length} categories</span>
                <span className="text-2xl font-bold mt-1" style={{ fontFamily: "'Newsreader', serif" }}>₹{fmtINRCompact(portfolioData.totalAssets)}</span>
              </div>
            </div>

            <div className="flex flex-wrap justify-center gap-y-4 gap-x-8 w-full max-w-lg" role="list" aria-label="Asset Categories Legend">
              {activeAssetCategories.map((cat, i) => (
                <motion.div variants={itemVariants} key={cat.label} className="flex items-center gap-2" role="listitem">
                  <div className="w-3 h-3 rounded-full" style={{ backgroundColor: CHART_COLORS[i % CHART_COLORS.length] }} aria-hidden="true"></div>
                  <span className="text-sm font-medium" style={{ color: '#4d463a' }}>{cat.label}</span>
                </motion.div>
              ))}
            </div>
          </motion.section>

          {/* WHAT YOU OWN (BENTO) */}
          <motion.section variants={containerVariants} initial="hidden" animate="show" aria-labelledby="what-you-own-heading">
            <h3 id="what-you-own-heading" className="text-2xl font-semibold mb-6" style={{ fontFamily: "'Newsreader', serif" }}>What You Own</h3>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4" role="list">
              {activeAssetCategories.map((cat) => {
                const Icon = CATEGORY_ICONS[cat.label] || FileText;
                return (
                  <motion.div
                    variants={itemVariants}
                    key={cat.label}
                    className="p-6 rounded-xl transition-colors duration-300 group hover:shadow-sm"
                    style={{ backgroundColor: '#fcf2eb', border: '1px solid rgba(208, 197, 181, 0.2)' }}
                    role="listitem"
                  >
                    <Icon className="mb-4 w-7 h-7" style={{ color: '#735b29' }} aria-hidden="true" />
                    <h4 className="font-bold text-sm mb-1" style={{ color: '#4d463a' }}>{cat.label}</h4>
                    <p className="text-2xl font-bold" style={{ fontFamily: "'Newsreader', serif", color: '#1f1b17' }}>
                      ₹{fmtINR(cat.value)}
                    </p>
                    <p className="text-[10px] font-medium uppercase tracking-widest mt-2" style={{ color: 'rgba(77, 70, 58, 0.6)' }}>
                      {cat.sourceLabel || "verified"}
                    </p>
                  </motion.div>
                );
              })}
            </div>
          </motion.section>
        </>
      ) : (
        <motion.section variants={containerVariants} initial="hidden" animate="show" aria-labelledby="asset-heading">
          <h3 id="asset-heading" className="text-2xl font-semibold mb-6" style={{ fontFamily: "'Newsreader', serif" }}>What You Own</h3>
          <EmptyState
            title="No Assets Found"
            message="Upload bank statements, demat statements, or investment proofs to track your assets."
            ctaText="Upload Documents"
            onAction={() => setUploadModalOpen(true)}
          />
        </motion.section>
      )}

      {/* WHAT YOU OWE */}
      <motion.section variants={containerVariants} initial="hidden" animate="show" aria-labelledby="what-you-owe-heading">
        <h3 id="what-you-owe-heading" className="text-2xl font-semibold mb-6" style={{ fontFamily: "'Newsreader', serif" }}>What You Owe</h3>
        {hasLiabilities ? (
          <div className="space-y-4" role="list">
            {portfolioData.liabilities.map((liability) => {
              const Icon = CATEGORY_ICONS[liability.label] || Home;
              return (
                <motion.div
                  variants={itemVariants}
                  key={liability.label}
                  className="flex items-center justify-between p-6 rounded-xl shadow-sm"
                  style={{ backgroundColor: '#f6ece6' }}
                  role="listitem"
                >
                  <div className="flex items-center gap-4">
                    <div className="w-12 h-12 rounded-full flex items-center justify-center shrink-0" style={{ backgroundColor: 'rgba(154, 69, 35, 0.1)' }} aria-hidden="true">
                      <Icon className="w-5 h-5" style={{ color: '#9a4523' }} />
                    </div>
                    <div>
                      <h4 className="font-bold" style={{ color: '#1f1b17' }}>{liability.label}</h4>
                      <p className="text-xs" style={{ color: '#4d463a' }}>{liability.provider} · {liability.sourceLabel}</p>
                    </div>
                  </div>
                  <span className="text-xl font-bold" style={{ fontFamily: "'Newsreader', serif", color: '#9a4523' }}>
                    ₹{fmtINR(liability.value)}
                  </span>
                </motion.div>
              );
            })}
          </div>
        ) : (
          <EmptyState
            title="No Liabilities Detected"
            message="No loans or credit cards found. Upload your sanction letters or statements to track them here."
            ctaText="Upload Documents"
            onAction={() => setUploadModalOpen(true)}
          />
        )}
      </motion.section>

      {/* INSURANCE */}
      <motion.section variants={containerVariants} initial="hidden" animate="show" aria-labelledby="insurance-heading">
        <h3 id="insurance-heading" className="text-2xl font-semibold mb-6" style={{ fontFamily: "'Newsreader', serif" }}>Insurance Coverage</h3>
        {hasInsurance ? (
          <div className="grid grid-cols-2 gap-4" role="list">
            {portfolioData.insurance.policies.map((ins) => {
              const Icon = CATEGORY_ICONS[ins.label] || Shield;
              const isExpired = ins.status === 'expired';
              // If expired → 🔴 red gradient; If active → 🟢 green gradient
              const bgGradient = isExpired
                ? 'linear-gradient(135deg, #ba1a1a 0%, #ffdad6 100%)'
                : 'linear-gradient(135deg, #44664b 0%, #91b696 100%)';

              const textColor = isExpired ? '#410002' : '#ffffff';

              return (
                <motion.div
                  variants={itemVariants}
                  key={ins.label}
                  className="p-6 rounded-xl relative overflow-hidden"
                  style={{ background: bgGradient, color: textColor }}
                  role="listitem"
                >
                  {/* Decorative background icon */}
                  <Icon className="absolute -right-4 -bottom-4 w-24 h-24 opacity-10" aria-hidden="true" />

                  <Icon className="mb-2 w-6 h-6" style={{ opacity: 0.9 }} aria-hidden="true" />
                  <h4 className="text-[11px] uppercase tracking-widest opacity-80 mb-1 font-bold">
                    {ins.label}
                  </h4>
                  <p className="text-2xl font-bold" style={{ fontFamily: "'Newsreader', serif" }}>
                    {fmtINRCompact(ins.sumAssured)}
                  </p>
                  <div className="mt-2 flex flex-col gap-0.5">
                    <p className="text-[10px] opacity-80 font-medium">{ins.provider || 'Provider'} {ins.label.includes("Life") ? "policy" : ""}</p>
                    {isExpired && (
                      <p className="text-[10px] font-bold px-1.5 py-0.5 rounded-sm inline-block w-fit mt-1 uppercase" style={{ backgroundColor: 'rgba(255,255,255,0.4)' }}>
                        Expired
                      </p>
                    )}
                  </div>
                </motion.div>
              );
            })}
          </div>
        ) : (
          <EmptyState
            title="No Insurance Found"
            message="Protect your future. Upload life or medical insurance policies to track premiums and renewals."
            ctaText="Upload Documents"
            onAction={() => setUploadModalOpen(true)}
          />
        )}
      </motion.section>

      {/* FOOTER */}
      <footer className="flex items-center justify-between py-10 border-t" style={{ borderColor: 'rgba(127, 118, 104, 0.1)' }} role="contentinfo">
        <span className="text-sm opacity-60 font-medium" style={{ color: '#4d463a' }}>Data extracted from {portfolioData.totalDocuments} document{portfolioData.totalDocuments !== 1 ? 's' : ''}</span>
        <button
          onClick={() => navigate('/app/data-edge', { state: { view: 'collections' } })}
          className="flex items-center gap-2 font-bold transition-opacity hover:opacity-70"
          style={{ color: '#735b29' }} aria-label="View all extracted documents">
          View all <ArrowRight className="w-4 h-4" aria-hidden="true" />
        </button>
      </footer>
    </motion.main>

      <UploadModal
        isOpen={uploadModalOpen}
        onClose={() => setUploadModalOpen(false)}
        onUploadComplete={() => {
          setLoading(true);
          loadValuation();
        }}
        onNavigate={(path) => {
          window.location.href = path;
        }}
      />

    </>
  );
}
