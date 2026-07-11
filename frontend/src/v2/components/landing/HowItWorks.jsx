import { Card, CardContent, CardHeader, CardTitle } from "../ui/card";
import { Upload, FileSearch, Tags, Users, FileCheck, MessageSquare } from "lucide-react";

const STEPS = [
  { icon: Upload, title: "Upload", desc: "Drop PDF, DOCX, TXT, or MD into the chat" },
  { icon: FileSearch, title: "Extract & Split", desc: "OCR and clause segmentation" },
  { icon: Tags, title: "Classify", desc: "CUAD RAG + LLM labels each clause" },
  { icon: Users, title: "Analyze", desc: "Legal, compliance, financial agents in parallel" },
  { icon: FileCheck, title: "Summarize", desc: "Executive summary with risk scores" },
  { icon: MessageSquare, title: "Chat", desc: "Ask questions grounded on your contract" },
];

export default function HowItWorks() {
  return (
    <section className="py-20 bg-muted/30">
      <div className="mx-auto max-w-6xl px-6">
        <h2 className="text-3xl font-bold tracking-tight mb-4">How it works</h2>
        <p className="text-muted-foreground mb-12 max-w-2xl">
          A pipeline of specialized agents reviews every clause against your company policy and standard templates.
        </p>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {STEPS.map((step, i) => (
            <Card key={step.title} className="relative">
              <CardHeader className="pb-2">
                <div className="flex items-center gap-3">
                  <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary/10 text-primary text-sm font-bold">
                    {i + 1}
                  </span>
                  <step.icon className="h-5 w-5 text-muted-foreground" />
                </div>
                <CardTitle className="text-lg">{step.title}</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-sm text-muted-foreground">{step.desc}</p>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </section>
  );
}
