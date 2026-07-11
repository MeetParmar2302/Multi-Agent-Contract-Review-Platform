import { FileText } from "lucide-react";

function formatSize(bytes) {
  if (!bytes) return "";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function FileMessage({ filename, size }) {
  return (
    <div className="inline-flex items-center gap-3 rounded-xl border bg-card px-4 py-3 shadow-sm">
      <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10">
        <FileText className="h-5 w-5 text-primary" />
      </div>
      <div className="text-left">
        <p className="text-sm font-medium">{filename}</p>
        {size != null && <p className="text-xs text-muted-foreground">{formatSize(size)}</p>}
      </div>
    </div>
  );
}
