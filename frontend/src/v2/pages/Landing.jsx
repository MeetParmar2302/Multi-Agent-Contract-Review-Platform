import Hero from "../components/landing/Hero";
import HowItWorks from "../components/landing/HowItWorks";
import FeatureGrid from "../components/landing/FeatureGrid";
import TeamGrid from "../components/landing/TeamGrid";
import { Link } from "react-router-dom";

export default function Landing() {
  return (
    <div>
      <Hero />
      <HowItWorks />
      <FeatureGrid />
      <TeamGrid />
      <footer className="border-t py-12">
        <div className="mx-auto max-w-6xl px-6 flex flex-col md:flex-row items-center justify-between gap-4 text-sm text-muted-foreground">
          <p>Recursive Minds · Contract Review Agent · Hackathon 2026</p>
          <div className="flex gap-6">
            <Link to="/login" className="hover:text-foreground transition-colors">
              Sign in
            </Link>
            <a
              href="https://github.com"
              className="hover:text-foreground transition-colors"
              target="_blank"
              rel="noreferrer"
            >
              Documentation
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}
