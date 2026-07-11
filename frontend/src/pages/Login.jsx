import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { useAuth } from "../lib/auth";
import { Spinner } from "../components/ui";
import { LANDING_BG } from "../lib/landingTheme";

export default function Login() {
  const { login, signup } = useAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState("login");
  const [company, setCompany] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const redirectAfterAuth = (templateStatus) => {
    if (templateStatus !== "submitted") {
      navigate("/policy");
    } else {
      navigate("/chat");
    }
  };

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      if (mode === "signup") {
        const data = await signup(company, email, password);
        redirectAfterAuth(data.template_status);
      } else {
        const data = await login(email, password);
        redirectAfterAuth(data.template_status);
      }
    } catch (err) {
      setError(err.message || "Something went wrong");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div
      className="relative min-h-screen flex flex-col items-center justify-center px-4 py-12"
      style={{ backgroundColor: LANDING_BG }}
    >
      {/* Soft brand glow — ties to landing without competing with the form */}
      <div
        className="pointer-events-none absolute inset-0 overflow-hidden"
        aria-hidden
      >
        <div className="absolute -top-32 left-1/2 h-[28rem] w-[28rem] -translate-x-1/2 rounded-full bg-brand-500/10 blur-3xl" />
        <div className="absolute bottom-0 right-0 h-64 w-64 translate-x-1/4 translate-y-1/4 rounded-full bg-sky-300/20 blur-3xl" />
      </div>

      <div className="relative w-full max-w-[420px]">
        <Link
          to="/"
          className="mb-8 inline-flex items-center gap-1.5 text-sm font-medium text-slate-500 hover:text-brand-600 transition-colors"
        >
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden>
            <path
              d="M19 12H5M12 19l-7-7 7-7"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
          Back to home
        </Link>

        <div className="rounded-2xl border border-white/80 bg-white/90 p-8 shadow-xl shadow-slate-200/50 backdrop-blur-sm">
          <header className="mb-8 text-center">
            <p className="text-xs font-semibold uppercase tracking-[0.22em] text-brand-600 mb-3">
              Contract Review Agent
            </p>
            <h1 className="text-2xl font-bold text-slate-800 tracking-tight">
              {mode === "login" ? "Sign in to your workspace" : "Create your company"}
            </h1>
            <p className="mt-2 text-sm text-slate-500 leading-relaxed">
              {mode === "login"
                ? "Review contracts with AI-powered legal, compliance, and financial agents."
                : "Set up your organization and policy template to start reviewing."}
            </p>
          </header>

          <div
            role="tablist"
            className="mb-6 flex rounded-full bg-slate-100/90 p-1"
          >
            {[
              { id: "login", label: "Sign in" },
              { id: "signup", label: "Create company" },
            ].map(({ id, label }) => (
              <button
                key={id}
                type="button"
                role="tab"
                aria-selected={mode === id}
                onClick={() => {
                  setMode(id);
                  setError("");
                }}
                className={`flex-1 rounded-full py-2.5 text-sm font-semibold transition-all ${
                  mode === id
                    ? "bg-white text-slate-900 shadow-sm"
                    : "text-slate-500 hover:text-slate-700"
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          <form onSubmit={submit} className="space-y-4">
            {mode === "signup" && (
              <Field label="Company name">
                <input
                  className="input"
                  value={company}
                  required
                  autoComplete="organization"
                  onChange={(e) => setCompany(e.target.value)}
                  placeholder="e.g. Airtel, Jio"
                />
              </Field>
            )}
            <Field label="Work email">
              <input
                type="email"
                className="input"
                value={email}
                required
                autoComplete="email"
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@company.com"
              />
            </Field>
            <Field label="Password">
              <input
                type="password"
                className="input"
                value={password}
                required
                autoComplete={mode === "login" ? "current-password" : "new-password"}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
              />
            </Field>

            {error && (
              <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 border border-red-100">
                {error}
              </p>
            )}

            <button
              type="submit"
              disabled={busy}
              className="mt-2 flex w-full items-center justify-center gap-2 rounded-full bg-brand-600 px-6 py-3.5 text-sm font-semibold text-white shadow-lg shadow-brand-600/25 transition-colors hover:bg-brand-700 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {busy && <Spinner className="text-white" />}
              {mode === "login" ? "Sign in" : "Create company & continue"}
            </button>
          </form>

          {mode === "signup" && (
            <p className="mt-5 text-center text-xs text-slate-400 leading-relaxed">
              New companies complete a legal, compliance, and financial policy
              template before reviewing contracts.
            </p>
          )}
        </div>
      </div>

      <style>{`.input{width:100%;border:1px solid #e2e8f0;border-radius:0.625rem;padding:0.625rem 0.875rem;font-size:0.875rem;outline:none;background:#fff;transition:border-color .15s,box-shadow .15s}.input:focus{border-color:#3b6fe0;box-shadow:0 0 0 3px rgba(59,111,224,0.12)}`}</style>
    </div>
  );
}

function Field({ label, children }) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-sm font-medium text-slate-700">{label}</span>
      {children}
    </label>
  );
}
