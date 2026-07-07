"use client";
import { useEffect, useState } from "react";
import Shell from "../../components/Shell";
import { api, type Person } from "../../lib/api";

interface Entity {
  id: number;
  entity_type: string;
  value: string;
  confidence?: number;
}

export default function IntelligencePage() {
  const [persons, setPersons] = useState<Person[]>([]);
  const [selectedPerson, setSelectedPerson] = useState<Person | null>(null);
  const [fileId, setFileId] = useState("");
  const [entities, setEntities] = useState<Entity[]>([]);
  const [entityLoading, setEntityLoading] = useState(false);
  const [loadingPersons, setLoadingPersons] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api.listPersons().then(setPersons).catch(console.error).finally(() => setLoadingPersons(false));
  }, []);

  async function loadEntities() {
    const id = Number(fileId);
    if (!id) return;
    setEntityLoading(true);
    setError("");
    try {
      const data = await api.listEntities(id);
      setEntities(data);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load entities");
    } finally {
      setEntityLoading(false);
    }
  }

  const entityGroups = entities.reduce<Record<string, Entity[]>>((acc, e) => {
    const t = e.entity_type;
    if (!acc[t]) acc[t] = [];
    acc[t].push(e);
    return acc;
  }, {});

  return (
    <Shell title="Intelligence Mining">
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 24 }}>
        <div style={card}>
          <h2 style={cardTitle}>Known Persons</h2>
          <p style={subtext}>
            Persons tracked in the demo dataset. Click to view details.
          </p>
          {loadingPersons ? (
            <div style={{ color: "var(--fg-muted)" }}>Loading…</div>
          ) : persons.length === 0 ? (
            <div style={{ color: "var(--fg-muted)", fontSize: 14 }}>No persons profiled yet.</div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
              {persons.map((p) => (
                <div
                  key={p.id}
                  onClick={() => setSelectedPerson(p)}
                  style={{
                    padding: "10px 14px",
                    borderRadius: 6,
                    border: `1px solid ${selectedPerson?.id === p.id ? "var(--accent)" : "var(--border)"}`,
                    cursor: "pointer",
                    background: selectedPerson?.id === p.id ? "#0d1e38" : "transparent",
                  }}
                >
                  <div style={{ fontWeight: 600, fontSize: 14 }}>{p.full_name}</div>
                  {p.affiliation && (
                    <div style={{ fontSize: 12, color: "var(--fg-muted)" }}>{p.affiliation}</div>
                  )}
                  <div style={{ fontSize: 11, color: "var(--fg-muted)", marginTop: 4 }}>
                    {p.face_count} face(s) · {p.voiceprint_count} voice(s)
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          {selectedPerson && (
            <div style={card}>
              <h2 style={cardTitle}>Profile: {selectedPerson.full_name}</h2>
              <div style={{ fontSize: 13 }}>
                <div style={row}><span style={label}>ID</span>{selectedPerson.id}</div>
                <div style={row}><span style={label}>Affiliation</span>{selectedPerson.affiliation ?? "—"}</div>
                <div style={row}><span style={label}>Faces indexed</span>{selectedPerson.face_count}</div>
                <div style={row}><span style={label}>Voice-prints</span>{selectedPerson.voiceprint_count}</div>
              </div>
            </div>
          )}

          <div style={card}>
            <h2 style={cardTitle}>Entity Extraction</h2>
            <p style={subtext}>Load extracted entities for a file.</p>
            <div style={{ display: "flex", gap: 8, marginBottom: 12 }}>
              <input
                type="number"
                min={1}
                value={fileId}
                onChange={(e) => setFileId(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && loadEntities()}
                placeholder="File ID"
                style={inputStyle}
              />
              <button onClick={loadEntities} disabled={entityLoading || !fileId} style={primaryBtn}>
                {entityLoading ? "…" : "Load"}
              </button>
            </div>
            {error && <div style={errorBox}>{error}</div>}
            {entities.length > 0 && (
              <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                {Object.entries(entityGroups).map(([type, items]) => (
                  <div key={type}>
                    <div style={{ fontSize: 11, fontWeight: 600, textTransform: "uppercase", color: "var(--fg-muted)", letterSpacing: 1, marginBottom: 4 }}>
                      {type}
                    </div>
                    <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                      {items.map((e) => (
                        <span
                          key={e.id}
                          style={{
                            padding: "3px 10px",
                            borderRadius: 999,
                            fontSize: 12,
                            background: "var(--bg)",
                            border: "1px solid var(--border)",
                          }}
                        >
                          {e.value}
                        </span>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            )}
            {!entityLoading && entities.length === 0 && fileId && !error && (
              <div style={{ color: "var(--fg-muted)", fontSize: 13 }}>No entities found for this file.</div>
            )}
          </div>
        </div>
      </div>
    </Shell>
  );
}

const card: React.CSSProperties = { background: "var(--bg-card)", border: "1px solid var(--border)", borderRadius: 8, padding: "20px 24px" };
const cardTitle: React.CSSProperties = { fontSize: 15, fontWeight: 600, margin: "0 0 8px" };
const subtext: React.CSSProperties = { color: "var(--fg-muted)", fontSize: 13, margin: "0 0 16px" };
const row: React.CSSProperties = { display: "flex", gap: 12, padding: "5px 0", borderBottom: "1px solid var(--border)" };
const label: React.CSSProperties = { color: "var(--fg-muted)", minWidth: 110 };
const inputStyle: React.CSSProperties = { flex: 1, background: "var(--bg)", border: "1px solid var(--border)", borderRadius: 6, padding: "8px 10px", color: "var(--fg)", fontSize: 14, outline: "none" };
const primaryBtn: React.CSSProperties = { background: "var(--accent)", color: "#fff", border: "none", borderRadius: 6, padding: "8px 16px", fontWeight: 600, fontSize: 13, cursor: "pointer" };
const errorBox: React.CSSProperties = { color: "var(--danger)", fontSize: 13, padding: "7px 10px", background: "#2d1215", borderRadius: 4, marginBottom: 10 };
