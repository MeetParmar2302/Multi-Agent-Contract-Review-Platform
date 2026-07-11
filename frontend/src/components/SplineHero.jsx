import { Component, lazy, Suspense, useEffect, useState } from "react";

const Spline = lazy(() => import("@splinetool/react-spline"));

const SPLINE_PREVIEW_URL =
  "https://app.spline.design/file/7d603eb4-4cf1-4811-964d-226acca176b2?view=preview";

// Set in frontend/.env after Spline → Export → Code → React → Promote to Production.
const SPLINE_SCENE_URL =
  import.meta.env.VITE_SPLINE_SCENE_URL ||
  "https://prod.spline.design/sLz-7-YIddNh7a5c/scene.splinecode";

import { LANDING_BG } from "../lib/landingTheme";

const HIDE_OBJECT = /scroll|arrow|chevron|down icon|built with|watermark|spline badge|badge|logo/i;

function hideSplineChrome(spline) {
  for (const obj of spline.getAllObjects()) {
    if (HIDE_OBJECT.test(obj.name ?? "")) obj.hide();
  }
}

function removeSplineWatermark() {
  document
    .querySelectorAll(
      'a[href*="spline.design"], .spline-watermark, [class*="spline-watermark"]'
    )
    .forEach((el) => {
      el.style.display = "none";
      el.remove();
    });
}

function IframeSpline() {
  return (
    <iframe
      title="Spline 3D"
      src={SPLINE_PREVIEW_URL}
      className="absolute inset-x-0 top-0 h-[calc(100%+3.5rem)] w-full border-0"
      allow="fullscreen"
    />
  );
}

class SplineErrorBoundary extends Component {
  state = { hasError: false };

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  render() {
    if (this.state.hasError) return <IframeSpline />;
    return this.props.children;
  }
}

function SplineCanvas({ onReady }) {
  if (!SPLINE_SCENE_URL) return <IframeSpline />;

  return (
    <SplineErrorBoundary>
      <Suspense fallback={<div className="absolute inset-0" style={{ background: LANDING_BG }} aria-hidden />}>
        <Spline
          scene={SPLINE_SCENE_URL}
          className="absolute inset-0 h-full w-full"
          onLoad={(spline) => {
            spline.setBackgroundColor(LANDING_BG);
            hideSplineChrome(spline);
            removeSplineWatermark();
            onReady();
          }}
        />
      </Suspense>
    </SplineErrorBoundary>
  );
}

/** Full-page Spline landing background */
export default function SplineHero() {
  const [ready, setReady] = useState(!SPLINE_SCENE_URL);

  useEffect(() => {
    removeSplineWatermark();
    const observer = new MutationObserver(removeSplineWatermark);
    observer.observe(document.body, { childList: true, subtree: true });
    return () => observer.disconnect();
  }, []);

  return (
    <div className="absolute inset-0 overflow-hidden" style={{ background: LANDING_BG }}>
      <SplineCanvas onReady={() => setReady(true)} />
      {!ready && (
        <div
          className="pointer-events-none absolute inset-0"
          style={{ background: LANDING_BG }}
          aria-hidden
        />
      )}
      {/* Hide scroll arrow — gradient uses same bg as scene */}
      <div
        className="pointer-events-none absolute inset-x-0 bottom-0 z-[15] h-20"
        style={{
          background: `linear-gradient(to top, ${LANDING_BG} 40%, transparent)`,
        }}
      />
      {/* Hide Spline badge — same bg, flush to corner */}
      <div
        className="pointer-events-none absolute bottom-0 right-0 z-[16] h-14 w-72"
        style={{ background: LANDING_BG }}
      />
    </div>
  );
}
