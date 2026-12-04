"use client";
import { useMemo, useState } from "react";
import { formatClock, reviewEvents, type Recording, type ReviewEvent } from "@/lib/recording";

const KINDS: Record<ReviewEvent["kind"], { label: string; color: string; bg: string; border: string }> = {
  matched: { label: "Marked + detected", color: "var(--teal)", bg: "var(--teal-light)", border: "var(--teal-border)" },
  missed: { label: "Marked, missed", color: "var(--red)", bg: "var(--red-light)", border: "var(--red-border)" },
  "false-alarm": { label: "False alarm", color: "var(--amber)", bg: "var(--amber-light)", border: "var(--amber-border)" },
};

type Filter = "all" | ReviewEvent["kind"];

export default function EventsView({ rec, onOpenEeg }: { rec: Recording; onOpenEeg: (sec: number) => void }) {
  const events = useMemo(() => reviewEvents(rec), [rec]);
  const [filter, setFilter] = useState<Filter>("all");
  const shown = filter === "all" ? events : events.filter((e) => e.kind === filter);
  const count = (k: Filter) => (k === "all" ? events.length : events.filter((e) => e.kind === k).length);

  return (
    <div className="px-4 pt-6 pb-8 md:px-8 space-y-4 max-w-[1100px] mx-auto w-full">
      <div>
        <h1 className="text-xl font-semibold" style={{ letterSpacing: "-0.02em" }}>Events</h1>
        <p className="text-sm" style={{ color: "var(--text-secondary)" }}>
          Every clinician-marked spasm and every model detection, side by side. A spasm counts as detected when a detection overlaps it.
        </p>
      </div>

      <div className="flex flex-wrap gap-2">
        {(["all", "matched", "missed", "false-alarm"] as Filter[]).map((k) => {
          const active = filter === k;
          const style = k === "all" ? null : KINDS[k];
          return (
            <button key={k} onClick={() => setFilter(k)}
              className="px-3 py-1.5 rounded-full text-xs font-semibold"
              style={{
                background: active ? (style?.bg ?? "var(--blue-light)") : "var(--card-bg)",
                border: `1px solid ${active ? (style?.border ?? "var(--blue-border)") : "var(--border)"}`,
                color: active ? (style?.color ?? "var(--blue)") : "var(--text-secondary)",
              }}>
              {k === "all" ? "All" : KINDS[k].label} · {count(k)}
            </button>
          );
        })}
      </div>

      <div className="card overflow-x-auto">
        <table className="w-full text-sm min-w-[640px]">
          <thead>
            <tr className="label text-left" style={{ borderBottom: "1px solid var(--border)" }}>
              <th className="px-4 py-3 font-semibold">Event</th>
              <th className="px-4 py-3 font-semibold">Start</th>
              <th className="px-4 py-3 font-semibold">Duration</th>
              <th className="px-4 py-3 font-semibold">Peak model probability</th>
              <th className="px-4 py-3 font-semibold">Status</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {shown.map((e) => {
              const k = KINDS[e.kind];
              return (
                <tr key={`${e.kind}-${e.start}`} style={{ borderTop: "1px solid var(--border)" }}>
                  <td className="px-4 py-2.5 font-medium">{e.spasmNumber ? `Spasm ${e.spasmNumber}` : "Detection"}</td>
                  <td className="px-4 py-2.5 font-mono">{formatClock(e.start, 1)}</td>
                  <td className="px-4 py-2.5 font-mono">{(e.end - e.start).toFixed(1)} s</td>
                  <td className="px-4 py-2.5">
                    <div className="flex items-center gap-2">
                      <div className="w-24 h-1.5 rounded-full overflow-hidden" style={{ background: "var(--border)" }}>
                        <div className="h-full rounded-full" style={{ width: `${e.peak * 100}%`, background: "var(--blue)" }} />
                      </div>
                      <span className="font-mono text-xs">{e.peak.toFixed(2)}</span>
                    </div>
                  </td>
                  <td className="px-4 py-2.5">
                    <span className="px-2 py-0.5 rounded-full text-[11px] font-semibold"
                      style={{ background: k.bg, color: k.color, border: `1px solid ${k.border}` }}>{k.label}</span>
                  </td>
                  <td className="px-4 py-2.5 text-right">
                    <button onClick={() => onOpenEeg(e.start)} className="text-xs font-semibold" style={{ color: "var(--blue)" }}>View EEG →</button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
