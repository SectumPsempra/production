import { useState, useEffect } from "react";
import { useAuth } from "@clerk/nextjs";
import { useRouter } from "next/router";
import Link from "next/link";
import Layout from "../../components/Layout";
import { useToast } from "../../components/Toast";
import { getAccounts, getInstruments, upsertPosition, deletePosition } from "../../lib/api";

export default function AccountDetailPage() {
  const { getToken, isSignedIn } = useAuth();
  const router = useRouter();
  const { id } = router.query;
  const [account, setAccount] = useState<any>(null);
  const [instruments, setInstruments] = useState<any[]>([]);
  const [newSymbol, setNewSymbol] = useState("");
  const [newQty, setNewQty] = useState("");
  const [editingPos, setEditingPos] = useState<string | null>(null);
  const [editQty, setEditQty] = useState("");
  const { show, ToastComponent } = useToast();

  const load = async () => {
    if (!id || !isSignedIn) return;
    const token = await getToken();
    const [allAccounts, allInstruments] = await Promise.all([
      getAccounts(token!),
      getInstruments(token!),
    ]);
    const acct = allAccounts.find((a: any) => a.id === id);
    setAccount(acct || null);
    setInstruments(allInstruments);
  };

  useEffect(() => { load(); }, [id, isSignedIn]);

  const addPosition = async () => {
    if (!newSymbol || !newQty) return;
    try {
      const token = await getToken();
      await upsertPosition(token!, { account_id: id, symbol: newSymbol.toUpperCase(), quantity: parseFloat(newQty) });
      setNewSymbol(""); setNewQty("");
      await load();
      show("Position added!", "success");
    } catch (e: any) { show(e.message, "error"); }
  };

  const saveEdit = async (posId: string) => {
    try {
      const pos = account.positions.find((p: any) => p.id === posId);
      const token = await getToken();
      await upsertPosition(token!, { account_id: id, symbol: pos.symbol, quantity: parseFloat(editQty) });
      setEditingPos(null);
      await load();
      show("Position updated", "success");
    } catch (e: any) { show(e.message, "error"); }
  };

  const removePosition = async (posId: string, symbol: string) => {
    if (!confirm(`Remove ${symbol} from this account?`)) return;
    try {
      const token = await getToken();
      await deletePosition(token!, posId);
      await load();
      show(`${symbol} removed`, "info");
    } catch (e: any) { show(e.message, "error"); }
  };

  if (!account) return <Layout><p className="text-slate-400">Loading…</p></Layout>;

  const totalValue = account.positions.reduce(
    (s: number, p: any) => s + (p.value || 0), 0
  ) + (account.cash_balance || 0);

  return (
    <Layout>
      {ToastComponent}
      <div className="mb-6">
        <Link href="/accounts" className="text-slate-400 hover:text-slate-200 text-sm">
          ← Accounts
        </Link>
        <h1 className="text-2xl font-bold text-slate-100 mt-2">{account.account_name}</h1>
        <p className="text-slate-400 text-sm">{account.account_purpose}</p>
        <p className="text-emerald-400 font-semibold mt-1">
          Total: ${totalValue.toLocaleString(undefined, { maximumFractionDigits: 0 })}
        </p>
      </div>

      {/* Positions table */}
      <div className="card mb-6">
        <h2 className="font-semibold mb-4">Positions</h2>
        {account.positions.length === 0 ? (
          <p className="text-slate-500 text-sm">No positions yet.</p>
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="text-slate-500 text-xs border-b border-slate-700">
                <th className="text-left py-2">Symbol</th>
                <th className="text-left py-2 hidden md:table-cell">Name</th>
                <th className="text-right py-2">Quantity</th>
                <th className="text-right py-2">Price</th>
                <th className="text-right py-2">Value</th>
                <th className="py-2"></th>
              </tr>
            </thead>
            <tbody>
              {account.positions.map((pos: any) => (
                <tr key={pos.id} className="border-b border-slate-700/50 group">
                  <td className="py-2 font-medium text-slate-200">{pos.symbol}</td>
                  <td className="py-2 text-slate-400 hidden md:table-cell text-xs">{pos.name}</td>
                  <td className="py-2 text-right">
                    {editingPos === pos.id ? (
                      <input
                        type="number"
                        className="input w-24 text-right text-xs"
                        value={editQty}
                        onChange={e => setEditQty(e.target.value)}
                      />
                    ) : (
                      <span className="text-slate-300">{parseFloat(pos.quantity).toFixed(4)}</span>
                    )}
                  </td>
                  <td className="py-2 text-right text-slate-400">${parseFloat(pos.current_price || 0).toFixed(2)}</td>
                  <td className="py-2 text-right text-emerald-400">
                    ${parseFloat(pos.value || 0).toLocaleString(undefined, { maximumFractionDigits: 0 })}
                  </td>
                  <td className="py-2 text-right">
                    <div className="flex gap-1 justify-end opacity-0 group-hover:opacity-100 transition-opacity">
                      {editingPos === pos.id ? (
                        <>
                          <button onClick={() => saveEdit(pos.id)} className="text-emerald-400 text-xs hover:text-emerald-300">Save</button>
                          <button onClick={() => setEditingPos(null)} className="text-slate-400 text-xs hover:text-slate-200">Cancel</button>
                        </>
                      ) : (
                        <>
                          <button onClick={() => { setEditingPos(pos.id); setEditQty(pos.quantity.toString()); }} className="text-violet-400 text-xs hover:text-violet-300">Edit</button>
                          <button onClick={() => removePosition(pos.id, pos.symbol)} className="text-red-400 text-xs hover:text-red-300">Remove</button>
                        </>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* Add position */}
      <div className="card">
        <h2 className="font-semibold mb-4">Add Position</h2>
        <div className="flex gap-3 items-end">
          <div className="flex-1">
            <label className="label">Symbol</label>
            <input
              className="input uppercase"
              value={newSymbol}
              onChange={e => setNewSymbol(e.target.value.toUpperCase())}
              placeholder="SPY"
              list="instruments-list"
            />
            <datalist id="instruments-list">
              {instruments.map(i => <option key={i.symbol} value={i.symbol}>{i.name}</option>)}
            </datalist>
          </div>
          <div className="w-32">
            <label className="label">Quantity</label>
            <input className="input" type="number" value={newQty} onChange={e => setNewQty(e.target.value)} placeholder="10" />
          </div>
          <button onClick={addPosition} className="btn-primary">Add</button>
        </div>
      </div>
    </Layout>
  );
}
