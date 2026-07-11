import { useRef, useEffect } from "react";
import AssistantSteps from "./AssistantSteps";
import AssistantReply from "./AssistantReply";
import FileMessage from "./FileMessage";
import SummaryCard from "./SummaryCard";
import TypeConfirmCard from "./TypeConfirmCard";
import { cn } from "../../lib/cn";
import { Sparkles } from "lucide-react";

export default function MessageList({ messages, contract, contractId, contractTypes, onConfirmType, streaming }) {
  const endRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length, streaming]);

  if (messages.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center h-full text-center px-6 py-12">
        <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-primary/10 mb-4">
          <Sparkles className="h-7 w-7 text-primary" />
        </div>
        <p className="text-base font-semibold tracking-tight">Contract Review Agent</p>
        <p className="text-xs text-muted-foreground mt-2 max-w-md leading-relaxed">
          Say hello, ask how it works, or attach a contract to start a full multi-agent review.
        </p>
      </div>
    );
  }

  return (
    <div className="flex-1 overflow-y-auto scroll-thin px-4 py-4 space-y-4 max-w-3xl mx-auto w-full">
      {messages.map((msg) => (
        <MessageBubble
          key={msg.id}
          msg={msg}
          contract={contract}
          contractId={contractId}
          contractTypes={contractTypes}
          onConfirmType={onConfirmType}
          streaming={streaming && msg.id === messages[messages.length - 1]?.id}
        />
      ))}
      <div ref={endRef} />
    </div>
  );
}

function MessageBubble({ msg, contract, contractId, contractTypes, onConfirmType, streaming }) {
  if (msg.type === "user_text") {
    return (
      <div className="flex justify-end animate-fade-up">
        <div className="user-bubble rounded-2xl rounded-br-md px-3 py-2 text-[13px] leading-snug max-w-[85%] shadow-sm">
          {msg.text}
        </div>
      </div>
    );
  }

  if (msg.type === "user_file") {
    return (
      <div className="flex justify-end animate-fade-up">
        <FileMessage filename={msg.filename} size={msg.size} />
      </div>
    );
  }

  if (msg.type === "assistant_steps") {
    if (!contractId) return null;

    const terminal =
      contract?.status === "done" ||
      contract?.status === "cancelled" ||
      contract?.status === "error";
    if (terminal) return null;

    return (
      <div className="flex justify-start animate-fade-up">
        <AssistantSteps steps={msg.steps} />
      </div>
    );
  }

  if (msg.type === "assistant_reply") {
    return (
      <div className="flex justify-start">
        <AssistantReply
          steps={contractId ? msg.steps : undefined}
          text={msg.text}
          streaming={streaming}
        />
      </div>
    );
  }

  if (msg.type === "assistant_summary") {
    return (
      <div className="flex justify-start animate-fade-up max-w-[90%] w-full">
        <SummaryCard summary={msg.summary} />
      </div>
    );
  }

  if (msg.type === "assistant_type_confirm") {
    return (
      <div className="flex justify-start animate-fade-up max-w-[90%]">
        <TypeConfirmCard
          contract={contract}
          contractTypes={contractTypes}
          onConfirm={onConfirmType}
        />
      </div>
    );
  }

  if (msg.type === "assistant_chat") {
    return (
      <div className="flex justify-start animate-fade-up">
        <AssistantReply
          steps={contractId ? msg.steps : undefined}
          text={msg.text}
          streaming={streaming}
        />
      </div>
    );
  }

  if (msg.type === "system") {
    return (
      <div className="text-center animate-fade-up">
        <span
          className={cn(
            "text-xs px-3 py-1.5 rounded-full bg-muted text-muted-foreground",
            msg.error && "text-destructive bg-destructive/10"
          )}
        >
          {msg.text}
        </span>
      </div>
    );
  }

  return null;
}
