import { useState, useEffect, useCallback } from "react";
import { WorkbenchHub } from "../components/workbench/WorkbenchHub";
import { WorkflowDetailView } from "../components/workbench/WorkflowDetailView";
import { WorkflowExecutionView } from "../components/workbench/WorkflowExecutionView";
import ResearchHub from "../components/research/ResearchHub";
import StockProfile from "../components/research/StockProfile";
import {
  fetchWorkflows,
  fetchWorkflow,
  startWorkflowSession,
  listWorkflowSessions,
  type WorkflowDefinition,
  type WorkflowSession,
} from "../../lib/api";
import { getCurrentUser } from "../../lib/auth";

type View = "hub" | "detail" | "execution" | "research" | "stock-profile";

export function Workbench() {
  const [view, setView] = useState<View>("hub");
  const [workflows, setWorkflows] = useState<WorkflowDefinition[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedWorkflow, setSelectedWorkflow] = useState<WorkflowDefinition | null>(null);
  const [activeSession, setActiveSession] = useState<WorkflowSession | null>(null);
  const [starting, setStarting] = useState(false);
  const [completedSessions, setCompletedSessions] = useState<WorkflowSession[]>([]);

  // Research state
  const [selectedSymbol, setSelectedSymbol] = useState("");
  const [selectedName, setSelectedName] = useState("");

  const loadWorkflows = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchWorkflows();
      setWorkflows(res.workflows);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load workflows");
    } finally {
      setLoading(false);
    }
  }, []);

  const loadSessions = useCallback(async () => {
    const user = getCurrentUser();
    if (!user?.id) return;
    try {
      const sessions = await listWorkflowSessions(user.id);
      setCompletedSessions(sessions.filter((s) => s.status === "completed"));
      // If there's an in-progress session and we're not already viewing one, restore it
      const inProgress = sessions.find(
        (s) => s.status === "running" || s.status === "awaiting_input" || s.status === "created",
      );
      if (inProgress && !activeSession) {
        setActiveSession(inProgress);
      }
    } catch {
      // non-critical — silently ignore
    }
  }, [activeSession]);

  useEffect(() => {
    loadWorkflows();
    loadSessions();
  }, [loadWorkflows, loadSessions]);

  const handleSelectWorkflow = async (id: string) => {
    // Special case: stock research card
    if (id === "__stock_research__") {
      setView("research");
      window.scrollTo(0, 0);
      return;
    }

    const cached = workflows.find((w) => w.id === id);
    if (cached) {
      setSelectedWorkflow(cached);
      setView("detail");
      window.scrollTo(0, 0);
      return;
    }
    try {
      const wf = await fetchWorkflow(id);
      setSelectedWorkflow(wf);
      setView("detail");
      window.scrollTo(0, 0);
    } catch {
      setError("Could not load workflow details");
    }
  };

  const handleStartWorkflow = async (workflowId: string) => {
    setError(null);
    const user = getCurrentUser();
    const userId = user?.id ?? "guest";
    setStarting(true);
    try {
      const res = await startWorkflowSession(userId, workflowId);
      setActiveSession(res.session);
      setView("execution");
      window.scrollTo(0, 0);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to start session");
    } finally {
      setStarting(false);
    }
  };

  const handleContinueSession = (session: WorkflowSession) => {
    // Find matching workflow definition
    const wf = workflows.find((w) => w.id === session.workflow_id);
    if (wf) {
      setSelectedWorkflow(wf);
      setActiveSession(session);
      setView("execution");
      window.scrollTo(0, 0);
    }
  };

  const handleSelectStock = (symbol: string, name: string) => {
    setSelectedSymbol(symbol);
    setSelectedName(name);
    setView("stock-profile");
    window.scrollTo(0, 0);
  };

  const goToHub = () => {
    setError(null);
    setSelectedWorkflow(null);
    setActiveSession(null);
    setView("hub");
    window.scrollTo(0, 0);
    loadSessions();
  };

  return (
    <div className="min-h-[60vh]">
      {view === "hub" && (
        <WorkbenchHub
          workflows={workflows}
          loading={loading}
          error={error}
          onSelectWorkflow={handleSelectWorkflow}
          onRetry={loadWorkflows}
          activeSession={activeSession}
          completedSessions={completedSessions}
          onContinueSession={handleContinueSession}
        />
      )}

      {view === "detail" && selectedWorkflow && (
        <WorkflowDetailView
          workflow={selectedWorkflow}
          error={error}
          starting={starting}
          onClearError={() => setError(null)}
          onBack={goToHub}
          onStartWorkflow={handleStartWorkflow}
        />
      )}

      {view === "execution" && selectedWorkflow && activeSession && (
        <WorkflowExecutionView
          workflow={selectedWorkflow}
          session={activeSession}
          onBack={() => {
            setActiveSession(null);
            setView("detail");
            window.scrollTo(0, 0);
          }}
          onSessionUpdate={setActiveSession}
        />
      )}

      {view === "research" && (
        <ResearchHub
          onSelectStock={handleSelectStock}
          onStartWorkflow={(wfId) => handleSelectWorkflow(wfId)}
          onBack={goToHub}
        />
      )}

      {view === "stock-profile" && (
        <StockProfile
          symbol={selectedSymbol}
          companyName={selectedName}
          onBack={() => {
            setView("research");
            window.scrollTo(0, 0);
          }}
        />
      )}
    </div>
  );
}
