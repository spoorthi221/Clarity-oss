import { useState, useEffect, useCallback, Component, type ReactNode } from 'react';
import { useNavigate, useSearchParams, useLocation } from 'react-router';
import { motion } from 'motion/react';
import { OverviewView } from '../components/data-infrastructure/OverviewView';
import { CollectionsView } from '../components/data-infrastructure/CollectionsView';
import { TimelineView } from '../components/data-infrastructure/TimelineView';
import { ItemDetailView } from '../components/data-infrastructure/ItemDetailView';
import { AddItemView } from '../components/data-infrastructure/AddItemView';
import { SectionDetailView } from '../components/data-infrastructure/SectionDetailView';
import { UploadModal } from '../components/data-infrastructure/UploadModal';
import { VaultPinGate } from '../components/data-infrastructure/VaultPinGate';
import { useClarityAIContext } from '../contexts/ClarityAIContext';
import { getCurrentUser } from '../../lib/auth';
import {
  getVaultStats,
  getCollections,
  listDocuments,
  getDocument,
  deleteDocument,
  getVaultInsights,
  type VaultStats,
  type VaultCollection,
  type VaultDocument,
} from '../../lib/api';
import {
  Upload,
  LayoutGrid,
  AlertTriangle,
} from 'lucide-react';
import { HeroSkeleton, TextSkeleton, InlineRowSkeleton, CardSkeleton } from '../components/LoadingSkeleton';

// --- Error Boundary ---
interface ErrorBoundaryProps {
  children: ReactNode;
  fallbackLabel?: string;
}

interface ErrorBoundaryState {
  hasError: boolean;
}

class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  constructor(props: ErrorBoundaryProps) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError(): ErrorBoundaryState {
    return { hasError: true };
  }

  componentDidCatch(error: Error, info: React.ErrorInfo) {
    console.warn("ErrorBoundary caught:", error, info);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="flex flex-col items-center justify-center py-16 px-6">
          <AlertTriangle className="w-10 h-10 mb-3" style={{ color: '#C8A96F' }} />
          <h3 className="text-sm font-semibold mb-1" style={{ color: '#1C1917' }}>Something went wrong</h3>
          <p className="text-xs text-center max-w-[260px] mb-4" style={{ color: '#78716C' }}>
            {this.props.fallbackLabel || "An unexpected error occurred in this section."}
          </p>
          <button
            onClick={() => this.setState({ hasError: false })}
            className="px-4 py-2 rounded-lg text-white text-xs font-semibold hover:opacity-90 transition-opacity"
            style={{ background: 'linear-gradient(135deg, #C8A96F 0%, #B89A5E 100%)' }}
          >
            Try Again
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}

type ViewState = 'overview' | 'collections' | 'timeline' | 'item_detail' | 'add_item' | 'section_detail';

interface NetWorthData {
  netWorth: number;
  totalAssets: number;
  totalLiabilities: number;
  bankBalances: number;
  mutualFunds: number;
  stocks: number;
  fixedDeposits: number;
  otherAssets: number;
}

const TABS = [
  { key: 'overview' as const, label: 'Overview', icon: LayoutGrid },
];

