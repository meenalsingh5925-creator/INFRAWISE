
import type { ReactNode } from "react";

export const instant = false;

type Row = Record<string, string | number | null | undefined>;

const API = (
  process.env.INFRAWISE_API_BASE_URL || "http://127.0.0.1:8000"
).replace(/\/$/, "");

async function getData(path: string): Promise<Row[]> {
  try {
    const response = await fetch(`${API}${path}`, {
      cache: "no-store",
    });

    if (!response.ok) return [];

    const result = await response.json();
    return Array.isArray(result)
      ? result
      : result.records ?? result.data ?? [];
  } catch {
    return [];
  }
}

function n(value: unknown): number {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : 0;
}

function f(value: unknown, digits = 2): string {
  if (value === null || value === undefined || value === "") return "—";
  const parsed = Number(value);
  return Number.isFinite(parsed)
    ? parsed.toLocaleString("en-IN", {
        maximumFractionDigits: digits,
      })
    : String(value);
}

function Panel({
  title,
  description,
  children,
}: {
  title: string;
  description?: string;
  children: ReactNode;
}) {
  return (
    <section className="rounded-2xl border border-slate-800 bg-[#0b1424] p-5">
      <h2 className="text-sm font-bold text-slate-100">{title}</h2>
      {description && (
        <p className="mt-1 text-xs leading-5 text-slate-500">
          {description}
        </p>
      )}
      <div className="mt-5">{children}</div>
    </section>
  );
}

function Metric({
  label,
  value,
  detail,
  tone = "cyan",
}: {
  label: string;
  value: string;
  detail: string;
  tone?: "cyan" | "amber" | "red" | "emerald" | "violet";
}) {
  const tones = {
    cyan: "text-cyan-300",
    amber: "text-amber-300",
    red: "text-rose-300",
    emerald: "text-emerald-300",
    violet: "text-violet-300",
  };

  return (
    <div className="rounded-2xl border border-slate-800 bg-[#0b1424] p-5">
      <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
        {label}
      </p>
      <p className={`mt-3 text-2xl font-bold ${tones[tone]}`}>
        {value}
      </p>
      <p className="mt-2 text-[11px] leading-5 text-slate-500">
        {detail}
      </p>
    </div>
  );
}

function RiskBadge({ value }: { value: unknown }) {
  const label = String(value ?? "UNCLASSIFIED").toUpperCase();

  const style =
    label.includes("HIGH") || label.includes("CRITICAL")
      ? "border-rose-400/20 bg-rose-400/10 text-rose-300"
      : label.includes("MODERATE") || label.includes("MEDIUM")
        ? "border-amber-400/20 bg-amber-400/10 text-amber-300"
        : label.includes("LOW")
          ? "border-emerald-400/20 bg-emerald-400/10 text-emerald-300"
          : "border-slate-700 bg-slate-800/60 text-slate-300";

  return (
    <span className={`rounded-full border px-2.5 py-1 text-[10px] font-semibold ${style}`}>
      {label}
    </span>
  );
}

