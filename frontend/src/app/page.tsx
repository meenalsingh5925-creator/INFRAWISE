
import Link from "next/link";
import type { ReactNode } from "react";

export const instant = false;

const API = (
  process.env.INFRAWISE_API_BASE_URL || "http://127.0.0.1:8000"
).replace(/\/$/, "");

async function getJson(path: string): Promise<Record<string, unknown>> {
  try {
    const response = await fetch(`${API}${path}`, {
      cache: "no-store",
    });

    if (!response.ok) return {};

    const result = await response.json();

    return result && typeof result === "object" && !Array.isArray(result)
      ? result
      : { records: result };
  } catch {
    return {};
  }
}

function value(data: Record<string, unknown>, ...keys: string[]) {
  for (const key of keys) {
    if (data[key] !== undefined && data[key] !== null) {
      return data[key];
    }
  }
  return null;
}

function fmt(input: unknown) {
  if (input === null || input === undefined) return "—";

  const number = Number(input);

  return Number.isFinite(number)
    ? number.toLocaleString("en-IN", { maximumFractionDigits: 2 })
    : String(input);
}

function Metric({
  label,
  amount,
  description,
}: {
  label: string;
  amount: string;
  description: string;
}) {
  return (
    <div className="rounded-2xl border border-slate-800 bg-[#0b1424] p-5">
      <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
        {label}
      </p>
      <p className="mt-3 text-3xl font-bold tracking-tight text-cyan-300">
        {amount}
      </p>
      <p className="mt-2 text-xs leading-5 text-slate-500">
        {description}
      </p>
    </div>
  );
}

function ModuleCard({
  number,
  title,
  description,
  href,
  tag,
}: {
  number: string;
  title: string;
  description: string;
  href: string;
  tag: string;
}) {
  return (
    <Link
      href={href}
      className="group rounded-2xl border border-slate-800 bg-[#0b1424] p-5 transition duration-200 hover:-translate-y-1 hover:border-cyan-400/40 hover:bg-[#101d30]"
    >
      <div className="flex items-center justify-between">
        <span className="text-xs font-bold tracking-[0.2em] text-cyan-400">
          {number}
        </span>
        <span className="rounded-full border border-slate-700 px-2.5 py-1 text-[9px] uppercase tracking-wider text-slate-500">
          {tag}
        </span>
      </div>

      <h3 className="mt-6 text-lg font-bold text-slate-100 transition group-hover:text-cyan-300">
        {title}
      </h3>

      <p className="mt-3 text-xs leading-6 text-slate-500">
        {description}
      </p>

      <div className="mt-6 flex items-center justify-between border-t border-slate-800 pt-4">
        <span className="text-[10px] font-semibold uppercase tracking-widest text-slate-500">
          Explore module
        </span>
        <span className="text-lg text-cyan-400 transition group-hover:translate-x-1">
          →
        </span>
      </div>
    </Link>
  );
}

function Section({
  eyebrow,
  title,
  children,
}: {
  eyebrow: string;
  title: string;
  children: ReactNode;
}) {
  return (
    <section className="mt-12">
      <div className="mb-5">
        <p className="text-[10px] font-bold uppercase tracking-[0.22em] text-cyan-400">
          {eyebrow}
        </p>
        <h2 className="mt-2 text-2xl font-bold tracking-tight text-white">
          {title}
        </h2>
      </div>
      {children}
    </section>
  );
}

