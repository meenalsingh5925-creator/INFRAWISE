export const instant = false; 

type DataRow = Record<string, string | number | boolean | null | undefined>;

type DatasetResponse = {
  records?: DataRow[];
  total_rows?: number;
  returned_rows?: number;
  columns?: string[];
  dataset?: string;
  error?: string;
};

type DatasetResult = {
  data: DatasetResponse;
  connected: boolean;
};

const API_BASE =
  (process.env.INFRAWISE_API_BASE_URL || "http://127.0.0.1:8000").replace(
    /\/$/,
    ""
  );

async function loadDataset(path: string): Promise<DatasetResult> {
  try {
    const response = await fetch(`${API_BASE}${path}`, {
      cache: "no-store",
    });

    if (!response.ok) {
      return { data: {}, connected: false };
    }

    const data = (await response.json()) as DatasetResponse;

    return {
      data,
      connected: Array.isArray(data.records),
    };
  } catch {
    return { data: {}, connected: false };
  }
}

function rows(result: DatasetResult): DataRow[] {
  return result.data.records ?? [];
}

function numeric(value: unknown): number {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : 0;
}

function formatNumber(value: unknown, digits = 1): string {
  if (value === null || value === undefined || value === "") return "—";

  const parsed = Number(value);

  if (!Number.isFinite(parsed)) return String(value);

  return parsed.toLocaleString("en-IN", {
    maximumFractionDigits: digits,
  });
}

function formatPercent(value: unknown): string {
  return `${formatNumber(value, 2)}%`;
}

function latestByYear(data: DataRow[]): DataRow | undefined {
  return [...data].sort(
    (a, b) => numeric(b.year) - numeric(a.year)
  )[0];
}

function latestByDate(data: DataRow[]): DataRow | undefined {
  return [...data].sort(
    (a, b) =>
      new Date(String(b.date ?? "")).getTime() -
      new Date(String(a.date ?? "")).getTime()
  )[0];
}

function Panel({
  title,
  description,
  children,
  className = "",
}: {
  title: string;
  description?: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <section
      className={`rounded-2xl border border-slate-800 bg-[#0b1424] p-5 shadow-[0_12px_45px_rgba(0,0,0,0.16)] ${className}`}
    >
      <div className="mb-5">
        <h2 className="text-sm font-bold tracking-wide text-slate-100">
          {title}
        </h2>
        {description && (
          <p className="mt-1 text-xs leading-5 text-slate-500">
            {description}
          </p>
        )}
      </div>
      {children}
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
  accent?: "cyan" | "emerald" | "amber" | "violet";
}) {
  const accents = {
    cyan: "text-cyan-300 border-cyan-400/20",
    emerald: "text-emerald-300 border-emerald-400/20",
    amber: "text-amber-300 border-amber-400/20",
    violet: "text-violet-300 border-violet-400/20",
  };

  return (
    <div className="rounded-2xl border border-slate-800 bg-[#0b1424] p-5">
      <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
        {label}
      </p>
      <p className={`mt-3 text-2xl font-bold tracking-tight ${accents[accent].split(" ")[0]}`}>
        {value}
      </p>
      <p className="mt-2 text-[11px] leading-4 text-slate-500">
        {detail}
      </p>
    </div>
  );
}

function Status({
  connected,
}: {
  connected: boolean;
}) {
  return (
    <span
      className={`inline-flex items-center gap-2 rounded-full border px-2.5 py-1 text-[10px] font-semibold ${
        connected
          ? "border-emerald-400/20 bg-emerald-400/5 text-emerald-300"
          : "border-amber-400/20 bg-amber-400/5 text-amber-300"
      }`}
    >
      <span
        className={`h-1.5 w-1.5 rounded-full ${
          connected ? "bg-emerald-400" : "bg-amber-400"
        }`}
      />
      {connected ? "CONNECTED" : "UNAVAILABLE"}
    </span>
  );
}

