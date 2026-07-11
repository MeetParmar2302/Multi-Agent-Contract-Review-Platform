import { Loader2 } from "lucide-react";

export default function ChatAnswer({ text, streaming }) {
  return (
    <div className="rounded-2xl rounded-bl-sm bg-muted px-4 py-2.5 text-sm max-w-[85%] whitespace-pre-wrap">
      {text || (streaming ? <Loader2 className="h-4 w-4 animate-spin" /> : "")}
    </div>
  );
}
