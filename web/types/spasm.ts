export type SpasmType = "FOCAL" | "CLUSTER" | "DIFFUSE";
export type Laterality = "L" | "R" | "BILATERAL" | null;

export interface SpasmEvent {
  id: number;
  startRaw: string;
  endRaw: string;
  startSec: number;
  endSec: number;
  durationSec: number;
  startFormatted: string;
  endFormatted: string;
  wallClockTime: string;
  interSpasmInterval: number | null;
  type: SpasmType;
  laterality: Laterality;
  fusionConfidencePct: number;
  description: string;
  isClusterTail: boolean;
}


export interface SpasmCluster {
  id: number;
  spasmIds: number[];
  startSec: number;
  endSec: number;
  durationSec: number;
  count: number;
}


export interface TimelineBucket {
  timeSec: number;
  label: string;
  count: number;
  burdenPct: number;
}


export interface SeverityScore {
  score: number;
  maxScore: number;
  delta24h: number;
  interpretation: string;
}


export interface PatientInfo {
  name: string;
  id: string;
  sex: "M" | "F" | "Unknown";
  ageMonths: number;
  dayOfAdmission: number;
  weightKg: number | null;
  etiology: string;
  diagnosis: string;
  clinician: string;
  examDate: string;
}


export interface ExamInfo {
  date: string;
  durationSec: number;
  format: string;
  eegChannels: number;
  samplingRateHz: number;
  hasVideo: boolean;
  hasAudio: boolean;
  doctor: string;
}


export interface SpasmSummary {
  totalSpasms: number;
  totalDurationSec: number;
  avgDurationSec: number;
  minDurationSec: number;
  maxDurationSec: number;
  recordingDurationSec: number;
  spasmBurdenPercent: number;
  avgInterSpasmIntervalSec: number;
  minInterSpasmIntervalSec: number;
  maxInterSpasmIntervalSec: number;
  firstSpasmSec: number;
  lastSpasmSec: number;
  spasmsPerMinute: number;
  clusters: SpasmCluster[];
  severity: SeverityScore;
  patient: PatientInfo;
  exam: ExamInfo;
}


export interface SpasmsApiResponse {
  events: SpasmEvent[];
  summary: SpasmSummary;
  meta: { total: number; filtered: boolean; fromSec: number | null; toSec: number | null };
}

export interface ClustersApiResponse {
  clusters: Array<SpasmCluster & { events: SpasmEvent[] }>;
  total: number;
  totalSpasmsInClusters: number;
}
