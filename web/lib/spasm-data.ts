import {
  getPatient,
  getExam,
  getExamParam,
  hasVideoStream,
  hasAudioStream,
  getEegChannelCount,
} from "@/lib/nspack-reader";
import dashboard from "@/config/dashboard.json";
import spasmConfig from "@/config/spasms.json";

import type {
  SpasmEvent,
  SpasmCluster,
  SpasmSummary,
  SpasmType,
  Laterality,
  TimelineBucket,
  PatientInfo,
  ExamInfo,
  SeverityScore,
} from "@/types/spasm";

let _cache: { events: SpasmEvent[]; summary: SpasmSummary } | null = null;

const RAW = spasmConfig.timestamps as Array<[id: number, start: string, end: string]>;

const UI_META = spasmConfig.phenotypes as Record<number, {
  type: SpasmType;
  laterality: Laterality;
  fusionConfidencePct: number;
  description: string;
}>;

function toSeconds(ts: string): number {
  const t = ts.trim().toLowerCase();
  const full = t.match(/^(?:(\d+)\s*m(?:in)?\s*)?(\d+\.?\d*)?\s*(?:s(?:ec)?\.?)?$/);
  if (full) {
    return parseFloat(full[1] ?? "0") * 60 + parseFloat(full[2] ?? "0");
  }
  throw new Error(`Cannot parse timestamp: "${ts}"`);
}

function fmtSec(s: number): string {
  const m = Math.floor(s / 60);
  const sec = s % 60;
  if (m === 0) return `${sec % 1 === 0 ? sec.toFixed(0) : sec.toFixed(1)}s`;
  return `${m}m ${sec % 1 === 0 ? sec.toFixed(0) : sec.toFixed(1)}s`;
}

function toWallClock(examStartIso: string, offsetSec: number): string {
  const start = new Date(examStartIso);
  const wall  = new Date(start.getTime() + offsetSec * 1000);
  return wall.toLocaleTimeString("en-GB", { timeZone: dashboard.exam.timeZone, hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false });
}

const CLUSTER_GAP_SEC = spasmConfig.clusterGapSec;

function buildClusters(events: SpasmEvent[]): SpasmCluster[] {
  const clusters: SpasmCluster[] = [];
  let group = [events[0]];

  const flush = () => {
    if (group.length >= 2) {
      clusters.push({
        id:          clusters.length + 1,
        spasmIds:    group.map((e) => e.id),
        startSec:    group[0].startSec,
        endSec:      group[group.length - 1].endSec,
        durationSec: group[group.length - 1].endSec - group[0].startSec,
        count:       group.length,
      });
    }
    group = [];
  };

  for (let i = 1; i < events.length; i++) {
    if (events[i].startSec - events[i - 1].endSec <= CLUSTER_GAP_SEC) {
      group.push(events[i]);
    } else {
      flush();
      group = [events[i]];
    }
  }
  flush();
  return clusters;
}

function computeSeverity(
  totalSpasms: number,
  burdenPct: number,
  clusterCount: number,
  recordingMinutes: number
): SeverityScore {
  const base         = Math.min(burdenPct * 1.5, 6);
  const clusterBonus = Math.min(clusterCount * 0.4, 3);
  const rateBonus    = Math.min((totalSpasms / recordingMinutes) * 0.3, 1);
  const score        = Math.round((base + clusterBonus + rateBonus) * 10) / 10;

  let interpretation = "";
  if (score >= 7)      interpretation = dashboard.severity.interpretation.high;
  else if (score >= 5) interpretation = dashboard.severity.interpretation.moderate;
  else                 interpretation = dashboard.severity.interpretation.low;

  return { score: Math.min(score, 10), maxScore: 10, delta24h: dashboard.severity.delta24h, interpretation };
}

