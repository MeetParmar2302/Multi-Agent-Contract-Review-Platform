import { useCallback, useRef, useState } from "react";
import ResizeHandle, { loadPanelWidth, savePanelWidth } from "../components/layout/ResizeHandle";

const MIN_LEFT = 160;
const MIN_RIGHT = 240;
const DEFAULT_LEFT = 220;
const DEFAULT_RIGHT = 360;
const STORAGE_KEY = "v2-panel-widths";

function loadWidths() {
  const w = loadPanelWidth(STORAGE_KEY, { left: DEFAULT_LEFT, right: DEFAULT_RIGHT });
  if (w.right < 320) w.right = DEFAULT_RIGHT;
  return w;
}

export default function ChatLayout({ sessions, chat, events, header }) {
  const [{ left, right }, setWidths] = useState(loadWidths);

  const onDragLeft = useCallback((delta) => {
    setWidths((prev) => {
      const next = { ...prev, left: Math.max(MIN_LEFT, Math.min(400, prev.left + delta)) };
      savePanelWidth(STORAGE_KEY, next);
      return next;
    });
  }, []);

  const onDragRight = useCallback((delta) => {
    setWidths((prev) => {
      const next = { ...prev, right: Math.max(MIN_RIGHT, Math.min(520, prev.right - delta)) };
      savePanelWidth(STORAGE_KEY, next);
      return next;
    });
  }, []);

  return (
    <div className="flex flex-col h-[calc(100vh-3.5rem)] min-h-0">
      {header}
      <div className="flex-1 flex min-h-0 overflow-hidden gap-1 p-2 bg-muted/30 dark:bg-muted/10">
        <div className="workspace-panel workspace-panel-sessions hidden lg:flex" style={{ width: left }}>
          {sessions}
        </div>
        <ResizeHandle onDrag={onDragLeft} label="Resize sessions panel" />
        <div className="workspace-panel workspace-panel-chat flex-1 min-w-0">{chat}</div>
        <ResizeHandle onDrag={onDragRight} label="Resize events panel" />
        <div className="workspace-panel workspace-panel-events hidden lg:flex flex-col min-h-0" style={{ width: right }}>
          {events}
        </div>
      </div>
    </div>
  );
}
