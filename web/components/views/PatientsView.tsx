"use client";
import { useSpasmData } from "@/lib/use-spasm-data";

export default function PatientsView() {
  const { summary, loading, error } = useSpasmData();
  const p = summary
    ? {
        id:        summary.patient.id,
        label:     summary.patient.name,
        ageMonths: summary.patient.ageMonths,
        spasms:    summary.totalSpasms,
        iess:      summary.severity.score,
        etiology:  summary.patient.etiology,
      }
    : null;

  return (
    <div className="px-4 pt-6 pb-4 md:px-10 md:pt-8 md:pb-6 space-y-5 max-w-[1600px] mx-auto w-full">
      <div>
        <h1 className="text-xl font-semibold" style={{ color: "var(--text-primary)", letterSpacing: "-0.02em" }}>
          Patients
        </h1>
        <p className="text-sm mt-0.5" style={{ color: "var(--text-secondary)" }}>
          {p ? "1 recording" : error ? `Error: ${error}` : loading ? "Loading…" : "No recording loaded"}
        </p>
      </div>

      <div className="card overflow-hidden">
        <div className="px-5 py-4" style={{ borderBottom: "1px solid var(--border)" }}>
          <div className="label">Patient Roster</div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full" style={{ minWidth: 700 }}>
            <thead>
              <tr style={{ borderBottom: "1px solid var(--border)", background: "var(--page-bg)" }}>
                {["Patient", "Age", "IESS", "Spasms", "Etiology"].map((h) => (
                  <th key={h} className="text-left px-5 py-3 text-[10px] font-semibold uppercase tracking-widest"
                    style={{ color: "var(--text-muted)" }}>
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {p && (
                <tr key={p.id} style={{ background: "var(--blue-light)" }}>
                  <td className="px-5 py-3.5">
                    <div className="text-sm font-semibold" style={{ color: "var(--text-primary)" }}>{p.label}</div>
                  </td>
                  <td className="px-5 py-3.5">
                    <span className="text-sm font-mono" style={{ color: "var(--text-secondary)" }}>{p.ageMonths} mo</span>
                  </td>
                  <td className="px-5 py-3.5">
                    <span className="metric text-base"
                      style={{ color: p.iess >= 6 ? "var(--red)" : p.iess >= 4 ? "var(--amber)" : "var(--teal)" }}>
                      {p.iess}
                    </span>
                    <span className="text-xs" style={{ color: "var(--text-muted)" }}>/10</span>
                  </td>
                  <td className="px-5 py-3.5"><span className="metric text-base">{p.spasms}</span></td>
                  <td className="px-5 py-3.5">
                    <span className="text-sm" style={{ color: "var(--text-secondary)" }}>{p.etiology}</span>
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
