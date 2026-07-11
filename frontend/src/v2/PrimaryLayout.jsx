import { Outlet } from "react-router-dom";
import { ThemeProvider, useTheme } from "./lib/ThemeProvider";
import { PortalProvider } from "./lib/portal";
import "./styles/v2.css";
import { cn } from "./lib/cn";

function ThemeWrapper({ children }) {
  const { theme } = useTheme();
  return (
    <div className={cn("v2-theme min-h-screen", theme === "dark" && "dark")}>
      <PortalProvider>{children}</PortalProvider>
    </div>
  );
}

/** Wraps chat, policy, analytics with v2 theme + outlet for nested routes. */
export default function PrimaryLayout() {
  return (
    <ThemeProvider>
      <ThemeWrapper>
        <Outlet />
      </ThemeWrapper>
    </ThemeProvider>
  );
}
