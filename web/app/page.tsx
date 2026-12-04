"use client";
import { useEffect, useState } from "react";
import Sidebar from "@/components/Sidebar";
import TopBar from "@/components/TopBar";
import OverviewView from "@/components/views/OverviewView";
import EEGReviewView from "@/components/views/EEGReviewView";
import EventsView from "@/components/views/EventsView";
import DocsView from "@/components/views/DocsView";
import { useRecording } from "@/lib/recording";

export type NavId = "overview" | "eeg" | "events" | "method";

const VIEWS: NavId[] = ["overview", "eeg", "events", "method"];

export default function Dashboard() {
  const [activeView, setActiveView] = useState<NavId>("overview");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [eegSeek, setEegSeek] = useState<{ sec: number } | null>(null);
  const { recording, error } = useRecording();

  useEffect(() => {
    const [view, sec] = window.location.hash.slice(1).split("/");
    if (VIEWS.includes(view as NavId)) setActiveView(view as NavId);
    if (view === "eeg" && sec && !Number.isNaN(Number(sec))) setEegSeek({ sec: Number(sec) });
  }, []);

  function showView(view: NavId) {
    setActiveView(view);
    window.history.replaceState(null, "", `#${view}`);
  }

  function openEeg(sec: number) {
    setEegSeek({ sec });
    setActiveView("eeg");
    window.history.replaceState(null, "", `#eeg/${Math.round(sec * 10) / 10}`);
  }

  return (
    <div className="flex h-screen overflow-hidden" style={{ background: "var(--page-bg)" }}>
      {sidebarOpen && (
        <div
          className="fixed inset-0 bg-black/50 z-30 md:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      <Sidebar
        activeView={activeView}
        onNavChange={showView}
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        spasmCount={recording?.spasms.length ?? 0}
      />

      <div className="flex-1 flex flex-col md:ml-60 min-w-0 overflow-hidden">
        <TopBar activeView={activeView} onMenuClick={() => setSidebarOpen(true)} />

        <div className="flex-1 overflow-y-auto">
          {!recording && (
            <div className="p-10 text-sm" style={{ color: error ? "var(--red)" : "var(--text-secondary)" }}>
              {error ? `Could not load the recording: ${error}` : "Loading recording…"}
            </div>
          )}
          {recording && activeView === "overview" && <OverviewView rec={recording} onOpenEeg={openEeg} />}
          {recording && activeView === "eeg"      && <EEGReviewView rec={recording} seek={eegSeek} />}
          {recording && activeView === "events"   && <EventsView rec={recording} onOpenEeg={openEeg} />}
          {recording && activeView === "method"   && <DocsView rec={recording} />}
        </div>
      </div>
    </div>
  );
}
