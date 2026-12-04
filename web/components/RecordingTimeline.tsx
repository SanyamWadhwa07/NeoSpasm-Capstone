"use client";
import { clusters, formatClock, windowInterval, type Detection, type Interval, type Recording } from "@/lib/recording";

const W = 1000;

export default function RecordingTimeline({
  rec,
  found,
  onSeek,
  view,
  height = 120,
}: {
  rec: Recording;
  found: Detection[];
  onSeek: (sec: number) => void;
  view?: Interval;
  height?: number;
}) {
  const dur = rec.durationSec;
  const x = (t: number) => (t / dur) * W;
  const laneH = 14;
  const probTop = laneH * 2 + 6;
  const probH = height - probTop - 2;
  const y = (p: number) => probTop + probH - p * probH;

  const path = rec.model.probabilities
    .map((p, i) => {
      const w = windowInterval(rec.model, i);
      return `${i ? "L" : "M"}${x((w.start + w.end) / 2).toFixed(2)},${y(p).toFixed(2)}`;
    })
    .join(" ");
  const minutes = Array.from({ length: Math.floor(dur / 60) + 1 }, (_, m) => m * 60);

  return (
    <div className="w-full">
      <div
        className="relative w-full cursor-pointer"
        style={{ height }}
        onClick={(e) => {
          const r = e.currentTarget.getBoundingClientRect();
          onSeek(((e.clientX - r.left) / r.width) * dur);
        }}
      >
        <svg viewBox={`0 0 ${W} ${height}`} preserveAspectRatio="none" className="absolute inset-0 w-full h-full">
          {clusters(rec.spasms).map((c) => (
            <rect key={c.first} x={x(c.start)} y={0} width={Math.max(1, x(c.end) - x(c.start))} height={height}
              fill="var(--red)" opacity={0.06} />
          ))}
          {view && (
            <rect x={x(view.start)} y={0} width={Math.max(2, x(view.end) - x(view.start))} height={height}
              fill="var(--blue)" opacity={0.12} />
          )}
          {minutes.map((t) => (
            <line key={t} x1={x(t)} x2={x(t)} y1={0} y2={height} stroke="var(--border)" vectorEffect="non-scaling-stroke" />
          ))}
          {rec.spasms.map((s, i) => (
            <rect key={i} x={x(s.start)} y={2} width={Math.max(2, x(s.end) - x(s.start))} height={laneH - 4} fill="var(--red)" />
          ))}
          {found.map((d, i) => (
            <rect key={i} x={x(d.start)} y={laneH + 2} width={Math.max(2, x(d.end) - x(d.start))} height={laneH - 4} fill="var(--amber)" />
          ))}
          <path d={`${path} L${W},${probTop + probH} L0,${probTop + probH} Z`} fill="var(--blue)" opacity={0.15} />
          <path d={path} fill="none" stroke="var(--blue)" strokeWidth={1.25} vectorEffect="non-scaling-stroke" />
          <line x1={0} x2={W} y1={y(rec.model.threshold)} y2={y(rec.model.threshold)} stroke="var(--amber)"
            strokeDasharray="4 4" vectorEffect="non-scaling-stroke" />
        </svg>
      </div>
      <div className="relative h-4 mt-1">
        {minutes.map((t) => (
          <span key={t} className="absolute font-mono text-[10px] -translate-x-1/2" style={{ left: `${(t / dur) * 100}%`, color: "var(--text-muted)" }}>
            {formatClock(t)}
          </span>
        ))}
      </div>
    </div>
  );
}

export function TimelineLegend() {
  const item = (color: string, label: string, dashed = false) => (
    <span className="flex items-center gap-1.5">
      <span className="inline-block w-3" style={{ height: dashed ? 0 : 6, borderTop: dashed ? `2px dashed ${color}` : undefined, background: dashed ? undefined : color, borderRadius: 2 }} />
      {label}
    </span>
  );
  return (
    <div className="flex flex-wrap gap-x-4 gap-y-1 text-[11px]" style={{ color: "var(--text-secondary)" }}>
      {item("var(--red)", "Clinician-marked spasm")}
      {item("var(--amber)", "Model detection")}
      {item("var(--blue)", "Model spasm probability")}
      {item("var(--amber)", "Decision threshold", true)}
    </div>
  );
}