export function getSpasmData(): { events: SpasmEvent[]; summary: SpasmSummary } {
  if (_cache) return _cache;

  const rawPatient = getPatient();
  const rawExam    = getExam();
  const hasVideo   = hasVideoStream();
  const hasAudio   = hasAudioStream();
  const eegCh      = getEegChannelCount();
  const isVideoPr  = getExamParam("IsVideoPresent");

  const examStartIso = rawExam.ExamDate;

  const sexMap: Record<number, "M" | "F" | "Unknown"> = { 0: "F", 1: "M", 2: "F" };

  const patient: PatientInfo = {
    name:           dashboard.patient.name,
    id:             dashboard.patient.id,
    sex:            sexMap[rawPatient.Sex] ?? "F",
    ageMonths:      dashboard.patient.ageMonths,
    dayOfAdmission: dashboard.patient.dayOfAdmission,
    weightKg:       rawPatient.Weight ?? null,
    etiology:       dashboard.patient.etiology,
    diagnosis:      rawPatient.Diagnosis ?? dashboard.patient.diagnosis,
    clinician:      dashboard.patient.clinician,
    examDate:       rawExam.ExamDate,
  };

  const exam: ExamInfo = {
    date:           rawExam.ExamDate,
    durationSec:    rawExam.ExamDuration,
    format:         rawExam.Format || dashboard.exam.format,
    eegChannels:    eegCh,
    samplingRateHz: dashboard.exam.samplingRateHz,
    hasVideo:       hasVideo || isVideoPr === 1,
    hasAudio:       hasAudio,
    doctor:         dashboard.patient.clinician,
  };

  const events: SpasmEvent[] = RAW.map(([id, startRaw, endRaw], i) => {
    const startSec    = toSeconds(startRaw);
    const endSec      = toSeconds(endRaw);
    const durationSec = Math.round((endSec - startSec) * 10) / 10;
    const meta        = UI_META[id];

    let interSpasmInterval: number | null = null;
    if (i > 0) {
      const prevEnd = toSeconds(RAW[i - 1][2]);
      interSpasmInterval = Math.round((startSec - prevEnd) * 10) / 10;
    }

    const nextStart = i < RAW.length - 1 ? toSeconds(RAW[i + 1][1]) : Infinity;
    const isClusterTail = meta.type === "CLUSTER" && (nextStart - endSec) > CLUSTER_GAP_SEC;

    return {
      id,
      startRaw,
      endRaw,
      startSec,
      endSec,
      durationSec,
      startFormatted:      fmtSec(startSec),
      endFormatted:        fmtSec(endSec),
      wallClockTime:       toWallClock(examStartIso, startSec),
      interSpasmInterval,
      type:                meta.type,
      laterality:          meta.laterality,
      fusionConfidencePct: meta.fusionConfidencePct,
      description:         meta.description,
      isClusterTail,
    };
  });

  const durations = events.map((e) => e.durationSec);
  const intervals = events.map((e) => e.interSpasmInterval).filter((v): v is number => v !== null);
  const totalDur  = durations.reduce((a, b) => a + b, 0);
  const recDur    = rawExam.ExamDuration;
  const clusters  = buildClusters(events);

  const summary: SpasmSummary = {
    totalSpasms:               events.length,
    totalDurationSec:          Math.round(totalDur * 10) / 10,
    avgDurationSec:            Math.round((totalDur / events.length) * 100) / 100,
    minDurationSec:            Math.min(...durations),
    maxDurationSec:            Math.max(...durations),
    recordingDurationSec:      recDur,
    spasmBurdenPercent:        Math.round((totalDur / recDur) * 10000) / 100,
    avgInterSpasmIntervalSec:  Math.round((intervals.reduce((a, b) => a + b, 0) / intervals.length) * 100) / 100,
    minInterSpasmIntervalSec:  Math.min(...intervals),
    maxInterSpasmIntervalSec:  Math.max(...intervals),
    firstSpasmSec:             events[0].startSec,
    lastSpasmSec:              events[events.length - 1].endSec,
    spasmsPerMinute:           Math.round((events.length / (recDur / 60)) * 100) / 100,
    clusters,
    severity: computeSeverity(
      events.length,
      Math.round((totalDur / recDur) * 10000) / 100,
      clusters.length,
      recDur / 60
    ),
    patient,
    exam,
  };

  _cache = { events, summary };
  return _cache;
}

export function getTimelineData(events: SpasmEvent[], bucketSizeSec = dashboard.timeline.bucketSizeSec): TimelineBucket[] {
  const totalSec = dashboard.timeline.totalSec;
  const buckets: TimelineBucket[] = [];

  for (let t = 0; t < totalSec; t += bucketSizeSec) {
    const end   = t + bucketSizeSec;
    const label = `${Math.floor(t / 60)}:${String(t % 60).padStart(2, "0")}`;

    const overlapping = events.filter((e) => e.startSec < end && e.endSec > t);
    const overlapSec  = overlapping.reduce((sum, e) =>
      sum + Math.max(0, Math.min(e.endSec, end) - Math.max(e.startSec, t)), 0
    );

    buckets.push({
      timeSec:   t,
      label,
      count:     overlapping.length,
      burdenPct: Math.round((overlapSec / bucketSizeSec) * 100),
    });
  }

  return buckets;
}