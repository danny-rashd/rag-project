"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Shell from "../../components/Shell";
import { api, clearToken, type UploadedFile } from "../../lib/api";

const MODALITY_COLOR: Record<string, string> = {
  document: "var(--accent)",
  audio: "var(--success)",
  video: "var(--warning)",
  pcap: "var(--fg-muted)",
};

export default function Dashboard() {
  const router = useRouter();
  const [files, setFiles] = useState<UploadedFile[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.listUploads().then(setFiles).catch(console.error).finally(() => setLoading(false));
  }, []);

  const counts = files.reduce<Record<string, number>>((acc, f) => {
    acc[f.modality] = (acc[f.modality] ?? 0) + 1;
    return acc;
  }, {});

  function logout() {
    clearToken();
    router.push("/login");
  }

  return (
    <Shell title="Dashboard">
      <div style={{ display: "flex", justifyContent: "flex-end", marginTop: -8, marginBottom: 16 }}>
        <button onClick={logout} style={ghostBtn}>Sign out</button>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 16, marginBottom: 32 }}>
        {[
          { label: "Total Files", value: files.length, color: "var(--fg)" },
          { label: "Documents", value: counts.document ?? 0, color: MODALITY_COLOR.document },
          { label: "Audio", value: counts.audio ?? 0, color: MODALITY_COLOR.audio },
          { label: "Video", value: counts.video ?? 0, color: MODALITY_COLOR.video },
        ].map((stat) => (
          <div key={stat.label} style={card}>
            <div style={{ fontSize: 28, fontWeight: 700, color: stat.color }}>{stat.value}</div>
            <div style={{ fontSize: 12, color: "var(--fg-muted)", marginTop: 4 }}>{stat.label}</div>
          </div>
        ))}
      </div>

      <div style={card}>
        <h2 style={{ fontSize: 15, fontWeight: 600, margin: "0 0 16px" }}>Recent Uploads</h2>
        {loading ? (
          <div style={{ color: "var(--fg-muted)" }}>Loading…</div>
        ) : files.length === 0 ? (
          <div style={{ color: "var(--fg-muted)", fontSize: 14 }}>
            No files yet.{" "}
            <a href="/upload" style={{ color: "var(--accent)" }}>Upload a file</a> to get started.
          </div>
        ) : (
          <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
            <thead>
              <tr style={{ color: "var(--fg-muted)", borderBottom: "1px solid var(--border)" }}>
                {["ID", "Filename", "Modality", "Size", "Status", "Uploaded"].map((h) => (
                  <th key={h} style={{ textAlign: "left", padding: "6px 8px", fontWeight: 500 }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {files.slice(0, 20).map((f) => (
                <tr key={f.id} style={{ borderBottom: "1px solid var(--border)" }}>
                  <td style={td}>{f.id}</td>
                  <td style={td}>{f.filename}</td>
                  <td style={td}>
                    <span style={{ color: MODALITY_COLOR[f.modality] ?? "var(--fg)" }}>
                      {f.modality}
                    </span>
                  </td>
                  <td style={td}>{(f.size_bytes / 1024).toFixed(1)} KB</td>
                  <td style={td}>
                    <span style={{
                      padding: "2px 8px",
                      borderRadius: 999,
                      fontSize: 11,
                      background: f.status === "completed" ? "#1a3326" : "#2a1f14",
                      color: f.status === "completed" ? "var(--success)" : "var(--warning)",
                    }}>
                      {f.status}
                    </span>
                  </td>
                  <td style={td}>{new Date(f.uploaded_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </Shell>
  );
}

const card: React.CSSProperties = {
  background: "var(--bg-card)",
  border: "1px solid var(--border)",
  borderRadius: 8,
  padding: "20px 24px",
};
const td: React.CSSProperties = { padding: "8px 8px" };
const ghostBtn: React.CSSProperties = {
  background: "transparent",
  border: "1px solid var(--border)",
  color: "var(--fg-muted)",
  borderRadius: 6,
  padding: "6px 14px",
  fontSize: 13,
  cursor: "pointer",
};
