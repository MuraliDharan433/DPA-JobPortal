import "./globals.css";
import type { ReactNode } from "react";
import AppShell from "@/components/AppShell";

export const metadata = { title: "Job Portal Automation" };

// Applies the saved/OS theme before first paint to avoid a flash.
const THEME_SCRIPT = `try{var t=localStorage.getItem('jp_theme')||(matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light');document.documentElement.dataset.theme=t}catch(e){}`;

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head><script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} /></head>
      <body><AppShell>{children}</AppShell></body>
    </html>
  );
}
