"use client";
import { useState } from "react";
import Shell from "../../components/Shell";
import { api } from "../../lib/api";

interface LanguageResult {
  file_id: number;
  language: string;
  confidence: number;
}

export default function LanguagePage() {
  const [fileId, setFileId] = useState("");
  const [result, setResult] = useState<LanguageResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function detect() {
    const id = Number(fileId);
    if (!id) return;
    setLoading(true);
    setError("");
    setResult(null);
    try {
      const data = await api.getLanguage(id);
      setResult(data as LanguageResult);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Detection failed");
    } finally {
      setLoading(false);
    }
  }

  const confidence = result ? Math.round(result.confidence * 100) : 0;

  return (
    <Shell title="Language Identification">
      <div style={{ maxWidth: 480 }}>
        <p style={{ color: "var(--fg-muted)", fontSize: 14, marginBottom: 20 }}>
          Detect the primary language of an uploaded file. Enter a file ID from the dashboard.
        </p>

        <div style={{ display: "flex", gap: 8, marginBottom: 24 }}>
          <input
            type="number"
            min={1}
            value={fileId}
            onChange={(e) => setFileId(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && detect()}
            placeholder="File ID"
            style={inputStyle}
          />
          <button onClick={detect} disabled={loading || !fileId} style={primaryBtn}>
            {loading ? "…" : "Detect"}
          </button>
        </div>

        {error && <div style={errorBox}>{error}</div>}

        {result && (
          <div style={{ background: "var(--bg-card)", border: "1px solid var(--border)", borderRadius: 8, padding: "24px 28px" }}>
            <div style={{ fontSize: 13, color: "var(--fg-muted)", marginBottom: 6 }}>File #{result.file_id}</div>
            <div style={{ fontSize: 32, fontWeight: 700, marginBottom: 4 }}>{result.language.toUpperCase()}</div>
            <div style={{ fontSize: 13, color: "var(--fg-muted)", marginBottom: 16 }}>Detected language</div>

            <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
              <div style={{
                flex: 1,
                height: 6,
                background: "var(--border)",
                borderRadius: 3,
                overflow: "hidden",
              }}>
                <div style={{
                  height: "100%",
                  width: `${confidence}%`,
                  background: confidence > 80 ? "var(--success)" : confidence > 50 ? "var(--warning)" : "var(--danger)",
                  borderRadius: 3,
                  transition: "width 0.4s",
                }} />
              </div>
              <span style={{ fontSize: 13, fontWeight: 600, minWidth: 40 }}>{confidence}%</span>
            </div>
            <div style={{ fontSize: 12, color: "var(--fg-muted)", marginTop: 4 }}>Confidence</div>
          </div>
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
  marginBottom: 12,
};
