import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "JIBONMESH Rescue Dashboard",
  description: "Prioritised SOS requests from the JIBONMESH offline relay network",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
