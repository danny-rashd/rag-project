"use client";
import { useState } from "react";
import Shell from "../../components/Shell";
import { api } from "../../lib/api";

interface AgentResult {
  answer: string;
  tool_calls: string[];
}

export default function AnalysisPage() {
  const [query, setQuery] = useState("");
  const [result, setResult] = useState<AgentResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [history, setHistory] = useState<{ q: string; r: AgentResult }[]>([]);

  async function runQuery() {
    if (!query.trim()) return;
    setLoading(true);
    setError("");
    setResult(null);
    const q = query;
    setQuery("");
    try {
      const data = await api.agentQuery(q);
      setResult(data);
      setHistory((h) => [{ q, r: data }, ...h].slice(0, 10));
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Query failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <Shell title="AI Agent Query">
      <div style={{ maxWidth: 720 }}>
        <p style={{ color: "var(--fg-muted)", fontSize: 14, marginBottom: 20 }}>
          Ask the intelligence agent questions about the ingested data. The agent uses document, audio, and keyword search tools to find relevant information.
        </p>

        <div style={{ display: "flex", gap: 8, marginBottom: 24 }}>
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && !loading && runQuery()}
            placeholder="Ask a question about the data…"
            disabled={loading}
            style={inputStyle}
          />
          <button onClick={runQuery} disabled={loading || !query.trim()} style={primaryBtn}>
            {loading ? "Thinking…" : "Ask"}
          </button>
        </div>

        {error && <div style={errorBox}>{error}</div>}

        {loading && (
          <div style={{ background: "var(--bg-card)", border: "1px solid var(--border)", borderRadius: 8, padding: 20, color: "var(--fg-muted)", fontSize: 14 }}>
            Agent is searching through the data…
          </div>
        )}

        {result && (
          <div style={{ background: "var(--bg-card)", border: "1px solid var(--border)", borderRadius: 8, padding: "20px 24px", marginBottom: 24 }}>
            <div style={{ fontSize: 13, color: "var(--fg-muted)", marginBottom: 12 }}>Answer</div>
            <div style={{ fontSize: 14, lineHeight: 1.7, whiteSpace: "pre-wrap" }}>{result.answer}</div>
            {result.tool_calls.length > 0 && (
              <div style={{ marginTop: 16, paddingTop: 16, borderTop: "1px solid var(--border)" }}>
                <div style={{ fontSize: 12, color: "var(--fg-muted)", marginBottom: 8 }}>Tools used</div>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                  {result.tool_calls.map((t, i) => (
                    <span key={i} style={{ padding: "2px 10px", borderRadius: 999, fontSize: 11, background: "var(--bg)", border: "1px solid var(--border)", color: "var(--fg-muted)" }}>
                      {t}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {history.length > 0 && (
          <div>
            <div style={{ fontSize: 13, fontWeight: 600, marginBottom: 12 }}>Recent queries</div>
            <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
              {history.map((item, i) => (
                <div
                  key={i}
                  onClick={() => setResult(item.r)}
                  style={{
                    background: "var(--bg-card)",
                    border: "1px solid var(--border)",
                    borderRadius: 8,
                    padding: "12px 16px",
                    cursor: "pointer",
                  }}
                >
                  <div style={{ fontSize: 13, fontWeight: 500, marginBottom: 4 }}>{item.q}</div>
                  <div style={{ fontSize: 12, color: "var(--fg-muted)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                    {item.r.answer}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </Shell>
  );
}

const inputStyle: React.CSSProperties = { flex: 1, background: "var(--bg-card)", border: "1px solid var(--border)", borderRadius: 6, padding: "10px 14px", color: "var(--fg)", fontSize: 14, outline: "none" };
const primaryBtn: React.CSSProperties = { background: "var(--accent)", color: "#fff", border: "none", borderRadius: 6, padding: "10px 20px", fontWeight: 600, fontSize: 14, cursor: "pointer" };
const errorBox: React.CSSProperties = { color: "var(--danger)", fontSize: 13, padding: "8px 12px", background: "#2d1215", borderRadius: 4, marginBottom: 16 };
