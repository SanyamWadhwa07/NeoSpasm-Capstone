"use client";
import viewer from "@/config/viewer.json";
import type { NavId } from "@/app/page";

const nav = [
  {
    group: "Review",
    items: [
      { id: "overview", label: "Overview",   icon: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z" },
      { id: "eeg",      label: "EEG review", icon: "M3 12 Q5 6 7 12 Q9 18 11 12 Q13 6 15 12 Q17 18 19 12 Q21 6 23 12", polyline: true },
      { id: "events",   label: "Events",     icon: "M13 2L3 14h9l-1 8 10-12h-9l1-8z", badge: true },
    ],
  },
  {
    group: "About",
    items: [
      { id: "method", label: "Method", icon: "M12 22c5.523 0 10-4.477 10-10S17.523 2 12 2 2 6.477 2 12s4.477 10 10 10zM9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3M12 17h.01" },
    ],
  },
];

function NavIcon({ d, polyline }: { d: string; polyline?: boolean }) {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round">
      {polyline ? <polyline points={d.replace(/M|Q/g, " ")} /> : <path d={d} />}
    </svg>
  );
}

export default function Sidebar({
  activeView,
  onNavChange,
  isOpen,
  onClose,
  spasmCount,
}: {
  spasmCount: number;
  activeView: NavId;
  onNavChange: (id: NavId) => void;
  isOpen: boolean;
  onClose: () => void;
}) {
  function handleNav(id: NavId) {
    onNavChange(id);
    onClose();
  }

  return (
    <aside
      className={`fixed left-0 top-0 h-screen w-60 flex flex-col z-40 sidebar-texture transition-transform duration-200 ease-in-out ${
        isOpen ? "translate-x-0" : "-translate-x-full md:translate-x-0"
      }`}
      style={{ background: "var(--sidebar-bg)", borderRight: "1px solid var(--sidebar-border)" }}
    >
      <div className="px-5 pt-6 pb-5" style={{ borderBottom: "1px solid var(--sidebar-border)" }}>
        <div className="flex items-center gap-3">
          <div className="relative w-8 h-8 flex-shrink-0">
            <div className="absolute inset-0 rounded-lg bg-blue-600 opacity-20 blur-sm" />
            <div className="relative w-8 h-8 rounded-lg flex items-center justify-center"
              style={{ background: "linear-gradient(135deg, #2563EB, #1D4ED8)" }}>
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
                <path d="M3 12 Q5 5 8 12 Q11 19 14 12 Q17 5 21 12"
                  stroke="white" strokeWidth="2.5" strokeLinecap="round" fill="none"/>
              </svg>
            </div>
          </div>
          <div>
            <div className="text-white font-semibold text-[15px] leading-none tracking-tight">
              Neo<span style={{ color: "#FF5C5C" }}>Spasm</span>
            </div>
            <div className="text-[10px] mt-0.5" style={{ color: "rgba(255,255,255,0.35)", letterSpacing: "0.06em" }}>
              EEG REVIEW
            </div>
          </div>
        </div>
      </div>

      <nav className="flex-1 px-3 py-4 space-y-5 overflow-y-auto">
        {nav.map((group) => (
          <div key={group.group}>
            <div className="px-2 mb-1.5 text-[10px] font-semibold tracking-widest uppercase"
              style={{ color: "rgba(255,255,255,0.22)" }}>
              {group.group}
            </div>
            <div className="space-y-0.5">
              {group.items.map((item) => {
                const isActive = activeView === item.id;
                return (
                  <button
                    key={item.id}
                    onClick={() => handleNav(item.id as NavId)}
                    className="w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-left text-sm font-medium transition-all relative"
                    style={{
                      background:  isActive ? "rgba(255,255,255,0.09)" : "transparent",
                      color:       isActive ? "rgba(255,255,255,0.95)" : "rgba(255,255,255,0.45)",
                    }}
                  >
                    <NavIcon d={item.icon} polyline={item.polyline} />
                    <span className="flex-1">{item.label}</span>
                    {item.badge && spasmCount > 0 && (
                      <span className="text-[10px] font-bold px-1.5 py-0.5 rounded-full"
                        style={{ background: "rgba(217,48,37,0.3)", color: "#FF7070" }}>
                        {spasmCount}
                      </span>
                    )}
                  </button>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      <div className="px-5 py-4 space-y-2" style={{ borderTop: "1px solid var(--sidebar-border)" }}>
        <div className="text-[12px] font-semibold" style={{ color: "rgba(255,255,255,0.8)" }}>{viewer.recordingLabel}</div>
        <div className="text-[10px]" style={{ color: "rgba(255,255,255,0.35)" }}>{viewer.recordingSource}</div>
        <a href={viewer.repoUrl} target="_blank" rel="noreferrer"
          className="flex items-center gap-2 text-[12px] pt-1" style={{ color: "rgba(255,255,255,0.55)" }}>
          <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor">
            <path d="M12 .5C5.65.5.5 5.65.5 12a11.5 11.5 0 0 0 7.86 10.92c.58.1.79-.25.79-.56v-2c-3.2.7-3.87-1.37-3.87-1.37-.52-1.33-1.28-1.69-1.28-1.69-1.05-.72.08-.7.08-.7 1.16.08 1.77 1.19 1.77 1.19 1.03 1.77 2.7 1.26 3.36.96.1-.75.4-1.26.73-1.55-2.55-.29-5.24-1.28-5.24-5.68 0-1.26.45-2.28 1.19-3.09-.12-.29-.52-1.46.11-3.05 0 0 .97-.31 3.17 1.18a11 11 0 0 1 5.77 0c2.2-1.49 3.17-1.18 3.17-1.18.63 1.59.23 2.76.11 3.05.74.81 1.19 1.83 1.19 3.09 0 4.41-2.69 5.38-5.26 5.67.41.36.78 1.06.78 2.14v3.17c0 .31.21.67.8.56A11.5 11.5 0 0 0 23.5 12C23.5 5.65 18.35.5 12 .5z"/>
          </svg>
          Source on GitHub
        </a>
      </div>
    </aside>
  );
}
