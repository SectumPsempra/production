import { useEffect } from "react";
import { useRouter } from "next/router";
import Link from "next/link";
import { useAuth, SignInButton } from "@clerk/nextjs";
import { APP_NAME, APP_TAGLINE } from "../lib/config";

const FEATURES = [
  {
    icon: "",
    title: "Portfolio Analysis",
    desc: "Deep analysis of your holdings across asset classes, regions, and sectors.",
  },
  {
    icon: "",
    title: "Multi-Agent AI",
    desc: "5 specialist AI agents work in parallel: Tagger, Reporter, Charter, Retirement Planner, and Orchestrator.",
  },
  {
    icon: "",
    title: "Retirement Planning",
    desc: "Monte Carlo simulations project your retirement income with confidence intervals.",
  },
  {
    icon: "",
    title: "Live Research",
    desc: "An autonomous Researcher agent continuously browses financial news to inform your analysis.",
  },
];

export default function LandingPage() {
  const { isSignedIn } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (isSignedIn) router.push("/dashboard");
  }, [isSignedIn, router]);

  return (
    <div className="min-h-screen bg-slate-900 text-slate-100">
      <header className="border-b border-slate-800">
        <div className="max-w-7xl mx-auto px-6 py-4 flex items-center justify-between">
          <span className="text-2xl font-bold bg-gradient-to-r from-violet-400 to-cyan-400 bg-clip-text text-transparent">
            {APP_NAME}
          </span>
          <SignInButton mode="modal">
            <button className="btn-primary">Sign In</button>
          </SignInButton>
        </div>
      </header>

      <main>
        {/* Hero */}
        <section className="py-24 px-6 text-center">
          <div className="max-w-3xl mx-auto">
            <h1 className="text-5xl md:text-6xl font-bold mb-6 bg-gradient-to-r from-violet-400 via-cyan-400 to-emerald-400 bg-clip-text text-transparent">
              {APP_NAME}
            </h1>
            <p className="text-xl text-slate-400 mb-8">{APP_TAGLINE}</p>
            <p className="text-slate-500 mb-10 max-w-xl mx-auto">
              A multi-agent AI system that analyzes your investment portfolio,
              projects your retirement, and continuously researches the markets — powered by OpenRouter.
            </p>
            <SignInButton mode="modal">
              <button className="btn-primary text-lg px-8 py-3">
                Get Started Free →
              </button>
            </SignInButton>
          </div>
        </section>

        {/* Features */}
        <section className="py-16 px-6 bg-slate-800/50">
          <div className="max-w-5xl mx-auto">
            <h2 className="text-3xl font-bold text-center mb-12 text-slate-100">
              How Alex Works
            </h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {FEATURES.map((f) => (
                <div key={f.title} className="card flex gap-4">
                  <span className="text-3xl">{f.icon}</span>
                  <div>
                    <h3 className="font-semibold text-slate-100 mb-1">{f.title}</h3>
                    <p className="text-slate-400 text-sm">{f.desc}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Agent Architecture */}
        <section className="py-16 px-6">
          <div className="max-w-4xl mx-auto text-center">
            <h2 className="text-3xl font-bold mb-4 text-slate-100">Meet Your Advisory Team</h2>
            <p className="text-slate-400 mb-10">5 specialized AI agents, each an expert in its domain.</p>
            <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
              {[
                { name: "Financial Planner", role: "Orchestrator", color: "violet" },
                { name: "InstrumentTagger", role: "Asset Classifier", color: "cyan" },
                { name: "Report Writer", role: "Portfolio Analyst", color: "emerald" },
                { name: "Chart Maker", role: "Visualizations", color: "yellow" },
                { name: "Retirement Specialist", role: "Monte Carlo", color: "pink" },
                { name: "Researcher", role: "Market Intelligence", color: "blue" },
              ].map((agent) => (
                <div key={agent.name} className="card text-center">
                  <div className={`w-10 h-10 rounded-full bg-${agent.color}-600/20 mx-auto mb-2 flex items-center justify-center text-${agent.color}-400 font-bold`}>
                    {agent.name[0]}
                  </div>
                  <p className="font-medium text-slate-200 text-sm">{agent.name}</p>
                  <p className="text-xs text-slate-500 mt-0.5">{agent.role}</p>
                </div>
              ))}
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-slate-800 py-8 text-center text-slate-500 text-sm">
        Alex provides AI-generated analysis for informational purposes only. Not financial advice.
      </footer>
    </div>
  );
}
