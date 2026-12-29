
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

    if (Array.isArray(result)) return result;

    if (Array.isArray(result.records)) return result.records;

    if (Array.isArray(result.data)) return result.data;

    if (Array.isArray(result.datasets)) return result.datasets;

    return [];
  } catch {
    return [];
  }
}

function n(input: unknown): number {
  const parsed = Number(input);
  return Number.isFinite(parsed) ? parsed : 0;
}

function fmt(input: unknown, digits = 2): string {
  if (input === null || input === undefined || input === "") return "—";

  const parsed = Number(input);

  return Number.isFinite(parsed)
    ? parsed.toLocaleString("en-IN", {
        maximumFractionDigits: digits,
      })
    : String(input);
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
  amount,
  detail,
  color = "cyan",
}: {
  label: string;
  amount: string;
  detail: string;
  color?: "cyan" | "emerald" | "amber" | "violet";
}) {
  const colors = {
    cyan: "text-cyan-300",
    emerald: "text-emerald-300",
    amber: "text-amber-300",
    violet: "text-violet-300",
  };

  return (
    <div className="rounded-2xl border border-slate-800 bg-[#0b1424] p-5">
      <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
        {label}
      </p>
      <p className={`mt-3 text-2xl font-bold ${colors[color]}`}>
        {amount}
      </p>
      <p className="mt-2 text-[11px] leading-5 text-slate-500">
        {detail}
      </p>
    </div>
  );
}

