"use client";
import { useEffect, useMemo, useState } from "react";
import viewer from "@/config/viewer.json";
import EegCanvas, { type Trace } from "@/components/EegCanvas";
import RecordingTimeline, { TimelineLegend } from "@/components/RecordingTimeline";
import { detections, formatClock, type Interval, type Recording } from "@/lib/recording";

function montageSignals(rec: Recording, montage: string): { label: string; data: Float32Array }[] {
  const index = (name: string) => rec.channels.indexOf(name);
  const scalp = rec.channels.filter((c) => c !== "ECG");
  const pairs = viewer.montages.find((m) => m.name === montage)?.pairs ?? [];
  if (pairs.length) {
    return pairs.map(([a, b]) => {
      const sa = rec.signals[index(a)];
      const sb = rec.signals[index(b)];
      const out = new Float32Array(sa.length);
      for (let i = 0; i < sa.length; i++) out[i] = sa[i] - sb[i];
      return { label: `${a}-${b}`, data: out };
    });
  }
  const n = rec.signals[0].length;
  const mean = new Float32Array(n);
  scalp.forEach((c) => {
    const s = rec.signals[index(c)];
    for (let i = 0; i < n; i++) mean[i] += s[i] / scalp.length;
  });
  return scalp.map((c) => {
    const s = rec.signals[index(c)];
    const out = new Float32Array(n);
    for (let i = 0; i < n; i++) out[i] = s[i] - mean[i];
    return { label: `${c}-Avg`, data: out };
  });
}

function Select<T extends string | number>({ label, value, options, onChange, format }: {
  label: string;
  value: T;
  options: T[];
  onChange: (v: T) => void;
  format?: (v: T) => string;
}) {
  return (
    <label className="flex items-center gap-2 text-xs" style={{ color: "var(--text-secondary)" }}>
      <span className="label">{label}</span>
      <select
        value={String(value)}
        onChange={(e) => onChange(options.find((o) => String(o) === e.target.value) as T)}
        className="px-2 py-1 rounded-md text-xs font-medium outline-none"
        style={{ background: "var(--card-bg)", border: "1px solid var(--border)", color: "var(--text-primary)" }}
      >
        {options.map((o) => (
          <option key={String(o)} value={String(o)}>{format ? format(o) : String(o)}</option>
        ))}
      </select>
    </label>
  );
}

function NavButton({ onClick, children, title }: { onClick: () => void; children: React.ReactNode; title: string }) {
  return (
    <button onClick={onClick} title={title}
      className="px-2.5 py-1 rounded-md text-xs font-medium transition-colors"
      style={{ background: "var(--card-bg)", border: "1px solid var(--border)", color: "var(--text-primary)" }}>
      {children}
    </button>
  );
}

