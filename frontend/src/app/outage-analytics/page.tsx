
import type { ReactNode } from "react";

export const instant = false;

type Row = Record<string, string | number | null | undefined>;

type Dataset = {
  records?: Row[];
  total_rows?: number;
  columns?: string[];
};

const API =
  (process.env.INFRAWISE_API_BASE_URL || "http://127.0.0.1:8000").replace(
    /\/$/,
    ""
  );

async function getData(path: string): Promise<Row[]> {
  try {
    const response = await fetch(`${API}${path}`, {
      cache: "no-store",
    });

    if (!response.ok) return [];

    const result = (await response.json()) as Dataset;
    return result.records ?? [];
  } catch {
    return [];
  }
}

function num(value: unknown): number {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : 0;
}

function fmt(value: unknown, digits = 1): string {
  if (value === null || value === undefined || value === "") return "—";

  const parsed = Number(value);

  return Number.isFinite(parsed)
    ? parsed.toLocaleString("en-IN", {
        maximumFractionDigits: digits,
      })
    : String(value);
}

function percent(value: unknown): string {
  return `${fmt(value, 2)}%`;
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
  accent = "cyan",
}: {
  label: string;
  value: string;
  detail: string;
  accent?: "cyan" | "amber" | "emerald" | "violet";
}) {
  const colors = {
    cyan: "text-cyan-300",
    amber: "text-amber-300",
    emerald: "text-emerald-300",
    violet: "text-violet-300",
  };

  return (
    <div className="rounded-2xl border border-slate-800 bg-[#0b1424] p-5">
      <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
        {label}
      </p>
      <p className={`mt-3 text-2xl font-bold ${colors[accent]}`}>
        {value}
      </p>
      <p className="mt-2 text-[11px] leading-5 text-slate-500">
        {detail}
      </p>
    </div>
  );
}

