import { useState, useEffect } from "react";
import { useAuth } from "@clerk/nextjs";
import { useRouter } from "next/router";
import ReactMarkdown from "react-markdown";
import {
  PieChart, Pie, Cell, BarChart, Bar, XAxis, YAxis, Tooltip,
  ResponsiveContainer, Legend
} from "recharts";
import Layout from "../components/Layout";
import { SkeletonCard } from "../components/Skeleton";
import { getJobs, getJob } from "../lib/api";

type Tab = "overview" | "charts" | "retirement" | "recommendations";

const TABS: { id: Tab; label: string }[] = [
  { id: "overview", label: "Overview" },
  { id: "charts", label: "Charts" },
  { id: "retirement", label: "Retirement" },
  { id: "recommendations", label: "Recommendations" },
];

function ChartWidget({ chart }: { chart: any }) {
  if (!chart || !chart.data) return null;
  return (
    <div className="card">
      <h3 className="font-medium text-slate-200 mb-4">{chart.title}</h3>
      <ResponsiveContainer width="100%" height={240}>
        {chart.type === "bar" ? (
          <BarChart data={chart.data}>
            <XAxis dataKey="name" tick={{ fill: "#94a3b8", fontSize: 11 }} />
            <YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} />
            <Tooltip contentStyle={{ background: "#1e293b", border: "1px solid #334155", color: "#f1f5f9" }} />
            <Bar dataKey="value" fill="#8b5cf6" radius={[4, 4, 0, 0]} />
          </BarChart>
        ) : (
          <PieChart>
            <Pie data={chart.data} cx="50%" cy="50%" outerRadius={90} dataKey="value" label={({ name, value }) => `${name}: ${value}%`}>
              {chart.data.map((entry: any, idx: number) => (
                <Cell key={idx} fill={entry.color || `hsl(${idx * 50}, 60%, 50%)`} />
              ))}
            </Pie>
            <Tooltip contentStyle={{ background: "#1e293b", border: "1px solid #334155" }} />
          </PieChart>
        )}
      </ResponsiveContainer>
    </div>
  );
}

