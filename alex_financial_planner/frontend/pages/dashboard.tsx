import { useEffect, useState } from "react";
import { useAuth } from "@clerk/nextjs";
import { useRouter } from "next/router";
import Link from "next/link";
import Layout from "../components/Layout";
import { SkeletonCard } from "../components/Skeleton";
import { getUser, getAccounts, getJobs } from "../lib/api";

export default function DashboardPage() {
  const { getToken, isLoaded, isSignedIn } = useAuth();
  const router = useRouter();
  const [user, setUser] = useState<any>(null);
  const [accounts, setAccounts] = useState<any[]>([]);
  const [recentJob, setRecentJob] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (isLoaded && !isSignedIn) router.push("/");
  }, [isLoaded, isSignedIn, router]);

  useEffect(() => {
    if (!isSignedIn) return;
    (async () => {
      const token = await getToken();
      const [userData, accountsData, jobsData] = await Promise.all([
        getUser(token!),
        getAccounts(token!),
        getJobs(token!),
      ]);
      setUser(userData);
      setAccounts(accountsData);
      setRecentJob(jobsData[0] || null);
      setLoading(false);
    })();
  }, [isSignedIn, getToken]);

  const totalValue = accounts.reduce((sum: number, acct: any) => {
    const posValue = (acct.positions || []).reduce(
      (s: number, p: any) => s + (p.value || 0), 0
    );
    return sum + posValue + (acct.cash_balance || 0);
  }, 0);

  const totalPositions = accounts.reduce(
    (sum: number, a: any) => sum + (a.positions || []).length, 0
  );

  if (loading) {
    return (
      <Layout>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <SkeletonCard />
          <SkeletonCard />
          <SkeletonCard />
        </div>
      </Layout>
    );
  }

  return (
    <Layout>
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-slate-100">
          Welcome back, {user?.display_name || "Investor"} 
        </h1>
        <p className="text-slate-400 mt-1">Here's your financial overview</p>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
        <div className="card">
          <p className="text-slate-400 text-sm mb-1">Total Portfolio Value</p>
          <p className="text-3xl font-bold text-emerald-400">
            ${totalValue.toLocaleString("en-US", { minimumFractionDigits: 0, maximumFractionDigits: 0 })}
          </p>
        </div>
        <div className="card">
          <p className="text-slate-400 text-sm mb-1">Accounts</p>
          <p className="text-3xl font-bold text-violet-400">{accounts.length}</p>
        </div>
        <div className="card">
          <p className="text-slate-400 text-sm mb-1">Positions</p>
          <p className="text-3xl font-bold text-cyan-400">{totalPositions}</p>
        </div>
      </div>

      {/* Retirement progress */}
      {user && (
        <div className="card mb-8">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-lg font-semibold">Retirement Goal</h2>
              <p className="text-slate-400 text-sm">
                {user.years_until_retirement} years away · Target: $
                {parseFloat(user.target_retirement_income).toLocaleString()}/yr
              </p>
            </div>
            <Link href="/advisor-team" className="btn-primary text-sm">
              Run Analysis →
            </Link>
          </div>
          <div className="w-full bg-slate-700 rounded-full h-2">
            <div
              className="bg-gradient-to-r from-violet-500 to-cyan-500 h-2 rounded-full"
              style={{ width: `${Math.min(100, (totalValue / (user.target_retirement_income * 25)) * 100)}%` }}
            />
          </div>
          <p className="text-xs text-slate-500 mt-2">
            Progress toward retirement nest egg target (25× annual income)
          </p>
        </div>
      )}

      {/* Recent analysis */}
      <div className="card">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold">Recent Analysis</h2>
          <Link href="/analysis" className="text-violet-400 hover:text-violet-300 text-sm">
            View all →
          </Link>
        </div>
        {recentJob ? (
          <div className="flex items-center justify-between p-4 bg-slate-700/50 rounded-lg">
            <div>
              <p className="text-sm font-medium text-slate-200">Portfolio Analysis</p>
              <p className="text-xs text-slate-400 mt-0.5">
                {new Date(recentJob.created_at).toLocaleDateString()} ·{" "}
                <span className={
                  recentJob.status === "completed" ? "text-emerald-400" :
                  recentJob.status === "failed" ? "text-red-400" :
                  "text-yellow-400"
                }>
                  {recentJob.status}
                </span>
              </p>
            </div>
            <Link href="/analysis" className="btn-secondary text-xs">
              View →
            </Link>
          </div>
        ) : (
          <div className="text-center py-8">
            <p className="text-slate-400 mb-4">No analysis yet</p>
            <Link href="/advisor-team" className="btn-primary">
              Start Your First Analysis
            </Link>
          </div>
        )}
      </div>
    </Layout>
  );
}
