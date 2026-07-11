import { Link, NavLink } from "react-router-dom";
import { useTheme } from "../lib/ThemeProvider";
import { Button } from "../components/ui/button";
import UserMenu from "../components/layout/UserMenu";
import { LayoutGrid, BarChart3, Settings, Activity, Sun, Moon } from "lucide-react";
import { cn } from "../lib/cn";

const navLink = ({ isActive }) =>
  cn(
    "flex items-center gap-2 px-3 py-2 rounded-lg text-sm font-medium transition-all",
    isActive
      ? "bg-primary/12 text-primary shadow-sm"
      : "text-muted-foreground hover:text-foreground hover:bg-muted/60"
  );

export default function V2Shell({ children, minimal = false, fullBleed = false }) {
  const { toggle, isDark } = useTheme();

  if (minimal) {
    return (
      <div className="min-h-screen flex flex-col">
        <div className="absolute top-4 right-4 z-50">
          <Button variant="outline" size="icon" className="rounded-full glass-header" onClick={toggle} title="Toggle theme">
            {isDark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </Button>
        </div>
        {children}
      </div>
    );
  }

  return (
    <div className="min-h-screen flex flex-col">
      <header className="glass-header sticky top-0 z-40 border-b shrink-0">
        <div className={cn("px-4 h-14 flex items-center justify-between", !fullBleed && "mx-auto max-w-[1600px]")}>
          <div className="flex items-center gap-5">
            <Link to="/chat" className="font-bold flex items-center gap-2 tracking-tight text-[15px]">
              <span className="w-2 h-2 rounded-full bg-primary shadow-[0_0_10px_hsl(var(--primary)/0.6)]" />
              Recursive Minds
            </Link>
            <nav className="hidden sm:flex items-center gap-0.5">
              <NavLink to="/chat" className={navLink}>
                <LayoutGrid className="h-4 w-4" /> Workspace
              </NavLink>
              <NavLink to="/analytics" className={navLink}>
                <BarChart3 className="h-4 w-4" /> Analytics
              </NavLink>
              <NavLink to="/policy" className={navLink}>
                <Settings className="h-4 w-4" /> Policy
              </NavLink>
              <NavLink to="/observability" className={navLink}>
                <Activity className="h-4 w-4" /> Observability
              </NavLink>
            </nav>
          </div>
          <div className="flex items-center gap-1">
            <Button variant="ghost" size="icon" className="rounded-full" onClick={toggle} title="Toggle theme">
              {isDark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </Button>
            <UserMenu />
          </div>
        </div>
      </header>
      <main className={cn("flex-1 flex flex-col min-h-0", !fullBleed && "")}>{children}</main>
    </div>
  );
}
