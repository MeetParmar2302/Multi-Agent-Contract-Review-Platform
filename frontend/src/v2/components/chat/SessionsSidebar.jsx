import { Link, useParams } from "react-router-dom";
import { Plus, FileText, MessageSquare, Loader2, Trash2 } from "lucide-react";
import { Button } from "../ui/button";
import { cn } from "../../lib/cn";
import { formatDateTime } from "../../lib/formatDate";
import { sessionSortTime, normalizeSessionTimestamp } from "../../lib/chatSession";

export default function SessionsSidebar({
  contracts,
  textSessions,
  loading,
  onDeleteContract,
  onDeleteTextSession,
  deletingId,
}) {
  const { contractId, sessionId } = useParams();
  const activeContractId = contractId ? String(contractId) : null;
  const activeSessionId = sessionId || null;

  const items = [
    ...textSessions.map((s) => ({
      kind: "text",
      id: s.id,
      label: s.title,
      updatedAt: s.updatedAt,
      to: `/chat/s/${s.id}`,
    })),
    ...contracts.map((c) => ({
      kind: "contract",
      id: String(c.id),
      label: c.filename,
      updatedAt: c.last_activity_at || normalizeSessionTimestamp(c) || c.created_at,
      to: `/chat/${c.id}`,
    })),
  ].sort((a, b) => sessionSortTime(b.updatedAt) - sessionSortTime(a.updatedAt));

  const requestDelete = (e, item) => {
    e.preventDefault();
    e.stopPropagation();
    if (item.kind === "contract") {
      onDeleteContract?.(item.id, item.label);
    } else {
      onDeleteTextSession?.(item.id, item.label);
    }
  };

  return (
    <aside className="flex flex-col h-full min-h-0">
      <div className="workspace-panel-header flex items-center justify-between">
        <span>Sessions</span>
        <span className="text-[10px] font-normal normal-case tabular-nums">{items.length}</span>
      </div>

      <div className="p-2.5 shrink-0 border-b border-border/40">
        <Button
          asChild
          variant={!activeContractId && !activeSessionId ? "default" : "outline"}
          size="sm"
          className="w-full justify-start gap-2 h-9"
        >
          <Link to="/chat">
            <Plus className="h-4 w-4" />
            New review
          </Link>
        </Button>
      </div>

      <div className="flex-1 min-h-0 overflow-y-auto scroll-thin">
        <div className="p-2 space-y-0.5">
          {loading && (
            <div className="flex justify-center py-6">
              <Loader2 className="h-4 w-4 animate-spin text-muted-foreground" />
            </div>
          )}
          {!loading && items.length === 0 && (
            <p className="text-[11px] text-muted-foreground text-center py-6 px-2">
              No sessions yet — start a chat or upload a contract
            </p>
          )}
          {items.map((item) => {
            const isActive =
              item.kind === "contract"
                ? activeContractId === item.id
                : activeSessionId === item.id;
            const isDeleting = deletingId === `${item.kind}-${item.id}`;

            return (
              <div key={`${item.kind}-${item.id}`} className="group relative">
                <Link
                  to={item.to}
                  className={cn(
                    "flex items-center gap-2 rounded-lg px-2.5 py-2 pr-9 text-sm transition-colors border border-transparent",
                    isActive
                      ? "bg-primary/12 text-primary border-primary/20 shadow-sm"
                      : "hover:bg-background/60 text-foreground/80"
                  )}
                >
                  {item.kind === "text" ? (
                    <MessageSquare className="h-4 w-4 shrink-0 opacity-60" />
                  ) : (
                    <FileText className="h-4 w-4 shrink-0 opacity-60" />
                  )}
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-xs font-medium">{item.label}</span>
                    {item.updatedAt && (
                      <span className="block text-[9px] text-muted-foreground truncate">
                        {formatDateTime(item.updatedAt)}
                      </span>
                    )}
                  </span>
                </Link>
                <button
                  type="button"
                  title="Delete session"
                  disabled={isDeleting}
                  onClick={(e) => requestDelete(e, item)}
                  className={cn(
                    "absolute right-1.5 top-1/2 -translate-y-1/2 p-1.5 rounded-md",
                    "opacity-0 group-hover:opacity-100 focus:opacity-100 transition-all",
                    "text-muted-foreground/70 hover:text-destructive hover:bg-destructive/10",
                    isDeleting && "opacity-100"
                  )}
                >
                  {isDeleting ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Trash2 className="h-3.5 w-3.5" />
                  )}
                </button>
              </div>
            );
          })}
        </div>
      </div>
    </aside>
  );
}
