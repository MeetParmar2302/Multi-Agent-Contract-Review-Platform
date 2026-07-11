import { Navigate, Route, Routes, NavLink, useNavigate, useLocation } from "react-router-dom";
import { useAuth } from "./lib/auth";
import Login from "./pages/Login";
import Landing from "./pages/Landing";
import Dashboard from "./pages/Dashboard";
import Analysis from "./pages/Analysis";
import PolicyEditor from "./pages/PolicyEditor";
import Observability from "./pages/Observability";
import PrimaryLayout from "./v2/PrimaryLayout";
import V2Shell from "./v2/layouts/V2Shell";
import PolicyPortal from "./v2/pages/Onboarding";
import ChatWorkspace from "./v2/pages/ChatWorkspace";
import Analytics from "./v2/pages/Analytics";
import ContractAnalytics from "./v2/pages/ContractAnalytics";
import V2Observability from "./v2/pages/Observability";

function redirectAfterAuth(templateStatus) {
  return templateStatus !== "submitted" ? "/policy" : "/chat";
}

function Protected({ children }) {
  const { isAuthed } = useAuth();
  return isAuthed ? children : <Navigate to="/login" replace />;
}

function LegacyV2Redirect() {
  const { pathname, search } = useLocation();
  let path = pathname.replace(/^\/v2\/?/, "/") || "/chat";
  if (path === "/auth") path = "/login";
  return <Navigate to={`${path}${search}`} replace />;
}

function NavBar() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const link = ({ isActive }) =>
    `px-3 py-2 rounded-lg text-sm font-medium ${
      isActive ? "bg-brand-50 text-brand-700" : "text-slate-600 hover:bg-slate-100"
    }`;
  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="max-w-7xl mx-auto px-6 h-14 flex items-center justify-between">
        <div className="flex items-center gap-6">
          <span className="font-semibold text-slate-900 flex items-center gap-2">
            <span className="w-2.5 h-2.5 rounded-sm bg-brand-600" /> Contract Review Agent
            <span className="text-xs font-normal text-slate-400">(Classic)</span>
          </span>
          <nav className="flex items-center gap-1">
            <NavLink to="/old" end className={link}>
              Contracts
            </NavLink>
            <NavLink to="/old/policy" className={link}>
              Policy Portal
            </NavLink>
            <NavLink to="/old/observability" className={link}>
              Observability
            </NavLink>
          </nav>
        </div>
        <div className="flex items-center gap-3 text-sm">
          <NavLink to="/chat" className="text-slate-500 hover:text-brand-600">
            Main app
          </NavLink>
          <span className="text-slate-500">{user?.company_name}</span>
          <button
            onClick={() => {
              logout();
              navigate("/");
            }}
            className="text-slate-500 hover:text-slate-800"
          >
            Sign out
          </button>
        </div>
      </div>
    </header>
  );
}

function Shell({ children }) {
  return (
    <div className="min-h-screen">
      <NavBar />
      <main className="max-w-7xl mx-auto px-6 py-6">{children}</main>
    </div>
  );
}

export default function App() {
  const { isAuthed, user } = useAuth();
  const authedHome = redirectAfterAuth(user?.template_status);

  return (
    <Routes>
      <Route
        path="/"
        element={isAuthed ? <Navigate to={authedHome} replace /> : <Landing />}
      />
      <Route
        path="/login"
        element={isAuthed ? <Navigate to={authedHome} replace /> : <Login />}
      />
      <Route path="/auth" element={<Navigate to="/login" replace />} />

      <Route element={<PrimaryLayout />}>
        <Route
          path="/policy"
          element={
            <Protected>
              <V2Shell>
                <PolicyPortal />
              </V2Shell>
            </Protected>
          }
        />
        <Route path="/onboarding" element={<Navigate to="/policy" replace />} />
        <Route
          path="/chat"
          element={
            <Protected>
              <V2Shell fullBleed>
                <ChatWorkspace />
              </V2Shell>
            </Protected>
          }
        />
        <Route
          path="/chat/s/:sessionId"
          element={
            <Protected>
              <V2Shell fullBleed>
                <ChatWorkspace />
              </V2Shell>
            </Protected>
          }
        />
        <Route
          path="/chat/:contractId"
          element={
            <Protected>
              <V2Shell fullBleed>
                <ChatWorkspace />
              </V2Shell>
            </Protected>
          }
        />
        <Route
          path="/analytics"
          element={
            <Protected>
              <V2Shell>
                <Analytics />
              </V2Shell>
            </Protected>
          }
        />
        <Route
          path="/analytics/:contractId"
          element={
            <Protected>
              <V2Shell>
                <ContractAnalytics />
              </V2Shell>
            </Protected>
          }
        />
        <Route
          path="/observability"
          element={
            <Protected>
              <V2Shell>
                <V2Observability />
              </V2Shell>
            </Protected>
          }
        />
      </Route>

      <Route
        path="/old"
        element={
          <Protected>
            <Shell>
              <Dashboard />
            </Shell>
          </Protected>
        }
      />
      <Route
        path="/old/contracts/:id"
        element={
          <Protected>
            <Shell>
              <Analysis />
            </Shell>
          </Protected>
        }
      />
      <Route
        path="/old/policy"
        element={
          <Protected>
            <Shell>
              <PolicyEditor />
            </Shell>
          </Protected>
        }
      />
      <Route
        path="/old/observability"
        element={
          <Protected>
            <Shell>
              <Observability />
            </Shell>
          </Protected>
        }
      />

      <Route path="/contracts/:id" element={<Navigate to="/old/contracts/:id" replace />} />
      <Route path="/observability" element={<Navigate to="/old/observability" replace />} />

      <Route path="/v2" element={<Navigate to="/chat" replace />} />
      <Route path="/v2/*" element={<LegacyV2Redirect />} />

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
