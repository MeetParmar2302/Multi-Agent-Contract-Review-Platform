import { useRef, useState } from "react";
import { Button } from "../ui/button";
import { Input } from "../ui/input";
import { Paperclip, Send, Loader2, StopCircle } from "lucide-react";
import { cn } from "../../lib/cn";

export default function ChatComposer({
  onSendText,
  onUploadFile,
  disabled,
  uploading,
  running = false,
  stopping = false,
  onStop,
  placeholder = "Message Recursive Minds…",
  allowUpload = true,
}) {
  const fileRef = useRef(null);
  const [text, setText] = useState("");

  const inputDisabled = disabled || running || uploading;

  const handleSubmit = (e) => {
    e.preventDefault();
    if (running || inputDisabled) return;
    const q = text.trim();
    if (!q) return;
    setText("");
    onSendText(q);
  };

  const handleFile = (e) => {
    const file = e.target.files?.[0];
    if (file && onUploadFile) onUploadFile(file);
    if (fileRef.current) fileRef.current.value = "";
  };

  return (
    <div className="p-3 pb-4">
      <form
        onSubmit={handleSubmit}
        className={cn("chat-composer flex items-center gap-2 p-1.5 pl-2.5 mx-auto max-w-3xl text-sm")}
      >
        {allowUpload && (
          <>
            <input
              ref={fileRef}
              type="file"
              accept=".pdf,.docx,.txt,.md"
              className="hidden"
              onChange={handleFile}
            />
            <Button
              type="button"
              variant="ghost"
              size="icon"
              className="shrink-0 rounded-xl"
              disabled={uploading || running}
              onClick={() => fileRef.current?.click()}
              title="Attach contract"
            >
              {uploading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Paperclip className="h-4 w-4" />}
            </Button>
          </>
        )}
        <Input
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={running ? "Analysis running…" : placeholder}
          disabled={inputDisabled}
          className="flex-1 border-0 bg-transparent shadow-none focus-visible:ring-0 px-1 text-[13px] h-8"
        />
        {running ? (
          <Button
            type="button"
            size="icon"
            variant="destructive"
            className="shrink-0 rounded-xl"
            disabled={stopping}
            onClick={onStop}
            title="Stop analysis"
          >
            {stopping ? <Loader2 className="h-4 w-4 animate-spin" /> : <StopCircle className="h-4 w-4" />}
          </Button>
        ) : (
          <Button
            type="submit"
            size="icon"
            className="shrink-0 rounded-xl"
            disabled={inputDisabled || !text.trim()}
          >
            <Send className="h-4 w-4" />
          </Button>
        )}
      </form>
    </div>
  );
}
