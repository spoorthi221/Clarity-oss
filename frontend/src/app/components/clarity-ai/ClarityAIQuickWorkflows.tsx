import { useState, useEffect, type MouseEvent } from 'react';
import { motion } from 'motion/react';
import { MessageCircle } from 'lucide-react';
import { fetchContextualPrompts, type ContextualPrompt } from '../../../lib/api';
import type { ClarityAIPageContext } from '../../contexts/ClarityAIContext';

const FALLBACK_PROMPTS: ContextualPrompt[] = [
  { label: "What's my total TDS this year?", query: "What's my total TDS this year?" },
  { label: 'Summarize my insurance coverage', query: 'Summarize my insurance coverage' },
  { label: 'Am I ready to file ITR?', query: 'Am I ready to file my ITR? What documents are missing?' },
  { label: 'Review my finances', query: "Review my finances and tell me how I'm doing overall" },
];

interface ClarityAIQuickWorkflowsProps {
  onSelectWorkflow: (prompt: string) => void;
  compact?: boolean;
  context?: ClarityAIPageContext;
  onGreetingLoaded?: (greeting: string) => void;
  onFocusInput?: () => void;
}

export function ClarityAIQuickWorkflows({
  onSelectWorkflow,
  compact,
  context,
  onGreetingLoaded,
  onFocusInput,
}: ClarityAIQuickWorkflowsProps) {
  const [prompts, setPrompts] = useState<ContextualPrompt[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);

    const timeoutId = setTimeout(() => {
      if (!cancelled) {
        setPrompts(FALLBACK_PROMPTS);
        setLoading(false);
      }
    }, 3000);

    fetchContextualPrompts({
      page_type: context?.pageType || 'home',
      document_type: context?.documentType,
      document_name: context?.documentName,
      extracted_data: context?.extractedData,
    })
      .then((result) => {
        if (cancelled) return;
        clearTimeout(timeoutId);
        setPrompts(result.prompts);
        if (result.greeting) {
          onGreetingLoaded?.(result.greeting);
        }
        setLoading(false);
      })
      .catch(() => {
        if (cancelled) return;
        clearTimeout(timeoutId);
        setPrompts(FALLBACK_PROMPTS);
        setLoading(false);
      });

    return () => {
      cancelled = true;
      clearTimeout(timeoutId);
    };
  }, [context?.pageType, context?.documentId, context?.documentType]);

  if (loading) {
    if (compact) {
      return (
        <div className="overflow-x-auto pb-2 -mx-2 px-2" style={{ scrollbarWidth: 'none' }}>
          <div className="flex gap-2.5 w-max">
            {Array.from({ length: 4 }).map((_, i) => (
              <div
                key={i}
                className="shrink-0 h-10 rounded-full animate-pulse"
                style={{
                  width: `${100 + i * 20}px`,
                  backgroundColor: '#F5F0E8',
                }}
              />
            ))}
          </div>
        </div>
      );
    }
    return (
      <div className="px-6 py-4 space-y-3">
        {Array.from({ length: 4 }).map((_, i) => (
          <div
            key={i}
            className="h-12 rounded-xl animate-pulse"
            style={{ backgroundColor: '#F5F0E8' }}
          />
        ))}
      </div>
    );
  }

  const pillStyle = {
    backgroundColor: '#FAF8F5',
    border: '1px solid #E8E0D4',
  } as const;

  const pillHover = {
    onMouseEnter: (e: MouseEvent<HTMLElement>) => {
      (e.currentTarget as HTMLElement).style.backgroundColor = '#F5F0E8';
      (e.currentTarget as HTMLElement).style.borderColor = 'rgba(200,169,111,0.4)';
    },
    onMouseLeave: (e: MouseEvent<HTMLElement>) => {
      (e.currentTarget as HTMLElement).style.backgroundColor = '#FAF8F5';
      (e.currentTarget as HTMLElement).style.borderColor = '#E8E0D4';
    },
  };

  if (compact) {
    return (
      <div className="overflow-x-auto pb-2 -mx-2 px-2" style={{ scrollbarWidth: 'none' }}>
        <div className="flex gap-2.5 w-max">
          {prompts.map((p, i) => (
            <motion.button
              key={`${p.label}-${i}`}
              initial={{ opacity: 0, x: 12 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ duration: 0.25, delay: 0.04 * i }}
              whileTap={{ scale: 0.96 }}
              onClick={() => onSelectWorkflow(p.query)}
              className="shrink-0 px-4 py-2.5 rounded-full text-sm whitespace-nowrap transition-colors cursor-pointer"
              style={pillStyle}
              {...pillHover}
            >
              {p.label}
            </motion.button>
          ))}
          {onFocusInput && (
            <motion.button
              initial={{ opacity: 0, x: 12 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ duration: 0.25, delay: 0.04 * prompts.length }}
              whileTap={{ scale: 0.96 }}
              onClick={() => onFocusInput()}
              className="shrink-0 px-4 py-2.5 rounded-full text-sm whitespace-nowrap transition-colors cursor-pointer flex items-center gap-1.5"
              style={{
                backgroundColor: 'transparent',
                border: '1px dashed #D6D3D1',
              }}
              onMouseEnter={(e) => {
                (e.currentTarget as HTMLElement).style.backgroundColor = '#FAF8F5';
                (e.currentTarget as HTMLElement).style.borderColor = 'rgba(200,169,111,0.3)';
              }}
              onMouseLeave={(e) => {
                (e.currentTarget as HTMLElement).style.backgroundColor = 'transparent';
                (e.currentTarget as HTMLElement).style.borderColor = '#D6D3D1';
              }}
            >
              <MessageCircle className="w-3.5 h-3.5 shrink-0" style={{ color: '#78716C' }} />
              Something else
            </motion.button>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="px-6 py-2">
      <p className="text-sm font-medium mb-4" style={{ color: '#78716C' }}>
        What would you like to do?
      </p>

      <div className="space-y-2.5">
        {prompts.slice(0, 4).map((p, i) => (
          <motion.button
            key={`${p.label}-${i}`}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.25, delay: 0.06 * i }}
            whileTap={{ scale: 0.98 }}
            onClick={() => onSelectWorkflow(p.query)}
            className="w-full flex items-center gap-3 px-4 py-3 rounded-xl text-left transition-all cursor-pointer"
            style={pillStyle}
            {...pillHover}
          >
            <span
              className="shrink-0 w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold"
              style={{
                background: 'linear-gradient(135deg, #C8A96F, #B89A5E)',
                color: '#FFFFFF',
              }}
            >
              {i + 1}
            </span>
            <span className="text-sm" style={{ color: '#44403C' }}>
              {p.label}
            </span>
          </motion.button>
        ))}

        <motion.button
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.25, delay: 0.06 * 4 }}
          whileTap={{ scale: 0.98 }}
          onClick={() => onFocusInput?.()}
          className="w-full flex items-center gap-3 px-4 py-3 rounded-xl text-left transition-all cursor-pointer"
          style={{
            backgroundColor: 'transparent',
            border: '1px dashed #D6D3D1',
          }}
          onMouseEnter={(e) => {
            (e.currentTarget as HTMLElement).style.backgroundColor = '#FAF8F5';
            (e.currentTarget as HTMLElement).style.borderColor = 'rgba(200,169,111,0.3)';
          }}
          onMouseLeave={(e) => {
            (e.currentTarget as HTMLElement).style.backgroundColor = 'transparent';
            (e.currentTarget as HTMLElement).style.borderColor = '#D6D3D1';
          }}
        >
          <span
            className="shrink-0 w-6 h-6 rounded-full flex items-center justify-center"
            style={{ backgroundColor: '#F5F0E8' }}
          >
            <MessageCircle className="w-3 h-3" style={{ color: '#78716C' }} />
          </span>
          <span className="text-sm" style={{ color: '#78716C' }}>
            Something else...
          </span>
        </motion.button>
      </div>
    </div>
  );
}
