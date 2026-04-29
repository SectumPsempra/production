import { useState, useEffect } from "react";
import { useAuth } from "@clerk/nextjs";
import { useRouter } from "next/router";
import Link from "next/link";
import Layout from "../components/Layout";
import { SkeletonCard } from "../components/Skeleton";
import { useToast } from "../components/Toast";
import {
  getAccounts, createAccount, deleteAccount, populateTestData
} from "../lib/api";

export default function AccountsPage() {
  const { getToken, isLoaded, isSignedIn } = useAuth();
  const router = useRouter();
  const [accounts, setAccounts] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [showNew, setShowNew] = useState(false);
  const [newName, setNewName] = useState("");
  const [newPurpose, setNewPurpose] = useState("");
  const [newCash, setNewCash] = useState("0");
  const { show, ToastComponent } = useToast();

  useEffect(() => {
    if (isLoaded && !isSignedIn) router.push("/");
  }, [isLoaded, isSignedIn, router]);

  const load = async () => {
    const token = await getToken();
    const data = await getAccounts(token!);
    setAccounts(data);
    setLoading(false);
  };

  useEffect(() => {
    if (isSignedIn) load();
  }, [isSignedIn]);

  const handleCreate = async () => {
    if (!newName.trim()) return;
    try {
      const token = await getToken();
      await createAccount(token!, {
        account_name: newName,
        account_purpose: newPurpose,
        cash_balance: parseFloat(newCash) || 0,
      });
      setNewName(""); setNewPurpose(""); setNewCash("0");
      setShowNew(false);
      await load();
      show("Account created!", "success");
    } catch (e: any) { show(e.message, "error"); }
  };

  const handleDelete = async (id: string, name: string) => {
    if (!confirm(`Delete account "${name}"? This will remove all positions.`)) return;
    try {
      const token = await getToken();
      await deleteAccount(token!, id);
      await load();
      show("Account deleted", "info");
    } catch (e: any) { show(e.message, "error"); }
  };

  const handlePopulateTest = async () => {
    try {
      const token = await getToken();
      await populateTestData(token!);
      await load();
      show("Test data populated!", "success");
    } catch (e: any) { show(e.message, "error"); }
  };

  const totalValue = accounts.reduce((sum: number, a: any) =>
    sum + (a.positions || []).reduce((s: number, p: any) => s + (p.value || 0), 0) + (a.cash_balance || 0), 0
  );

  if (loading) return <Layout><SkeletonCard /></Layout>;

  return (
    <Layout>
      {ToastComponent}
      <div className="mb-6 flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-100">Investment Accounts</h1>
          <p className="text-slate-400 text-sm mt-1">
            Total value: ${totalValue.toLocaleString(undefined, { maximumFractionDigits: 0 })}
          </p>
        </div>
        <div className="flex gap-3">
          {accounts.length === 0 && (
            <button onClick={handlePopulateTest} className="btn-secondary text-sm">
              Populate Test Data
            </button>
          )}
          <button onClick={() => setShowNew(!showNew)} className="btn-primary">
            + New Account
          </button>
        </div>
      </div>

      {showNew && (
        <div className="card mb-6">
          <h2 className="font-semibold mb-4">New Account</h2>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-4">
            <div>
              <label className="label">Name *</label>
              <input className="input" value={newName} onChange={e => setNewName(e.target.value)} placeholder="401(k)" />
            </div>
            <div>
              <label className="label">Purpose</label>
              <input className="input" value={newPurpose} onChange={e => setNewPurpose(e.target.value)} placeholder="Retirement savings" />
            </div>
            <div>
              <label className="label">Cash Balance ($)</label>
              <input className="input" type="number" value={newCash} onChange={e => setNewCash(e.target.value)} />
            </div>
          </div>
          <div className="flex gap-3">
            <button onClick={handleCreate} className="btn-primary">Create</button>
            <button onClick={() => setShowNew(false)} className="btn-secondary">Cancel</button>
          </div>
        </div>
      )}

      {accounts.length === 0 ? (
        <div className="card text-center py-12">
          <p className="text-slate-400 text-lg mb-2">No accounts yet</p>
          <p className="text-slate-500 text-sm mb-6">Add your investment accounts to get started</p>
          <button onClick={handlePopulateTest} className="btn-primary">
            Populate Test Data
          </button>
        </div>
      ) : (
        <div className="space-y-4">
          {accounts.map((acct: any) => {
            const acctValue = (acct.positions || []).reduce(
              (s: number, p: any) => s + (p.value || 0), 0
            ) + (acct.cash_balance || 0);
            return (
              <div key={acct.id} className="card">
                <div className="flex items-start justify-between mb-4">
                  <div>
                    <Link href={`/accounts/${acct.id}`} className="font-semibold text-slate-100 hover:text-violet-400 text-lg">
                      {acct.account_name}
                    </Link>
                    {acct.account_purpose && (
                      <p className="text-slate-500 text-sm mt-0.5">{acct.account_purpose}</p>
                    )}
                    <p className="text-emerald-400 font-medium mt-1">
                      ${acctValue.toLocaleString(undefined, { maximumFractionDigits: 0 })}
                    </p>
                  </div>
                  <div className="flex gap-2">
                    <Link href={`/accounts/${acct.id}`} className="btn-secondary text-xs">
                      Manage
                    </Link>
                    <button onClick={() => handleDelete(acct.id, acct.account_name)} className="btn-danger text-xs">
                      Delete
                    </button>
                  </div>
                </div>
                {(acct.positions || []).length > 0 ? (
                  <div className="overflow-x-auto">
                    <table className="w-full text-sm">
                      <thead>
                        <tr className="text-slate-500 text-xs border-b border-slate-700">
                          <th className="text-left py-1">Symbol</th>
                          <th className="text-right py-1">Qty</th>
                          <th className="text-right py-1">Price</th>
                          <th className="text-right py-1">Value</th>
                        </tr>
                      </thead>
                      <tbody>
                        {acct.positions.slice(0, 5).map((pos: any) => (
                          <tr key={pos.id} className="border-b border-slate-700/50">
                            <td className="py-1.5 font-medium text-slate-200">{pos.symbol}</td>
                            <td className="py-1.5 text-right text-slate-400">{parseFloat(pos.quantity).toFixed(2)}</td>
                            <td className="py-1.5 text-right text-slate-400">${parseFloat(pos.current_price || 0).toFixed(2)}</td>
                            <td className="py-1.5 text-right text-emerald-400">${parseFloat(pos.value || 0).toLocaleString(undefined, { maximumFractionDigits: 0 })}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                    {acct.positions.length > 5 && (
                      <p className="text-slate-500 text-xs mt-2">
                        +{acct.positions.length - 5} more positions
                      </p>
                    )}
                  </div>
                ) : (
                  <p className="text-slate-500 text-sm">No positions · Cash: ${parseFloat(acct.cash_balance).toLocaleString()}</p>
                )}
              </div>
            );
          })}
        </div>
      )}
    </Layout>
  );
}