export default async function HomePage() {
  const [health, info, datasets, quality] = await Promise.all([
    getJson("/api/health"),
    getJson("/api/info"),
    getJson("/api/datasets/"),
    getJson("/api/data-quality/catalog"),
  ]);

  const healthStatus = value(health, "status");
  const platform = value(health, "platform");
  const version = value(info, "version");
  const datasetCount = value(datasets, "total", "total_datasets", "count");
  const validatorCount = value(quality, "total", "total_reports", "count");

  const backendOnline = healthStatus === "healthy";

  const modules = [
    {
      number: "01",
      title: "Grid Intelligence",
      description:
        "Explore electricity demand, supply, generation, renewable energy, reliability and regional grid indicators.",
      href: "/grid-intelligence",
      tag: "Core intelligence",
    },
    {
      number: "02",
      title: "Forecasting",
      description:
        "Examine historical demand and supply patterns alongside available supply forecast outputs.",
      href: "/forecasting",
      tag: "Predictive analytics",
    },
    {
      number: "03",
      title: "Risk Assessment",
      description:
        "Review regional risk scores, relative priorities, risk classifications and historical indicators.",
      href: "/risk-assessment",
      tag: "Risk intelligence",
    },
    {
      number: "04",
      title: "Outage Analytics",
      description:
        "Study historical energy shortages, reliability indicators and regional supply adequacy.",
      href: "/outage-analytics",
      tag: "Reliability",
    },
    {
      number: "05",
      title: "Geospatial Insights",
      description:
        "Explore regional infrastructure inventories, station records, capacity and associated indicators.",
      href: "/geospatial-insights",
      tag: "Infrastructure",
    },
    {
      number: "06",
      title: "Research Reports",
      description:
        "Bring together research findings, evidence tables, source coverage and methodological limitations.",
      href: "/research-reports",
      tag: "Research workspace",
    },
  ];

  return (
    <main className="min-h-screen bg-[#060c17] px-4 py-6 text-slate-100 sm:px-7 lg:px-10">
      <div className="mx-auto max-w-[1500px]">
        {/* NAVIGATION */}
        <nav className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-5">
          <Link href="/" className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-cyan-400/30 bg-cyan-400/10 text-lg font-black text-cyan-300">
              I
            </div>
            <div>
              <p className="text-sm font-black tracking-[0.2em] text-white">
                INFRAWISE
              </p>
              <p className="text-[9px] uppercase tracking-[0.17em] text-slate-500">
                Infrastructure Intelligence
              </p>
            </div>
          </Link>

          <div className="flex flex-wrap items-center gap-3">
            <span className="rounded-full border border-slate-800 px-3 py-2 text-[9px] font-semibold tracking-widest text-slate-400">
              INDIA / ENERGY
            </span>
            <span className="flex items-center gap-2 rounded-full border border-slate-800 px-3 py-2 text-[9px] text-slate-400">
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  backendOnline ? "bg-emerald-400" : "bg-amber-400"
                }`}
              />
              {backendOnline ? "API CONNECTED" : "API UNAVAILABLE"}
            </span>
          </div>
        </nav>

        {/* HERO */}
        <header className="relative mt-7 overflow-hidden rounded-3xl border border-cyan-400/15 bg-gradient-to-br from-[#102b40] via-[#101b30] to-[#080f1c] p-6 sm:p-10 lg:p-12">
          <div className="pointer-events-none absolute -right-20 -top-32 h-96 w-96 rounded-full bg-cyan-400/[0.08] blur-3xl" />
          <div className="pointer-events-none absolute bottom-0 right-1/3 h-48 w-48 rounded-full bg-blue-500/[0.07] blur-3xl" />

          <div className="relative grid gap-10 lg:grid-cols-[1.45fr_0.55fr] lg:items-end">
            <div>
              <div className="inline-flex items-center gap-2 rounded-full border border-cyan-400/20 bg-cyan-400/5 px-3 py-1.5">
                <span className="h-1.5 w-1.5 rounded-full bg-cyan-300" />
                <span className="text-[9px] font-bold uppercase tracking-[0.2em] text-cyan-200">
                  National Infrastructure Intelligence Platform
                </span>
              </div>

              <h1 className="mt-7 max-w-3xl text-4xl font-black leading-[1.08] tracking-tight text-white sm:text-6xl">
                Understand the grid.
                <br />
                <span className="text-cyan-300">
                  Anticipate what comes next.
                </span>
              </h1>

              <p className="mt-6 max-w-2xl text-sm leading-7 text-slate-400 sm:text-base">
                INFRAWISE is an analytical intelligence platform for
                exploring electricity demand, supply adequacy, renewable
                energy, infrastructure indicators, regional reliability and
                risk across India.
              </p>

              <div className="mt-8 flex flex-wrap gap-3">
                <Link
                  href="/grid-intelligence"
                  className="rounded-xl bg-cyan-400 px-5 py-3 text-xs font-bold text-slate-950 transition hover:bg-cyan-300"
                >
                  Explore Grid Intelligence →
                </Link>
                <Link
                  href="/research-reports"
                  className="rounded-xl border border-slate-600 bg-slate-950/30 px-5 py-3 text-xs font-semibold text-slate-200 transition hover:border-cyan-400/50"
                >
                  View Research Workspace
                </Link>
              </div>
            </div>

            <div className="rounded-2xl border border-cyan-300/15 bg-[#071321]/75 p-5 backdrop-blur">
              <p className="text-[10px] font-bold uppercase tracking-[0.2em] text-slate-500">
                Platform identity
              </p>

              <div className="mt-5 space-y-4">
                {[
                  ["DOMAIN", "Energy infrastructure"],
                  ["GEOGRAPHY", "India"],
                  ["PLATFORM", String(platform ?? "INFRAWISE")],
                  ["API VERSION", String(version ?? "—")],
                  ["ARCHITECTURE", "Data + Analytics + Intelligence"],
                ].map(([label, content]) => (
                  <div
                    key={label}
                    className="flex justify-between gap-4 border-b border-slate-800 pb-3 last:border-0 last:pb-0"
                  >
                    <span className="text-[9px] font-semibold tracking-widest text-slate-500">
                      {label}
                    </span>
                    <span className="text-right text-xs font-semibold text-slate-300">
                      {content}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </header>

        {/* METRICS */}
        <Section eyebrow="Platform overview" title="Intelligence at a glance">
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <Metric
              label="Registered datasets"
              amount={fmt(datasetCount)}
              description="Records reported by the dataset registry."
            />
            <Metric
              label="Quality reports"
              amount={fmt(validatorCount)}
              description="Report count returned by the quality catalog."
            />
            <Metric
              label="Analytical modules"
              amount="06"
              description="Integrated frontend intelligence workspaces."
            />
            <Metric
              label="API status"
              amount={backendOnline ? "ONLINE" : "OFFLINE"}
              description="Backend health endpoint response."
            />
          </div>
        </Section>

        {/* MODULES */}
        <Section eyebrow="Intelligence suite" title="Explore the platform">
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {modules.map((module) => (
              <ModuleCard key={module.number} {...module} />
            ))}
          </div>
        </Section>

        {/* CAPABILITIES */}
        <Section eyebrow="Analytical architecture" title="From data to intelligence">
          <div className="grid gap-3 lg:grid-cols-4">
            {[
              {
                number: "01",
                title: "Data foundation",
                description:
                  "Dataset registration, source inventories and structured energy data.",
              },
              {
                number: "02",
                title: "Analytical engine",
                description:
                  "Demand, generation, supply adequacy, reliability and anomaly analysis.",
              },
              {
                number: "03",
                title: "Intelligence layer",
                description:
                  "Forecast outputs, regional risk indicators and infrastructure insights.",
              },
              {
                number: "04",
                title: "Decision workspace",
                description:
                  "Interactive dashboards, evidence tables and research summaries.",
              },
            ].map((item) => (
              <div
                key={item.number}
                className="rounded-2xl border border-slate-800 bg-[#0b1424] p-5"
              >
                <span className="text-xs font-bold text-cyan-400">
                  {item.number}
                </span>
                <h3 className="mt-5 text-sm font-bold text-slate-200">
                  {item.title}
                </h3>
                <p className="mt-2 text-xs leading-6 text-slate-500">
                  {item.description}
                </p>
              </div>
            ))}
          </div>
        </Section>

        {/* BOUNDARIES */}
        <Section eyebrow="Transparency" title="Built around evidence">
          <div className="grid gap-4 lg:grid-cols-2">
            <div className="rounded-2xl border border-emerald-400/15 bg-emerald-400/[0.035] p-5">
              <h3 className="text-sm font-bold text-emerald-300">
                Available analytical capabilities
              </h3>
              <ul className="mt-4 space-y-3 text-xs leading-5 text-slate-400">
                <li>• Historical electricity demand and supply analysis</li>
                <li>• Regional reliability and shortage indicators</li>
                <li>• Relative regional risk prioritisation</li>
                <li>• Renewable energy and generation summaries</li>
                <li>• Regional infrastructure inventory indicators</li>
                <li>• Data-quality and anomaly reporting</li>
              </ul>
            </div>

            <div className="rounded-2xl border border-amber-400/15 bg-amber-400/[0.035] p-5">
              <h3 className="text-sm font-bold text-amber-300">
                Important platform boundaries
              </h3>
              <ul className="mt-4 space-y-3 text-xs leading-5 text-slate-400">
                <li>• No live SCADA or real-time grid telemetry claim</li>
                <li>• No verified physical network topology integration</li>
                <li>• No event-level outage and restoration tracking</li>
                <li>• Forecast outputs require further validation</li>
                <li>• Risk scores are not calibrated failure probabilities</li>
                <li>• Source units and reporting periods require harmonisation</li>
              </ul>
            </div>
          </div>
        </Section>

        {/* FOOTER */}
        <footer className="mt-14 border-t border-slate-800 py-7">
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
            <div>
              <p className="text-xs font-black tracking-[0.2em] text-slate-300">
                INFRAWISE
              </p>
              <p className="mt-1 text-[10px] text-slate-600">
                Infrastructure Intelligence Platform
              </p>
            </div>

            <p className="text-[10px] leading-5 text-slate-600">
              Evidence-led analytics · India · Research and decision support
            </p>
          </div>
        </footer>
      </div>
    </main>
  );
}
