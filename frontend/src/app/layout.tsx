
import type { Metadata, Viewport } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "INFRAWISE | Infrastructure Intelligence",
    template: "%s | INFRAWISE",
  },
  description:
    "INFRAWISE is an analytical intelligence platform for exploring electricity demand, supply, renewable energy, reliability, infrastructure and regional risk across India.",
  applicationName: "INFRAWISE",
  keywords: [
    "INFRAWISE",
    "India electricity analytics",
    "energy infrastructure",
    "grid intelligence",
    "electricity forecasting",
    "renewable energy",
    "power reliability",
    "infrastructure risk",
  ],
  authors: [{ name: "INFRAWISE" }],
  robots: {
    index: true,
    follow: true,
  },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#060c17",
  colorScheme: "dark",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-[#060c17] font-sans text-slate-100 antialiased selection:bg-cyan-400/30 selection:text-cyan-100">
        {children}
      </body>
    </html>
  );
}
