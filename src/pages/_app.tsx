import "../styles/globals.scss";
import type { AppProps } from "next/app";
import { useEffect, useState } from "react";
import Script from "next/script";
import Lenis from "lenis";
import { isLocalHost, loadPostHog } from "../lib/posthog";
import * as gtag from "../lib/gtag";
import { themes, ColorMode, applyTheme } from "../lib/themes";
import { Space_Grotesk, JetBrains_Mono } from "next/font/google";
import WorkshopBackground from "../components/WorkshopBackground";
import { HiViewGrid, HiAdjustments } from "react-icons/hi";

// Self-hosted at build time: no render-blocking request to Google Fonts.
const displayFont = Space_Grotesk({ subsets: ["latin"], display: "swap" });
// No adjusted fallback for mono: it would redraw the → ✓ □ glyphs in Arial.
const monoFont = JetBrains_Mono({ subsets: ["latin"], display: "swap", adjustFontFallback: false });

const MODE_STORAGE_KEY = "narun-mode";
const GRID_STORAGE_KEY = "narun-grid";
const GRID_SETTINGS_KEY = "narun-grid-settings";

type GridStyle = "wave" | "pulse" | "vortex" | "glitch" | "hex" | "circuit" | "noise" | "radial" | "floor";
type HoverEffect = "glow" | "repel" | "attract" | "ripple" | "warp";

const GRID_STYLES: GridStyle[] = ["wave", "pulse", "vortex", "glitch", "hex", "circuit", "noise", "radial", "floor"];
const HOVER_EFFECTS: HoverEffect[] = ["repel", "attract", "warp", "ripple", "glow"];

interface GridSettings {
  intensity: number;
  hoverEffect: HoverEffect;
  hoverRadius: number;
  hoverStrength: number;
  glowEnabled: boolean;
  glowIntensity: number;
}

const DEFAULT_SETTINGS: GridSettings = {
  intensity: 50,
  hoverEffect: "repel",
  hoverRadius: 150,
  hoverStrength: 50,
  glowEnabled: true,
  glowIntensity: 50,
};

