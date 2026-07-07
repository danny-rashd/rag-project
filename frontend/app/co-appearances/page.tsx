"use client";
import { useEffect, useState } from "react";
import Shell from "../../components/Shell";
import { api, type Person } from "../../lib/api";

type CoAppearance = { id: number; person_a_id: number; person_b_id: number; co_appearance_count: number };

export default function CoAppearancesPage() {
  const [relations, setRelations] = useState<CoAppearance[]>([]);
  const [persons, setPersons] = useState<Person[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([api.listCoAppearances(), api.listPersons()])
      .then(([rels, ps]) => { setRelations(rels); setPersons(ps); })
      .catch(console.error)
      .finally(() => setLoading(false));
  }, []);

  function name(id: number) {
    return persons.find((p) => p.id === id)?.full_name ?? `Person #${id}`;
  }

  const sorted = [...relations].sort((a, b) => b.co_appearance_count - a.co_appearance_count);
  const maxCount = sorted[0]?.co_appearance_count ?? 1;

  return (
    <Shell title="Co-appearance Relations">
      {loading ? (
        <div style={{ color: "var(--fg-muted)" }}>Loading…</div>
      ) : relations.length === 0 ? (
        <div style={{ color: "var(--fg-muted)", fontSize: 14 }}>No co-appearance data yet. Upload video files and run analysis to populate this view.</div>
      ) : (
        <div style={{ background: "var(--bg-card)", border: "1px solid var(--border)", borderRadius: 8, overflow: "hidden" }}>
          <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
            <thead>
              <tr style={{ borderBottom: "1px solid var(--border)" }}>
                {["Person A", "Person B", "Co-appearances", "Strength"].map((h) => (
                  <th key={h} style={{ textAlign: "left", padding: "10px 16px", color: "var(--fg-muted)", fontWeight: 500, fontSize: 12 }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {sorted.map((r) => {
                const pct = Math.round((r.co_appearance_count / maxCount) * 100);
                return (
                  <tr key={r.id} style={{ borderBottom: "1px solid var(--border)" }}>
                    <td style={{ padding: "10px 16px", fontWeight: 500 }}>{name(r.person_a_id)}</td>
                    <td style={{ padding: "10px 16px", fontWeight: 500 }}>{name(r.person_b_id)}</td>
                    <td style={{ padding: "10px 16px" }}>{r.co_appearance_count}</td>
                    <td style={{ padding: "10px 16px" }}>
                      <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                        <div style={{ flex: 1, maxWidth: 120, height: 6, background: "var(--border)", borderRadius: 3, overflow: "hidden" }}>
                          <div style={{ height: "100%", width: `${pct}%`, background: "var(--accent)", borderRadius: 3 }} />
                        </div>
                        <span style={{ fontSize: 12, color: "var(--fg-muted)" }}>{pct}%</span>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </Shell>
  );
}