function BarList({
  data,
  labelKey,
  valueKey,
  suffix = "",
}: {
  data: DataRow[];
  labelKey: string;
  valueKey: string;
  suffix?: string;
}) {
  const valid = data.filter(
    (item) => Number.isFinite(Number(item[valueKey]))
  );

  const maximum = Math.max(
    ...valid.map((item) => numeric(item[valueKey])),
    1
  );

  if (!valid.length) {
    return (
      <p className="text-xs text-slate-500">
        No records available for this view.
      </p>
    );
  }

  return (
    <div className="space-y-4">
      {valid.slice(0, 8).map((item, index) => {
        const value = numeric(item[valueKey]);
        const width = Math.max((value / maximum) * 100, 2);

        return (
          <div key={`${String(item[labelKey])}-${index}`}>
            <div className="mb-1.5 flex items-center justify-between gap-3 text-xs">
              <span className="truncate text-slate-300">
                {String(item[labelKey] ?? "Unknown")}
              </span>
              <span className="shrink-0 font-mono text-slate-400">
                {formatNumber(value)}{suffix}
              </span>
            </div>
            <div className="h-2 overflow-hidden rounded-full bg-slate-800">
              <div
                className="h-full rounded-full bg-gradient-to-r from-cyan-500 to-blue-400"
                style={{ width: `${width}%` }}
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
  data: DataRow[];
  columns: { key: string; label: string; percent?: boolean }[];
}) {
  if (!data.length) {
    return (
      <p className="py-5 text-xs text-slate-500">
        No records available.
      </p>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[540px] text-left text-xs">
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
          {data.slice(0, 10).map((item, index) => (
            <tr
              key={index}
              className="border-b border-slate-800/70 last:border-0 hover:bg-slate-800/20"
            >
              {columns.map((column) => (
                <td
                  key={column.key}
                  className="px-3 py-3 text-slate-300"
                >
                  {column.percent
                    ? formatPercent(item[column.key])
                    : typeof item[column.key] === "number"
                      ? formatNumber(item[column.key])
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

export default async function GridIntelligencePage() {
  const endpoints = {
    monthlyDemand: "/api/analytics/india/demand/monthly?limit=200",
    peakDemand: "/api/analytics/india/demand/peak?limit=200",
    regionalDemand: "/api/analytics/india/demand/regional?limit=50",
    nationalGeneration: "/api/analytics/india/generation/national?limit=100",
    stateGeneration: "/api/analytics/india/generation/state?limit=100",
    annualSupply: "/api/analytics/india/supply/annual?limit=100",
    regionalReliability: "/api/analytics/india/reliability/regional?limit=50",
    regionalRenewable: "/api/analytics/india/renewable/regional?limit=50",
    regionalRisk: "/api/analytics/india/risk/regional?limit=50",
    anomalySummary: "/api/analytics/india/anomaly/summary?limit=100",
    stateRenewable: "/api/renewable/india_state_summary?limit=100",
    regionalInsights: "/api/geospatial/india_region_insights?limit=50",
  };

  const entries = await Promise.all(
    Object.entries(endpoints).map(async ([key, endpoint]) => [
      key,
      await loadDataset(endpoint),
    ] as const)
  );

  const datasets = Object.fromEntries(entries) as Record<
    keyof typeof endpoints,
    DatasetResult
  >;

  const monthly = rows(datasets.monthlyDemand);
  const annual = rows(datasets.annualSupply);
  const fuel = rows(datasets.nationalGeneration);
  const regional = rows(datasets.regionalInsights);
  const reliability = rows(datasets.regionalReliability);
  const risk = rows(datasets.regionalRisk);
  const renewable = rows(datasets.stateRenewable);
  const renewableRegional = rows(datasets.regionalRenewable);
  const anomalies = rows(datasets.anomalySummary);
  const stateGeneration = rows(datasets.stateGeneration);

  const latestAnnual = latestByYear(annual);
  const latestMonth = latestByDate(monthly);

  const totalAnomalies = anomalies.reduce(
    (sum, item) => sum + numeric(item.flagged_records),
    0
  );

  const connectedCount = Object.values(datasets).filter(
    (item) => item.connected
  ).length;

  const riskSorted = [...risk].sort(
    (a, b) => numeric(b.risk_score) - numeric(a.risk_score)
  );

  const regionalSorted = [...regional].sort(
    (a, b) => numeric(b.actual_generation) - numeric(a.actual_generation)
  );

  return (
    <main className="min-h-screen bg-[#060c17] px-4 py-7 text-slate-100 sm:px-7 lg:px-10">
      <div className="mx-auto max-w-[1500px]">
        {/* HERO */}
        <header className="relative overflow-hidden rounded-3xl border border-cyan-400/15 bg-gradient-to-br from-[#10243b] via-[#0b1729] to-[#080f1c] p-6 sm:p-9">
          <div className="pointer-events-none absolute -right-20 -top-32 h-80 w-80 rounded-full bg-cyan-400/10 blur-3xl" />
          <div className="pointer-events-none absolute -bottom-36 left-1/3 h-72 w-72 rounded-full bg-blue-500/10 blur-3xl" />

          <div className="relative">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-full border border-cyan-400/25 bg-cyan-400/10 px-3 py-1 text-[10px] font-bold tracking-[0.18em] text-cyan-300">
                INFRAWISE / ENERGY SYSTEMS
              </span>
              <span className="rounded-full border border-slate-700 px-3 py-1 text-[10px] font-semibold tracking-wider text-slate-400">
                INDIA ANALYTICS
              </span>
            </div>

            <div className="mt-7 grid gap-8 lg:grid-cols-[1.5fr_0.7fr] lg:items-end">
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.28em] text-cyan-300/70">
                  National Power System Intelligence
                </p>
                <h1 className="mt-3 max-w-3xl text-3xl font-bold leading-tight tracking-tight sm:text-5xl">
                  Grid Intelligence
                  <span className="text-cyan-300">.</span>
                </h1>
                <p className="mt-4 max-w-2xl text-sm leading-7 text-slate-400">
                  An integrated analytical view of electricity demand,
                  generation, supply adequacy, regional performance,
                  renewable contribution and system risk across India.
                </p>
              </div>

              <div className="rounded-2xl border border-cyan-300/15 bg-black/20 p-5">
                <p className="text-[10px] font-semibold uppercase tracking-[0.2em] text-slate-500">
                  Data connectivity
                </p>
                <div className="mt-3 flex items-end gap-2">
                  <span className="text-4xl font-bold text-cyan-300">
                    {connectedCount}
                  </span>
                  <span className="pb-1 text-sm text-slate-500">
                    / {Object.keys(endpoints).length} datasets
                  </span>
                </div>
                <div className="mt-4 h-1.5 overflow-hidden rounded-full bg-slate-800">
                  <div
                    className="h-full rounded-full bg-cyan-400"
                    style={{
                      width: `${(connectedCount / Object.keys(endpoints).length) * 100}%`,
                    }}
                  />
                </div>
                <p className="mt-3 text-[10px] text-slate-500">
                  Backend connection status for this page.
                </p>
              </div>
            </div>
          </div>
        </header>

        {/* CONNECTIVITY */}
        <section className="mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {[
            ["Demand analytics", datasets.monthlyDemand],
            ["Generation analytics", datasets.nationalGeneration],
            ["Supply analytics", datasets.annualSupply],
            ["Regional intelligence", datasets.regionalInsights],
            ["Reliability analytics", datasets.regionalReliability],
            ["Renewable analytics", datasets.stateRenewable],
            ["Risk analytics", datasets.regionalRisk],
            ["Anomaly analytics", datasets.anomalySummary],
          ].map(([name, result]) => (
            <div
              key={String(name)}
              className="flex items-center justify-between rounded-xl border border-slate-800 bg-[#0b1424] px-4 py-3"
            >
              <span className="text-xs text-slate-400">{String(name)}</span>
              <Status connected={(result as DatasetResult).connected} />
            </div>
          ))}
        </section>

        {/* KEY METRICS */}
        <section className="mt-8">
          <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
            <div>
              <p className="text-[10px] font-bold uppercase tracking-[0.2em] text-cyan-400">
                System overview
              </p>
              <h2 className="mt-1 text-xl font-bold">National indicators</h2>
            </div>
            <p className="text-[10px] text-slate-500">
              Annual and monthly source records; periods shown separately.
            </p>
          </div>

          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <Metric
              label="Annual energy requirement"
              value={formatNumber(latestAnnual?.energy_requirement, 0)}
              detail={`Latest annual record: ${latestAnnual?.year ?? "Unavailable"} · source-reported units`}
              accent="cyan"
            />
            <Metric
              label="Annual energy supplied"
              value={formatNumber(latestAnnual?.energy_supplied, 0)}
              detail="Latest annual supply summary"
              accent="emerald"
            />
            <Metric
              label="Energy not supplied"
              value={formatNumber(latestAnnual?.energy_not_supplied, 0)}
              detail="Reported annual requirement minus supply"
              accent="amber"
            />
            <Metric
              label="Latest monthly peak demand"
              value={formatNumber(latestMonth?.peak_demand, 0)}
              detail={`${latestMonth?.month_name ?? "Latest month"} ${latestMonth?.year ?? ""} · source-reported units`}
              accent="violet"
            />
          </div>
        </section>

        {/* DEMAND AND SUPPLY */}
        <section className="mt-8 grid gap-5 xl:grid-cols-2">
          <Panel
            title="Monthly electricity demand"
            description="Monthly energy requirement across the available historical series."
          >
            <BarList
              data={[...monthly].sort(
                (a, b) =>
                  new Date(String(a.date)).getTime() -
                  new Date(String(b.date)).getTime()
              ).slice(-12)}
              labelKey="month_name"
              valueKey="energy_requirement"
            />
            <p className="mt-4 border-t border-slate-800 pt-3 text-[10px] text-slate-500">
              Showing the latest 12 available monthly records. Values retain
              the source dataset's units.
            </p>
          </Panel>

          <Panel
            title="Annual supply adequacy"
            description="Energy requirement, energy supplied and calculated shortage."
          >
            <DataTable
              data={[...annual].sort(
                (a, b) => numeric(b.year) - numeric(a.year)
              )}
              columns={[
                { key: "year", label: "Year" },
                { key: "energy_requirement", label: "Requirement" },
                { key: "energy_supplied", label: "Supplied" },
                {
                  key: "energy_shortage_pct_calculated",
                  label: "Shortage",
                  percent: true,
                },
              ]}
            />
            <p className="mt-3 text-[10px] text-slate-500">
              Shortage percentages are calculated in the source analytics
              dataset, not live system measurements.
            </p>
          </Panel>
        </section>

        {/* GENERATION */}
        <section className="mt-5 grid gap-5 xl:grid-cols-2">
          <Panel
            title="National generation by fuel"
            description="Installed capacity and reported generation by fuel category."
          >
            <DataTable
              data={fuel}
              columns={[
                { key: "fuel", label: "Fuel" },
                { key: "station_records", label: "Stations" },
                {
                  key: "installed_capacity_total",
                  label: "Installed capacity",
                },
                {
                  key: "actual_generation_total",
                  label: "Actual generation",
                },
              ]}
            />
          </Panel>

          <Panel
            title="State generation performance"
            description="State-level generation records available in the source dataset."
          >
            <DataTable
              data={stateGeneration}
              columns={[
                { key: "state", label: "State" },
                {
                  key: "installed_capacity_total",
                  label: "Capacity",
                },
                {
                  key: "program_generation_total",
                  label: "Program",
                },
                {
                  key: "actual_generation_total",
                  label: "Actual",
                },
              ]}
            />
            <p className="mt-3 text-[10px] text-slate-500">
              The currently available state-generation file reports
              October 2015. It should not be interpreted as current
              generation.
            </p>
          </Panel>
        </section>

        {/* REGIONAL */}
        <section className="mt-8">
          <div className="mb-4">
            <p className="text-[10px] font-bold uppercase tracking-[0.2em] text-cyan-400">
              Regional intelligence
            </p>
            <h2 className="mt-1 text-xl font-bold">
              Regional performance and risk
            </h2>
          </div>

          <div className="grid gap-5 xl:grid-cols-2">
            <Panel
              title="Actual generation by region"
              description="Regional generation performance from the available regional insights dataset."
            >
              <BarList
                data={regionalSorted}
                labelKey="region_name"
                valueKey="actual_generation"
              />
              <div className="mt-4 border-t border-slate-800 pt-3">
                <DataTable
                  data={regionalSorted}
                  columns={[
                    { key: "region_name", label: "Region" },
                    {
                      key: "installed_capacity",
                      label: "Capacity",
                    },
                    {
                      key: "achievement_pct",
                      label: "Achievement",
                      percent: true,
                    },
                  ]}
                />
              </div>
            </Panel>

            <Panel
              title="Regional risk prioritisation"
              description="Relative analytical risk scores; not calibrated failure probabilities."
            >
              <DataTable
                data={riskSorted}
                columns={[
                  { key: "region_normalized", label: "Region" },
                  { key: "risk_score", label: "Score" },
                  { key: "risk_class", label: "Classification" },
                  { key: "risk_priority", label: "Priority" },
                ]}
              />
              <p className="mt-4 text-[10px] leading-5 text-slate-500">
                Risk scores are relative to the regions and observations in
                this dataset. They should be used for analytical
                prioritisation, not as probabilities of an outage.
              </p>
            </Panel>
          </div>
        </section>

        {/* RENEWABLES AND RELIABILITY */}
        <section className="mt-5 grid gap-5 xl:grid-cols-2">
          <Panel
            title="Renewable energy intelligence"
            description="State and regional renewable generation summaries."
          >
            <BarList
              data={[...renewable].sort(
                (a, b) =>
                  numeric(b.renewable_generation) -
                  numeric(a.renewable_generation)
              )}
              labelKey="state"
              valueKey="renewable_generation"
            />
            <div className="mt-5 border-t border-slate-800 pt-4">
              <p className="mb-3 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                Regional renewable generation
              </p>
              <DataTable
                data={renewableRegional}
                columns={[
                  { key: "region", label: "Region" },
                  {
                    key: "renewable_generation",
                    label: "Renewable generation",
                  },
                  {
                    key: "station_records",
                    label: "Stations",
                  },
                ]}
              />
            </div>
          </Panel>

          <Panel
            title="Regional reliability profile"
            description="Historical energy-shortage indicators from regional reliability analytics."
          >
            <DataTable
              data={reliability}
              columns={[
                { key: "region", label: "Region" },
                {
                  key: "energy_shortage_pct",
                  label: "Energy shortage",
                  percent: true,
                },
                {
                  key: "reliability_class",
                  label: "Classification",
                },
                {
                  key: "observations",
                  label: "Records",
                },
              ]}
            />
            <p className="mt-4 text-[10px] leading-5 text-slate-500">
              This is historical regional summary data. It does not
              provide event-level outage duration, affected customers
              or restoration timelines.
            </p>
          </Panel>
        </section>

        {/* ANOMALIES */}
        <section className="mt-5">
          <Panel
            title="Data anomaly intelligence"
            description="Quality and anomaly flags reported by the India anomaly detection summary."
          >
            <div className="mb-5 grid gap-3 sm:grid-cols-2">
              <div className="rounded-xl border border-amber-400/15 bg-amber-400/5 p-4">
                <p className="text-[10px] uppercase tracking-wider text-amber-300/70">
                  Total flagged records
                </p>
                <p className="mt-2 text-3xl font-bold text-amber-300">
                  {formatNumber(totalAnomalies, 0)}
                </p>
              </div>
              <div className="rounded-xl border border-slate-700 bg-slate-900/60 p-4">
                <p className="text-[10px] uppercase tracking-wider text-slate-500">
                  Anomaly categories
                </p>
                <p className="mt-2 text-3xl font-bold text-slate-100">
                  {anomalies.length}
                </p>
              </div>
            </div>

            <DataTable
              data={anomalies}
              columns={[
                { key: "anomaly_type", label: "Anomaly type" },
                { key: "flagged_records", label: "Flagged records" },
              ]}
            />
          </Panel>
        </section>

        {/* ARCHITECTURE */}
        <section className="mt-8">
          <div className="mb-4">
            <p className="text-[10px] font-bold uppercase tracking-[0.2em] text-cyan-400">
              Platform architecture
            </p>
            <h2 className="mt-1 text-xl font-bold">
              Grid intelligence coverage
            </h2>
          </div>

          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            {[
              {
                number: "01",
                title: "Generation",
                state: "ANALYTICS CONNECTED",
                detail:
                  "National fuel summaries, state generation and renewable generation datasets.",
                active: true,
              },
              {
                number: "02",
                title: "Transmission",
                state: "TOPOLOGY PENDING",
                detail:
                  "Physical transmission lines, substations and network connectivity require validated infrastructure inventories.",
                active: false,
              },
              {
                number: "03",
                title: "Distribution",
                state: "INFRASTRUCTURE PENDING",
                detail:
                  "Distribution feeders, transformers and consumer-level network data are not yet integrated.",
                active: false,
              },
              {
                number: "04",
                title: "Grid operations",
                state: "HISTORICAL ANALYTICS",
                detail:
                  "Demand, supply adequacy, reliability, anomaly and relative risk summaries.",
                active: true,
              },
            ].map((item) => (
              <div
                key={item.number}
                className="rounded-2xl border border-slate-800 bg-[#0b1424] p-5"
              >
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs text-cyan-400">
                    {item.number}
                  </span>
                  <span
                    className={`text-[9px] font-bold tracking-wider ${
                      item.active ? "text-emerald-300" : "text-amber-300"
                    }`}
                  >
                    {item.state}
                  </span>
                </div>
                <h3 className="mt-5 text-base font-bold text-slate-100">
                  {item.title}
                </h3>
                <p className="mt-2 text-xs leading-6 text-slate-500">
                  {item.detail}
                </p>
              </div>
            ))}
          </div>
        </section>

        {/* DATA LIMITATIONS */}
        <section className="mt-8 rounded-2xl border border-amber-400/20 bg-amber-400/[0.04] p-5">
          <div className="flex items-start gap-3">
            <div className="mt-0.5 rounded-lg border border-amber-400/20 bg-amber-400/10 p-2 text-amber-300">
              !
            </div>
            <div>
              <h2 className="text-sm font-bold text-amber-200">
                Research integrity and data limitations
              </h2>
              <ul className="mt-3 space-y-2 text-xs leading-6 text-slate-400">
                <li>
                  • Source units and reporting periods must be verified
                  before combining demand and generation measurements.
                </li>
                <li>
                  • Some generation datasets represent a historical
                  reporting period and are not live operational feeds.
                </li>
                <li>
                  • Regional summaries do not contain physical geographic
                  boundaries, coordinates or transmission topology.
                </li>
                <li>
                  • Reliability and risk indicators are analytical
                  summaries, not real-time outage predictions.
                </li>
                <li>
                  • No live SCADA, feeder-level telemetry, restoration
                  tracking or consumer interruption feed is represented
                  on this page.
                </li>
              </ul>
            </div>
          </div>
        </section>

        <footer className="mt-10 border-t border-slate-800 py-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-[10px] font-semibold tracking-[0.18em] text-slate-500">
              INFRAWISE / GRID INTELLIGENCE
            </p>
            <p className="text-[10px] text-slate-600">
              Evidence-led energy system analytics · India
            </p>
          </div>
        </footer>
      </div>
    </main>
  );
}
