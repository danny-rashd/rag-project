"use client";
import { useState } from "react";
import Shell from "../../components/Shell";
import { api, type SearchHit } from "../../lib/api";

type Mode = "face" | "voiceprint";

export default function ImageSearchPage() {
  const [mode, setMode] = useState<Mode>("face");
  const [file, setFile] = useState<File | null>(null);
  const [results, setResults] = useState<SearchHit[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function runSearch() {
    if (!file) return;
    setLoading(true);
    setError("");
    setResults([]);
    try {
      const hits = mode === "face" ? await api.searchFaces(file) : await api.searchVoiceprints(file);
      setResults(hits);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Search failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <Shell title="Image / Voice Search">
      <div style={{ maxWidth: 600 }}>
        <div style={{ display: "flex", gap: 8, marginBottom: 20 }}>
          {(["face", "voiceprint"] as Mode[]).map((m) => (
            <button
              key={m}
              onClick={() => { setMode(m); setFile(null); setResults([]); }}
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
              {m === "face" ? "Face Image" : "Voice Clip"}
            </button>
          ))}
        </div>

        <div style={{ background: "var(--bg-card)", border: "1px solid var(--border)", borderRadius: 8, padding: 24, marginBottom: 16 }}>
          <div style={{ marginBottom: 12, fontSize: 13, color: "var(--fg-muted)" }}>
            {mode === "face"
              ? "Upload an image file (JPG, PNG) to find matching faces in indexed video frames."
              : "Upload an audio clip (WAV, MP3) to find matching voice-prints."}
          </div>
          <label style={{
            display: "inline-block",
            background: "var(--accent)",
            color: "#fff",
            padding: "8px 18px",
            borderRadius: 6,
            cursor: "pointer",
            fontSize: 13,
            fontWeight: 600,
          }}>
            {file ? file.name : "Choose file"}
            <input
              type="file"
              accept={mode === "face" ? "image/*" : "audio/*"}
              style={{ display: "none" }}
              onChange={(e) => e.target.files && setFile(e.target.files[0])}
            />
          </label>
          {file && (
            <button
              onClick={() => setFile(null)}
              style={{ marginLeft: 12, background: "transparent", border: "none", color: "var(--fg-muted)", cursor: "pointer", fontSize: 13 }}
            >
              ✕ Clear
            </button>
          )}
        </div>

        <button
          onClick={runSearch}
          disabled={loading || !file}
          style={{ ...primaryBtn, opacity: !file ? 0.5 : 1 }}
        >
          {loading ? "Searching…" : "Search"}
        </button>

        {error && <div style={errorBox}>{error}</div>}

        {results.length > 0 && (
          <div style={{ marginTop: 20, display: "flex", flexDirection: "column", gap: 8 }}>
            {results.map((hit, i) => (
              <div key={i} style={{ background: "var(--bg-card)", border: "1px solid var(--border)", borderRadius: 8, padding: "14px 16px" }}>
                <div style={{ display: "flex", justifyContent: "space-between" }}>
                  <span style={{ fontSize: 13, fontWeight: 600 }}>File #{hit.file_id}</span>
                  <span style={{ fontSize: 12, color: "var(--fg-muted)" }}>
                    score: {hit.score?.toFixed(3) ?? "—"}
                  </span>
                </div>
                {hit.text && <div style={{ fontSize: 13, color: "var(--fg-muted)", marginTop: 6 }}>{hit.text}</div>}
              </div>
            ))}
          </div>
        )}

        {!loading && results.length === 0 && file && !error && (
          <div style={{ color: "var(--fg-muted)", fontSize: 14, marginTop: 16 }}>No matches found.</div>
        )}
      </div>
    </Shell>
  );
}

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
  marginTop: 12,
};