function RiskBars({ data }: { data: Row[] }) {
  if (!data.length) {
    return <p className="text-xs text-slate-500">No regional risk records available.</p>;
  }

  const max = Math.max(...data.map((row) => n(row.risk_score)), 1);

  return (
    <div className="space-y-5">
      {data.map((row, index) => {
        const score = n(row.risk_score);
        const label = String(
          row.region_normalized ?? row.region ?? `Region ${index + 1}`
        );

        return (
          <div key={`${label}-${index}`}>
            <div className="mb-2 flex items-center justify-between gap-3">
              <span className="text-xs font-medium text-slate-300">{label}</span>
              <span className="font-mono text-xs text-slate-400">
                {f(score)}
              </span>
            </div>
            <div className="h-2 overflow-hidden rounded-full bg-slate-800">
              <div
                className="h-full rounded-full bg-gradient-to-r from-amber-500 to-rose-400"
                style={{ width: `${Math.max((score / max) * 100, 1)}%` }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}

function DataTable({
  data,
  columns,
}: {
  data: Row[];
  columns: { key: string; label: string; risk?: boolean }[];
}) {
  if (!data.length) {
    return <p className="py-4 text-xs text-slate-500">No records available.</p>;
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[600px] text-left text-xs">
        <thead>
          <tr className="border-b border-slate-800 text-[10px] uppercase tracking-wider text-slate-500">
            {columns.map((column) => (
              <th key={column.key} className="px-3 py-3 font-semibold">
                {column.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {data.map((row, index) => (
            <tr
              key={index}
              className="border-b border-slate-800/70 last:border-0 hover:bg-slate-800/20"
            >
              {columns.map((column) => (
                <td key={column.key} className="px-3 py-3 text-slate-300">
                  {column.risk ? (
                    <RiskBadge value={row[column.key]} />
                  ) : typeof row[column.key] === "number" ? (
                    f(row[column.key])
                  ) : (
                    String(row[column.key] ?? "—")
                  )}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function DynamicTable({ data }: { data: Row[] }) {
  if (!data.length) {
    return <p className="text-xs text-slate-500">No records available.</p>;
  }

  const columns = Object.keys(data[0]).slice(0, 7);

  return (
    <DataTable
      data={data}
      columns={columns.map((key) => ({
        key,
        label: key.replaceAll("_", " "),
        risk: key === "risk_class" || key === "risk_priority",
      }))}
    />
  );
}

export default async function RiskAssessmentPage() {
  const [
    regionalRisk,
    annualRisk,
    regionalReliability,
    regionalDemand,
    anomalySummary,
    annualDemand,
    monthlyRisk,
  ] = await Promise.all([
    getData("/api/analytics/india/risk/regional?limit=100"),
    getData("/api/risk/annual_summary"),
    getData("/api/analytics/india/reliability/regional?limit=100"),
    getData("/api/analytics/india/demand/regional?limit=100"),
    getData("/api/analytics/india/anomaly/summary?limit=100"),
    getData("/api/analytics/india/demand/annual?limit=100"),
    getData("/api/analytics/india/risk/annual?limit=100"),
  ]);

  const sortedRisk = [...regionalRisk].sort(
    (a, b) => n(a.risk_priority) - n(b.risk_priority)
  );

  const highRisk = regionalRisk.filter((row) => {
    const classification = String(row.risk_class ?? "").toUpperCase();
    return classification.includes("HIGH") || classification.includes("CRITICAL");
  }).length;

  const averageRisk =
    regionalRisk.length > 0
      ? regionalRisk.reduce((sum, row) => sum + n(row.risk_score), 0) /
        regionalRisk.length
      : 0;

  const totalFlagged = anomalySummary.reduce(
    (sum, row) => sum + n(row.flagged_records),
    0
  );

  const totalEnergyExposure = regionalRisk.reduce(
    (sum, row) => sum + n(row.energy_not_supplied),
    0
  );

  const connected = [
    regionalRisk,
    annualRisk,
    regionalReliability,
    regionalDemand,
    anomalySummary,
    annualDemand,
    monthlyRisk,
  ].filter((dataset) => dataset.length > 0).length;

  return (
    <main className="min-h-screen bg-[#060c17] px-4 py-7 text-slate-100 sm:px-7 lg:px-10">
      <div className="mx-auto max-w-[1500px]">
        {/* HERO */}
        <header className="relative overflow-hidden rounded-3xl border border-rose-400/15 bg-gradient-to-br from-[#321c28] via-[#1a1728] to-[#080f1c] p-6 sm:p-9">
          <div className="pointer-events-none absolute -right-20 -top-28 h-80 w-80 rounded-full bg-rose-500/10 blur-3xl" />

          <div className="relative">
            <div className="flex flex-wrap gap-2">
              <span className="rounded-full border border-rose-400/25 bg-rose-400/10 px-3 py-1 text-[10px] font-bold tracking-[0.18em] text-rose-300">
                INFRAWISE / RISK INTELLIGENCE
              </span>
              <span className="rounded-full border border-slate-700 px-3 py-1 text-[10px] text-slate-400">
                EVIDENCE-BASED ASSESSMENT
              </span>
            </div>

            <div className="mt-8 grid gap-8 lg:grid-cols-[1.5fr_0.65fr] lg:items-end">
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.25em] text-rose-300/70">
                  Electricity Infrastructure Risk
                </p>
                <h1 className="mt-3 text-3xl font-bold tracking-tight sm:text-5xl">
                  Risk Assessment<span className="text-rose-300">.</span>
                </h1>
                <p className="mt-4 max-w-2xl text-sm leading-7 text-slate-400">
                  A regional intelligence layer for understanding historical
                  supply stress, energy shortages, peak-demand gaps, anomaly
                  signals and relative infrastructure risk priorities.
                </p>
              </div>

              <div className="rounded-2xl border border-rose-300/15 bg-black/20 p-5">
                <p className="text-[10px] font-semibold uppercase tracking-widest text-slate-500">
                  Connected risk datasets
                </p>
                <p className="mt-2 text-4xl font-bold text-rose-300">
                  {connected}
                  <span className="text-lg text-slate-500"> / 7</span>
                </p>
                <p className="mt-2 text-xs text-slate-500">
                  Datasets returning records from the backend.
                </p>
              </div>
            </div>
          </div>
        </header>

        {/* CONNECTIVITY */}
        <section className="mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {[
            ["Regional risk", regionalRisk],
            ["Annual risk", annualRisk],
            ["Regional reliability", regionalReliability],
            ["Regional demand", regionalDemand],
            ["Anomaly summary", anomalySummary],
            ["Annual demand", annualDemand],
            ["Annual risk history", monthlyRisk],
          ].map(([label, data]) => (
            <div
              key={String(label)}
              className="flex items-center justify-between gap-2 rounded-xl border border-slate-800 bg-[#0b1424] px-4 py-3"
            >
              <span className="text-xs text-slate-400">{String(label)}</span>
              <span
                className={`rounded-full border px-2 py-1 text-[9px] font-semibold ${
                  (data as Row[]).length
                    ? "border-emerald-400/20 bg-emerald-400/5 text-emerald-300"
                    : "border-amber-400/20 bg-amber-400/5 text-amber-300"
                }`}
              >
                {(data as Row[]).length ? "CONNECTED" : "UNAVAILABLE"}
              </span>
            </div>
          ))}
        </section>

        {/* KPI */}
        <section className="mt-8">
          <div className="mb-4">
            <p className="text-[10px] font-bold uppercase tracking-[0.2em] text-rose-400">
              Risk overview
            </p>
            <h2 className="mt-1 text-xl font-bold">
              Regional exposure indicators
            </h2>
          </div>

          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <Metric
              label="Regions assessed"
              value={f(regionalRisk.length, 0)}
              detail="Regions with returned risk records"
            />
            <Metric
              label="High / critical classifications"
              value={f(highRisk, 0)}
              detail="Based on source-reported risk classes"
              tone="red"
            />
            <Metric
              label="Mean regional risk score"
              value={f(averageRisk)}
              detail="Average across returned regional scores"
              tone="amber"
            />
            <Metric
              label="Energy not supplied"
              value={f(totalEnergyExposure, 0)}
              detail="Sum of regional shortage values; source units"
              tone="violet"
            />
          </div>
        </section>

        {/* RISK RANKING */}
        <section className="mt-8 grid gap-5 xl:grid-cols-2">
          <Panel
            title="Regional risk score distribution"
            description="Relative risk scores returned by the regional risk analytics endpoint."
          >
            <RiskBars data={sortedRisk} />
          </Panel>

          <Panel
            title="Regional priority register"
            description="Regional risk classifications and prioritisation indicators."
          >
            <DataTable
              data={sortedRisk}
              columns={[
                { key: "region_normalized", label: "Region" },
                { key: "risk_score", label: "Risk score" },
                { key: "risk_class", label: "Risk class", risk: true },
                { key: "risk_priority", label: "Priority" },
                { key: "risk_interpretation", label: "Interpretation" },
              ]}
            />
          </Panel>
        </section>

        {/* RISK COMPONENTS */}
        <section className="mt-5">
          <Panel
            title="Risk component analysis"
            description="Energy and peak-demand stress indicators contributing to regional risk assessment."
          >
            <DataTable
              data={sortedRisk}
              columns={[
                { key: "region_normalized", label: "Region" },
                { key: "energy_shortage_pct", label: "Energy shortage %" },
                {
                  key: "average_monthly_peak_shortage_pct",
                  label: "Peak shortage %",
                },
                {
                  key: "energy_risk_percentile",
                  label: "Energy risk percentile",
                },
                {
                  key: "peak_risk_percentile",
                  label: "Peak risk percentile",
                },
                { key: "risk_score", label: "Risk score" },
              ]}
            />
          </Panel>
        </section>

        {/* RELIABILITY */}
        <section className="mt-5 grid gap-5 xl:grid-cols-2">
          <Panel
            title="Regional supply reliability"
            description="Historical regional energy requirement and supply adequacy."
          >
            <DataTable
              data={regionalReliability}
              columns={[
                { key: "region", label: "Region" },
                { key: "energy_requirement", label: "Requirement" },
                { key: "energy_supplied", label: "Supplied" },
                { key: "energy_not_supplied", label: "Not supplied" },
                { key: "energy_shortage_pct", label: "Shortage %" },
                {
                  key: "reliability_class",
                  label: "Reliability",
                  risk: true,
                },
              ]}
            />
          </Panel>

          <Panel
            title="Regional demand profile"
            description="Regional demand indicators returned by the analytics API."
          >
            <div className="overflow-x-auto">
              <DynamicTable data={regionalDemand} />
            </div>
          </Panel>
        </section>

        {/* ANOMALIES */}
        <section className="mt-5 grid gap-5 xl:grid-cols-2">
          <Panel
            title="Anomaly evidence"
            description="Data-quality and analytical anomaly categories available to the risk layer."
          >
            <div className="mb-5 rounded-xl border border-amber-400/15 bg-amber-400/[0.05] p-4">
              <p className="text-[10px] uppercase tracking-wider text-amber-300/70">
                Total flagged records
              </p>
              <p className="mt-2 text-3xl font-bold text-amber-300">
                {f(totalFlagged, 0)}
              </p>
            </div>

            <DataTable
              data={anomalySummary}
              columns={[
                { key: "anomaly_type", label: "Anomaly type" },
                { key: "flagged_records", label: "Flagged records" },
              ]}
            />
          </Panel>

          <Panel
            title="Annual risk history"
            description="Historical risk summary records returned by the risk API."
          >
            <DynamicTable data={annualRisk} />
          </Panel>
        </section>

        {/* ANNUAL DEMAND */}
        <section className="mt-5">
          <Panel
            title="Annual demand evidence"
            description="Historical demand and supply context available to the risk assessment layer."
          >
            <DynamicTable data={annualDemand} />
          </Panel>
        </section>

        {/* INTERPRETATION */}
        <section className="mt-8 rounded-2xl border border-rose-400/20 bg-rose-400/[0.04] p-5">
          <h2 className="text-sm font-bold text-rose-200">
            Risk interpretation and methodology boundaries
          </h2>

          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            <div className="rounded-xl border border-emerald-400/15 bg-emerald-400/[0.04] p-4">
              <p className="text-xs font-bold text-emerald-300">
                Evidence currently available
              </p>
              <ul className="mt-2 space-y-1.5 text-xs leading-5 text-slate-400">
                <li>• Historical regional energy shortages</li>
                <li>• Peak-demand stress indicators</li>
                <li>• Regional risk scores and classifications</li>
                <li>• Relative risk percentiles and priority</li>
                <li>• Anomaly and data-quality summaries</li>
              </ul>
            </div>

            <div className="rounded-xl border border-amber-400/15 bg-amber-400/[0.04] p-4">
              <p className="text-xs font-bold text-amber-300">
                Further evidence required
              </p>
              <ul className="mt-2 space-y-1.5 text-xs leading-5 text-slate-400">
                <li>• Asset-level condition and failure history</li>
                <li>• Live SCADA and sensor measurements</li>
                <li>• Verified transmission topology</li>
                <li>• Weather and hazard exposure integration</li>
                <li>• Calibrated probability-of-failure models</li>
              </ul>
            </div>
          </div>

          <p className="mt-4 text-xs leading-6 text-slate-400">
            Risk scores are relative analytical indicators, not calibrated
            probabilities of failure. A high-priority region should be
            interpreted as requiring further investigation, not as proof
            that an outage or asset failure will occur. Source coverage,
            reporting periods and measurement units must be validated
            before operational decisions.
          </p>
        </section>

        <footer className="mt-10 border-t border-slate-800 py-6">
          <div className="flex flex-wrap justify-between gap-3">
            <p className="text-[10px] font-semibold tracking-[0.18em] text-slate-500">
              INFRAWISE / RISK ASSESSMENT
            </p>
            <p className="text-[10px] text-slate-600">
              Regional risk intelligence · India
            </p>
          </div>
        </footer>
      </div>
    </main>
  );
}
