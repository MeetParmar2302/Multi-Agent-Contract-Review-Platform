import { Card, CardContent, CardHeader, CardTitle } from "../ui/card";
import { Brain, Shield, FileStack, Radio, LineChart } from "lucide-react";

const FEATURES = [
  {
    icon: Brain,
    title: "CUAD Classification",
    desc: "41-label taxonomy with RAG confidence gating and LLM fallback for accurate clause routing.",
  },
  {
    icon: Shield,
    title: "Multi-Agent Review",
    desc: "Legal, compliance, and financial agents run in parallel against your company policy.",
  },
  {
    icon: FileStack,
    title: "Template Matching",
    desc: "Detect missing and weak clauses by comparing against standard contract templates.",
  },
  {
    icon: Radio,
    title: "Live Streaming",
    desc: "Watch agent thoughts and findings stream in real time via Server-Sent Events.",
  },
  {
    icon: LineChart,
    title: "Langfuse Tracing",
    desc: "Every LLM call traced for observability and debugging in production.",
  },
];

export default function FeatureGrid() {
  return (
    <section className="py-20">
      <div className="mx-auto max-w-6xl px-6">
        <h2 className="text-3xl font-bold tracking-tight mb-4">Features</h2>
        <p className="text-muted-foreground mb-12 max-w-2xl">
          Built for legal ops teams who need fast, explainable contract risk assessment.
        </p>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {FEATURES.map((f) => (
            <Card key={f.title}>
              <CardHeader>
                <f.icon className="h-8 w-8 text-primary mb-2" />
                <CardTitle className="text-lg">{f.title}</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-sm text-muted-foreground">{f.desc}</p>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </section>
  );
}
