"use client";
import { useEffect, useState } from "react";
import Shell from "../../components/Shell";
import { api, type Alert, type WatchlistEntry } from "../../lib/api";

export default function EarlyWarningPage() {
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [watchlist, setWatchlist] = useState<WatchlistEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState<"alerts" | "watchlist">("alerts");
  const [newLabel, setNewLabel] = useState("");
  const [newKeyword, setNewKeyword] = useState("");
  const [addLoading, setAddLoading] = useState(false);
  const [statusFilter, setStatusFilter] = useState<"" | "new" | "dismissed">("");

  async function refresh() {
    const [a, w] = await Promise.all([
      api.listAlerts(statusFilter || undefined),
      api.listWatchlist(),
    ]);
    setAlerts(a);
    setWatchlist(w);
  }

  useEffect(() => {
    setLoading(true);
    refresh().catch(console.error).finally(() => setLoading(false));
  }, [statusFilter]);

  async function dismiss(id: number) {
    await api.dismissAlert(id);
    setAlerts((a) => a.map((x) => x.id === id ? { ...x, status: "dismissed" } : x));
  }

  async function addKeyword() {
    if (!newLabel || !newKeyword) return;
    setAddLoading(true);
    try {
      await api.addKeywordWatch(newLabel, newKeyword);
      setNewLabel("");
      setNewKeyword("");
      const w = await api.listWatchlist();
      setWatchlist(w);
    } catch (e) {
      console.error(e);
    } finally {
      setAddLoading(false);
    }
  }

  return (
    <Shell title="Early Warning">
      <div style={{ display: "flex", gap: 8, marginBottom: 20 }}>
        {(["alerts", "watchlist"] as const).map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            style={{
              padding: "6px 18px",
              borderRadius: 6,
              border: "1px solid var(--border)",
              background: tab === t ? "var(--accent)" : "transparent",
              color: tab === t ? "#fff" : "var(--fg-muted)",
              cursor: "pointer",
              fontSize: 13,
              fontWeight: 500,
            }}
          >
            {t === "alerts" ? `Alerts (${alerts.length})` : `Watchlist (${watchlist.length})`}
          </button>
        ))}
      </div>

      {tab === "alerts" && (
        <>
          <div style={{ display: "flex", gap: 8, marginBottom: 16 }}>
            {(["", "new", "dismissed"] as const).map((s) => (
              <button
                key={s}
                onClick={() => setStatusFilter(s)}
                style={{
                  padding: "4px 12px",
                  borderRadius: 999,
                  border: "1px solid var(--border)",
                  background: statusFilter === s ? "var(--bg-card)" : "transparent",
                  color: statusFilter === s ? "var(--fg)" : "var(--fg-muted)",
                  cursor: "pointer",
                  fontSize: 12,
                }}
              >
                {s === "" ? "All" : s.charAt(0).toUpperCase() + s.slice(1)}
              </button>
            ))}
          </div>
          {loading ? (
            <div style={{ color: "var(--fg-muted)" }}>Loading…</div>
          ) : alerts.length === 0 ? (
            <div style={{ color: "var(--fg-muted)", fontSize: 14 }}>No alerts.</div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
              {alerts.map((a) => (
                <div key={a.id} style={{ background: "var(--bg-card)", border: "1px solid var(--border)", borderRadius: 8, padding: "14px 18px", display: "flex", alignItems: "flex-start", gap: 16 }}>
                  <div style={{ flex: 1 }}>
                    <div style={{ display: "flex", gap: 8, marginBottom: 6 }}>
                      <span style={{
                        padding: "2px 8px",
                        borderRadius: 999,
                        fontSize: 11,
                        background: a.alert_type === "keyword" ? "#1a2a10" : "#1a1a2a",
                        color: a.alert_type === "keyword" ? "var(--success)" : "var(--accent)",
                      }}>
                        {a.alert_type}
                      </span>
                      <span style={{
                        padding: "2px 8px",
                        borderRadius: 999,
                        fontSize: 11,
                        background: a.status === "new" ? "#2a1f14" : "#1a1a1a",
                        color: a.status === "new" ? "var(--warning)" : "var(--fg-muted)",
                      }}>
                        {a.status}
                      </span>
                    </div>
                    <div style={{ fontSize: 13, marginBottom: 4 }}>{a.detected_data}</div>
                    <div style={{ fontSize: 12, color: "var(--fg-muted)" }}>
                      File #{a.uploaded_file_id} · {new Date(a.detected_at).toLocaleString()}
                    </div>
                  </div>
                  {a.status === "new" && (
                    <button
                      onClick={() => dismiss(a.id)}
                      style={{ background: "transparent", border: "1px solid var(--border)", color: "var(--fg-muted)", borderRadius: 6, padding: "5px 12px", cursor: "pointer", fontSize: 12 }}
                    >
                      Dismiss
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </>
      )}

      {tab === "watchlist" && (
        <>
          <div style={{ background: "var(--bg-card)", border: "1px solid var(--border)", borderRadius: 8, padding: "18px 20px", marginBottom: 16 }}>
            <h3 style={{ fontSize: 14, fontWeight: 600, margin: "0 0 12px" }}>Add Keyword Watch</h3>
            <div style={{ display: "flex", gap: 8 }}>
              <input
                value={newLabel}
                onChange={(e) => setNewLabel(e.target.value)}
                placeholder="Label"
                style={inputStyle}
              />
              <input
                value={newKeyword}
                onChange={(e) => setNewKeyword(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && addKeyword()}
                placeholder="Keyword"
                style={inputStyle}
              />
              <button onClick={addKeyword} disabled={addLoading || !newLabel || !newKeyword} style={primaryBtn}>
                {addLoading ? "…" : "Add"}
              </button>
            </div>
          </div>

          {watchlist.length === 0 ? (
            <div style={{ color: "var(--fg-muted)", fontSize: 14 }}>No watchlist entries yet.</div>
          ) : (
            <div style={{ background: "var(--bg-card)", border: "1px solid var(--border)", borderRadius: 8, overflow: "hidden" }}>
              {watchlist.map((w, i) => (
                <div
                  key={w.id}
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: 12,
                    padding: "11px 18px",
                    borderBottom: i < watchlist.length - 1 ? "1px solid var(--border)" : "none",
                    fontSize: 13,
                  }}
                >
                  <span style={{ padding: "2px 8px", borderRadius: 999, fontSize: 11, background: "#1a2a10", color: "var(--success)" }}>{w.watch_type}</span>
                  <span style={{ fontWeight: 500, flex: 1 }}>{w.label}</span>
                  {w.keyword && <span style={{ color: "var(--fg-muted)" }}>{w.keyword}</span>}
                  <span style={{ fontSize: 11, color: w.is_active ? "var(--success)" : "var(--fg-muted)" }}>
                    {w.is_active ? "Active" : "Inactive"}
                  </span>
                </div>
              ))}
            </div>
          )}
        </>
      )}
    </Shell>
  );
}

const inputStyle: React.CSSProperties = { flex: 1, background: "var(--bg)", border: "1px solid var(--border)", borderRadius: 6, padding: "8px 10px", color: "var(--fg)", fontSize: 13, outline: "none" };
const primaryBtn: React.CSSProperties = { background: "var(--accent)", color: "#fff", border: "none", borderRadius: 6, padding: "8px 16px", fontWeight: 600, fontSize: 13, cursor: "pointer" };
