"use client";
import { useEffect, useRef, useState } from "react";
import viewer from "@/config/viewer.json";
import { formatClock, windowInterval, type Detection, type Recording } from "@/lib/recording";

export interface Trace {
  label: string;
  data: Float32Array;
  sensitivity: number;
  tone: "eeg" | "ecg";
}

const L = viewer.layout;

function cssVar(name: string) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

function axisStep(pageSec: number) {
  return pageSec <= 10 ? 1 : pageSec <= 20 ? 2 : 5;
}

export default function EegCanvas({
  rec,
  traces,
  found,
  startSec,
  pageSec,
}: {
  rec: Recording;
  traces: Trace[];
  found: Detection[];
  startSec: number;
  pageSec: number;
}) {
  const wrapRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [width, setWidth] = useState(0);
  const [theme, setTheme] = useState("");
  const [hoverX, setHoverX] = useState<number | null>(null);

  const plotW = Math.max(0, width - L.gutterPx - 12);
  const tracesTop = L.markerLanePx;
  const probTop = tracesTop + traces.length * L.rowPx;
  const height = probTop + L.probTrackPx + L.axisPx;
  const xOf = (t: number) => L.gutterPx + ((t - startSec) / pageSec) * plotW;
  const hoverSec = hoverX == null ? null : startSec + ((hoverX - L.gutterPx) / plotW) * pageSec;

  useEffect(() => {
    const el = wrapRef.current;
    if (!el) return;
    const ro = new ResizeObserver(([entry]) => setWidth(Math.floor(entry.contentRect.width)));
    ro.observe(el);
    const mo = new MutationObserver(() => setTheme(document.documentElement.getAttribute("data-theme") ?? ""));
    mo.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    return () => {
      ro.disconnect();
      mo.disconnect();
    };
  }, []);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || width === 0) return;
    const dpr = window.devicePixelRatio || 1;
    canvas.width = width * dpr;
    canvas.height = height * dpr;
    const ctx = canvas.getContext("2d")!;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, width, height);

    const text = cssVar("--text-primary");
    const muted = cssVar("--text-muted");
    const border = cssVar("--border");
    const red = cssVar("--red");
    const amber = cssVar("--amber");
    const blue = cssVar("--blue");
    const teal = cssVar("--teal");
    const endSec = startSec + pageSec;
    const x0 = L.gutterPx;
    const x1 = L.gutterPx + plotW;

    ctx.font = `600 10px ${cssVar("--font-mono")}`;
    ctx.textBaseline = "middle";

    rec.spasms.forEach((s, i) => {
      if (s.end <= startSec || s.start >= endSec) return;
      const a = Math.max(x0, xOf(s.start));
      const b = Math.min(x1, xOf(s.end));
      ctx.fillStyle = red;
      ctx.globalAlpha = 0.1;
      ctx.fillRect(a, 0, b - a, probTop);
      ctx.globalAlpha = 1;
      ctx.fillRect(a, 2, b - a, 3);
      ctx.fillText(`Spasm ${i + 1}`, Math.min(a + 3, x1 - 56), 11);
    });

    found.forEach((d) => {
      if (d.end <= startSec || d.start >= endSec) return;
      const a = Math.max(x0, xOf(d.start));
      const b = Math.min(x1, xOf(d.end));
      ctx.fillStyle = amber;
      ctx.fillRect(a, L.markerLanePx - 5, b - a, 3);
    });

    const minorPx = (L.minorGridSec / pageSec) * plotW;
    if (minorPx >= L.minMinorGridPx) {
      ctx.strokeStyle = border;
      ctx.globalAlpha = 0.45;
      ctx.lineWidth = 1;
      ctx.beginPath();
      for (let t = Math.ceil(startSec / L.minorGridSec) * L.minorGridSec; t < endSec; t += L.minorGridSec) {
        const x = Math.round(xOf(t)) + 0.5;
        ctx.moveTo(x, tracesTop);
        ctx.lineTo(x, probTop + L.probTrackPx);
      }
      ctx.stroke();
    }
    ctx.globalAlpha = 1;
    ctx.strokeStyle = border;
    ctx.beginPath();
    for (let t = Math.ceil(startSec); t <= endSec; t += 1) {
      const x = Math.round(xOf(t)) + 0.5;
      ctx.moveTo(x, tracesTop);
      ctx.lineTo(x, probTop + L.probTrackPx);
    }
    ctx.stroke();

    const i0 = Math.max(0, Math.floor(startSec * rec.fs));
    const i1 = Math.min(rec.signals[0].length - 1, Math.ceil(endSec * rec.fs));
    ctx.save();
    ctx.beginPath();
    ctx.rect(x0, tracesTop, plotW, probTop - tracesTop);
    ctx.clip();
    traces.forEach((trace, r) => {
      const base = tracesTop + r * L.rowPx + L.rowPx / 2;
      const pxPerUv = viewer.pxPerMm / trace.sensitivity;
      ctx.strokeStyle = trace.tone === "ecg" ? teal : text;
      ctx.globalAlpha = trace.tone === "ecg" ? 0.9 : 0.82;
      ctx.lineWidth = 1;
      ctx.lineJoin = "round";
      ctx.beginPath();
      for (let i = i0; i <= i1; i++) {
        const x = xOf(i / rec.fs);
        const y = base - trace.data[i] * pxPerUv;
        if (i === i0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.stroke();
    });
    ctx.restore();
    ctx.globalAlpha = 1;

    ctx.textAlign = "right";
    traces.forEach((trace, r) => {
      ctx.fillStyle = trace.tone === "ecg" ? teal : muted;
      ctx.fillText(trace.label, x0 - 8, tracesTop + r * L.rowPx + L.rowPx / 2);
    });
    ctx.fillStyle = muted;
    ctx.fillText("P(spasm)", x0 - 8, probTop + L.probTrackPx / 2);
    ctx.textAlign = "left";

    const eeg = traces.find((t) => t.tone === "eeg");
    if (eeg) {
      const barPx = (viewer.calibrationUv * viewer.pxPerMm) / eeg.sensitivity;
      const bx = x1 - 6;
      const by = tracesTop + 6;
      ctx.fillStyle = cssVar("--card-bg");
      ctx.fillRect(bx - 52, by - 2, 56, barPx + 4);
      ctx.strokeStyle = text;
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo(bx, by);
      ctx.lineTo(bx, by + barPx);
      ctx.stroke();
      ctx.textAlign = "right";
      ctx.fillStyle = text;
      ctx.fillText(`${viewer.calibrationUv} µV`, bx - 5, by + barPx / 2);
      ctx.textAlign = "left";
    }

    const pTop = probTop + 6;
    const pH = L.probTrackPx - 12;
    ctx.strokeStyle = border;
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(x0, pTop + pH + 0.5);
    ctx.lineTo(x1, pTop + pH + 0.5);
    ctx.stroke();
    ctx.save();
    ctx.beginPath();
    ctx.rect(x0, pTop - 1, plotW, pH + 2);
    ctx.clip();
    ctx.fillStyle = blue;
    ctx.globalAlpha = 0.18;
    ctx.beginPath();
    ctx.moveTo(x0, pTop + pH);
    const probs = rec.model.probabilities;
    const points: [number, number][] = [];
    probs.forEach((p, i) => {
      const w = windowInterval(rec.model, i);
      const mid = (w.start + w.end) / 2;
      if (mid < startSec - 1 || mid > endSec + 1) return;
      points.push([xOf(mid), pTop + pH - p * pH]);
    });
    points.forEach(([x, y]) => ctx.lineTo(x, y));
    if (points.length) ctx.lineTo(points[points.length - 1][0], pTop + pH);
    ctx.fill();
    ctx.globalAlpha = 1;
    ctx.strokeStyle = blue;
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    points.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
    ctx.stroke();
    ctx.restore();
    const ty = pTop + pH - rec.model.threshold * pH;
    ctx.setLineDash([4, 4]);
    ctx.strokeStyle = amber;
    ctx.beginPath();
    ctx.moveTo(x0, ty);
    ctx.lineTo(x1, ty);
    ctx.stroke();
    ctx.setLineDash([]);

    ctx.fillStyle = muted;
    ctx.textAlign = "center";
    const step = axisStep(pageSec);
    for (let t = Math.ceil(startSec / step) * step; t <= endSec; t += step) {
      ctx.fillText(formatClock(t), xOf(t), probTop + L.probTrackPx + L.axisPx / 2);
    }
    ctx.textAlign = "left";

    if (hoverX != null && hoverX >= x0 && hoverX <= x1) {
      ctx.strokeStyle = blue;
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(hoverX + 0.5, tracesTop);
      ctx.lineTo(hoverX + 0.5, probTop + L.probTrackPx);
      ctx.stroke();
    }
  }, [rec, traces, found, startSec, pageSec, width, height, plotW, theme, hoverX, probTop, tracesTop]);

  let hoverProb: number | null = null;
  if (hoverSec != null) {
    const i = Math.round((hoverSec - rec.model.windowSec / 2) / rec.model.stepSec);
    hoverProb = rec.model.probabilities[i] ?? null;
  }

  return (
    <div ref={wrapRef} className="relative w-full select-none">
      <canvas
        ref={canvasRef}
        style={{ width: "100%", height, display: "block", cursor: "crosshair" }}
        onMouseMove={(e) => setHoverX(e.clientX - e.currentTarget.getBoundingClientRect().left)}
        onMouseLeave={() => setHoverX(null)}
      />
      {hoverSec != null && hoverX != null && hoverX >= L.gutterPx && hoverX <= L.gutterPx + plotW && (
        <div
          className="absolute top-0 font-mono text-[10px] px-1.5 py-0.5 rounded pointer-events-none"
          style={{
            left: Math.min(hoverX + 6, width - 120),
            top: probTop - 22,
            background: "var(--card-bg)",
            border: "1px solid var(--border)",
            color: "var(--text-primary)",
          }}
        >
          {formatClock(hoverSec, 2)}
          {hoverProb != null && ` · p ${hoverProb.toFixed(2)}`}
        </div>
      )}
    </div>
  );
}