const App = ({ Component, pageProps }: AppProps) => {
  const [colorMode, setColorMode] = useState<ColorMode>("dark");
  const [gridStyle, setGridStyle] = useState<GridStyle>("wave");
  const [gridSettings, setGridSettings] = useState<GridSettings>(DEFAULT_SETTINGS);
  const [showSettings, setShowSettings] = useState(false);
  const [mounted, setMounted] = useState(false);
  const [isLocal, setIsLocal] = useState(false);

  // PostHog analytics, once the page has settled
  useEffect(() => {
    const start = () => { loadPostHog()?.catch(() => {}); };
    // Safari has no requestIdleCallback.
    if (!window.requestIdleCallback) {
      const timer = setTimeout(start, 1000);
      return () => clearTimeout(timer);
    }
    const id = requestIdleCallback(start, { timeout: 3000 });
    return () => cancelIdleCallback(id);
  }, []);

  // Console easter egg
  useEffect(() => {
    console.log(
      "%c> narun@console:~$ %cwhoami",
      "color: #00ff88; font-family: monospace; font-size: 14px;",
      "color: #fff; font-family: monospace; font-size: 14px;"
    );
    console.log(
      "%cFounder-grade engineer. If you're reading this, we should talk.\nhttps://l.narun.in/meet",
      "color: #b8b8b8; font-family: monospace; font-size: 12px;"
    );
  }, []);

  useEffect(() => {
    const savedMode = localStorage.getItem(MODE_STORAGE_KEY) as ColorMode | null;
    const savedGrid = localStorage.getItem(GRID_STORAGE_KEY) as GridStyle | null;
    const savedSettings = localStorage.getItem(GRID_SETTINGS_KEY);

    // Follow system theme by default
    const systemPrefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
    const modeToApply: ColorMode = savedMode || (systemPrefersDark ? "dark" : "light");

    // Detect mobile
    const isMobile = window.innerWidth <= 768;

    // Default grid styles based on device and theme
    // Desktop: light = hex, dark = pulse
    // Mobile: light = glitch, dark = pulse
    let defaultGrid: GridStyle;
    let defaultSettings = { ...DEFAULT_SETTINGS };

    if (isMobile) {
      defaultGrid = modeToApply === "light" ? "glitch" : "pulse";
      defaultSettings.hoverEffect = "ripple";
    } else {
      defaultGrid = modeToApply === "light" ? "hex" : "pulse";
    }

    const gridToApply = savedGrid || defaultGrid;

    // Browser-only preference: set after hydration so the first render matches the server.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setColorMode(modeToApply);
    setGridStyle(gridToApply);
    if (savedSettings) {
      try {
        setGridSettings({ ...defaultSettings, ...JSON.parse(savedSettings) });
      } catch {}
    } else if (isMobile) {
      setGridSettings(defaultSettings);
    }
    applyTheme(themes[0], modeToApply);
    setIsLocal(isLocalHost());
    setMounted(true);
  }, []);

  // Smooth scroll with Lenis
  useEffect(() => {
    const isMobile = window.innerWidth <= 768;
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const lenis = new Lenis({
      duration: isMobile ? 0.8 : 1.2,
      easing: (t) => Math.min(1, 1.001 - Math.pow(2, -10 * t)),
      // Firefox already smooths wheel scrolling; layering Lenis on top makes it judder.
      smoothWheel: !reduceMotion && !/firefox/i.test(navigator.userAgent),
      touchMultiplier: isMobile ? 1.5 : 2,
    });

    // Expose globally for nav links
    (window as any).lenis = lenis;

    // Run frames only while a scroll is in progress. An always-on loop keeps the
    // browser producing 60-120 frames a second on an idle page.
    let rafId = 0;
    let awakeUntil = 0;
    const raf = (time: number) => {
      lenis.raf(time);
      rafId = lenis.isScrolling === "smooth" || time < awakeUntil ? requestAnimationFrame(raf) : 0;
    };
    const wake = () => {
      awakeUntil = performance.now() + 200;
      if (rafId) return;
      lenis.time = 0; // forget the idle gap, or the animation would jump to its end
      rafId = requestAnimationFrame(raf);
    };
    window.addEventListener("wheel", wake, { passive: true, capture: true });

    // Handle anchor link clicks
    const handleAnchorClick = (e: MouseEvent) => {
      const target = e.target as HTMLElement;
      const anchor = target.closest('a[href^="#"], a[href^="/#"]');
      if (anchor) {
        let href = anchor.getAttribute("href");
        if (href && href.startsWith("/#")) {
          if (window.location.pathname !== "/") return; // let Next navigate home
          href = href.slice(1);
        }
        if (href && href !== "#") {
          e.preventDefault();
          const element = document.querySelector(href);
          if (element) {
            lenis.scrollTo(element as HTMLElement, { offset: -80, immediate: reduceMotion });
            wake();
          }
        }
      }
    };

    document.addEventListener("click", handleAnchorClick);

    return () => {
      document.removeEventListener("click", handleAnchorClick);
      window.removeEventListener("wheel", wake, { capture: true });
      cancelAnimationFrame(rafId);
      lenis.destroy();
    };
  }, []);

  const cycleGrid = () => {
    const currentIndex = GRID_STYLES.indexOf(gridStyle);
    const nextIndex = (currentIndex + 1) % GRID_STYLES.length;
    const newStyle = GRID_STYLES[nextIndex];
    setGridStyle(newStyle);
    localStorage.setItem(GRID_STORAGE_KEY, newStyle);
  };

  const updateGridSettings = (updates: Partial<GridSettings>) => {
    const newSettings = { ...gridSettings, ...updates };
    setGridSettings(newSettings);
    localStorage.setItem(GRID_SETTINGS_KEY, JSON.stringify(newSettings));
  };

  return (
    <>
      <style jsx global>{`
        :root {
          --ff-display: ${displayFont.style.fontFamily};
          --ff-mono: ${monoFont.style.fontFamily};
        }
      `}</style>

      {/* Global Site Tag (gtag.js) - Google Analytics */}
      {mounted && !isLocal && <Script
        strategy="afterInteractive"
        src={`https://www.googletagmanager.com/gtag/js?id=${gtag.GA_TRACKING_ID}`}
      />}
      {mounted && !isLocal && <Script
        id="gtag-init"
        strategy="afterInteractive"
        dangerouslySetInnerHTML={{
          __html: `
            window.dataLayer = window.dataLayer || [];
            function gtag(){dataLayer.push(arguments);}
            gtag('js', new Date());
            // GA4 enhanced measurement already sends a page_view on in-app
            // navigation, so sending one by hand would count every page twice.
            gtag('config', '${gtag.GA_TRACKING_ID}');
          `,
        }}
      />}

      {/* Workshop Background */}
      {mounted && (
        <WorkshopBackground
          style={gridStyle}
          intensity={gridSettings.intensity}
          hoverEffect={gridSettings.hoverEffect}
          hoverRadius={gridSettings.hoverRadius}
          hoverStrength={gridSettings.hoverStrength}
          glowEnabled={gridSettings.glowEnabled}
          glowIntensity={gridSettings.glowIntensity}
        />
      )}

      <Component {...pageProps} />

      {/* Control Panel - only on localhost */}
      {mounted && isLocal && (
        <div className="controls">
          {/* Settings Toggle */}
          <button
            className="control-btn"
            onClick={() => setShowSettings(!showSettings)}
            aria-label="Grid settings"
            title="Settings"
          >
            <HiAdjustments />
          </button>

          {/* Grid Style Toggle */}
          <button
            className="control-btn"
            onClick={cycleGrid}
            aria-label={`Grid style: ${gridStyle}`}
            title={`Grid: ${gridStyle}`}
          >
            <HiViewGrid />
            <span className="control-btn__label">{gridStyle}</span>
          </button>
        </div>
      )}

      {/* Settings Panel - only on localhost */}
      {mounted && isLocal && showSettings && (
        <div className="settings-panel settings-panel--open">
          <div className="settings-panel__header">
            <span>Grid Settings</span>
            <button onClick={() => setShowSettings(false)}>&times;</button>
          </div>

          <div className="settings-panel__group">
            <label>Grid Style</label>
            <div className="settings-panel__buttons">
              {GRID_STYLES.map((s) => (
                <button
                  key={s}
                  className={gridStyle === s ? "active" : ""}
                  onClick={() => {
                    setGridStyle(s);
                    localStorage.setItem(GRID_STORAGE_KEY, s);
                  }}
                >
                  {s}
                </button>
              ))}
            </div>
          </div>

          <div className="settings-panel__group">
            <label>Intensity: {gridSettings.intensity}%</label>
            <input
              type="range"
              min="0"
              max="100"
              value={gridSettings.intensity}
              onChange={(e) => updateGridSettings({ intensity: Number(e.target.value) })}
            />
          </div>

          <div className="settings-panel__group">
            <label>Hover Effect</label>
            <div className="settings-panel__buttons">
              {HOVER_EFFECTS.map((effect) => (
                <button
                  key={effect}
                  className={gridSettings.hoverEffect === effect ? "active" : ""}
                  onClick={() => updateGridSettings({ hoverEffect: effect })}
                >
                  {effect}
                </button>
              ))}
            </div>
          </div>

          <div className="settings-panel__group">
            <label>Hover Radius: {gridSettings.hoverRadius}px</label>
            <input
              type="range"
              min="50"
              max="300"
              value={gridSettings.hoverRadius}
              onChange={(e) => updateGridSettings({ hoverRadius: Number(e.target.value) })}
            />
          </div>

          <div className="settings-panel__group">
            <label>Hover Strength: {gridSettings.hoverStrength}%</label>
            <input
              type="range"
              min="0"
              max="100"
              value={gridSettings.hoverStrength}
              onChange={(e) => updateGridSettings({ hoverStrength: Number(e.target.value) })}
            />
          </div>

          <div className="settings-panel__group">
            <label style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <input
                type="checkbox"
                checked={gridSettings.glowEnabled}
                onChange={(e) => updateGridSettings({ glowEnabled: e.target.checked })}
                style={{ width: "auto", margin: 0 }}
              />
              Mouse Glow
            </label>
          </div>

          {gridSettings.glowEnabled && (
            <div className="settings-panel__group">
              <label>Glow Intensity: {gridSettings.glowIntensity}%</label>
              <input
                type="range"
                min="10"
                max="100"
                value={gridSettings.glowIntensity}
                onChange={(e) => updateGridSettings({ glowIntensity: Number(e.target.value) })}
              />
            </div>
          )}

          <button
            className="settings-panel__reset"
            onClick={() => {
              setGridSettings(DEFAULT_SETTINGS);
              localStorage.setItem(GRID_SETTINGS_KEY, JSON.stringify(DEFAULT_SETTINGS));
            }}
          >
            Reset to Defaults
          </button>
        </div>
      )}
    </>
  );
};

export default App;
