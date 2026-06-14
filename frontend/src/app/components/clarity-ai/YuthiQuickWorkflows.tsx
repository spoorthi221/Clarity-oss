import { motion } from 'motion/react';
import {
  Search,
  Calendar,
  Target,
  Receipt,
  PieChart,
  Users,
  Trash2,
  Tag,
  GitCompareArrows,
  FileUp,
  ShieldAlert,
  Sparkles,
} from 'lucide-react';

interface Workflow {
  id: string;
  icon: typeof Search;
  label: string;
  description: string;
  prompt: string;
  color: string;
}

const WORKFLOWS: Workflow[] = [
  {
    id: 'review',
    icon: Sparkles,
    label: 'Review Finances',
    description: 'Full financial health check',
    prompt: 'Review my finances and tell me how I\'m doing overall',
    color: 'text-primary',
  },
  {
    id: 'anomalies',
    icon: ShieldAlert,
    label: 'Find Issues',
    description: 'Detect mismatches & errors',
    prompt: 'Find any issues or anomalies in my documents',
    color: 'text-warn',
  },
  {
    id: 'itr',
    icon: Receipt,
    label: 'ITR Readiness',
    description: 'Check filing readiness',
    prompt: 'Am I ready to file my ITR? Show me which schedules are ready',
    color: 'text-blue-400',
  },
  {
    id: 'goals',
    icon: Target,
    label: 'Goal Progress',
    description: '80C, insurance, emergency fund',
    prompt: 'Show me my progress toward financial goals',
    color: 'text-violet-400',
  },
  {
    id: 'calendar',
    icon: Calendar,
    label: 'Calendar',
    description: 'Upcoming deadlines & dates',
    prompt: 'Show me my financial calendar with all upcoming dates',
    color: 'text-cyan-400',
  },
  {
    id: 'expenses',
    icon: PieChart,
    label: 'Expenses',
    description: 'Spending breakdown',
    prompt: 'Categorize my expenses and show where my money is going',
    color: 'text-pink-400',
  },
  {
    id: 'upload',
    icon: FileUp,
    label: 'What to Upload',
    description: 'Prioritized suggestions',
    prompt: 'What documents should I upload next for maximum impact?',
    color: 'text-primary',
  },
  {
    id: 'compare',
    icon: GitCompareArrows,
    label: 'Compare Years',
    description: 'Year-over-year analysis',
    prompt: 'Compare my finances from FY 2023-24 vs FY 2024-25',
    color: 'text-amber-400',
  },
  {
    id: 'family',
    icon: Users,
    label: 'Family View',
    description: 'Aggregate family finances',
    prompt: 'Show me a family-wide view of our finances',
    color: 'text-teal-400',
  },
  {
    id: 'delete',
    icon: Trash2,
    label: 'Delete Document',
    description: 'Remove a document',
    prompt: 'I want to delete a document from my vault',
    color: 'text-loss',
  },
  {
    id: 'tag',
    icon: Tag,
    label: 'Tag & Organize',
    description: 'Tag or move documents',
    prompt: 'Help me organize and tag my documents',
    color: 'text-muted-foreground',
  },
  {
    id: 'search',
    icon: Search,
    label: 'Search Docs',
    description: 'Find specific content',
    prompt: 'Search my documents for ',
    color: 'text-muted-foreground',
  },
];

interface YuthiQuickWorkflowsProps {
  onSelectWorkflow: (prompt: string) => void;
  compact?: boolean;
}

export function YuthiQuickWorkflows({ onSelectWorkflow, compact = false }: YuthiQuickWorkflowsProps) {
  const displayed = compact ? WORKFLOWS.slice(0, 6) : WORKFLOWS;

  return (
    <div className="px-2">
      <p className="text-[10px] font-semibold text-muted-foreground uppercase tracking-widest mb-3 px-1">
        Quick workflows
      </p>
      <div className={`grid ${compact ? 'grid-cols-3' : 'grid-cols-3'} gap-2`}>
        {displayed.map((wf, i) => {
          const Icon = wf.icon;
          return (
            <motion.button
              key={wf.id}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.3, delay: 0.05 * i, ease: [0.16, 1, 0.3, 1] }}
              whileHover={{ y: -2, scale: 1.02 }}
              whileTap={{ scale: 0.97 }}
              onClick={() => onSelectWorkflow(wf.prompt)}
              className="flex flex-col items-center gap-1.5 p-3 rounded-xl bg-card border border-card-border hover:border-border-hover hover:bg-surface-2 transition-colors text-center"
            >
              <div className="w-8 h-8 rounded-lg bg-surface-2 border border-border flex items-center justify-center">
                <Icon className={`w-4 h-4 ${wf.color}`} />
              </div>
              <p className="text-[11px] font-medium text-foreground leading-tight break-words">{wf.label}</p>
              {!compact && (
                <p className="text-[10px] text-muted-foreground leading-tight line-clamp-2">{wf.description}</p>
              )}
            </motion.button>
          );
        })}
      </div>
    </div>
  );
}
