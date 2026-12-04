"use client";
import { useEffect, useState } from "react";
import viewer from "@/config/viewer.json";

export interface Interval {
  start: number;
  end: number;
}

interface RecordingMeta {
  samplingRateHz: number;
  nSamples: number;
  channels: string[];
  microvoltsPerCount: number;
  bandpassHz: [number, number];
  notchHz: number;
  spasms: [number, number][];
  model: {
    name: string;
    windowSec: number;
    stepSec: number;
    threshold: number;
    probabilities: number[];
  };
}

export interface Recording {
  fs: number;
  durationSec: number;
  channels: string[];
  signals: Float32Array[];
  bandpassHz: [number, number];
  notchHz: number;
  spasms: Interval[];
  model: RecordingMeta["model"];
}

export interface Detection extends Interval {
  peak: number;
}

export interface ReviewEvent extends Interval {
  kind: "matched" | "missed" | "false-alarm";
  spasmNumber: number | null;
  peak: number;
}

export interface Cluster extends Interval {
  count: number;
  first: number;
}

let pending: Promise<Recording> | null = null;

async function fetchRecording(): Promise<Recording> {
  const [meta, buffer] = await Promise.all([
    fetch(viewer.data.meta).then((r) => r.json() as Promise<RecordingMeta>),
    fetch(viewer.data.signals).then((r) => r.arrayBuffer()),
  ]);
  const counts = new Int16Array(buffer);
  const signals = meta.channels.map((_, c) => {
    const out = new Float32Array(meta.nSamples);
    const offset = c * meta.nSamples;
    for (let i = 0; i < meta.nSamples; i++) out[i] = counts[offset + i] * meta.microvoltsPerCount;
    return out;
  });
  return {
    fs: meta.samplingRateHz,
    durationSec: meta.nSamples / meta.samplingRateHz,
    channels: meta.channels,
    signals,
    bandpassHz: meta.bandpassHz,
    notchHz: meta.notchHz,
    spasms: meta.spasms.map(([start, end]) => ({ start, end })),
    model: { ...meta.model, name: meta.model.name.replace(/^\d+\s+/, "") },
  };
}

export function useRecording() {
  const [recording, setRecording] = useState<Recording | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    pending ??= fetchRecording();
    pending.then(setRecording).catch((e: Error) => setError(e.message));
  }, []);
  return { recording, error };
}

export function windowInterval(model: Recording["model"], i: number): Interval {
  return { start: i * model.stepSec, end: i * model.stepSec + model.windowSec };
}

function overlaps(a: Interval, b: Interval) {
  return a.start < b.end && b.start < a.end;
}

export function detections(rec: Recording): Detection[] {
  const out: Detection[] = [];
  rec.model.probabilities.forEach((p, i) => {
    if (p < rec.model.threshold) return;
    const w = windowInterval(rec.model, i);
    const last = out[out.length - 1];
    if (last && w.start <= last.end) {
      last.end = w.end;
      last.peak = Math.max(last.peak, p);
    } else {
      out.push({ ...w, peak: p });
    }
  });
  return out;
}

export function peakProbability(rec: Recording, span: Interval) {
  let peak = 0;
  rec.model.probabilities.forEach((p, i) => {
    if (overlaps(windowInterval(rec.model, i), span)) peak = Math.max(peak, p);
  });
  return peak;
}

export function reviewEvents(rec: Recording): ReviewEvent[] {
  const found = detections(rec);
  const spasmEvents: ReviewEvent[] = rec.spasms.map((s, i) => ({
    ...s,
    kind: found.some((d) => overlaps(d, s)) ? "matched" : "missed",
    spasmNumber: i + 1,
    peak: peakProbability(rec, s),
  }));
  const falseAlarms: ReviewEvent[] = found
    .filter((d) => !rec.spasms.some((s) => overlaps(d, s)))
    .map((d) => ({ start: d.start, end: d.end, kind: "false-alarm", spasmNumber: null, peak: d.peak }));
  return [...spasmEvents, ...falseAlarms].sort((a, b) => a.start - b.start);
}

export function clusters(spasms: Interval[]): Cluster[] {
  const out: Cluster[] = [];
  let group: number[] = [];
  const flush = () => {
    if (group.length >= 2) {
      out.push({ start: spasms[group[0]].start, end: spasms[group[group.length - 1]].end, count: group.length, first: group[0] + 1 });
    }
  };
  spasms.forEach((s, i) => {
    if (group.length && s.start - spasms[group[group.length - 1]].end > viewer.clusterGapSec) {
      flush();
      group = [];
    }
    group.push(i);
  });
  flush();
  return out;
}

export function correlation(a: Float32Array, b: Float32Array) {
  let ma = 0;
  let mb = 0;
  for (let i = 0; i < a.length; i++) {
    ma += a[i];
    mb += b[i];
  }
  ma /= a.length;
  mb /= b.length;
  let ab = 0;
  let aa = 0;
  let bb = 0;
  for (let i = 0; i < a.length; i++) {
    ab += (a[i] - ma) * (b[i] - mb);
    aa += (a[i] - ma) ** 2;
    bb += (b[i] - mb) ** 2;
  }
  return ab / Math.sqrt(aa * bb);
}

export function formatDuration(sec: number) {
  return `${Math.floor(sec / 60)} min ${Math.round(sec % 60)} s`;
}

export function formatClock(sec: number, decimals = 0) {
  const m = Math.floor(sec / 60);
  const s = sec - m * 60;
  const text = decimals ? s.toFixed(decimals).padStart(3 + decimals, "0") : String(Math.floor(s)).padStart(2, "0");
  return `${String(m).padStart(2, "0")}:${text}`;
}
