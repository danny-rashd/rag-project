"use client";
import { useEffect, useState } from "react";
import Shell from "../../components/Shell";
import { api, type Person, type CoAppearance } from "../../lib/api";

export default function AccompanyPage() {
  const [persons, setPersons] = useState<Person[]>([]);
  const [selected, setSelected] = useState<Person | null>(null);
  const [coApps, setCoApps] = useState<{ other_person_id: number; co_appearance_count: number }[]>([]);
  const [loading, setLoading] = useState(false);
  const [loadingPersons, setLoadingPersons] = useState(true);

  useEffect(() => {
    api.listPersons().then(setPersons).catch(console.error).finally(() => setLoadingPersons(false));
  }, []);

  async function loadCoAppearances(person: Person) {
    setSelected(person);
    setLoading(true);
    try {
      const data = await api.getTopCoAppearances(person.id, 10);
      setCoApps(data);
    } catch (e) {
      console.error(e);
      setCoApps([]);
    } finally {
      setLoading(false);
    }
  }

  function getPersonName(id: number) {
    return persons.find((p) => p.id === id)?.full_name ?? `Person #${id}`;
  }

  return (
    <Shell title="Accompany Analysis">
      <div style={{ display: "grid", gridTemplateColumns: "240px 1fr", gap: 24 }}>
        <div style={card}>
          <h2 style={cardTitle}>Select Person</h2>
          {loadingPersons ? (
            <div style={{ color: "var(--fg-muted)" }}>Loading…</div>
          ) : persons.length === 0 ? (
            <div style={{ color: "var(--fg-muted)", fontSize: 13 }}>No persons profiled yet.</div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
              {persons.map((p) => (
                <button
                  key={p.id}
                  onClick={() => loadCoAppearances(p)}
                  style={{
                    textAlign: "left",
                    padding: "8px 12px",
                    borderRadius: 6,
                    border: `1px solid ${selected?.id === p.id ? "var(--accent)" : "var(--border)"}`,
                    background: selected?.id === p.id ? "#0d1e38" : "transparent",
                    color: "var(--fg)",
                    cursor: "pointer",
                    fontSize: 13,
                  }}
                >
                  {p.full_name}
                </button>
              ))}
            </div>
          )}
        </div>

        <div style={card}>
          {!selected ? (
            <div style={{ color: "var(--fg-muted)", fontSize: 14 }}>Select a person to view their co-appearances.</div>
          ) : (
            <>
              <h2 style={cardTitle}>Top Co-appearances for {selected.full_name}</h2>
              {loading ? (
                <div style={{ color: "var(--fg-muted)" }}>Loading…</div>
              ) : coApps.length === 0 ? (
                <div style={{ color: "var(--fg-muted)", fontSize: 14 }}>No co-appearances recorded.</div>
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                  {coApps.map((ca, i) => {
                    const pct = coApps[0].co_appearance_count > 0 ? (ca.co_appearance_count / coApps[0].co_appearance_count) * 100 : 0;
                    return (
                      <div key={ca.other_person_id} style={{ display: "flex", alignItems: "center", gap: 12 }}>
                        <div style={{ width: 20, fontSize: 12, color: "var(--fg-muted)", textAlign: "right" }}>{i + 1}</div>
                        <div style={{ minWidth: 140, fontSize: 13, fontWeight: 500 }}>{getPersonName(ca.other_person_id)}</div>
                        <div style={{ flex: 1, height: 8, background: "var(--border)", borderRadius: 4, overflow: "hidden" }}>
                          <div style={{ height: "100%", width: `${pct}%`, background: "var(--accent)", borderRadius: 4 }} />
                        </div>
                        <div style={{ fontSize: 13, color: "var(--fg-muted)", minWidth: 30 }}>{ca.co_appearance_count}</div>
                      </div>
                    );
                  })}
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </Shell>
  );
}

const card: React.CSSProperties = { background: "var(--bg-card)", border: "1px solid var(--border)", borderRadius: 8, padding: "20px 24px" };
const cardTitle: React.CSSProperties = { fontSize: 15, fontWeight: 600, margin: "0 0 16px" };
