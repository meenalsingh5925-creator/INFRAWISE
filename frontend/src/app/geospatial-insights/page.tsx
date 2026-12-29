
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

function n(value: unknown): number {
  const result = Number(value);
  return Number.isFinite(result) ? result : 0;
}

function fmt(value: unknown, digits = 1): string {
  if (value === null || value === undefined || value === "") return "—";
  const valueNumber = Number(value);
  return Number.isFinite(valueNumber)
    ? valueNumber.toLocaleString("en-IN", { maximumFractionDigits: digits })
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
        <p className="mt-1 text-xs leading-5 text-slate-500">{description}</p>
      )}
      <div className="mt-5">{children}</div>
    </section>
  );
}

function Metric({
  label,
  value,
  detail,
  color = "cyan",
}: {
  label: string;
  value: string;
  detail: string;
  color?: string;
}) {
  const colors: Record<string, string> = {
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
      <p className={`mt-3 text-2xl font-bold ${colors[color] ?? colors.cyan}`}>
        {value}
      </p>
      <p className="mt-2 text-[11px] leading-5 text-slate-500">{detail}</p>
    </div>
  );
}

function HorizontalBars({
  data,
  label,
  value,
  suffix = "",
}: {
  data: Row[];
  label: string;
  value: string;
  suffix?: string;
}) {
  if (!data.length) {
    return <p className="text-xs text-slate-500">No regional records available.</p>;
  }

  const maximum = Math.max(...data.map((item) => n(item[value])), 1);

  return (
    <div className="space-y-4">
      {data.map((item, index) => {
        const amount = n(item[value]);
        return (
          <div key={`${String(item[label])}-${index}`}>
            <div className="mb-1.5 flex justify-between gap-3 text-xs">
              <span className="truncate text-slate-300">
                {String(item[label] ?? "Unknown")}
              </span>
              <span className="shrink-0 font-mono text-slate-400">
                {fmt(amount)}{suffix}
              </span>
            </div>
            <div className="h-2 overflow-hidden rounded-full bg-slate-800">
              <div
                className="h-full rounded-full bg-gradient-to-r from-cyan-600 to-cyan-300"
                style={{ width: `${Math.max((amount / maximum) * 100, 1)}%` }}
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
  columns: { key: string; label: string; percent?: boolean }[];
}) {
  if (!data.length) {
    return <p className="text-xs text-slate-500">No records available.</p>;
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[500px] text-left text-xs">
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
              className="border-b border-slate-800/70 last:border-0"
            >
              {columns.map((column) => (
                <td key={column.key} className="px-3 py-3 text-slate-300">
                  {column.percent
                    ? `${fmt(item[column.key], 2)}%`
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

export default async function GeospatialInsightsPage() {
  const [
    regionSummary,
    regionInsights,
    regionalDemand,
    regionalReliability,
    regionalRenewable,
    regionalRisk,
    stateRenewable,
  ] = await Promise.all([
    getData("/api/geospatial/india_region_summary?limit=100"),
    getData("/api/geospatial/india_region_insights?limit=100"),
    getData("/api/analytics/india/demand/regional?limit=100"),
    getData("/api/analytics/india/reliability/regional?limit=100"),
    getData("/api/analytics/india/renewable/regional?limit=100"),
    getData("/api/analytics/india/risk/regional?limit=100"),
    getData("/api/renewable/india_state_summary?limit=100"),
  ]);

  const totalStations = regionSummary.reduce(
    (sum, item) => sum + n(item.station_records),
    0
  );

  const totalCapacity = regionSummary.reduce(
    (sum, item) => sum + n(item.installed_capacity),
    0
  );

  const totalGeneration = regionSummary.reduce(
    (sum, item) => sum + n(item.actual_generation),
    0
  );

  const sortedInsights = [...regionInsights].sort(
    (a, b) => n(b.achievement_pct) - n(a.achievement_pct)
  );

  const sortedRisk = [...regionalRisk].sort(
    (a, b) => n(b.risk_score) - n(a.risk_score)
  );

  const connected = [
    regionSummary,
    regionInsights,
    regionalDemand,
    regionalReliability,
    regionalRenewable,
    regionalRisk,
    stateRenewable,
  ].filter((item) => item.length > 0).length;

  return (
    <main className="min-h-screen bg-[#060c17] px-4 py-7 text-slate-100 sm:px-7 lg:px-10">
      <div className="mx-auto max-w-[1500px]">
        <header className="relative overflow-hidden rounded-3xl border border-cyan-400/15 bg-gradient-to-br from-[#142b42] via-[#0b1729] to-[#080f1c] p-6 sm:p-9">
          <div className="pointer-events-none absolute -right-20 -top-28 h-80 w-80 rounded-full bg-cyan-400/10 blur-3xl" />
          <div className="relative">
            <div className="flex flex-wrap gap-2">
              <span className="rounded-full border border-cyan-400/25 bg-cyan-400/10 px-3 py-1 text-[10px] font-bold tracking-widest text-cyan-300">
                INFRAWISE / SPATIAL ANALYTICS
              </span>
              <span className="rounded-full border border-slate-700 px-3 py-1 text-[10px] text-slate-400">
                INDIA REGIONAL DATA
              </span>
            </div>

            <div className="mt-8 grid gap-8 lg:grid-cols-[1.5fr_0.6fr] lg:items-end">
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.25em] text-cyan-300/70">
                  Regional Infrastructure Intelligence
                </p>
                <h1 className="mt-3 text-3xl font-bold tracking-tight sm:text-5xl">
                  Geospatial Insights<span className="text-cyan-300">.</span>
                </h1>
                <p className="mt-4 max-w-2xl text-sm leading-7 text-slate-400">
                  Explore regional energy infrastructure, generation
                  performance, renewable contribution, electricity
                  reliability and analytical risk across the available
                  India regional datasets.
                </p>
              </div>

              <div className="rounded-2xl border border-cyan-300/15 bg-black/20 p-5">
                <p className="text-[10px] uppercase tracking-widest text-slate-500">
                  Regional data connections
                </p>
                <p className="mt-2 text-4xl font-bold text-cyan-300">
                  {connected}<span className="text-lg text-slate-500"> / 7</span>
                </p>
                <p className="mt-2 text-xs text-slate-500">
                  Datasets returning regional or state records.
                </p>
              </div>
            </div>
          </div>
        </header>

        <section className="mt-6 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <Metric
            label="Regional station records"
            value={fmt(totalStations, 0)}
            detail="Sum of station records in regional summary"
            color="cyan"
          />
          <Metric
            label="Installed capacity"
            value={fmt(totalCapacity)}
            detail="Source-reported regional capacity; units require validation"
            color="violet"
          />
          <Metric
            label="Actual generation"
            value={fmt(totalGeneration)}
            detail="Regional summary; reporting period and units require validation"
            color="emerald"
          />
          <Metric
            label="Regional coverage"
            value={fmt(regionSummary.length, 0)}
            detail="Regional summary records returned by the API"
            color="amber"
          />
        </section>

        <section className="mt-8">
          <div className="mb-4">
            <p className="text-[10px] font-bold uppercase tracking-[0.2em] text-cyan-400">
              Spatial overview
            </p>
            <h2 className="mt-1 text-xl font-bold">Regional infrastructure profile</h2>
          </div>

          <div className="grid gap-5 xl:grid-cols-[1.1fr_0.9fr]">
            <Panel
              title="Regional generation distribution"
              description="Actual generation values in the available regional infrastructure summary."
            >
              <HorizontalBars
                data={[...regionSummary].sort(
                  (a, b) => n(b.actual_generation) - n(a.actual_generation)
                )}
                label="region_name"
                value="actual_generation"
              />
            </Panel>

            <Panel
              title="Regional capacity distribution"
              description="Installed capacity reported in the regional summary."
            >
              <HorizontalBars
                data={[...regionSummary].sort(
                  (a, b) => n(b.installed_capacity) - n(a.installed_capacity)
                )}
                label="region_name"
                value="installed_capacity"
              />
            </Panel>
          </div>
        </section>

        <section className="mt-5">
          <Panel
            title="Regional generation performance"
            description="Comparison of planned and actual generation and source-reported achievement."
          >
            <Table
              data={sortedInsights}
              columns={[
                { key: "region_name", label: "Region" },
                { key: "station_records", label: "Stations" },
                { key: "installed_capacity", label: "Capacity" },
                { key: "planned_generation", label: "Planned generation" },
                { key: "actual_generation", label: "Actual generation" },
                { key: "achievement_pct", label: "Achievement", percent: true },
              ]}
            />
          </Panel>
        </section>

        <section className="mt-8 grid gap-5 xl:grid-cols-2">
          <Panel
            title="Regional electricity demand"
            description="Historical regional demand summaries."
          >
            <Table
              data={regionalDemand}
              columns={[
                { key: "region", label: "Region" },
                { key: "observations", label: "Observations" },
                { key: "total_energy_requirement", label: "Total requirement" },
                { key: "maximum_peak_demand", label: "Maximum peak demand" },
              ]}
            />
          </Panel>

          <Panel
            title="Regional reliability"
            description="Historical shortage and reliability classifications."
          >
            <Table
              data={regionalReliability}
              columns={[
                { key: "region", label: "Region" },
                { key: "energy_shortage_pct", label: "Shortage", percent: true },
                { key: "reliability_class", label: "Classification" },
                { key: "observations", label: "Records" },
              ]}
            />
          </Panel>
        </section>

        <section className="mt-5 grid gap-5 xl:grid-cols-2">
          <Panel
            title="Regional risk ranking"
            description="Relative risk prioritisation based on the available historical risk dataset."
          >
            <Table
              data={sortedRisk}
              columns={[
                { key: "region_normalized", label: "Region" },
                { key: "risk_score", label: "Risk score" },
                { key: "risk_class", label: "Classification" },
                { key: "risk_priority", label: "Priority" },
              ]}
            />
            <p className="mt-3 text-[10px] leading-5 text-slate-500">
              Risk scores are relative analytical rankings, not calibrated
              probabilities of regional infrastructure failure.
            </p>
          </Panel>

          <Panel
            title="Regional renewable contribution"
            description="Renewable generation summaries grouped by region."
          >
            <HorizontalBars
              data={regionalRenewable}
              label="region"
              value="renewable_generation"
            />
            <div className="mt-5 border-t border-slate-800 pt-4">
              <p className="mb-3 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                State-level renewable generation
              </p>
              <Table
                data={[...stateRenewable].sort(
                  (a, b) => n(b.renewable_generation) - n(a.renewable_generation)
                )}
                columns={[
                  { key: "state", label: "State" },
                  { key: "renewable_generation", label: "Generation" },
                  { key: "renewable_capacity", label: "Capacity" },
                  { key: "renewable_station_records", label: "Stations" },
                ]}
              />
            </div>
          </Panel>
        </section>

        <section className="mt-8">
          <Panel
            title="Regional dataset inventory"
            description="The regional datasets currently used by this module."
          >
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {[
                ["Regional infrastructure summary", regionSummary],
                ["Regional generation insights", regionInsights],
                ["Regional demand analytics", regionalDemand],
                ["Regional reliability analytics", regionalReliability],
                ["Regional renewable analytics", regionalRenewable],
                ["Regional risk ranking", regionalRisk],
                ["State renewable summary", stateRenewable],
              ].map(([name, records]) => (
                <div
                  key={String(name)}
                  className="rounded-xl border border-slate-800 bg-slate-900/50 p-4"
                >
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-xs font-semibold text-slate-300">
                      {String(name)}
                    </p>
                    <span
                      className={`h-2 w-2 shrink-0 rounded-full ${
                        (records as Row[]).length ? "bg-emerald-400" : "bg-amber-400"
                      }`}
                    />
                  </div>
                  <p className="mt-2 text-xl font-bold text-cyan-300">
                    {(records as Row[]).length}
                  </p>
                  <p className="text-[10px] text-slate-500">Returned records</p>
                </div>
              ))}
            </div>
          </Panel>
        </section>

        <section className="mt-8 rounded-2xl border border-amber-400/20 bg-amber-400/[0.04] p-5">
          <h2 className="text-sm font-bold text-amber-200">
            Geographic data limitations
          </h2>
          <ul className="mt-3 space-y-2 text-xs leading-6 text-slate-400">
            <li>
              • Current regional datasets provide aggregate regional labels
              and statistics, not verified latitude and longitude coordinates.
            </li>
            <li>
              • No verified GeoJSON boundaries, state polygons or regional
              transmission network geometries are currently represented here.
            </li>
            <li>
              • Regional identifiers such as REG1–REG5 must not be treated
              as geographic coordinates or physical network locations.
            </li>
            <li>
              • Capacity and generation units and reporting periods need
              source-level validation before cross-dataset comparisons.
            </li>
          </ul>
        </section>

        <footer className="mt-10 border-t border-slate-800 py-6">
          <div className="flex flex-wrap justify-between gap-3">
            <p className="text-[10px] font-semibold tracking-[0.18em] text-slate-500">
              INFRAWISE / GEOSPATIAL INTELLIGENCE
            </p>
            <p className="text-[10px] text-slate-600">
              Regional evidence · India
            </p>
          </div>
        </footer>
      </div>
    </main>
  );
}
