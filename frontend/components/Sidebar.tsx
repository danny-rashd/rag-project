"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const NAV = [
  { href: "/dashboard", label: "Dashboard", icon: "⊞" },
  { href: "/upload", label: "Upload", icon: "↑" },
  { href: "/search", label: "Unified Search", icon: "⊕" },
  { href: "/image-search", label: "Image Search", icon: "◑" },
  { href: "/language", label: "Language ID", icon: "⊛" },
  { href: "/intelligence", label: "Intelligence Mining", icon: "◈" },
  { href: "/accompany", label: "Accompany Analysis", icon: "⊜" },
  { href: "/co-appearances", label: "Co-appearances", icon: "⊙" },
  { href: "/early-warning", label: "Early Warning", icon: "⊘" },
];

export default function Sidebar() {
  const pathname = usePathname();
  return (
    <aside
      style={{
        background: "var(--bg-sidebar)",
        borderRight: "1px solid var(--border)",
        width: 220,
        minHeight: "100vh",
        display: "flex",
        flexDirection: "column",
        padding: "16px 0",
        flexShrink: 0,
      }}
    >
      <div style={{ padding: "0 16px 24px" }}>
        <div
          style={{
            color: "var(--accent)",
            fontWeight: 700,
            fontSize: 18,
            letterSpacing: 1,
          }}
        >
          DataIntell
        </div>
        <div style={{ color: "var(--fg-muted)", fontSize: 11, marginTop: 2 }}>
          Intelligence Platform
        </div>
      </div>
      <nav style={{ flex: 1 }}>
        {NAV.map((item) => {
          const active = pathname === item.href;
          return (
            <Link
              key={item.href}
              href={item.href}
              style={{
                display: "flex",
                alignItems: "center",
                gap: 10,
                padding: "9px 16px",
                color: active ? "var(--fg)" : "var(--fg-muted)",
                background: active ? "var(--bg-card)" : "transparent",
                borderLeft: active
                  ? "2px solid var(--accent)"
                  : "2px solid transparent",
                textDecoration: "none",
                fontSize: 13,
                transition: "background 0.15s",
              }}
            >
              <span style={{ fontSize: 14 }}>{item.icon}</span>
              {item.label}
            </Link>
          );
        })}
      </nav>
    </aside>
  );
}