export default function EEGReviewView({ rec, seek }: { rec: Recording; seek: { sec: number } | null }) {
  const [montage, setMontage] = useState(viewer.montages[0].name);
  const [sensitivity, setSensitivity] = useState(viewer.defaultSensitivity);
  const [pageSec, setPageSec] = useState(viewer.defaultPageSec);
  const [showEcg, setShowEcg] = useState(true);
  const [startSec, setStartSec] = useState(0);

  const maxStart = Math.max(0, rec.durationSec - pageSec);
  const clamp = (t: number) => Math.min(maxStart, Math.max(0, t));
  const lead = viewer.seekLeadSec;

  useEffect(() => {
    if (seek) setStartSec(Math.min(Math.max(0, rec.durationSec - viewer.defaultPageSec), Math.max(0, seek.sec - lead)));
  }, [seek, rec.durationSec, lead]);

  const found = useMemo(() => detections(rec), [rec]);
  const signals = useMemo(() => montageSignals(rec, montage), [rec, montage]);
  const traces: Trace[] = useMemo(() => {
    const eeg: Trace[] = signals.map((s) => ({ ...s, sensitivity, tone: "eeg" }));
    if (!showEcg) return eeg;
    return [...eeg, { label: "ECG", data: rec.signals[rec.channels.indexOf("ECG")], sensitivity: viewer.ecgSensitivity, tone: "ecg" }];
  }, [signals, sensitivity, showEcg, rec]);

  const jump = (events: Interval[], dir: 1 | -1) => {
    const anchor = startSec + lead;
    const target = dir === 1
      ? events.find((e) => e.start > anchor + 0.01)
      : [...events].reverse().find((e) => e.start < anchor - 0.01);
    if (target) setStartSec(clamp(target.start - lead));
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLSelectElement || e.target instanceof HTMLInputElement) return;
      if (e.key === "ArrowRight") setStartSec((s) => Math.min(maxStart, s + pageSec));
      if (e.key === "ArrowLeft") setStartSec((s) => Math.max(0, s - pageSec));
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [pageSec, maxStart]);

  const inView = rec.spasms
    .map((s, i) => ({ ...s, n: i + 1 }))
    .filter((s) => s.end > startSec && s.start < startSec + pageSec);

  return (
    <div className="px-4 pt-6 pb-8 md:px-8 space-y-4 max-w-[1500px] mx-auto w-full">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold" style={{ letterSpacing: "-0.02em" }}>EEG review</h1>
          <p className="text-sm" style={{ color: "var(--text-secondary)" }}>
            {rec.notchHz} Hz notch · {rec.bandpassHz[0]}–{rec.bandpassHz[1]} Hz band-pass · {rec.fs} Hz · the same signal the models are trained on
          </p>
        </div>
        <div className="font-mono text-sm tabular-nums" style={{ color: "var(--text-secondary)" }}>
          {formatClock(startSec, 1)} – {formatClock(startSec + pageSec, 1)} <span style={{ color: "var(--text-muted)" }}>/ {formatClock(rec.durationSec)}</span>
        </div>
      </div>

      <div className="card p-3 flex flex-wrap items-center gap-x-5 gap-y-2">
        <Select label="Montage" value={montage} options={viewer.montages.map((m) => m.name)} onChange={setMontage} />
        <Select label="Sensitivity" value={sensitivity} options={viewer.sensitivityOptions} onChange={setSensitivity} format={(v) => `${v} µV/mm`} />
        <Select label="Page" value={pageSec} options={viewer.pageSecOptions} onChange={(v) => { setPageSec(v); setStartSec((s) => Math.min(Math.max(0, rec.durationSec - v), s)); }} format={(v) => `${v} s`} />
        <label className="flex items-center gap-2 text-xs cursor-pointer" style={{ color: "var(--text-secondary)" }}>
          <input type="checkbox" checked={showEcg} onChange={(e) => setShowEcg(e.target.checked)} />
          <span className="label">ECG</span>
        </label>
        <div className="flex-1" />
        <div className="flex flex-wrap gap-1.5">
          <NavButton title="Previous page (←)" onClick={() => setStartSec((s) => clamp(s - pageSec))}>← Page</NavButton>
          <NavButton title="Next page (→)" onClick={() => setStartSec((s) => clamp(s + pageSec))}>Page →</NavButton>
          <NavButton title="Previous clinician-marked spasm" onClick={() => jump(rec.spasms, -1)}>← Spasm</NavButton>
          <NavButton title="Next clinician-marked spasm" onClick={() => jump(rec.spasms, 1)}>Spasm →</NavButton>
          <NavButton title="Previous model detection" onClick={() => jump(found, -1)}>← Detection</NavButton>
          <NavButton title="Next model detection" onClick={() => jump(found, 1)}>Detection →</NavButton>
        </div>
      </div>

      <div className="card p-3 md:p-4 overflow-hidden">
        <EegCanvas rec={rec} traces={traces} found={found} startSec={startSec} pageSec={pageSec} />
        <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
          <TimelineLegend />
          <span className="text-[11px]" style={{ color: "var(--text-muted)" }}>
            {inView.length ? `In view: ${inView.map((s) => `Spasm ${s.n}`).join(", ")}` : "No clinician-marked spasm in view"} · ← → to page
          </span>
        </div>
      </div>

      <div className="card p-4">
        <div className="flex items-center justify-between mb-2">
          <span className="label">Whole recording · click to jump</span>
        </div>
        <RecordingTimeline rec={rec} found={found} height={72} view={{ start: startSec, end: startSec + pageSec }}
          onSeek={(t) => setStartSec(clamp(t - pageSec / 2))} />
      </div>
    </div>
  );
}