export default function AnalysisPage() {
  const { getToken, isLoaded, isSignedIn } = useAuth();
  const router = useRouter();
  const [jobs, setJobs] = useState<any[]>([]);
  const [selectedJob, setSelectedJob] = useState<any>(null);
  const [activeTab, setActiveTab] = useState<Tab>("overview");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (isLoaded && !isSignedIn) router.push("/");
  }, [isLoaded, isSignedIn, router]);

  useEffect(() => {
    if (!isSignedIn) return;
    (async () => {
      const token = await getToken();
      const jobList = await getJobs(token!);
      setJobs(jobList);
      const completed = jobList.find((j: any) => j.status === "completed");
      if (completed) {
        const full = await getJob(token!, completed.id);
        setSelectedJob(full);
      }
      setLoading(false);
    })();
  }, [isSignedIn, getToken]);

  const loadJob = async (jobId: string) => {
    const token = await getToken();
    const full = await getJob(token!, jobId);
    setSelectedJob(full);
    setActiveTab("overview");
  };

  if (loading) return <Layout><SkeletonCard /></Layout>;

  const completedJobs = jobs.filter(j => j.status === "completed");
  const report = selectedJob?.report_payload?.report;
  const charts = selectedJob?.charts_payload?.charts || [];
  const retirement = selectedJob?.retirement_payload;
  const summary = selectedJob?.summary_payload?.summary;

  const recommendations = report?.match(/## Recommendations[\s\S]*?(?=##|$)/)?.[0] || "";

  return (
    <Layout>
      <div className="mb-6 flex items-start justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-100">Portfolio Analysis</h1>
          <p className="text-slate-400 text-sm mt-1">
            {completedJobs.length > 0
              ? `${completedJobs.length} completed analysis${completedJobs.length > 1 ? "es" : ""}`
              : "No completed analyses yet"}
          </p>
        </div>
        {completedJobs.length > 1 && (
          <select
            className="input w-auto text-sm"
            onChange={e => loadJob(e.target.value)}
            value={selectedJob?.id || ""}
          >
            {completedJobs.map(j => (
              <option key={j.id} value={j.id}>
                {new Date(j.created_at).toLocaleDateString()}
              </option>
            ))}
          </select>
        )}
      </div>

      {!selectedJob ? (
        <div className="card text-center py-16">
          <p className="text-slate-400 text-lg mb-2">No analysis available</p>
          <p className="text-slate-500 text-sm mb-6">
            Head to the Advisor Team page to run your first analysis.
          </p>
          <button onClick={() => router.push("/advisor-team")} className="btn-primary">
            Run Analysis →
          </button>
        </div>
      ) : (
        <>
          {summary && (
            <div className="card mb-6 border-violet-500/30 bg-violet-900/10">
              <p className="text-violet-400 text-xs font-semibold uppercase tracking-wide mb-2">Executive Summary</p>
              <p className="text-slate-200">{summary}</p>
            </div>
          )}

          {/* Tabs */}
          <div className="flex gap-1 mb-6 border-b border-slate-700 pb-0">
            {TABS.map(tab => (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors -mb-px ${
                  activeTab === tab.id
                    ? "border-violet-500 text-violet-400"
                    : "border-transparent text-slate-400 hover:text-slate-200"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          {/* Overview */}
          {activeTab === "overview" && report && (
            <div className="card prose prose-invert prose-sm max-w-none">
              <ReactMarkdown>{report}</ReactMarkdown>
            </div>
          )}

          {/* Charts */}
          {activeTab === "charts" && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {charts.length > 0 ? (
                charts.map((chart: any, i: number) => <ChartWidget key={i} chart={chart} />)
              ) : (
                <div className="card col-span-2 text-center py-8 text-slate-400">No chart data available</div>
              )}
            </div>
          )}

          {/* Retirement */}
          {activeTab === "retirement" && retirement && (
            <div className="space-y-6">
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                {[
                  { label: "Success Probability", value: `${retirement.success_probability}%`, color: "emerald" },
                  { label: "Projected Nest Egg", value: `$${(retirement.projected_portfolio_at_retirement || 0).toLocaleString(undefined, { maximumFractionDigits: 0 })}`, color: "violet" },
                  { label: "Safe Withdrawal", value: `$${(retirement.safe_withdrawal_amount || 0).toLocaleString(undefined, { maximumFractionDigits: 0 })}/yr`, color: "cyan" },
                  { label: "Income Gap", value: `$${Math.abs(retirement.gap_analysis?.gap || 0).toLocaleString(undefined, { maximumFractionDigits: 0 })}`, color: retirement.gap_analysis?.gap >= 0 ? "emerald" : "red" },
                ].map(stat => (
                  <div key={stat.label} className="card text-center">
                    <p className="text-slate-400 text-xs mb-1">{stat.label}</p>
                    <p className={`text-2xl font-bold text-${stat.color}-400`}>{stat.value}</p>
                  </div>
                ))}
              </div>

              {retirement.projection_chart && <ChartWidget chart={retirement.projection_chart} />}

              {retirement.key_findings?.length > 0 && (
                <div className="card">
                  <h3 className="font-semibold mb-3">Key Findings</h3>
                  <ul className="space-y-2">
                    {retirement.key_findings.map((f: string, i: number) => (
                      <li key={i} className="flex gap-2 text-sm text-slate-300">
                        <span className="text-cyan-400 mt-0.5">→</span>{f}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}

          {/* Recommendations */}
          {activeTab === "recommendations" && report && (
            <div className="card prose prose-invert prose-sm max-w-none">
              <ReactMarkdown>{recommendations || report}</ReactMarkdown>
            </div>
          )}
        </>
      )}
    </Layout>
  );
}
