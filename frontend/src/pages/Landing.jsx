import { useNavigate } from "react-router-dom";
import { LANDING_BG } from "../lib/landingTheme";
import SplineHero from "../components/SplineHero";

export default function Landing() {
  const navigate = useNavigate();

  return (
    <div
      className="relative min-h-screen w-full overflow-hidden"
      style={{ backgroundColor: LANDING_BG }}
    >
      <SplineHero />

      {/* Our copy + Get Started — sits in the left space of the Spline scene */}
      <div className="relative z-10 flex min-h-screen items-center pointer-events-none">
        <div className="w-full max-w-xl px-10 sm:px-14 lg:px-16 xl:px-24 py-16">
          <p className="text-xs font-semibold uppercase tracking-[0.22em] text-brand-600 mb-5">
            Contract Review Agent
          </p>
          <h1 className="text-[2.35rem] sm:text-5xl lg:text-[3.35rem] xl:text-[3.75rem] font-bold text-slate-800 leading-[1.06] tracking-tight">
            AI-driven review for{" "}
            <span className="text-brand-600">business contracts</span>
          </h1>
          <p className="mt-6 text-slate-600 text-lg sm:text-xl leading-relaxed max-w-[34rem]">
            Upload a contract. Specialized agents extract clauses, flag risks,
            and deliver a decision-ready executive summary.
          </p>
          <button
            type="button"
            onClick={() => navigate("/login")}
            className="pointer-events-auto mt-10 inline-flex items-center gap-3 rounded-full bg-brand-600 px-9 py-4 text-base font-semibold text-white shadow-lg shadow-sky-300/40 hover:bg-brand-700 transition-colors"
          >
            Get Started
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden>
              <path
                d="M5 12h14M13 6l6 6-6 6"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          </button>
        </div>
      </div>
    </div>
  );
}
