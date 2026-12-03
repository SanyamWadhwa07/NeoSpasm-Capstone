import fs from "fs";
import path from "path";
import AdmZip from "adm-zip";
import Database from "better-sqlite3";
import os from "os";

function getNspackPath(): string {
  const p = process.env.NSPACK_PATH;
  if (!p) {
    throw new Error(
      "NSPACK_PATH is not set. Set it in .env.local to either a .nspack file or an extracted folder:\n" +
      "  NSPACK_PATH=C:\\neospasm-data\\patient.nspack\n" +
      "  NSPACK_PATH=C:\\neospasm-data\\extracted_nspack"
    );
  }
  if (!fs.existsSync(p)) {
    throw new Error(`NSPACK_PATH points to a path that does not exist: ${p}`);
  }
  return p;
}

function nspackIsDirectory(): boolean {
  return fs.statSync(getNspackPath()).isDirectory();
}

let _cachedDbPath: string | null = null;

function findDbInDirectory(dir: string): string {
  const direct = path.join(dir, "Neurosoft.DB");
  if (fs.existsSync(direct)) return direct;

  const entries = fs.readdirSync(dir, { withFileTypes: true });
  for (const entry of entries) {
    if (entry.isDirectory()) {
      const nested = path.join(dir, entry.name, "Neurosoft.DB");
      if (fs.existsSync(nested)) return nested;
    }
  }

  throw new Error(`Neurosoft.DB not found inside extracted folder: ${dir}`);
}

function getExtractedDbPath(): string {
  if (_cachedDbPath && fs.existsSync(_cachedDbPath)) return _cachedDbPath;

  const nspackPath = getNspackPath();

  if (nspackIsDirectory()) {
    _cachedDbPath = findDbInDirectory(nspackPath);
    return _cachedDbPath;
  }

  const zip = new AdmZip(nspackPath);
  const entry = zip.getEntry("Neurosoft.DB");
  if (!entry) throw new Error("Neurosoft.DB not found inside the .nspack file");

  const tmpPath = path.join(os.tmpdir(), `neurosoft_${Date.now()}.db`);
  zip.extractEntryTo(entry, os.tmpdir(), false, true);
  const extracted = path.join(os.tmpdir(), "Neurosoft.DB");
  fs.renameSync(extracted, tmpPath);

  _cachedDbPath = tmpPath;
  return tmpPath;
}

let _db: Database.Database | null = null;

function getDb(): Database.Database {
  if (_db) return _db;
  const dbPath = getExtractedDbPath();
  _db = new Database(dbPath, { readonly: true });
  return _db;
}

export interface RawPatient {
  Id: number;
  FirstName: string;
  MiddleName: string;
  LastName: string;
  Sex: number;
  Birthday: string | null;
  Weight: number | null;
  Diagnosis: string | null;
  Comment: string | null;
}

export function getPatient(): RawPatient {
  const db = getDb();
  const row = db.prepare(`
    SELECT Id, FirstName, MiddleName, LastName, Sex, Birthday, Weight, Diagnosis, Comment
    FROM Patients
    LIMIT 1
  `).get() as RawPatient;
  if (!row) throw new Error("No patient found in Neurosoft.DB");
  return row;
}

export interface RawExam {
  Id: number;
  ExamDate: string;
  ExamDuration: number;
  Doctor: string;
  Diagnosis: string;
  Format: string;
  Comment: string;
}

export function getExam(): RawExam {
  const db = getDb();
  const row = db.prepare(`
    SELECT Id, ExamDate, ExamDuration, Doctor, Diagnosis, Format, Comment
    FROM Exams
    LIMIT 1
  `).get() as RawExam;
  if (!row) throw new Error("No exam found in Neurosoft.DB");
  return row;
}

export function getExamParam(name: string): string | number | null {
  const db = getDb();
  const row = db.prepare(`
    SELECT StringValue, LongValue, DoubleValue, ValueType
    FROM ExamParams
    WHERE Name = ?
    LIMIT 1
  `).get(name) as { StringValue: string; LongValue: number; DoubleValue: number; ValueType: number } | undefined;

  if (!row) return null;
  if (row.ValueType === 0) return row.StringValue;
  if (row.ValueType === 4) return row.LongValue;
  if (row.ValueType === 1) return row.LongValue;
  return row.DoubleValue;
}

