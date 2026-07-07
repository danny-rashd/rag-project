"use client";
import { useCallback, useState } from "react";
import Shell from "../../components/Shell";
import { api, type UploadedFile } from "../../lib/api";

type UploadState = { file: File; status: "pending" | "uploading" | "done" | "error"; result?: UploadedFile; error?: string };

export default function UploadPage() {
  const [queue, setQueue] = useState<UploadState[]>([]);
  const [dragging, setDragging] = useState(false);

  const enqueue = useCallback((files: FileList | File[]) => {
    const arr = Array.from(files);
    setQueue((q) => [...q, ...arr.map((f) => ({ file: f, status: "pending" as const }))]);
    arr.forEach((file) => uploadFile(file));
  }, []);

  async function uploadFile(file: File) {
    setQueue((q) => q.map((s) => s.file === file ? { ...s, status: "uploading" } : s));
    try {
      const result = await api.upload(file);
      setQueue((q) => q.map((s) => s.file === file ? { ...s, status: "done", result } : s));
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Upload failed";
      setQueue((q) => q.map((s) => s.file === file ? { ...s, status: "error", error: msg } : s));
    }
  }

  function onDrop(e: React.DragEvent) {
    e.preventDefault();
    setDragging(false);
    if (e.dataTransfer.files.length) enqueue(e.dataTransfer.files);
  }

  return (
    <Shell title="Upload Files">
      <div
        onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        style={{
          border: `2px dashed ${dragging ? "var(--accent)" : "var(--border)"}`,
          borderRadius: 8,
          padding: "48px 32px",
          textAlign: "center",
          marginBottom: 24,
          background: dragging ? "#0d1e38" : "var(--bg-card)",
          transition: "all 0.2s",
        }}
      >
        <div style={{ fontSize: 32, marginBottom: 12 }}>↑</div>
        <div style={{ fontWeight: 600, marginBottom: 8 }}>Drag & drop files here</div>
        <div style={{ color: "var(--fg-muted)", fontSize: 13, marginBottom: 20 }}>
          Supported: PDF, DOCX, TXT, MP3, WAV, MP4, AVI, PCAP
        </div>
        <label style={{
          background: "var(--accent)",
          color: "#fff",
          padding: "9px 20px",
          borderRadius: 6,
          cursor: "pointer",
          fontSize: 13,
          fontWeight: 600,
        }}>
          Browse Files
          <input
            type="file"
            multiple
            style={{ display: "none" }}
            accept=".pdf,.docx,.txt,.mp3,.wav,.mp4,.avi,.pcap"
            onChange={(e) => e.target.files && enqueue(e.target.files)}
          />
        </label>
      </div>

      {queue.length > 0 && (
        <div style={{ background: "var(--bg-card)", border: "1px solid var(--border)", borderRadius: 8, overflow: "hidden" }}>
          {queue.map((item, i) => (
            <div
              key={i}
              style={{
                display: "flex",
                alignItems: "center",
                gap: 12,
                padding: "12px 20px",
                borderBottom: i < queue.length - 1 ? "1px solid var(--border)" : "none",
              }}
            >
              <div style={{ flex: 1, fontSize: 13 }}>{item.file.name}</div>
              <div style={{ fontSize: 12, color: "var(--fg-muted)" }}>
                {(item.file.size / 1024).toFixed(0)} KB
              </div>
              <div style={{
                fontSize: 12,
                padding: "2px 10px",
                borderRadius: 999,
                background: item.status === "done" ? "#1a3326" : item.status === "error" ? "#2d1215" : "#1a2430",
                color: item.status === "done" ? "var(--success)" : item.status === "error" ? "var(--danger)" : "var(--accent)",
              }}>
                {item.status === "uploading" ? "Uploading…" : item.status === "done" ? `✓ id=${item.result?.id}` : item.status === "error" ? item.error : "Pending"}
              </div>
            </div>
          ))}
        </div>
      )}
    </Shell>
  );
}