function Table({
  data,
  columns,
}: {
  data: Row[];
  columns: { key: string; label: string }[];
}) {
  if (!data.length) {
    return (
      <p className="py-4 text-xs text-slate-500">
        No records available from this source.
      </p>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[560px] text-left text-xs">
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
                  {typeof row[column.key] === "number"
                    ? fmt(row[column.key])
                    : String(row[column.key] ?? "—")}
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
  maxColumns = 8,
}: {
  data: Row[];
  maxColumns?: number;
}) {
  if (!data.length) {
    return <p className="text-xs text-slate-500">No records available.</p>;
  }

  const columns = Object.keys(data[0]).slice(0, maxColumns);

  return (
    <Table
      data={data}
      columns={columns.map((key) => ({
        key,
        label: key.replaceAll("_", " "),
      }))}
    />
  );
}

function BarList({
  data,
  labelKey,
  valueKey,
}: {
  data: Row[];
  labelKey: string;
  valueKey: string;
}) {
  if (!data.length) {
    return <p className="text-xs text-slate-500">No chart data available.</p>;
  }

  const max = Math.max(...data.map((row) => n(row[valueKey])), 1);

  return (
    <div className="space-y-4">
      {data.map((row, index) => {
        const amount = n(row[valueKey]);

        return (
          <div key={index}>
            <div className="mb-1.5 flex justify-between gap-3 text-xs">
              <span className="truncate text-slate-300">
                {String(row[labelKey] ?? `Record ${index + 1}`)}
              </span>
              <span className="font-mono text-slate-400">
                {fmt(amount)}
              </span>
            </div>
            <div className="h-2 overflow-hidden rounded-full bg-slate-800">
              <div
                className="h-full rounded-full bg-gradient-to-r from-violet-500 to-cyan-400"
                style={{
                  width: `${Math.max((amount / max) * 100, 1)}%`,
                }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}

function Status({ available }: { available: boolean }) {
  return (
    <span
      className={`rounded-full border px-2.5 py-1 text-[9px] font-semibold ${
        available
          ? "border-emerald-400/20 bg-emerald-400/5 text-emerald-300"
          : "border-amber-400/20 bg-amber-400/5 text-amber-300"
      }`}
    >
      {available ? "AVAILABLE" : "NO RECORDS"}
    </span>
  );
}

function Finding({
  number,
  title,
  description,
  category,
}: {
  number: string;
  title: string;
  description: string;
  category: string;
}) {
  return (
    <article className="rounded-xl border border-slate-800 bg-slate-900/40 p-4">
      <div className="flex items-center justify-between gap-3">
        <span className="text-[10px] font-bold tracking-widest text-violet-300">
          {number}
        </span>
        <span className="rounded-full border border-slate-700 px-2 py-1 text-[9px] text-slate-500">
          {category}
        </span>
      </div>
      <h3 className="mt-3 text-sm font-semibold text-slate-200">{title}</h3>
      <p className="mt-2 text-xs leading-6 text-slate-500">
        {description}
      </p>
    </article>
  );
}

export default async function ResearchReportsPage() {
  const [
    annualDemand,
    monthlyDemand,
    annualSupply,
    regionalReliability,
    regionalRisk,
    anomalySummary,
    renewableSummary,
    geospatialSummary,
    globalCatalog,
  ] = await Promise.all([
    getData("/api/analytics/india/demand/annual?limit=100"),
    getData("/api/analytics/india/demand/monthly?limit=200"),
    getData("/api/analytics/india/supply/annual?limit=100"),
    getData("/api/analytics/india/reliability/regional?limit=100"),
    getData("/api/analytics/india/risk/regional?limit=100"),
    getData("/api/analytics/india/anomaly/summary?limit=100"),
    getData("/api/renewable/india_state_summary?limit=100"),
    getData("/api/geospatial/india_region_summary?limit=100"),
    getData("/api/analytics/catalog?domain=global"),
  ]);

  const connected = [
    annualDemand,
    monthlyDemand,
    annualSupply,
    regionalReliability,
    regionalRisk,
    anomalySummary,
    renewableSummary,
    geospatialSummary,
    globalCatalog,
  ].filter((dataset) => dataset.length > 0).length;

  const latestAnnual = [...annualDemand].sort(
    (a, b) => n(b.year) - n(a.year)
  )[0];

  const latestSupply = [...annualSupply].sort(
    (a, b) => n(b.year) - n(a.year)
  )[0];

  const totalAnomalies = anomalySummary.reduce(
    (sum, row) => sum + n(row.flagged_records),
    0
  );

  const totalStations = geospatialSummary.reduce(
    (sum, row) => sum + n(row.station_records),
    0
  );

  const totalCapacity = geospatialSummary.reduce(
    (sum, row) => sum + n(row.installed_capacity),
    0
  );

  const highestRisk = [...regionalRisk].sort(
    (a, b) => n(b.risk_score) - n(a.risk_score)
  )[0];

  const highestShortage = [...regionalReliability].sort(
    (a, b) => n(b.energy_shortage_pct) - n(a.energy_shortage_pct)
  )[0];

  const latestMonthly = [...monthlyDemand].sort(
    (a, b) =>
      new Date(String(b.date ?? "")).getTime() -
      new Date(String(a.date ?? "")).getTime()
  )[0];

  return (
    <main className="min-h-screen bg-[#060c17] px-4 py-7 text-slate-100 sm:px-7 lg:px-10">
      <div className="mx-auto max-w-[1500px]">
        {/* HERO */}
        <header className="relative overflow-hidden rounded-3xl border border-violet-400/15 bg-gradient-to-br from-[#28213d] via-[#171a2c] to-[#080f1c] p-6 sm:p-9">
          <div className="pointer-events-none absolute -right-20 -top-28 h-80 w-80 rounded-full bg-violet-400/10 blur-3xl" />

          <div className="relative">
            <div className="flex flex-wrap gap-2">
              <span className="rounded-full border border-violet-400/25 bg-violet-400/10 px-3 py-1 text-[10px] font-bold tracking-[0.18em] text-violet-300">
                INFRAWISE / RESEARCH INTELLIGENCE
              </span>
              <span className="rounded-full border border-slate-700 px-3 py-1 text-[10px] text-slate-400">
                ANALYTICAL EVIDENCE REGISTER
              </span>
            </div>

            <div className="mt-8 grid gap-8 lg:grid-cols-[1.5fr_0.65fr] lg:items-end">
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.25em] text-violet-300/70">
                  Research and Evidence Workspace
                </p>
                <h1 className="mt-3 text-3xl font-bold tracking-tight sm:text-5xl">
                  Research Reports<span className="text-violet-300">.</span>
                </h1>
                <p className="mt-4 max-w-2xl text-sm leading-7 text-slate-400">
                  A consolidated research workspace bringing together
                  electricity demand, supply adequacy, regional reliability,
                  risk prioritisation, renewable energy and geospatial
                  infrastructure evidence.
                </p>
              </div>

              <div className="rounded-2xl border border-violet-300/15 bg-black/20 p-5">
                <p className="text-[10px] font-semibold uppercase tracking-widest text-slate-500">
                  Evidence source coverage
                </p>
                <p className="mt-2 text-4xl font-bold text-violet-300">
                  {connected}
                  <span className="text-lg text-slate-500"> / 9</span>
                </p>
                <p className="mt-2 text-xs text-slate-500">
                  Research datasets returning records.
                </p>
              </div>
            </div>
          </div>
        </header>

        {/* SOURCE REGISTER */}
        <section className="mt-6">
          <Panel
            title="Research source connectivity"
            description="Availability of the analytical datasets used throughout this workspace."
          >
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {[
                ["Annual demand", annualDemand],
                ["Monthly demand", monthlyDemand],
                ["Annual supply", annualSupply],
                ["Regional reliability", regionalReliability],
                ["Regional risk", regionalRisk],
                ["Anomaly summary", anomalySummary],
                ["Renewable state summary", renewableSummary],
                ["Geospatial region summary", geospatialSummary],
                ["Global analytics catalog", globalCatalog],
              ].map(([label, data]) => (
                <div
                  key={String(label)}
                  className="flex items-center justify-between gap-2 rounded-xl border border-slate-800 bg-slate-900/40 p-3"
                >
                  <span className="text-xs text-slate-400">
                    {String(label)}
                  </span>
                  <Status available={(data as Row[]).length > 0} />
                </div>
              ))}
            </div>
          </Panel>
        </section>

        {/* EXECUTIVE SUMMARY */}
        <section className="mt-8">
          <div className="mb-4">
            <p className="text-[10px] font-bold uppercase tracking-[0.2em] text-violet-400">
              Research brief
            </p>
            <h2 className="mt-1 text-xl font-bold">
              Executive intelligence summary
            </h2>
          </div>

          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <Metric
              label="Latest annual demand period"
              amount={String(latestAnnual?.year ?? "—")}
              detail={`Requirement: ${fmt(latestAnnual?.energy_requirement, 0)}`}
            />
            <Metric
              label="Latest annual supply period"
              amount={String(latestSupply?.year ?? "—")}
              detail={`Supply: ${fmt(latestSupply?.energy_supplied, 0)}`}
              color="emerald"
            />
            <Metric
              label="Regional stations"
              amount={fmt(totalStations, 0)}
              detail="Station records in regional summary"
              color="violet"
            />
            <Metric
              label="Anomaly records"
              amount={fmt(totalAnomalies, 0)}
              detail="Sum of flagged records across returned categories"
              color="amber"
            />
          </div>
        </section>

        {/* FINDINGS */}
        <section className="mt-8">
          <div className="mb-4">
            <p className="text-[10px] font-bold uppercase tracking-[0.2em] text-violet-400">
              Evidence-led observations
            </p>
            <h2 className="mt-1 text-xl font-bold">
              Research findings
            </h2>
          </div>

          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            <Finding
              number="01"
              title="Electricity demand profile"
              category="DEMAND"
              description={`The latest returned monthly observation is ${latestMonthly?.month_name ?? "not available"} ${latestMonthly?.year ?? ""}. Its reported energy requirement is ${fmt(latestMonthly?.energy_requirement, 0)}.`}
            />

            <Finding
              number="02"
              title="Regional reliability variation"
              category="RELIABILITY"
              description={
                highestShortage
                  ? `${String(highestShortage.region ?? "A region")} has the highest energy shortage percentage among the returned regional reliability records: ${fmt(highestShortage.energy_shortage_pct)}%.`
                  : "Regional reliability records are not currently available."
              }
            />

            <Finding
              number="03"
              title="Regional risk prioritisation"
              category="RISK"
              description={
                highestRisk
                  ? `${String(highestRisk.region_normalized ?? "A region")} has the highest returned regional risk score: ${fmt(highestRisk.risk_score)}. This is a relative analytical score.`
                  : "Regional risk records are not currently available."
              }
            />

            <Finding
              number="04"
              title="Infrastructure inventory"
              category="GEOSPATIAL"
              description={`${fmt(totalStations, 0)} station records and ${fmt(totalCapacity, 0)} source-reported installed-capacity units are represented in the regional geospatial summary.`}
            />

            <Finding
              number="05"
              title="Data quality signals"
              category="ANOMALIES"
              description={`${fmt(totalAnomalies, 0)} flagged records are represented across the returned anomaly categories. These require investigation before being interpreted as physical infrastructure failures.`}
            />

            <Finding
              number="06"
              title="Renewable energy evidence"
              category="RENEWABLES"
              description={`${renewableSummary.length} renewable state-summary records are currently available. Coverage, units and reporting periods should be checked before combining them with demand datasets.`}
            />
          </div>
        </section>

        {/* DEMAND */}
        <section className="mt-8 grid gap-5 xl:grid-cols-2">
          <Panel
            title="Annual demand evidence"
            description="Historical annual electricity demand observations."
          >
            <Table
              data={[...annualDemand].sort(
                (a, b) => n(b.year) - n(a.year)
              )}
              columns={[
                { key: "year", label: "Year" },
                { key: "energy_requirement", label: "Requirement" },
                { key: "energy_supplied", label: "Supplied" },
                { key: "peak_demand", label: "Peak demand" },
              ]}
            />
          </Panel>

          <Panel
            title="Annual supply evidence"
            description="Historical annual electricity supply and shortage observations."
          >
            <Table
              data={[...annualSupply].sort(
                (a, b) => n(b.year) - n(a.year)
              )}
              columns={[
                { key: "year", label: "Year" },
                { key: "energy_requirement", label: "Requirement" },
                { key: "energy_supplied", label: "Supplied" },
                { key: "energy_not_supplied", label: "Not supplied" },
              ]}
            />
          </Panel>
        </section>

        {/* RELIABILITY */}
        <section className="mt-5 grid gap-5 xl:grid-cols-2">
          <Panel
            title="Regional reliability evidence"
            description="Regional energy shortage and reliability classifications."
          >
            <Table
              data={regionalReliability}
              columns={[
                { key: "region", label: "Region" },
                { key: "energy_shortage_pct", label: "Shortage %" },
                { key: "energy_not_supplied", label: "Not supplied" },
                { key: "reliability_class", label: "Classification" },
              ]}
            />
          </Panel>

          <Panel
            title="Regional risk evidence"
            description="Risk scores, classifications and priority indicators."
          >
            <Table
              data={regionalRisk}
              columns={[
                { key: "region_normalized", label: "Region" },
                { key: "risk_score", label: "Risk score" },
                { key: "risk_class", label: "Classification" },
                { key: "risk_priority", label: "Priority" },
              ]}
            />
          </Panel>
        </section>

        {/* RENEWABLE */}
        <section className="mt-5 grid gap-5 xl:grid-cols-2">
          <Panel
            title="Renewable energy evidence"
            description="State-level renewable summary returned by the backend."
          >
            <DynamicTable data={renewableSummary} />
          </Panel>

          <Panel
            title="Geospatial infrastructure evidence"
            description="Regional station inventory and capacity summary."
          >
            <Table
              data={geospatialSummary}
              columns={[
                { key: "region_name", label: "Region" },
                { key: "station_records", label: "Stations" },
                { key: "installed_capacity", label: "Capacity" },
                { key: "actual_generation", label: "Generation" },
              ]}
            />
          </Panel>
        </section>

        {/* ANOMALIES */}
        <section className="mt-5">
          <Panel
            title="Anomaly evidence register"
            description="Returned anomaly categories and flagged record totals."
          >
            <Table
              data={anomalySummary}
              columns={[
                { key: "anomaly_type", label: "Anomaly type" },
                { key: "flagged_records", label: "Flagged records" },
              ]}
            />
          </Panel>
        </section>

        {/* GLOBAL */}
        <section className="mt-5">
          <Panel
            title="Global research catalog"
            description="Available records from the global analytics catalog endpoint."
          >
            <DynamicTable data={globalCatalog} />
          </Panel>
        </section>

        {/* METHODOLOGY */}
        <section className="mt-8">
          <Panel
            title="Research methodology and interpretation"
            description="Evidence boundaries for analytical reporting and future publication."
          >
            <div className="grid gap-3 md:grid-cols-2">
              {[
                [
                  "Demand and supply",
                  "Analyse reported annual and monthly energy requirement, supply, unmet demand and peak indicators. Confirm units and time periods before cross-source calculations.",
                ],
                [
                  "Reliability",
                  "Use historical energy shortage and peak-demand indicators to describe supply adequacy. Do not interpret energy shortage as an outage-event count.",
                ],
                [
                  "Risk",
                  "Treat regional risk scores and priority values as relative analytical rankings, not calibrated probabilities of asset failure.",
                ],
                [
                  "Geospatial",
                  "Regional station counts and capacity summaries provide inventory context. Verified geographic coordinates and boundary geometries are not yet integrated.",
                ],
                [
                  "Renewables",
                  "Check source coverage, category definitions, measurement units and reporting dates before comparing renewable generation against demand.",
                ],
                [
                  "Data quality",
                  "Investigate flagged records and source-level inconsistencies. An anomaly is an analytical signal, not automatic evidence of a physical incident.",
                ],
              ].map(([title, description]) => (
                <div
                  key={title}
                  className="rounded-xl border border-slate-800 bg-slate-900/40 p-4"
                >
                  <h3 className="text-xs font-bold text-violet-200">
                    {title}
                  </h3>
                  <p className="mt-2 text-xs leading-6 text-slate-500">
                    {description}
                  </p>
                </div>
              ))}
            </div>
          </Panel>
        </section>

        {/* LIMITATIONS */}
        <section className="mt-8 rounded-2xl border border-amber-400/20 bg-amber-400/[0.04] p-5">
          <h2 className="text-sm font-bold text-amber-200">
            Research limitations and publication readiness
          </h2>

          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            <div className="rounded-xl border border-emerald-400/15 bg-emerald-400/[0.04] p-4">
              <p className="text-xs font-bold text-emerald-300">
                Current evidence
              </p>
              <ul className="mt-2 space-y-1.5 text-xs leading-5 text-slate-400">
                <li>• Historical demand and supply datasets</li>
                <li>• Regional reliability and risk summaries</li>
                <li>• Renewable state-summary records</li>
                <li>• Regional infrastructure inventory</li>
                <li>• Data-quality anomaly summaries</li>
              </ul>
            </div>

            <div className="rounded-xl border border-amber-400/15 bg-amber-400/[0.04] p-4">
              <p className="text-xs font-bold text-amber-300">
                Additional work required
              </p>
              <ul className="mt-2 space-y-1.5 text-xs leading-5 text-slate-400">
                <li>• Source-level citations and provenance</li>
                <li>• Unit and time-period harmonisation</li>
                <li>• Reproducible research methodology</li>
                <li>• Statistical uncertainty and validation</li>
                <li>• Verified geospatial geometry</li>
                <li>• Exportable, versioned research reports</li>
              </ul>
            </div>
          </div>

          <p className="mt-4 text-xs leading-6 text-slate-400">
            This page is an analytical research workspace, not a collection
            of independently peer-reviewed reports. Its findings are
            descriptive summaries of currently available backend records.
            Validate source provenance, definitions, units and coverage
            before external publication or operational use.
          </p>
        </section>

        <footer className="mt-10 border-t border-slate-800 py-6">
          <div className="flex flex-wrap justify-between gap-3">
            <p className="text-[10px] font-semibold tracking-[0.18em] text-slate-500">
              INFRAWISE / RESEARCH REPORTS
            </p>
            <p className="text-[10px] text-slate-600">
              Research and evidence workspace · India
            </p>
          </div>
        </footer>
      </div>
    </main>
  );
}
