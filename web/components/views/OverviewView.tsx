"use client";
import { useMemo } from "react";
import viewer from "@/config/viewer.json";
import RecordingTimeline, { TimelineLegend } from "@/components/RecordingTimeline";
import { clusters, detections, formatClock, formatDuration, reviewEvents, type Recording } from "@/lib/recording";

function Stat({ label, value, sub, tone }: { label: string; value: string; sub: string; tone?: string }) {
  return (
    <div className="card p-4">
      <div className="label">{label}</div>
      <div className="metric text-2xl mt-2" style={{ color: tone ?? "var(--text-primary)" }}>{value}</div>
      <div className="text-xs mt-1.5" style={{ color: "var(--text-secondary)" }}>{sub}</div>
    </div>
  );
}

export default function OverviewView({ rec, onOpenEeg }: { rec: Recording; onOpenEeg: (sec: number) => void }) {
  const found = useMemo(() => detections(rec), [rec]);
  const events = useMemo(() => reviewEvents(rec), [rec]);
  const groups = useMemo(() => clusters(rec.spasms), [rec]);

  const first = rec.spasms[0];
  const last = rec.spasms[rec.spasms.length - 1];
  const activeMin = (last.end - first.start) / 60;
  const gaps = rec.spasms.slice(1).map((s, i) => s.start - rec.spasms[i].start).sort((a, b) => a - b);
  const medianGap = gaps.length ? gaps[Math.floor(gaps.length / 2)] : 0;
  const matched = events.filter((e) => e.kind === "matched").length;
  const falseAlarms = events.filter((e) => e.kind === "false-alarm").length;
  const hours = rec.durationSec / 3600;
  const scalpCount = rec.channels.filter((c) => c !== "ECG").length;

  const minutes = Math.ceil(rec.durationSec / 60);
  const perMinute = Array.from({ length: minutes }, (_, m) => ({
    m,
    marked: rec.spasms.filter((s) => Math.floor(s.start / 60) === m).length,
    detected: found.filter((d) => Math.floor(d.start / 60) === m).length,
  }));
  const peak = Math.max(1, ...perMinute.map((p) => Math.max(p.marked, p.detected)));

  return (
    <div className="px-4 pt-6 pb-8 md:px-8 space-y-4 max-w-[1400px] mx-auto w-full">
      <div className="card p-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="label">{viewer.recordingSource}</div>
          <h1 className="text-xl font-semibold mt-1" style={{ letterSpacing: "-0.02em" }}>{viewer.recordingLabel}</h1>
          <p className="text-sm mt-1" style={{ color: "var(--text-secondary)" }}>
            {formatDuration(rec.durationSec)} · {scalpCount} scalp electrodes ({rec.channels.filter((c) => c !== "ECG").join(", ")}) + ECG · {rec.fs} Hz
          </p>
        </div>
        <button onClick={() => onOpenEeg(first.start)}
          className="px-4 py-2 rounded-lg text-sm font-semibold text-white"
          style={{ background: "linear-gradient(135deg, #2563EB, #1D4ED8)" }}>
          Review first spasm in EEG →
        </button>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <Stat label="Clinician-marked spasms" value={String(rec.spasms.length)}
          sub={`${formatClock(first.start)} to ${formatClock(last.end)} · ${(rec.spasms.length / activeMin).toFixed(1)} per min while active`} tone="var(--red)" />
        <Stat label="Clusters" value={String(groups.length)}
          sub={`gap ≤ ${viewer.clusterGapSec} s · median spacing ${medianGap.toFixed(1)} s`} />
        <Stat label="Found by the model" value={`${matched} / ${rec.spasms.length}`}
          sub={`${rec.model.name}, out-of-fold, threshold ${rec.model.threshold}`} tone="var(--teal)" />
        <Stat label="Model false alarms" value={String(falseAlarms)}
          sub={`${(falseAlarms / hours).toFixed(1)} per hour over the whole recording`} tone="var(--amber)" />
      </div>

      <div className="card p-4 md:p-5">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          <div>
            <div className="text-sm font-semibold">Whole recording</div>
            <div className="text-xs" style={{ color: "var(--text-secondary)" }}>Click anywhere to open that moment in the EEG.</div>
          </div>
          <TimelineLegend />
        </div>
        <RecordingTimeline rec={rec} found={found} onSeek={onOpenEeg} height={140} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-5 gap-4">
        <div className="card p-4 md:p-5 lg:col-span-3">
          <div className="text-sm font-semibold">Spasms per minute</div>
          <div className="text-xs mb-4" style={{ color: "var(--text-secondary)" }}>Marked by clinicians vs. detected by the model (by start time).</div>
          <div className="flex items-end gap-1.5 h-40">
            {perMinute.map((p) => (
              <button key={p.m} onClick={() => onOpenEeg(p.m * 60)} className="flex-1 h-full flex flex-col justify-end items-center gap-1 group" title={`${formatClock(p.m * 60)}: ${p.marked} marked, ${p.detected} detected`}>
                <div className="w-full flex items-end justify-center gap-0.5 flex-1">
                  <div className="w-1/2 rounded-t" style={{ height: `${(p.marked / peak) * 100}%`, background: "var(--red)", minHeight: p.marked ? 2 : 0 }} />
                  <div className="w-1/2 rounded-t" style={{ height: `${(p.detected / peak) * 100}%`, background: "var(--amber)", minHeight: p.detected ? 2 : 0 }} />
                </div>
                <span className="font-mono text-[10px]" style={{ color: "var(--text-muted)" }}>{p.m}</span>
              </button>
            ))}
          </div>
          <div className="text-[10px] text-center mt-1" style={{ color: "var(--text-muted)" }}>minute of recording</div>
        </div>

        <div className="card p-4 md:p-5 lg:col-span-2">
          <div className="text-sm font-semibold mb-3">Clusters</div>
          <table className="w-full text-sm">
            <thead>
              <tr className="label text-left">
                <th className="pb-2 font-semibold">Start</th>
                <th className="pb-2 font-semibold">Spasms</th>
                <th className="pb-2 font-semibold">Length</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {groups.map((c) => (
                <tr key={c.first} style={{ borderTop: "1px solid var(--border)" }}>
                  <td className="py-2 font-mono">{formatClock(c.start)}</td>
                  <td className="py-2 font-mono">{c.count} (#{c.first}–{c.first + c.count - 1})</td>
                  <td className="py-2 font-mono">{formatClock(c.end - c.start)}</td>
                  <td className="py-2 text-right">
                    <button onClick={() => onOpenEeg(c.start)} className="text-xs font-semibold" style={{ color: "var(--blue)" }}>Open →</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="text-xs mt-4" style={{ color: "var(--text-secondary)" }}>
            A cluster is two or more marked spasms with no gap longer than {viewer.clusterGapSec} s between them.
          </p>
        </div>
      </div>
    </div>
  );
}