export function DataEdge() {
  const [vaultUnlocked, setVaultUnlocked] = useState(() => {
    return !!sessionStorage.getItem("clarity_vault_token");
  });
  const [searchParams, setSearchParams] = useSearchParams();
  const currentView = (searchParams.get('view') as ViewState) || 'overview';

  const [activeSection, setActiveSection] = useState<string>('Essential Info');
  const [selectedDocId, setSelectedDocId] = useState<string | null>(null);
  const [selectedDocument, setSelectedDocument] = useState<VaultDocument | null>(null);

  const navigate = useNavigate();
  const location = useLocation();
  const { setContext } = useClarityAIContext();

  const [stats, setStats] = useState<VaultStats | null>(null);
  const [collections, setCollections] = useState<VaultCollection[]>([]);
  const [documents, setDocuments] = useState<VaultDocument[]>([]);
  const [netWorth, setNetWorth] = useState<NetWorthData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [uploadModalOpen, setUploadModalOpen] = useState(false);

  const refreshVaultData = useCallback(async () => {
    const user = getCurrentUser();
    if (!user?.id) {
      setStats(null);
      setCollections([]);
      setDocuments([]);
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const [statsResult, collectionsResult, docsResult, insightsResult] = await Promise.allSettled([
        getVaultStats(user.id),
        getCollections(user.id),
        listDocuments(user.id),
        getVaultInsights(user.id),
      ]);

      if (statsResult.status === 'fulfilled') {
        setStats(statsResult.value.stats);
      }

      if (collectionsResult.status === 'fulfilled') {
        setCollections(collectionsResult.value.collections || []);
      }

      if (docsResult.status === 'fulfilled') {
        setDocuments(docsResult.value.documents || []);
      }

      if (insightsResult.status === 'fulfilled') {
        setNetWorth(insightsResult.value?.netWorth || null);
      }

      const failures = [statsResult, collectionsResult, docsResult, insightsResult].filter(
        (r) => r.status === 'rejected'
      );
      if (failures.length === 4) {
        const firstErr = (failures[0] as PromiseRejectedResult).reason;
        setError(firstErr instanceof Error ? firstErr.message : 'Failed to load vault data');
      } else if (failures.length > 0) {
        console.warn('Some vault data requests failed:', failures.map((f) => (f as PromiseRejectedResult).reason));
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load vault data');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!vaultUnlocked) return;
    refreshVaultData();
  }, [refreshVaultData, vaultUnlocked]);

  useEffect(() => {
    const handleVaultLocked = () => {
      setVaultUnlocked(false);
      setUploadModalOpen(false);
    };

    window.addEventListener("clarity:vault-locked", handleVaultLocked);
    return () => window.removeEventListener("clarity:vault-locked", handleVaultLocked);
  }, []);

  const navTo = (view: ViewState) => {
    setSearchParams(prev => {
      const next = new URLSearchParams(prev);
      next.set('view', view);
      return next;
    });
    window.scrollTo(0, 0);
  };

  const handleNavigateToItemDetail = (id: string) => {
    const doc = documents.find((d) => d.id === id);
    setSelectedDocId(id);
    setSelectedDocument(doc || null);
    navTo('item_detail');
  };

  const fetchSelectedDocument = useCallback(async () => {
    if (!selectedDocId) return;
    const user = getCurrentUser();
    if (!user?.id) return;
    try {
      const res = await getDocument(user.id, selectedDocId);
      setSelectedDocument(res.document);
    } catch {
      setSelectedDocument(null);
    }
  }, [selectedDocId]);

  useEffect(() => {
    if (currentView === 'item_detail' && selectedDocId && !selectedDocument) {
      fetchSelectedDocument();
    }
  }, [currentView, selectedDocId, selectedDocument, fetchSelectedDocument]);

  const isMainView = ['overview', 'collections', 'timeline'].includes(currentView);
  const isTabView = TABS.some((t) => t.key === currentView);

  // Vault PIN Gate
  if (!vaultUnlocked) {
    return (
      <div style={{ color: '#1C1917', backgroundColor: '#FAF8F5' }}>
        <VaultPinGate onUnlocked={() => setVaultUnlocked(true)} />
      </div>
    );
  }

  return (
    <div style={{ color: '#1C1917', backgroundColor: '#FAF8F5' }}>
      {/* Tab bar — 3 tabs: Overview, Tax Planner, Intelligence */}
      {isTabView && (
        <div className="flex items-center justify-between mb-4">
          <div
            className="relative flex items-center gap-0.5 rounded-xl p-1"
            style={{ backgroundColor: '#F5F0E8' }}
          >
            {TABS.map((tab) => {
              const Icon = tab.icon;
              const active = currentView === tab.key;
              return (
                <button
                  key={tab.key}
                  className="relative flex items-center gap-1.5 py-2 px-3.5 rounded-lg text-xs font-medium transition-all z-10"
                  style={{ color: active ? '#C8A96F' : '#78716C' }}
                  onClick={() => navTo(tab.key)}
                >
                  {active && (
                    <motion.div
                      layoutId="vault-tab-indicator"
                      className="absolute inset-0 rounded-lg shadow-sm"
                      style={{ backgroundColor: '#FFFFFF', border: '1px solid #E8E0D4' }}
                      transition={{ type: 'spring', stiffness: 400, damping: 30 }}
                    />
                  )}
                  <Icon className="relative z-10 w-3.5 h-3.5" />
                  <span className="relative z-10 text-[11px] sm:text-xs">{tab.label}</span>
                </button>
              );
            })}
          </div>

          {currentView === 'overview' && (
            <motion.button
              whileHover={{ scale: 1.04 }}
              whileTap={{ scale: 0.96 }}
              className="flex items-center gap-2 h-8 px-3.5 rounded-lg text-xs font-semibold text-white hover:opacity-90 transition-all shadow-sm cursor-pointer"
              style={{ background: 'linear-gradient(135deg, #C8A96F 0%, #B89A5E 100%)' }}
              onClick={() => setUploadModalOpen(true)}
            >
              <Upload className="h-3.5 w-3.5" />
              Upload
            </motion.button>
          )}
        </div>
      )}

      {/* Content */}
      <div className="relative w-full">
        {loading && currentView === 'overview' && (
          <div className="max-w-[500px] mx-auto px-5 py-5 space-y-4">
            <HeroSkeleton />
            <CardSkeleton height="h-auto" className="p-4 space-y-2">
              <TextSkeleton height="h-2" className="w-24" />
              <TextSkeleton height="h-4" className="w-40" />
            </CardSkeleton>
            <div>
              <TextSkeleton height="h-5" className="w-20 mb-2" />
              <div className="grid grid-cols-2 gap-2.5">
                <InlineRowSkeleton />
                <InlineRowSkeleton />
                <InlineRowSkeleton />
                <InlineRowSkeleton />
              </div>
            </div>
          </div>
        )}
        {error && currentView === 'overview' && (
          <div className="px-5 py-4 text-sm" style={{ color: '#DC6B5A' }}>{error}</div>
        )}

        <div>
            {currentView === 'overview' && !loading && !error && (
              <ErrorBoundary fallbackLabel="Could not load the Overview. Please try again.">
                <OverviewView
                  onNavigateToCollections={() => navTo('collections')}
                  onOpenUpload={() => setUploadModalOpen(true)}
                  stats={stats}
                  collections={collections}
                  documents={documents}
                  netWorth={netWorth}
                />
              </ErrorBoundary>
            )}

            {currentView === 'collections' && !loading && (
              <ErrorBoundary fallbackLabel="Could not load Collections. Please try again.">
                <CollectionsView
                  collections={collections}
                  documents={documents}
                  onNavigateToItemDetail={handleNavigateToItemDetail}
                />
              </ErrorBoundary>
            )}

        </div>

        {currentView === 'item_detail' && (
          <ItemDetailView
            document={selectedDocument}
            documentId={selectedDocId}
            collectionName={selectedDocument?.collectionId ? collections.find((c) => c.id === selectedDocument.collectionId)?.name : undefined}
            onBack={() => {
              setSelectedDocId(null);
              setSelectedDocument(null);
              navTo('collections');
            }}
            onDeleteDocument={async (docId) => {
              const user = getCurrentUser();
              if (!user?.id) return;
              await deleteDocument(user.id, docId);
              setSelectedDocId(null);
              setSelectedDocument(null);
              await refreshVaultData();
            }}
            onNavigateToSection={(section) => {
              if (section === 'clarity-ai') {
                if (selectedDocument) {
                  setContext({
                    pageType: 'document',
                    documentId: selectedDocId || undefined,
                    documentType: selectedDocument.documentType,
                    extractedData: selectedDocument.structuredData as Record<string, unknown> | undefined,
                    documentName: selectedDocument.fileName || selectedDocument.summary || undefined,
                  });
                }
                  const viewTitles: Record<string, string> = {
                    overview: "Document Vault",
                    collections: "Collections",
                    item_detail: "Document Details",
                    timeline: "Timeline",
                  };
                  const currentViewStr = currentView as string;
                  navigate('/app/ai-chat', {
                    state: {
                      breadcrumbPrefix: [
                        { title: 'Document Vault', path: '/app/data-edge' },
                        ...(currentViewStr !== 'overview' ? [{ title: "Document Details", path: `/app/data-edge?view=${currentViewStr}` }] : [])
                      ]
                    }
                  });
                return;
              }
              const titleMap: Record<string, string> = {
                essential: 'Essential Info',
                key_details: 'Key Details',
                documents: 'File',
              };
              setActiveSection(titleMap[section] ?? 'Section Detail');
              navTo('section_detail');
            }}
          />
        )}

        {currentView === 'add_item' && (
          <AddItemView
            onBack={() => navTo('collections')}
            onSave={() => {
              refreshVaultData();
              navTo('collections');
            }}
            onOpenUploadModal={() => setUploadModalOpen(true)}
          />
        )}

        {currentView === 'section_detail' && (
          <SectionDetailView
            document={selectedDocument}
            sectionTitle={activeSection}
            onBack={() => navTo('item_detail')}
            onEditItemInfo={() => navTo('add_item')}
          />
        )}
      </div>

      {/* Upload modal */}
      <UploadModal
        isOpen={uploadModalOpen}
        onClose={() => setUploadModalOpen(false)}
        onUploadComplete={() => {
          refreshVaultData();
        }}
        onNavigate={(path) => {
          window.location.href = path;
        }}
      />

    </div>
  );
}
