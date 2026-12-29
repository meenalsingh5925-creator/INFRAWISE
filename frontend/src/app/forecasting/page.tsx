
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

function value(input: unknown, digits = 2): string {
  if (input === null || input === undefined || input === "") return "—";

  const parsed = Number(input);

  return Number.isFinite(parsed)
    ? parsed.toLocaleString("en-IN", {
        maximumFractionDigits: digits,
      })
    : String(input);
}

function number(input: unknown): number {
  const parsed = Number(input);
  return Number.isFinite(parsed) ? parsed : 0;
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

function Status({ available }: { available: boolean }) {
  return (
    <span
      className={`rounded-full border px-2.5 py-1 text-[9px] font-semibold ${
        available
          ? "border-emerald-400/20 bg-emerald-400/5 text-emerald-300"
          : "border-amber-400/20 bg-amber-400/5 text-amber-300"
      }`}
    >
      {available ? "CONNECTED" : "UNAVAILABLE"}
    </span>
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
        No records available from this dataset.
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
          {data.map((row, index) => (
            <tr
              key={index}
              className="border-b border-slate-800/70 last:border-0 hover:bg-slate-800/20"
            >
              {columns.map((column) => (
                <td key={column.key} className="px-3 py-3 text-slate-300">
                  {typeof row[column.key] === "number"
                    ? value(row[column.key])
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

function DynamicTable({ data }: { data: Row[] }) {
  if (!data.length) {
    return <p className="text-xs text-slate-500">No records available.</p>;
  }

  const columns = Object.keys(data[0]).slice(0, 8);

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

function TrendBars({
  data,
  labelKey,
  valueKey,
}: {
  data: Row[];
  labelKey: string;
  valueKey: string;
}) {
  if (!data.length) {
    return <p className="text-xs text-slate-500">No chart records available.</p>;
  }

  const max = Math.max(...data.map((row) => number(row[valueKey])), 1);

  return (
    <div className="space-y-4">
      {data.map((row, index) => {
        const amount = number(row[valueKey]);
        const width = Math.max((amount / max) * 100, 1);

        return (
          <div key={index}>
            <div className="mb-1.5 flex justify-between gap-3 text-xs">
              <span className="truncate text-slate-300">
                {String(row[labelKey] ?? `Record ${index + 1}`)}
              </span>
              <span className="font-mono text-slate-400">
                {value(amount)}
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

export default async function ForecastingPage() {
  const [forecast, annualDemand, monthlyDemand, annualSupply, peakDemand] =
    await Promise.all([
      getData("/api/forecasting/supply/forecast"),
      getData("/api/analytics/india/demand/annual?limit=100"),
      getData("/api/analytics/india/demand/monthly?limit=200"),
      getData("/api/analytics/india/supply/annual?limit=100"),
      getData("/api/analytics/india/demand/peak?limit=200"),
    ]);

  const sortedForecast = [...forecast].sort(
    (a, b) => number(a.year) - number(b.year)
  );

  const sortedAnnual = [...annualDemand].sort(
    (a, b) => number(a.year) - number(b.year)
  );

  const latestForecast = sortedForecast[sortedForecast.length - 1];
  const firstForecast = sortedForecast[0];

  const totalForecast = sortedForecast.reduce(
    (sum, row) =>
      sum + number(row.forecast_supply ?? row.energy_supplied ?? row.predicted_supply),
    0
  );

  const forecastField =
    sortedForecast.length > 0
      ? [
          "forecast_supply",
          "energy_supplied",
          "predicted_supply",
          "supply_forecast",
          "forecast",
        ].find((key) => sortedForecast[0][key] !== undefined)
      : undefined;

  const monthlyLatest = [...monthlyDemand].sort(
    (a, b) =>
      new Date(String(a.date ?? "")).getTime() -
      new Date(String(b.date ?? "")).getTime()
  );

  const latestMonth = monthlyLatest[monthlyLatest.length - 1];

  const connected = [
    forecast,
    annualDemand,
    monthlyDemand,
    annualSupply,
    peakDemand,
  ].filter((dataset) => dataset.length > 0).length;

  const modelName =
    String(
      firstForecast?.model ??
        firstForecast?.model_name ??
        latestForecast?.model ??
        latestForecast?.model_name ??
        "Seasonal naive"
    );

  return (
    <main className="min-h-screen bg-[#060c17] px-4 py-7 text-slate-100 sm:px-7 lg:px-10">
      <div className="mx-auto max-w-[1500px]">
        {/* HERO */}
        <header className="relative overflow-hidden rounded-3xl border border-cyan-400/15 bg-gradient-to-br from-[#122d3b] via-[#151b2d] to-[#080f1c] p-6 sm:p-9">
          <div className="pointer-events-none absolute -right-20 -top-28 h-80 w-80 rounded-full bg-cyan-400/10 blur-3xl" />

          <div className="relative">
            <div className="flex flex-wrap gap-2">
              <span className="rounded-full border border-cyan-400/25 bg-cyan-400/10 px-3 py-1 text-[10px] font-bold tracking-[0.18em] text-cyan-300">
                INFRAWISE / FORECAST ENGINE
              </span>
              <span className="rounded-full border border-slate-700 px-3 py-1 text-[10px] text-slate-400">
                INDIA ELECTRICITY
              </span>
            </div>

            <div className="mt-8 grid gap-8 lg:grid-cols-[1.5fr_0.65fr] lg:items-end">
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.25em] text-cyan-300/70">
                  Energy Supply and Demand Outlook
                </p>
                <h1 className="mt-3 text-3xl font-bold tracking-tight sm:text-5xl">
                  Forecasting<span className="text-cyan-300">.</span>
                </h1>
                <p className="mt-4 max-w-2xl text-sm leading-7 text-slate-400">
                  Explore the available electricity supply forecast alongside
                  historical demand, annual supply and peak-demand indicators.
                  Understand the forecast horizon, model basis and evidence
                  available to support planning.
                </p>
              </div>

              <div className="rounded-2xl border border-cyan-300/15 bg-black/20 p-5">
                <p className="text-[10px] font-semibold uppercase tracking-widest text-slate-500">
                  Connected datasets
                </p>
                <p className="mt-2 text-4xl font-bold text-cyan-300">
                  {connected}
                  <span className="text-lg text-slate-500"> / 5</span>
                </p>
                <p className="mt-2 text-xs text-slate-500">
                  Forecast and historical data feeds returning records.
                </p>
              </div>
            </div>
          </div>
        </header>

        {/* CONNECTIONS */}
        <section className="mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {[
            ["Supply forecast", forecast],
            ["Annual demand", annualDemand],
            ["Monthly demand", monthlyDemand],
            ["Annual supply", annualSupply],
            ["Peak demand", peakDemand],
          ].map(([label, data]) => (
            <div
              key={String(label)}
              className="flex items-center justify-between gap-2 rounded-xl border border-slate-800 bg-[#0b1424] px-4 py-3"
            >
              <span className="text-xs text-slate-400">{String(label)}</span>
              <Status available={(data as Row[]).length > 0} />
            </div>
          ))}
        </section>

        {/* KPI */}
        <section className="mt-8">
          <div className="mb-4">
            <p className="text-[10px] font-bold uppercase tracking-[0.2em] text-cyan-400">
              Forecast overview
            </p>
            <h2 className="mt-1 text-xl font-bold">
              Projection indicators
            </h2>
          </div>

          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <Metric
              label="Forecast records"
              amount={value(forecast.length, 0)}
              detail="Returned projection observations"
            />
            <Metric
              label="First forecast period"
              amount={String(firstForecast?.year ?? "—")}
              detail="Earliest returned forecast year"
              color="violet"
            />
            <Metric
              label="Latest forecast period"
              amount={String(latestForecast?.year ?? "—")}
              detail="Latest returned forecast year"
              color="emerald"
            />
            <Metric
              label="Latest monthly requirement"
              amount={value(latestMonth?.energy_requirement, 0)}
              detail={`${latestMonth?.month_name ?? "—"} ${latestMonth?.year ?? ""}`}
              color="amber"
            />
          </div>
        </section>

        {/* FORECAST */}
        <section className="mt-8 grid gap-5 xl:grid-cols-2">
          <Panel
            title="Supply forecast series"
            description="Forecast records returned by the backend. Values are shown using the source-provided fields."
          >
            {forecastField ? (
              <TrendBars
                data={sortedForecast}
                labelKey="year"
                valueKey={forecastField}
              />
            ) : (
              <DynamicTable data={sortedForecast} />
            )}
          </Panel>

          <Panel
            title="Forecast data register"
            description="Underlying forecast records and available metadata."
          >
            <DynamicTable data={sortedForecast} />
          </Panel>
        </section>

        {/* HISTORICAL */}
        <section className="mt-8">
          <div className="mb-4">
            <p className="text-[10px] font-bold uppercase tracking-[0.2em] text-cyan-400">
              Historical context
            </p>
            <h2 className="mt-1 text-xl font-bold">
              Demand and supply evidence
            </h2>
          </div>

          <div className="grid gap-5 xl:grid-cols-2">
            <Panel
              title="Annual electricity demand"
              description="Historical annual demand records."
            >
              <TrendBars
                data={sortedAnnual}
                labelKey="year"
                valueKey="energy_requirement"
              />
            </Panel>

            <Panel
              title="Annual demand register"
              description="Annual requirement, supply and related indicators."
            >
              <DynamicTable data={sortedAnnual} />
            </Panel>
          </div>
        </section>

        {/* MONTHLY */}
        <section className="mt-5 grid gap-5 xl:grid-cols-2">
          <Panel
            title="Recent monthly demand"
            description="Latest 12 monthly energy requirement observations."
          >
            <TrendBars
              data={monthlyLatest.slice(-12)}
              labelKey="month_name"
              valueKey="energy_requirement"
            />
          </Panel>

          <Panel
            title="Recent monthly demand records"
            description="Historical monthly demand and load indicators."
          >
            <Table
              data={[...monthlyLatest].reverse().slice(0, 12)}
              columns={[
                { key: "date", label: "Date" },
                { key: "energy_requirement", label: "Requirement" },
                { key: "energy_supplied", label: "Supplied" },
                { key: "peak_demand", label: "Peak demand" },
                { key: "load_factor_pct", label: "Load factor %" },
              ]}
            />
          </Panel>
        </section>

        {/* PEAK */}
        <section className="mt-5">
          <Panel
            title="Peak demand outlook context"
            description="Historical peak demand observations. This is not a separate peak-demand forecast."
          >
            <Table
              data={[...peakDemand].reverse().slice(0, 15)}
              columns={[
                { key: "date", label: "Date" },
                { key: "peak_demand", label: "Peak demand" },
                { key: "peak_met", label: "Peak met" },
                { key: "peak_met_pct", label: "Peak met %" },
                { key: "peak_demand_change_pct", label: "Change %" },
              ]}
            />
          </Panel>
        </section>

        {/* MODEL */}
        <section className="mt-8 grid gap-5 xl:grid-cols-2">
          <Panel
            title="Forecast model information"
            description="Model metadata inferred from the returned forecast records."
          >
            <div className="rounded-xl border border-cyan-400/15 bg-cyan-400/[0.04] p-5">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-cyan-300/70">
                Available model label
              </p>
              <p className="mt-2 text-2xl font-bold text-cyan-200">
                {modelName}
              </p>
              <p className="mt-3 text-xs leading-6 text-slate-400">
                The current forecast endpoint returns a pre-generated
                projection. Its underlying model metadata and validation
                statistics should be interpreted only where explicitly
                supplied by the source.
              </p>
            </div>
          </Panel>

          <Panel
            title="Forecast interpretation"
            description="How to interpret the current forecast output."
          >
            <div className="space-y-3">
              {[
                ["Forecast horizon", "Defined by the periods returned by the API."],
                ["Historical baseline", "Use annual and monthly demand records for context."],
                ["Model evaluation", "Accuracy metrics must be supplied before performance claims."],
                ["Operational use", "Treat projections as planning indicators, not guaranteed outcomes."],
              ].map(([title, description]) => (
                <div
                  key={title}
                  className="rounded-xl border border-slate-800 bg-slate-900/50 p-4"
                >
                  <p className="text-xs font-semibold text-slate-200">{title}</p>
                  <p className="mt-1 text-xs leading-5 text-slate-500">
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
            Forecasting limitations and next-stage capabilities
          </h2>

          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            <div className="rounded-xl border border-emerald-400/15 bg-emerald-400/[0.04] p-4">
              <p className="text-xs font-bold text-emerald-300">
                Available now
              </p>
              <ul className="mt-2 space-y-1.5 text-xs leading-5 text-slate-400">
                <li>• Pre-generated supply forecast</li>
                <li>• Historical annual demand</li>
                <li>• Historical monthly demand</li>
                <li>• Historical peak-demand observations</li>
                <li>• Annual supply context</li>
              </ul>
            </div>

            <div className="rounded-xl border border-amber-400/15 bg-amber-400/[0.04] p-4">
              <p className="text-xs font-bold text-amber-300">
                Further development
              </p>
              <ul className="mt-2 space-y-1.5 text-xs leading-5 text-slate-400">
                <li>• Reproducible model training pipeline</li>
                <li>• Rolling-origin backtesting</li>
                <li>• MAE, RMSE and WAPE evaluation</li>
                <li>• Prediction intervals and uncertainty</li>
                <li>• Weather and renewable generation features</li>
                <li>• Forecast monitoring and drift detection</li>
              </ul>
            </div>
          </div>

          <p className="mt-4 text-xs leading-6 text-slate-400">
            The current projection is pre-generated and should not be
            described as a live retrained forecasting model. Measurement
            units, reporting periods and source compatibility must be
            validated before combining demand and generation values.
          </p>
        </section>

        <footer className="mt-10 border-t border-slate-800 py-6">
          <div className="flex flex-wrap justify-between gap-3">
            <p className="text-[10px] font-semibold tracking-[0.18em] text-slate-500">
              INFRAWISE / FORECASTING
            </p>
            <p className="text-[10px] text-slate-600">
              Electricity supply outlook · India
            </p>
          </div>
        </footer>
      </div>
    </main>
  );
}
