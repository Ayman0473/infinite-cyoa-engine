import { Bell, LogOut, Plus, Search, User as UserIcon } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { useAuthStore } from "@/store/authStore";
import { useUiStore } from "@/store/uiStore";

export function TopBar() {
  const navigate = useNavigate();
  const { user, logout } = useAuthStore();
  const { globalSearchQuery, setGlobalSearchQuery } = useUiStore();

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  return (
    <header className="flex h-14 shrink-0 items-center justify-between gap-4 border-b border-border bg-surface/80 px-5 backdrop-blur-md">
      <div className="relative flex max-w-md flex-1 items-center">
        <Search className="pointer-events-none absolute left-3 h-4 w-4 text-muted" />
        <Input
          type="search"
          value={globalSearchQuery}
          onChange={(e) => setGlobalSearchQuery(e.target.value)}
          placeholder="Search concepts, documents, or relationships..."
          aria-label="Global search"
          className="bg-background/70 pl-9 text-xs"
        />
      </div>

      <div className="flex items-center gap-2.5">
        <Button
          size="sm"
          onClick={() => navigate("/documents")}
          title="Add document or note"
        >
          <Plus className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">Quick Add</span>
        </Button>

        <button
          type="button"
          aria-label="Notifications"
          className="relative rounded-lg border border-border bg-background/60 p-2 text-muted transition-colors hover:bg-surface-elevated hover:text-foreground"
        >
          <Bell className="h-4 w-4" />
        </button>

        <div className="flex items-center gap-2 rounded-lg border border-border bg-background/60 px-2.5 py-1.5">
          <div className="flex h-6 w-6 items-center justify-center rounded-full bg-accent/20 text-indigo-300">
            <UserIcon className="h-3.5 w-3.5" />
          </div>
          <div className="hidden flex-col text-left leading-tight md:flex">
            <span className="text-xs font-medium text-foreground">
              {user?.full_name || "Researcher"}
            </span>
            <span className="text-[10px] text-muted">{user?.email}</span>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            title="Sign out"
            aria-label="Sign out"
            className="ml-1 rounded p-1 text-muted transition-colors hover:bg-surface-elevated hover:text-accent-rose"
          >
            <LogOut className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </header>
  );
}
