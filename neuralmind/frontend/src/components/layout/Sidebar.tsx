import {
  Compass,
  FileText,
  LayoutDashboard,
  MessageSquare,
  Network,
  PanelLeftClose,
  PanelLeftOpen,
  Settings,
  StickyNote,
} from "lucide-react";
import { NavLink } from "react-router-dom";
import { cn } from "@/lib/utils";
import { useUiStore } from "@/store/uiStore";

const navItems = [
  { label: "Dashboard", to: "/", icon: LayoutDashboard },
  { label: "Knowledge Graph", to: "/graph", icon: Network },
  { label: "Documents", to: "/documents", icon: FileText },
  { label: "Notes", to: "/notes", icon: StickyNote },
  { label: "AI Assistant", to: "/assistant", icon: MessageSquare },
  { label: "Discovery", to: "/discovery", icon: Compass },
  { label: "Settings", to: "/settings", icon: Settings },
] as const;

export function Sidebar() {
  const { sidebarCollapsed, toggleSidebar } = useUiStore();

  return (
    <aside
      className={cn(
        "flex h-full flex-col border-r border-border bg-surface transition-all duration-200",
        sidebarCollapsed ? "w-16" : "w-60"
      )}
    >
      <div className="flex h-14 items-center justify-between border-b border-border px-3.5">
        <div className="flex items-center gap-2.5 overflow-hidden">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-accent/40 bg-accent/15 text-indigo-300">
            <Network className="h-4 w-4" />
          </div>
          {!sidebarCollapsed && (
            <div className="flex flex-col leading-tight">
              <span className="text-sm font-semibold tracking-tight text-foreground">
                NeuralMind
              </span>
              <span className="font-mono text-[10px] uppercase tracking-wider text-muted">
                Knowledge Graph
              </span>
            </div>
          )}
        </div>
        <button
          type="button"
          onClick={toggleSidebar}
          aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
          className="rounded-md p-1.5 text-muted transition-colors hover:bg-surface-elevated hover:text-foreground"
        >
          {sidebarCollapsed ? (
            <PanelLeftOpen className="h-4 w-4" />
          ) : (
            <PanelLeftClose className="h-4 w-4" />
          )}
        </button>
      </div>

      <nav className="flex-1 space-y-1 p-2.5" aria-label="Main navigation">
        {navItems.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === "/"}
              title={sidebarCollapsed ? item.label : undefined}
              className={({ isActive }) =>
                cn(
                  "flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                  isActive
                    ? "border border-accent/30 bg-accent/15 text-foreground"
                    : "border border-transparent text-muted hover:bg-surface-elevated hover:text-foreground",
                  sidebarCollapsed && "justify-center px-0"
                )
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              {!sidebarCollapsed && <span>{item.label}</span>}
            </NavLink>
          );
        })}
      </nav>

      {!sidebarCollapsed && (
        <div className="border-t border-border p-3">
          <div className="rounded-lg border border-border bg-background/70 p-2.5">
            <div className="flex items-center justify-between text-[11px] text-muted">
              <span>Pipeline Status</span>
              <span className="inline-flex items-center gap-1 text-emerald-400">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                Ready
              </span>
            </div>
            <p className="mt-1 text-[11px] text-muted/80">
              Grounded retrieval &amp; graph indexing active.
            </p>
          </div>
        </div>
      )}
    </aside>
  );
}
