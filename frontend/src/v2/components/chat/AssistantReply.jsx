import { Loader2 } from "lucide-react";
import AssistantSteps from "./AssistantSteps";
import MarkdownContent from "./MarkdownContent";
import { cn } from "../../lib/cn";

export default function AssistantReply({ steps, text, streaming }) {
  const showSteps = steps?.length > 0;

  return (
    <div className="flex flex-col gap-2 max-w-[88%] animate-fade-up">
      {showSteps && <AssistantSteps steps={steps} compact />}
      {(text || streaming) && (
        <div
          className={cn(
            "rounded-2xl rounded-bl-sm bg-card/90 border border-border/40 px-3 py-2 text-[13px]",
            "leading-snug shadow-sm"
          )}
        >
          {text ? (
            <MarkdownContent text={text} />
          ) : streaming ? (
            <Loader2 className="h-4 w-4 animate-spin text-primary" />
          ) : null}
        </div>
      )}
    </div>
  );
}
