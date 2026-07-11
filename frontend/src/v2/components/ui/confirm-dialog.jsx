import { AlertTriangle, Loader2 } from "lucide-react";
import { Button } from "./button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "./dialog";
import { cn } from "../../lib/cn";

export default function ConfirmDialog({
  open,
  onOpenChange,
  title,
  description,
  confirmLabel = "Confirm",
  cancelLabel = "Cancel",
  onConfirm,
  loading = false,
  destructive = false,
}) {
  return (
    <Dialog open={open} onOpenChange={(next) => !loading && onOpenChange(next)}>
      <DialogContent className="sm:max-w-[420px] gap-0 p-0 overflow-hidden" hideClose>
        <div className="p-6 pb-4">
          <DialogHeader className="space-y-4 text-left">
            <div className="flex items-start gap-4">
              {destructive && (
                <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-destructive/10 text-destructive">
                  <AlertTriangle className="h-5 w-5" />
                </div>
              )}
              <div className="space-y-1.5 min-w-0">
                <DialogTitle className="text-base">{title}</DialogTitle>
                {description && (
                  <DialogDescription className="text-sm leading-relaxed">{description}</DialogDescription>
                )}
              </div>
            </div>
          </DialogHeader>
        </div>
        <DialogFooter
          className={cn(
            "flex flex-row justify-end gap-2 border-t border-border/80 bg-muted/40 px-6 py-4",
            "sm:space-x-0"
          )}
        >
          <Button variant="outline" onClick={() => onOpenChange(false)} disabled={loading}>
            {cancelLabel}
          </Button>
          <Button variant={destructive ? "destructive" : "default"} onClick={onConfirm} disabled={loading}>
            {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : confirmLabel}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
