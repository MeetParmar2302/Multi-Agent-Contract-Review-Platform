import { Link } from "react-router-dom";
import { ArrowRight, Sparkles } from "lucide-react";
import { Button } from "../ui/button";

export default function Hero() {
  return (
    <section className="relative overflow-hidden border-b bg-gradient-to-b from-primary/5 to-background">
      <div className="mx-auto max-w-6xl px-6 py-24 md:py-32">
        <div className="flex items-center gap-2 text-sm font-medium text-primary mb-6">
          <Sparkles className="h-4 w-4" />
          Recursive Minds · Hackathon 2026
        </div>
        <h1 className="text-4xl md:text-6xl font-bold tracking-tight text-foreground max-w-3xl">
          Contract Review Agent
        </h1>
        <p className="mt-6 text-lg md:text-xl text-muted-foreground max-w-2xl leading-relaxed">
          Upload a contract, watch multi-agent AI review it live, and chat with your document.
          Legal, compliance, and financial risks — classified, scored, and summarized in minutes.
        </p>
        <div className="mt-10 flex flex-wrap gap-4">
          <Button size="lg" asChild>
            <Link to="/login">
              Get started <ArrowRight className="h-4 w-4" />
            </Link>
          </Button>
        </div>
      </div>
    </section>
  );
}
