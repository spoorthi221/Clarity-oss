import {
  FileSearch,
  Table2,
  Calculator,
  Presentation,
  PieChart,
  Clock,
  ChevronRight,
  type LucideIcon,
} from "lucide-react";
import type { WorkflowDefinition } from "../../../lib/api";

const ICON_MAP: Record<string, LucideIcon> = {
  FileSearch,
  Table2,
  Calculator,
  Presentation,
  PieChart,
};

function getColors(id: string): { border: string; iconBg: string; iconColor: string } {
  if (id.includes("research") || id.includes("report"))
    return { border: "#6B8F71", iconBg: "rgba(107,143,113,0.1)", iconColor: "#6B8F71" };
  if (id.includes("spreadsheet") || id.includes("financial") || id.includes("model"))
    return { border: "#C8A96F", iconBg: "rgba(200,169,111,0.1)", iconColor: "#C8A96F" };
  if (id.includes("deal") || id.includes("portfolio") || id.includes("presentation"))
    return { border: "#B85C38", iconBg: "rgba(184,92,56,0.1)", iconColor: "#B85C38" };
  return { border: "#C8A96F", iconBg: "rgba(200,169,111,0.1)", iconColor: "#C8A96F" };
}

interface WorkflowCardProps {
  workflow: WorkflowDefinition;
  onSelect: (id: string) => void;
}

export function WorkflowCard({ workflow, onSelect }: WorkflowCardProps) {
  const Icon = ICON_MAP[workflow.icon] || FileSearch;
  const isDisabled = workflow.status === "coming_soon";
  const colors = getColors(workflow.id);

  return (
    <button
      type="button"
      disabled={isDisabled}
      onClick={() => onSelect(workflow.id)}
      className={`w-full text-left flex items-center gap-4 p-4 rounded-xl shadow-sm transition-all group ${
        isDisabled
          ? "opacity-50 cursor-not-allowed"
          : "hover:shadow-md cursor-pointer"
      }`}
      style={{
        backgroundColor: '#FFFFFF',
        borderWidth: '1px',
        borderStyle: 'solid',
        borderColor: '#E8E0D4',
        borderLeftWidth: 4,
        borderLeftColor: colors.border,
      }}
    >
      <div
        className="w-12 h-12 rounded-lg flex items-center justify-center shrink-0"
        style={{ backgroundColor: colors.iconBg }}
      >
        <Icon className="w-6 h-6" style={{ color: colors.iconColor }} />
      </div>

      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2 mb-0.5">
          <h3 className="text-sm font-bold" style={{ color: '#1C1917' }}>
            {workflow.title}
          </h3>
          {workflow.status === "beta" && (
            <span
              className="px-1.5 py-0.5 rounded text-[9px] font-bold uppercase tracking-wider"
              style={{ backgroundColor: 'rgba(184,92,56,0.08)', color: '#B85C38' }}
            >
              BETA
            </span>
          )}
        </div>
        <p className="text-xs leading-relaxed line-clamp-2 mb-2" style={{ color: '#78716C' }}>
          {workflow.short_description}
        </p>
        <div className="flex gap-2">
          <span
            className="flex items-center gap-1 text-[10px] px-2 py-0.5 rounded"
            style={{ backgroundColor: '#F8F7F6', border: '1px solid #E8E0D4', color: '#78716C' }}
          >
            <Clock className="w-3 h-3" />
            {workflow.estimated_duration}
          </span>
          <span
            className="text-[10px] px-2 py-0.5 rounded"
            style={{ backgroundColor: '#F8F7F6', border: '1px solid #E8E0D4', color: '#78716C' }}
          >
            {workflow.output_formats.map((f) => f.toUpperCase()).join(" · ")}
          </span>
        </div>
      </div>

      {!isDisabled && (
        <ChevronRight
          className="w-5 h-5 shrink-0 transition-colors"
          style={{ color: '#D4D4D4' }}
        />
      )}
    </button>
  );
}
