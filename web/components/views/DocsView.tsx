"use client";
import { useMemo, type ReactNode } from "react";
import viewer from "@/config/viewer.json";
import { correlation, formatDuration, type Recording } from "@/lib/recording";

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="card p-5 space-y-2.5 text-sm leading-relaxed" style={{ color: "var(--text-secondary)" }}>
      <h2 className="text-base font-semibold" style={{ color: "var(--text-primary)" }}>{title}</h2>
      {children}
    </section>
  );
}

export default function DocsView({ rec }: { rec: Recording }) {
  const scalp = useMemo(() => rec.channels.filter((c) => c !== "ECG"), [rec]);
  const bipolar = viewer.montages[0];
  const bridged = useMemo(() => {
    const out: { a: string; b: string; r: number }[] = [];
    scalp.forEach((a, i) => scalp.slice(i + 1).forEach((b) => {
      const r = correlation(rec.signals[rec.channels.indexOf(a)], rec.signals[rec.channels.indexOf(b)]);
      if (r >= viewer.bridgeCorrelation) out.push({ a, b, r });
    }));
    return out;
  }, [rec, scalp]);
  return (
    <div className="px-4 pt-6 pb-8 md:px-8 space-y-4 max-w-[860px] mx-auto w-full">
      <div>
        <h1 className="text-xl font-semibold" style={{ letterSpacing: "-0.02em" }}>Method</h1>
        <p className="text-sm" style={{ color: "var(--text-secondary)" }}>What this page shows and how every number on it is produced.</p>
      </div>

      <Section title="The recording">
        <p>
          One video-EEG recording of an infant with West syndrome (IESS) from PGIMER Chandigarh, {formatDuration(rec.durationSec)} long,
          sampled at {rec.fs} Hz. Clinicians marked the start and end of {rec.spasms.length} spasms. The data here is de-identified:
          only the signals and the spasm times are published. No name, ID, date, video or clinical record leaves the hospital file.
        </p>
        <p>
          Usable scalp electrodes: {scalp.join(", ")}. C4 and CZ were flat in this recording and are excluded. The ECG lead is shown
          for heart rate, which the feature-based models also use.
        </p>
      </Section>

      <Section title="Signal processing">
        <p>
          Each channel is filtered exactly as it is before the models see it: a {rec.notchHz} Hz notch for mains noise, a zero-phase
          4th-order Butterworth band-pass from {rec.bandpassHz[0]} to {rec.bandpassHz[1]} Hz, and linear detrending. ECG uses a 5–35 Hz
          band-pass.
        </p>
        <p>
          The {bipolar.name.toLowerCase()} montage shows {bipolar.pairs.map(([a, b]) => `${a}-${b}`).join(", ")}. The right
          parasagittal chain is missing because C4 is not usable.
          {bridged.map((p) => ` ${p.a} and ${p.b} are almost identical across the recording (r = ${p.r.toFixed(2)}), most likely an electrode bridge, so the ${p.a}-${p.b} derivation would be a flat line and is left out.`).join("")}
          {" "}The average-reference montage subtracts the mean of the {scalp.length} scalp
          electrodes from each one, which is the common average reference the models use.
        </p>
      </Section>

      <Section title="The model track">
        <p>
          The blue track is the spasm probability from the {rec.model.name} (Random Forest, XGBoost, LightGBM and SVM, soft vote) on
          381 features per {rec.model.windowSec} s window, stepped every {rec.model.stepSec} s.
        </p>
        <p>
          Every probability is <strong>out-of-fold</strong>. The recording is cut into 60 s blocks and split five ways, keeping each block
          whole (StratifiedGroupKFold). Each window is scored by a model that never trained on its block, so the track is not just the
          model remembering its training data.
        </p>
        <p>
          Windows at or above {rec.model.threshold} are merged into detections (amber). A marked spasm counts as found when a detection
          overlaps it. A detection that overlaps no marked spasm is a false alarm.
        </p>
      </Section>

      <Section title="Limits">
        <p>
          This is one patient, so these numbers describe this recording only and say nothing about other infants. The page is a
          capstone research prototype, not a medical device, and it is not for clinical decisions.
        </p>
        <p>
          Code: <a href={viewer.repoUrl} className="font-medium underline" style={{ color: "var(--blue)" }}>{viewer.repoUrl.replace("https://", "")}</a>
        </p>
      </Section>
    </div>
  );
}
