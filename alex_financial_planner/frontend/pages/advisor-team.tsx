import { useState, useEffect } from "react";
import { useAuth } from "@clerk/nextjs";
import { useRouter } from "next/router";
import { motion, AnimatePresence } from "framer-motion";
import Layout from "../components/Layout";
import { triggerAnalysis, pollJob } from "../lib/api";
import { useToast } from "../components/Toast";

const AGENTS = [
  { id: "planner", name: "Financial Planner", role: "Orchestrates the analysis", color: "violet" },
  { id: "tagger", name: "InstrumentTagger", role: "Classifies your holdings", color: "cyan" },
  { id: "reporter", name: "Report Writer", role: "Writes portfolio analysis", color: "emerald" },
  { id: "charter", name: "Chart Maker", role: "Generates visualizations", color: "yellow" },
  { id: "retirement", name: "Retirement Specialist", role: "Projects retirement income", color: "pink" },
];

const STATUS_STEPS = [
  { status: "pending", label: "Queued", agents: [] },
  { status: "processing", label: "Classifying Assets", agents: ["planner", "tagger"] },
  { status: "analyzing", label: "Running Analysis", agents: ["reporter", "charter", "retirement"] },
  { status: "completed", label: "Complete", agents: [] },
];

export default function AdvisorTeamPage() {
  const { getToken, isLoaded, isSignedIn } = useAuth();
  const router = useRouter();
  const [jobId, setJobId] = useState<string | null>(null);
  const [jobStatus, setJobStatus] = useState<string>("idle");
  const [activeAgents, setActiveAgents] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const { show, ToastComponent } = useToast();

  useEffect(() => {
    if (isLoaded && !isSignedIn) router.push("/");
  }, [isLoaded, isSignedIn, router]);

  const startAnalysis = async () => {
    setLoading(true);
    try {
      const token = await getToken();
      const { job_id } = await triggerAnalysis(token!);
      setJobId(job_id);
      setJobStatus("pending");

      let step = 0;
      await pollJob(
        token!,
        job_id,
        (job) => {
          setJobStatus(job.status);
          if (job.status === "processing") {
            step = 1;
            setActiveAgents(["planner", "tagger"]);
            setTimeout(() => setActiveAgents(["reporter", "charter", "retirement"]), 10000);
          }
          if (job.status === "completed") {
            setActiveAgents([]);
            show("Analysis complete! Redirecting…", "success");
            setTimeout(() => router.push("/analysis"), 1500);
          }
          if (job.status === "failed") {
            show("Analysis failed. Please try again.", "error");
          }
        }
      );
    } catch (e: any) {
      show(e.message, "error");
    } finally {
      setLoading(false);
    }
  };

  const isRunning = ["pending", "processing"].includes(jobStatus);

  return (
    <Layout>
      {ToastComponent}
      <div className="max-w-3xl mx-auto">
        <div className="mb-8 text-center">
          <h1 className="text-3xl font-bold text-slate-100 mb-2">Your Advisory Team</h1>
          <p className="text-slate-400">
            5 specialized AI agents collaborate to analyze your portfolio
          </p>
        </div>

        {/* Agent cards */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-8">
          {AGENTS.map((agent) => {
            const isActive = activeAgents.includes(agent.id);
            return (
              <motion.div
                key={agent.id}
                className={`card border transition-all ${
                  isActive
                    ? "border-violet-500/50 bg-violet-900/20"
                    : "border-slate-700"
                }`}
                animate={isActive ? { scale: [1, 1.02, 1] } : {}}
                transition={{ repeat: Infinity, duration: 1.5 }}
              >
                <div className="flex items-center gap-3">
                  <div className={`w-10 h-10 rounded-full flex items-center justify-center font-bold text-lg ${
                    isActive ? "bg-violet-600 text-white" : "bg-slate-700 text-slate-400"
                  }`}>
                    {agent.name[0]}
                  </div>
                  <div className="flex-1">
                    <p className="font-semibold text-slate-100 text-sm">{agent.name}</p>
                    <p className="text-slate-500 text-xs">{agent.role}</p>
                  </div>
                  {isActive && (
                    <div className="w-2 h-2 rounded-full bg-violet-400 animate-pulse" />
                  )}
                </div>
              </motion.div>
            );
          })}
        </div>

        {/* Status */}
        {jobStatus !== "idle" && (
          <div className="card mb-6">
            <div className="flex items-center justify-between">
              <span className="text-sm font-medium text-slate-300">Status</span>
              <span className={`badge ${
                jobStatus === "completed" ? "bg-emerald-900/50 text-emerald-400" :
                jobStatus === "failed" ? "bg-red-900/50 text-red-400" :
                "bg-violet-900/50 text-violet-400"
              }`}>
                {jobStatus}
              </span>
            </div>
            {isRunning && (
              <div className="mt-3 w-full bg-slate-700 rounded-full h-1.5">
                <motion.div
                  className="h-1.5 rounded-full bg-gradient-to-r from-violet-500 to-cyan-500"
                  animate={{ width: ["0%", "90%"] }}
                  transition={{ duration: 90, ease: "linear" }}
                />
              </div>
            )}
          </div>
        )}

        {/* CTA */}
        {!isRunning && jobStatus !== "completed" && (
          <div className="text-center">
            <button
              onClick={startAnalysis}
              disabled={loading}
              className="btn-primary text-lg px-10 py-4 disabled:opacity-50"
            >
              {loading ? "Starting…" : " Start New Analysis"}
            </button>
            <p className="text-slate-500 text-sm mt-3">
              Analysis takes 60–90 seconds. Your portfolio data must be set up first.
            </p>
          </div>
        )}
      </div>
    </Layout>
  );
}
