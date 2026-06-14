import { useLocation, useNavigate } from "react-router";
import { X, Home, Sun, Database, Hammer, Sparkles, UserCircle, Settings } from "lucide-react";

interface MenuDrawerProps {
  isOpen: boolean;
  onClose: () => void;
}

export function MenuDrawer({ isOpen, onClose }: MenuDrawerProps) {
  const location = useLocation();
  const navigate = useNavigate();

  const menuItems = [
    { path: "/app", label: "Portfolio Home", icon: Home },
    { path: "/app/morning-brief", label: "Morning Brief", icon: Sun },
    { path: "/app/data-edge", label: "Data Edge", icon: Database },
    { path: "/app/workbench", label: "Workbench", icon: Hammer },
    { path: "/app/ai-chat", label: "AI Chat", icon: Sparkles },
    { path: "/app/profile", label: "My Profile", icon: UserCircle },
    { path: "/app/settings", label: "Settings", icon: Settings },
  ];

  if (!isOpen) return null;

  return (
    <>
      {/* Backdrop */}
      <div
        className="fixed inset-0 bg-black/80 backdrop-blur-sm z-50 transition-opacity"
        onClick={onClose}
      />

      {/* Drawer */}
      <div className="fixed top-0 left-0 h-full w-80 max-w-[85vw] bg-card/95 backdrop-blur-2xl border-r border-card-border z-50 shadow-2xl">
        <div className="flex flex-col h-full">
          {/* Header */}
          <div className="p-6 flex items-center justify-between border-b border-card-border">
            <div>
              <h2 className="text-xl font-semibold text-foreground flex items-center gap-2">
                <Sparkles className="w-5 h-5 text-primary" />
                Clarity
              </h2>
              <p className="text-sm text-muted-foreground">Market Intelligence</p>
            </div>
            <button
              onClick={onClose}
              className="w-10 h-10 flex items-center justify-center bg-card border border-card-border rounded-full shadow-lg hover:shadow-primary/20 hover:border-primary/30 transition-all"
            >
              <X className="w-5 h-5 text-foreground" />
            </button>
          </div>

          {/* Menu Items */}
          <nav className="flex-1 overflow-y-auto p-4">
            <div className="space-y-2">
              {menuItems.map((item) => {
                const Icon = item.icon;
                const isActive = location.pathname === item.path;

                return (
                  <button
                    key={item.path}
                    onClick={() => {
                      navigate(item.path);
                      onClose();
                    }}
                    className={`w-full flex items-center gap-3 px-4 py-3 rounded-2xl transition-all text-left ${
                      isActive
                        ? "bg-primary/20 border border-primary/30 text-primary shadow-lg"
                        : "hover:bg-card/50 hover:border hover:border-card-border text-foreground"
                    }`}
                    style={isActive ? {
                      boxShadow: '0 0 20px rgba(16, 185, 129, 0.2)'
                    } : {}}
                  >
                    <Icon className="w-5 h-5" />
                    <span className="font-medium">{item.label}</span>
                  </button>
                );
              })}
            </div>
          </nav>

          {/* Footer */}
          <div className="p-6 border-t border-card-border">
            <div className="text-center">
              <p className="text-sm font-semibold text-foreground mb-1">
                Clarity v2.0
              </p>
              <p className="text-xs text-muted-foreground">Powered by AI & Real-time Data</p>
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