export function hasVideoStream(): boolean {
  const db = getDb();
  const row = db.prepare(`
    SELECT COUNT(*) as cnt FROM ExamStreams WHERE StreamKey LIKE '%VideoStream%'
  `).get() as { cnt: number };
  return row.cnt > 0;
}

export function hasAudioStream(): boolean {
  const db = getDb();
  const row = db.prepare(`
    SELECT COUNT(*) as cnt FROM ExamStreams WHERE StreamKey LIKE '%AudioStream%'
  `).get() as { cnt: number };
  return row.cnt > 0;
}

function hasSignal(filePath: string): boolean {
  const buf = fs.readFileSync(filePath);
  const arr = new Float32Array(buf.buffer, buf.byteOffset, Math.floor(buf.length / 4));
  if (arr.length === 0) return false;
  const threshold = Math.max(1, Math.floor(arr.length * 0.005));
  let nonZero = 0;
  for (let i = 0; i < arr.length; i++) {
    if (arr[i] !== 0) {
      nonZero++;
      if (nonZero >= threshold) return true;
    }
  }
  return false;
}

export function getEegChannelCount(): number {
  const nspackPath = getNspackPath();

  if (nspackIsDirectory()) {
    return listEegCurves().length;
  }

  const zip = new AdmZip(nspackPath);
  const entries = zip.getEntries();
  return entries.filter((e) => e.entryName.endsWith(".nscurve") && e.header.size > 0 && e.header.size % 4 === 0).length;
}

export const EEG_SAMPLE_RATE_HZ = 200;

export interface CurveFileInfo {
  index: number;
  filePath: string;
  byteLength: number;
  sampleCount: number;
}

function findCurveFilesInDirectory(dir: string): CurveFileInfo[] {
  const out: CurveFileInfo[] = [];
  const walk = (d: string) => {
    for (const entry of fs.readdirSync(d, { withFileTypes: true })) {
      const full = path.join(d, entry.name);
      if (entry.isDirectory()) { walk(full); continue; }
      const m = entry.name.match(/NeuroSoft\.Curves\.Curve\.(\d+)\.nscurve$/);
      if (!m) continue;
      const byteLength = fs.statSync(full).size;
      if (byteLength === 0 || byteLength % 4 !== 0) continue;
      if (!hasSignal(full)) continue;
      out.push({ index: Number(m[1]), filePath: full, byteLength, sampleCount: byteLength / 4 });
    }
  };
  walk(dir);
  out.sort((a, b) => a.index - b.index);
  return out;
}

let _cachedCurveDir: string | null = null;
let _cachedCurves: CurveFileInfo[] | null = null;

export function listEegCurves(): CurveFileInfo[] {
  const nspackPath = getNspackPath();
  if (!nspackIsDirectory()) {
    throw new Error("EEG curve reading currently only supports an already-extracted NSPACK_PATH folder, not a raw .nspack zip.");
  }
  if (_cachedCurves && _cachedCurveDir === nspackPath) return _cachedCurves;
  _cachedCurves = findCurveFilesInDirectory(nspackPath);
  _cachedCurveDir = nspackPath;
  return _cachedCurves;
}

export function readEegCurveWindow(curve: CurveFileInfo, startSec: number, durationSec: number): Float32Array {
  const totalSamples = curve.sampleCount;
  const startSample = Math.max(0, Math.min(totalSamples, Math.floor(startSec * EEG_SAMPLE_RATE_HZ)));
  const count = Math.max(0, Math.min(totalSamples - startSample, Math.round(durationSec * EEG_SAMPLE_RATE_HZ)));
  if (count === 0) return new Float32Array(0);

  const fd = fs.openSync(curve.filePath, "r");
  try {
    const buf = Buffer.alloc(count * 4);
    fs.readSync(fd, buf, 0, buf.length, startSample * 4);
    return new Float32Array(buf.buffer, buf.byteOffset, count);
  } finally {
    fs.closeSync(fd);
  }
}

process.on("exit", () => {
  if (_db) { try { _db.close(); } catch {} }
  if (_cachedDbPath && _cachedDbPath.startsWith(os.tmpdir()) && fs.existsSync(_cachedDbPath)) {
    try { fs.unlinkSync(_cachedDbPath); } catch {}
  }
});