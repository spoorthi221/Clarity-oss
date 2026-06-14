// frontend/src/app/contexts/ClarityAIContext.tsx
import { createContext, useContext, useState, useCallback, type ReactNode } from 'react';

export interface ClarityAIPageContext {
  pageType: 'home' | 'markets' | 'vault' | 'document' | 'workbench' | 'tax' | 'research';
  documentId?: string;
  documentType?: string;
  extractedData?: Record<string, unknown>;
  documentName?: string;
}

interface ClarityAIContextValue {
  context: ClarityAIPageContext;
  setContext: (ctx: ClarityAIPageContext) => void;
}

const defaultContext: ClarityAIPageContext = { pageType: 'home' };

const ClarityAICtx = createContext<ClarityAIContextValue>({
  context: defaultContext,
  setContext: () => {},
});

export function ClarityAIContextProvider({ children }: { children: ReactNode }) {
  const [context, setContextState] = useState<ClarityAIPageContext>(defaultContext);

  const setContext = useCallback((ctx: ClarityAIPageContext) => {
    setContextState(ctx);
  }, []);

  return (
    <ClarityAICtx.Provider value={{ context, setContext }}>
      {children}
    </ClarityAICtx.Provider>
  );
}

export function useClarityAIContext() {
  return useContext(ClarityAICtx);
}
