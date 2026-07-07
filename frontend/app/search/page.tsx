"use client";
import { useState } from "react";
import Shell from "../../components/Shell";
import { api, type SearchHit } from "../../lib/api";

type Mode = "text" | "audio" | "keyword";

export default function SearchPage() {
  const [mode, setMode] = useState<Mode>("text");
  const [query, setQuery] = useState("");
  const [limit, setLimit] = useState(10);
  const [results, setResults] = useState<SearchHit[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function runSearch() {
    if (!query.trim()) return;
    setLoading(true);
    setError("");
    setResults([]);
    try {
      let hits: SearchHit[];
      if (mode === "text") hits = await api.searchText(query, limit);
      else if (mode === "audio") hits = await api.searchAudio(query, limit);
      else hits = await api.searchKeyword(query);
      setResults(hits);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Search failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <Shell title="Unified Search">
      <div style={{ maxWidth: 700 }}>
        <div style={{ display: "flex", gap: 8, marginBottom: 20 }}>
          {(["text", "audio", "keyword"] as Mode[]).map((m) => (
            <button
              key={m}
              onClick={() => setMode(m)}
              style={{
                padding: "6px 16px",
                borderRadius: 6,
                border: "1px solid var(--border)",
                background: mode === m ? "var(--accent)" : "transparent",
                color: mode === m ? "#fff" : "var(--fg-muted)",
                cursor: "pointer",
                fontSize: 13,
                fontWeight: 500,
              }}
            >
              {m === "text" ? "Document" : m === "audio" ? "Audio" : "Keyword"}
            </button>
          ))}
        </div>

        <div style={{ display: "flex", gap: 8, marginBottom: 8 }}>
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && runSearch()}
            placeholder={mode === "keyword" ? "Keyword to match…" : "Semantic query…"}
            style={inputStyle}
          />
          {mode !== "keyword" && (
            <select
              value={limit}
              onChange={(e) => setLimit(Number(e.target.value))}
              style={{ ...inputStyle, width: 80 }}
            >
              {[5, 10, 20, 50].map((n) => <option key={n} value={n}>{n}</option>)}
            </select>
          )}
          <button onClick={runSearch} disabled={loading} style={primaryBtn}>
            {loading ? "…" : "Search"}
          </button>
        </div>

        {mode === "keyword" && (
          <div style={{ fontSize: 12, color: "var(--fg-muted)", marginBottom: 16 }}>
            Exact case-insensitive keyword match across all transcripts and documents.
          </div>
        )}

        {error && <div style={errorBox}>{error}</div>}

        {results.length > 0 && (
          <div style={{ marginTop: 16, display: "flex", flexDirection: "column", gap: 8 }}>
            {results.map((hit, i) => (
              <div key={i} style={{ background: "var(--bg-card)", border: "1px solid var(--border)", borderRadius: 8, padding: "14px 16px" }}>
                <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 8 }}>
                  <span style={{ fontSize: 13, fontWeight: 600 }}>File #{hit.file_id}</span>
                  <span style={{ fontSize: 12, color: "var(--fg-muted)" }}>
                    {hit.score !== undefined ? `score: ${hit.score.toFixed(3)}` : "keyword match"}
                  </span>
                </div>
                <div style={{ fontSize: 13, color: "var(--fg-muted)", lineHeight: 1.5 }}>{hit.text ?? hit.value}</div>
              </div>
            ))}
          </div>
        )}

        {!loading && results.length === 0 && query && !error && (
          <div style={{ color: "var(--fg-muted)", fontSize: 14, marginTop: 16 }}>No results found.</div>
        )}
      </div>
    </Shell>
  );
}

const inputStyle: React.CSSProperties = {
  flex: 1,
  background: "var(--bg-card)",
  border: "1px solid var(--border)",
  borderRadius: 6,
  padding: "9px 12px",
  color: "var(--fg)",
  fontSize: 14,
  outline: "none",
};
const primaryBtn: React.CSSProperties = {
  background: "var(--accent)",
  color: "#fff",
  border: "none",
  borderRadius: 6,
  padding: "9px 20px",
  fontWeight: 600,
  fontSize: 14,
  cursor: "pointer",
};
const errorBox: React.CSSProperties = {
  color: "var(--danger)",
  fontSize: 13,
  padding: "8px 12px",
  background: "#2d1215",
  borderRadius: 4,
  marginTop: 8,
};
