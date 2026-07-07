import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "DataIntell",
  description: "Multimodal Data Intelligence Platform",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
