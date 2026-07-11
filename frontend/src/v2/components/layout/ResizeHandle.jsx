import { useRef } from "react";
import { cn } from "../../lib/cn";

export default function ResizeHandle({ onDrag, label = "Resize panel", className }) {
  const dragging = useRef(false);

  const onMouseDown = (e) => {
    e.preventDefault();
    dragging.current = true;

    let lastX = e.clientX;
    const onMoveDelta = (ev) => {
      if (!dragging.current) return;
      const delta = ev.clientX - lastX;
      lastX = ev.clientX;
      onDrag(delta);
    };

    const onUp = () => {
      dragging.current = false;
      document.removeEventListener("mousemove", onMoveDelta);
      document.removeEventListener("mouseup", onUp);
      document.body.style.cursor = "";
      document.body.style.userSelect = "";
    };

    document.body.style.cursor = "col-resize";
    document.body.style.userSelect = "none";
    document.addEventListener("mousemove", onMoveDelta);
    document.addEventListener("mouseup", onUp);
  };

  return (
    <div
      role="separator"
      aria-orientation="vertical"
      aria-label={label}
      onMouseDown={onMouseDown}
      className={cn(
        "w-3 shrink-0 cursor-col-resize flex items-center justify-center group relative z-10",
        "hover:bg-primary/5 active:bg-primary/10 transition-colors",
        className
      )}
    >
      <div className="w-1 h-14 rounded-full bg-border/80 group-hover:bg-primary/50 transition-colors" />
    </div>
  );
}

export function loadPanelWidth(key, fallback) {
  try {
    const raw = localStorage.getItem(key);
    if (raw) return JSON.parse(raw);
  } catch {
    /* ignore */
  }
  return fallback;
}

export function savePanelWidth(key, value) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    /* ignore */
  }
}
