"use client";
import { useState, useEffect } from "react";
import viewer from "@/config/viewer.json";
import type { NavId } from "@/app/page";

const viewLabels: Record<NavId, string> = {
  overview: "Overview",
  eeg:      "EEG review",
  events:   "Events",
  method:   "Method",
};

export default function TopBar({
  activeView,
  onMenuClick,
}: {
  activeView: NavId;
  onMenuClick: () => void;
}) {
  const [theme, setTheme] = useState<"light" | "dark">("light");

  useEffect(() => {
    const current = document.documentElement.getAttribute("data-theme");
    setTheme(current === "dark" ? "dark" : "light");
  }, []);

  function toggleTheme() {
    const next = theme === "dark" ? "light" : "dark";
    setTheme(next);
    document.documentElement.setAttribute("data-theme", next);
    try { localStorage.setItem("neospasm-theme", next); } catch {}
  }

  return (
    <header className="h-14 flex items-center px-4 md:px-6 gap-3 sticky top-0 z-30"
      style={{ background: "var(--topbar-bg)", backdropFilter: "blur(8px)", borderBottom: "1px solid var(--border)" }}>

      <button
        className="md:hidden w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0 transition-colors"
        style={{ background: "var(--card-bg)", border: "1px solid var(--border)", color: "var(--text-secondary)" }}
        onClick={onMenuClick}
        aria-label="Open menu"
      >
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round">
          <line x1="4" y1="7" x2="20" y2="7"/><line x1="4" y1="12" x2="20" y2="12"/><line x1="4" y1="17" x2="20" y2="17"/>
        </svg>
      </button>

      <div className="flex items-center gap-2 text-sm min-w-0">
        <span className="font-semibold" style={{ color: "var(--text-primary)" }}>{viewLabels[activeView]}</span>
        <span className="hidden sm:block" style={{ color: "var(--text-muted)" }}>·</span>
        <span className="hidden sm:block truncate" style={{ color: "var(--text-secondary)" }}>{viewer.recordingLabel}</span>
      </div>

      <div className="flex-1" />

      <a href={viewer.repoUrl} target="_blank" rel="noreferrer"
        className="hidden sm:flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-sm font-medium"
        style={{ background: "var(--card-bg)", border: "1px solid var(--border)", color: "var(--text-secondary)", boxShadow: "var(--shadow-xs)" }}>
        GitHub
      </a>

      <button onClick={toggleTheme}
        className="w-8 h-8 rounded-lg flex items-center justify-center transition-colors"
        style={{ background: "var(--card-bg)", border: "1px solid var(--border)", color: "var(--text-secondary)", boxShadow: "var(--shadow-xs)" }}
        aria-label={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}>
        {theme === "dark" ? (
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <circle cx="12" cy="12" r="4"/>
            <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/>
          </svg>
        ) : (
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>
          </svg>
        )}
      </button>
    </header>
  );
}