function BarList({
  data,
  labelKey,
  valueKey,
  suffix = "",
}: {
  data: Row[];
  labelKey: string;
  valueKey: string;
  suffix?: string;
}) {
  if (!data.length) {
    return (
      <p className="text-xs text-slate-500">
        No records available for this view.
      </p>
    );
  }

  const max = Math.max(
    ...data.map((item) => num(item[valueKey])),
    1
  );

  return (
    <div className="space-y-4">
      {data.slice(0, 12).map((item, index) => {
        const value = num(item[valueKey]);

        return (
          <div key={`${String(item[labelKey])}-${index}`}>
            <div className="mb-1.5 flex justify-between gap-3 text-xs">
              <span className="truncate text-slate-300">
                {String(item[labelKey] ?? "Unknown")}
              </span>
              <span className="shrink-0 font-mono text-slate-400">
                {fmt(value)}{suffix}
              </span>
            </div>
            <div className="h-2 overflow-hidden rounded-full bg-slate-800">
              <div
                className="h-full rounded-full bg-gradient-to-r from-amber-500 to-orange-400"
                style={{
                  width: `${Math.max((value / max) * 100, 1)}%`,
                }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}

function Table({
  data,
  columns,
}: {
  data: Row[];
  columns: {
    key: string;
    label: string;
    percent?: boolean;
  }[];
}) {
  if (!data.length) {
    return (
      <p className="py-4 text-xs text-slate-500">
        No records available.
      </p>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[520px] text-left text-xs">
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
          {data.map((item, index) => (
            <tr
              key={index}
              className="border-b border-slate-800/70 last:border-0 hover:bg-slate-800/20"
            >
              {columns.map((column) => (
                <td key={column.key} className="px-3 py-3 text-slate-300">
                  {column.percent
                    ? percent(item[column.key])
                    : typeof item[column.key] === "number"
                      ? fmt(item[column.key])
                      : String(item[column.key] ?? "—")}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function DynamicTable({
  data,
  excluded = [],
  maxColumns = 6,
}: {
  data: Row[];
  excluded?: string[];
  maxColumns?: number;
}) {
  if (!data.length) {
    return (
      <p className="text-xs text-slate-500">
        No records available.
      </p>
    );
  }

  const columns = Object.keys(data[0])
    .filter((key) => !excluded.includes(key))
    .slice(0, maxColumns)
    .map((key) => ({
      key,
      label: key.replaceAll("_", " "),
    }));

  return <Table data={data} columns={columns} />;
}

function Status({
  active,
  label,
}: {
  active: boolean;
  label: string;
}) {
  return (
    <span
      className={`inline-flex items-center gap-2 rounded-full border px-2.5 py-1 text-[10px] font-semibold ${
        active
          ? "border-emerald-400/20 bg-emerald-400/5 text-emerald-300"
          : "border-amber-400/20 bg-amber-400/5 text-amber-300"
      }`}
    >
      <span
        className={`h-1.5 w-1.5 rounded-full ${
          active ? "bg-emerald-400" : "bg-amber-400"
        }`}
      />
      {label}
    </span>
  );
}

export default async function OutageAnalyticsPage() {
  const [
    annualSupply,
    monthlyDemand,
    peakDemand,
    regionalReliability,
    regionalRisk,
    anomalySummary,
    stateReliability,
    seasonalReliability,
  ] = await Promise.all([
    getData("/api/analytics/india/supply/annual?limit=100"),
    getData("/api/analytics/india/demand/monthly?limit=200"),
    getData("/api/analytics/india/demand/peak?limit=200"),
    getData("/api/analytics/india/reliability/regional?limit=100"),
    getData("/api/analytics/india/risk/regional?limit=100"),
    getData("/api/analytics/india/anomaly/summary?limit=100"),
    getData("/api/analytics/india/reliability/state?limit=100"),
    getData("/api/analytics/india/reliability/seasonal?limit=100"),
  ]);

  const totalRequirement = annualSupply.reduce(
    (sum, item) => sum + num(item.energy_requirement),
    0
  );

  const totalSupplied = annualSupply.reduce(
    (sum, item) => sum + num(item.energy_supplied),
    0
  );

  const totalNotSupplied = annualSupply.reduce(
    (sum, item) => sum + num(item.energy_not_supplied),
    0
  );

  const latestAnnual = [...annualSupply].sort(
    (a, b) => num(b.year) - num(a.year)
  )[0];

  const latestMonthly = [...monthlyDemand].sort(
    (a, b) =>
      new Date(String(b.date ?? "")).getTime() -
      new Date(String(a.date ?? "")).getTime()
  )[0];

  const regionalByShortage = [...regionalReliability].sort(
    (a, b) => num(b.energy_shortage_pct) - num(a.energy_shortage_pct)
  );

  const riskByPriority = [...regionalRisk].sort(
    (a, b) => num(a.risk_priority) - num(b.risk_priority)
  );

  const totalAnomalies = anomalySummary.reduce(
    (sum, item) => sum + num(item.flagged_records),
    0
  );

  const connected = [
    annualSupply,
    monthlyDemand,
    peakDemand,
    regionalReliability,
    regionalRisk,
    anomalySummary,
    stateReliability,
    seasonalReliability,
  ].filter((dataset) => dataset.length > 0).length;

  const annualShortagePercentage =
    totalRequirement > 0
      ? (totalNotSupplied / totalRequirement) * 100
      : 0;

  return (
    <main className="min-h-screen bg-[#060c17] px-4 py-7 text-slate-100 sm:px-7 lg:px-10">
      <div className="mx-auto max-w-[1500px]">
        {/* HERO */}
        <header className="relative overflow-hidden rounded-3xl border border-amber-400/15 bg-gradient-to-br from-[#33251c] via-[#171827] to-[#080f1c] p-6 sm:p-9">
          <div className="pointer-events-none absolute -right-20 -top-28 h-80 w-80 rounded-full bg-orange-400/10 blur-3xl" />
          <div className="relative">
            <div className="flex flex-wrap gap-2">
              <span className="rounded-full border border-amber-400/25 bg-amber-400/10 px-3 py-1 text-[10px] font-bold tracking-[0.18em] text-amber-300">
                INFRAWISE / RELIABILITY
              </span>
              <span className="rounded-full border border-slate-700 px-3 py-1 text-[10px] text-slate-400">
                HISTORICAL ANALYTICS
              </span>
            </div>

            <div className="mt-8 grid gap-8 lg:grid-cols-[1.5fr_0.65fr] lg:items-end">
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.25em] text-amber-300/70">
                  Electricity Supply and Reliability Intelligence
                </p>
                <h1 className="mt-3 text-3xl font-bold tracking-tight sm:text-5xl">
                  Outage Analytics<span className="text-amber-300">.</span>
                </h1>
                <p className="mt-4 max-w-2xl text-sm leading-7 text-slate-400">
                  Investigate historical electricity shortages, unmet
                  peak demand, regional reliability classifications
                  and analytical risk signals through an integrated
                  evidence-led interface.
                </p>
              </div>

              <div className="rounded-2xl border border-amber-300/15 bg-black/20 p-5">
                <p className="text-[10px] font-semibold uppercase tracking-widest text-slate-500">
                  Dataset connectivity
                </p>
                <p className="mt-2 text-4xl font-bold text-amber-300">
                  {connected}
                  <span className="text-lg text-slate-500"> / 8</span>
                </p>
                <p className="mt-2 text-xs text-slate-500">
                  Historical analytics datasets returning records.
                </p>
              </div>
            </div>
          </div>
        </header>

        {/* STATUS */}
        <section className="mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {[
            ["Annual supply", annualSupply],
            ["Monthly demand", monthlyDemand],
            ["Peak demand", peakDemand],
            ["Regional reliability", regionalReliability],
            ["Regional risk", regionalRisk],
            ["Anomaly summary", anomalySummary],
            ["State reliability", stateReliability],
            ["Seasonal reliability", seasonalReliability],
          ].map(([name, data]) => (
            <div
              key={String(name)}
              className="flex items-center justify-between gap-2 rounded-xl border border-slate-800 bg-[#0b1424] px-4 py-3"
            >
              <span className="text-xs text-slate-400">{String(name)}</span>
              <Status
                active={(data as Row[]).length > 0}
                label={(data as Row[]).length > 0 ? "CONNECTED" : "UNAVAILABLE"}
              />
            </div>
          ))}
        </section>

        {/* METRICS */}
        <section className="mt-8">
          <div className="mb-4">
            <p className="text-[10px] font-bold uppercase tracking-[0.2em] text-amber-400">
              Supply adequacy overview
            </p>
            <h2 className="mt-1 text-xl font-bold">
              Historical electricity indicators
            </h2>
          </div>

          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <Metric
              label="Latest annual requirement"
              value={fmt(latestAnnual?.energy_requirement, 0)}
              detail={`Year ${latestAnnual?.year ?? "—"} · source-reported units`}
            />
            <Metric
              label="Latest annual supply"
              value={fmt(latestAnnual?.energy_supplied, 0)}
              detail="Source-reported annual supply"
              accent="emerald"
            />
            <Metric
              label="Latest annual energy not supplied"
              value={fmt(latestAnnual?.energy_not_supplied, 0)}
              detail="Historical supply deficit"
              accent="amber"
            />
            <Metric
              label="Latest monthly peak demand"
              value={fmt(latestMonthly?.peak_demand, 0)}
              detail={`${latestMonthly?.month_name ?? "—"} ${latestMonthly?.year ?? ""}`}
              accent="violet"
            />
          </div>
        </section>

        {/* HISTORICAL SUPPLY */}
        <section className="mt-8 grid gap-5 xl:grid-cols-2">
          <Panel
            title="Annual energy shortage"
            description="Annual energy requirement not met by reported supply."
          >
            <div className="rounded-xl border border-amber-400/15 bg-amber-400/[0.05] p-5">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-amber-300/70">
                Aggregate shortage ratio across returned annual records
              </p>
              <p className="mt-2 text-3xl font-bold text-amber-300">
                {percent(annualShortagePercentage)}
              </p>
              <p className="mt-2 text-[10px] text-slate-500">
                Calculated as total energy not supplied divided by
                total energy requirement across the returned annual records.
              </p>
            </div>

            <div className="mt-5">
              <Table
                data={[...annualSupply].sort(
                  (a, b) => num(b.year) - num(a.year)
                )}
                columns={[
                  { key: "year", label: "Year" },
                  { key: "energy_requirement", label: "Requirement" },
                  { key: "energy_supplied", label: "Supplied" },
                  { key: "energy_not_supplied", label: "Not supplied" },
                  {
                    key: "energy_shortage_pct_calculated",
                    label: "Shortage",
                    percent: true,
                  },
                ]}
              />
            </div>
          </Panel>

          <Panel
            title="Peak-demand shortfall"
            description="Historical peak demand compared with peak demand met."
          >
            <Table
              data={[...peakDemand].sort(
                (a, b) =>
                  new Date(String(b.date ?? "")).getTime() -
                  new Date(String(a.date ?? "")).getTime()
              ).slice(0, 15)}
              columns={[
                { key: "date", label: "Date" },
                { key: "peak_demand", label: "Peak demand" },
                { key: "peak_met", label: "Peak met" },
                { key: "peak_met_pct", label: "Met", percent: true },
              ]}
            />
            <p className="mt-3 text-[10px] leading-5 text-slate-500">
              Peak demand not met is a historical supply adequacy
              indicator, not an event-level outage count.
            </p>
          </Panel>
        </section>

        {/* MONTHLY DEMAND */}
        <section className="mt-5 grid gap-5 xl:grid-cols-2">
          <Panel
            title="Monthly energy requirement"
            description="Latest 12 records in the monthly demand series."
          >
            <BarList
              data={[...monthlyDemand].sort(
                (a, b) =>
                  new Date(String(a.date ?? "")).getTime() -
                  new Date(String(b.date ?? "")).getTime()
              ).slice(-12)}
              labelKey="month_name"
              valueKey="energy_requirement"
            />
          </Panel>

          <Panel
            title="Monthly peak demand"
            description="Latest 12 available peak demand observations."
          >
            <BarList
              data={[...peakDemand].sort(
                (a, b) =>
                  new Date(String(a.date ?? "")).getTime() -
                  new Date(String(b.date ?? "")).getTime()
              ).slice(-12)}
              labelKey="date"
              valueKey="peak_demand"
            />
          </Panel>
        </section>

        {/* REGIONAL */}
        <section className="mt-8">
          <div className="mb-4">
            <p className="text-[10px] font-bold uppercase tracking-[0.2em] text-amber-400">
              Regional reliability intelligence
            </p>
            <h2 className="mt-1 text-xl font-bold">
              Where historical shortages are higher
            </h2>
          </div>

          <div className="grid gap-5 xl:grid-cols-2">
            <Panel
              title="Regional energy shortage"
              description="Regional energy shortage percentages from the reliability dataset."
            >
              <BarList
                data={regionalByShortage}
                labelKey="region"
                valueKey="energy_shortage_pct"
                suffix="%"
              />
            </Panel>

            <Panel
              title="Regional reliability classifications"
              description="Source-reported historical regional reliability summary."
            >
              <Table
                data={regionalReliability}
                columns={[
                  { key: "region", label: "Region" },
                  { key: "energy_requirement", label: "Requirement" },
                  { key: "energy_not_supplied", label: "Not supplied" },
                  {
                    key: "energy_shortage_pct",
                    label: "Shortage",
                    percent: true,
                  },
                  { key: "reliability_class", label: "Classification" },
                ]}
              />
            </Panel>
          </div>
        </section>

        {/* RISK */}
        <section className="mt-5 grid gap-5 xl:grid-cols-2">
          <Panel
            title="Regional risk prioritisation"
            description="Relative risk scores derived from historical regional analytics."
          >
            <Table
              data={riskByPriority}
              columns={[
                { key: "region_normalized", label: "Region" },
                { key: "risk_score", label: "Risk score" },
                { key: "risk_class", label: "Classification" },
                { key: "risk_priority", label: "Priority" },
                {
                  key: "energy_shortage_pct",
                  label: "Shortage",
                  percent: true,
                },
              ]}
            />
            <p className="mt-3 text-[10px] leading-5 text-slate-500">
              Priority scores are relative rankings. They are not
              probabilities of outages or infrastructure failure.
            </p>
          </Panel>

          <Panel
            title="State reliability coverage"
            description="State-level historical reliability records, where available."
          >
            <DynamicTable data={stateReliability} maxColumns={6} />
            <p className="mt-3 text-[10px] leading-5 text-slate-500">
              The table uses the actual columns returned by the API.
              No missing values or classifications are fabricated.
            </p>
          </Panel>
        </section>

        {/* SEASONAL */}
        <section className="mt-5">
          <Panel
            title="Seasonal reliability analysis"
            description="Seasonal summaries returned by the India reliability analytics dataset."
          >
            <DynamicTable data={seasonalReliability} maxColumns={7} />
          </Panel>
        </section>

        {/* ANOMALY */}
        <section className="mt-5">
          <Panel
            title="Anomaly and data-quality signals"
            description="Reported anomaly categories and their flagged record counts."
          >
            <div className="mb-5 grid gap-3 sm:grid-cols-2">
              <div className="rounded-xl border border-amber-400/15 bg-amber-400/[0.05] p-4">
                <p className="text-[10px] uppercase tracking-wider text-amber-300/70">
                  Flagged records
                </p>
                <p className="mt-2 text-3xl font-bold text-amber-300">
                  {fmt(totalAnomalies, 0)}
                </p>
              </div>
              <div className="rounded-xl border border-slate-700 bg-slate-900/60 p-4">
                <p className="text-[10px] uppercase tracking-wider text-slate-500">
                  Anomaly categories
                </p>
                <p className="mt-2 text-3xl font-bold text-slate-100">
                  {anomalySummary.length}
                </p>
              </div>
            </div>
            <Table
              data={anomalySummary}
              columns={[
                { key: "anomaly_type", label: "Anomaly type" },
                { key: "flagged_records", label: "Flagged records" },
              ]}
            />
          </Panel>
        </section>

        {/* CAPABILITY BOUNDARY */}
        <section className="mt-8 rounded-2xl border border-amber-400/20 bg-amber-400/[0.04] p-5">
          <h2 className="text-sm font-bold text-amber-200">
            Monitoring capability and evidence limitations
          </h2>

          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            <div className="rounded-xl border border-emerald-400/15 bg-emerald-400/[0.04] p-4">
              <p className="text-xs font-bold text-emerald-300">
                Available
              </p>
              <ul className="mt-2 space-y-1.5 text-xs leading-5 text-slate-400">
                <li>• Historical energy shortages</li>
                <li>• Historical peak-demand shortfalls</li>
                <li>• Regional reliability summaries</li>
                <li>• Relative regional risk ranking</li>
                <li>• Anomaly summary records</li>
              </ul>
            </div>

            <div className="rounded-xl border border-amber-400/15 bg-amber-400/[0.04] p-4">
              <p className="text-xs font-bold text-amber-300">
                Not yet integrated
              </p>
              <ul className="mt-2 space-y-1.5 text-xs leading-5 text-slate-400">
                <li>• Live outage event stream</li>
                <li>• Affected customers and feeders</li>
                <li>• Outage causes and event timelines</li>
                <li>• Restoration time and crew tracking</li>
                <li>• Live SCADA and feeder telemetry</li>
              </ul>
            </div>
          </div>

          <p className="mt-4 text-xs leading-6 text-slate-400">
            Historical energy not supplied is not equivalent to a
            count of outage events. This module provides historical
            reliability analysis rather than live outage monitoring.
            Reporting periods and measurement units should be verified
            before cross-dataset comparisons.
          </p>
        </section>

        <footer className="mt-10 border-t border-slate-800 py-6">
          <div className="flex flex-wrap justify-between gap-3">
            <p className="text-[10px] font-semibold tracking-[0.18em] text-slate-500">
              INFRAWISE / OUTAGE ANALYTICS
            </p>
            <p className="text-[10px] text-slate-600">
              Historical reliability intelligence · India
            </p>
          </div>
        </footer>
      </div>
    </main>
  );
}
