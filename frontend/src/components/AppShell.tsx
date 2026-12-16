"use client";
import Link from "next/link";
import { useEffect, useState, type ReactNode } from "react";
import { usePathname, useRouter } from "next/navigation";
import { api, auth } from "@/lib/api";
import Icon from "./Icon";
import { Avatar } from "./ui";

const NAV = [
  { href: "/", label: "Board", icon: "board" },
  { href: "/jobs", label: "Jobs", icon: "jobs" },
  { href: "/profile", label: "Profile", icon: "user" },
  { href: "/settings", label: "Settings", icon: "settings" },
  { href: "/logs", label: "Activity", icon: "activity" },
];

/** Layout shell + auth guard. Public routes (/login, /auth/callback) render without the sidebar. */
export default function AppShell({ children }: { children: ReactNode }) {
  const path = usePathname();
  const router = useRouter();
  const [ready, setReady] = useState(false);
  const [email, setEmail] = useState("");
  const [theme, setTheme] = useState("light");
  const [needs, setNeeds] = useState(0);
  const [compact, setCompact] = useState(true);   // icons only by default
  const isPublic = path === "/login" || path.startsWith("/auth/");

  useEffect(() => {
    setTheme(document.documentElement.dataset.theme || "light");
    setCompact(localStorage.getItem("jp_compact") !== "0");
    setEmail(auth.email());
    if (!isPublic && !auth.token()) { router.replace("/login"); return; }
    setReady(true);
  }, [path, isPublic, router]);

  useEffect(() => {
    if (isPublic || !auth.token()) return;
    const load = () => api<{ kind: string }[]>("/needs-attention").then((d) => setNeeds(d.filter((i) => i.kind !== "connect").length + (d.some((i) => i.kind === "connect") ? 1 : 0))).catch(() => {});
    load(); const t = setInterval(load, 15000); return () => clearInterval(t);
  }, [isPublic, path]);

  function toggleCompact() {
    const c = !compact; setCompact(c); localStorage.setItem("jp_compact", c ? "1" : "0");
  }

  function toggleTheme() {
    const t = theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = t;
    localStorage.setItem("jp_theme", t);
    setTheme(t);
  }

  if (!ready) return null;
  if (isPublic) return <div className="auth-shell">{children}</div>;
  return (
    <div className={"shell" + (compact ? " compact" : "")}>
      <aside className="sidebar">
        <div className="brand" title="Job Portal"><div className="logo"><Icon name="bolt" size={16} /></div><span className="lbl">Job Portal</span></div>
        {NAV.map((n) => {
          const active = n.href === "/" ? path === "/" || path.startsWith("/applications") : path.startsWith(n.href);
          return <Link key={n.href} href={n.href} className={"navlink" + (active ? " active" : "")} title={n.label}><Icon name={n.icon} /><span className="lbl">{n.label}</span>{n.href === "/" && needs > 0 && <span className="chip warn badge-n" title="The bot is waiting on you">{needs}</span>}</Link>;
        })}
        <div className="sidebar-foot">
          <button className="navlink btn-ghost" style={{ border: 0, background: "none", font: "inherit", cursor: "pointer", width: "100%" }} onClick={toggleTheme} title={theme === "dark" ? "Light mode" : "Dark mode"}>
            <Icon name={theme === "dark" ? "sun" : "moon"} /><span className="lbl">{theme === "dark" ? "Light mode" : "Dark mode"}</span></button>
          <div className="userbox" title={email}><Avatar name={email} /><span className="lbl">{email}</span></div>
          <button className="navlink" style={{ border: 0, background: "none", font: "inherit", cursor: "pointer", width: "100%" }}
            onClick={() => { auth.clear(); router.replace("/login"); }} title="Log out"><Icon name="logout" /><span className="lbl">Log out</span></button>
          <button className="navlink" style={{ border: 0, background: "none", font: "inherit", cursor: "pointer", width: "100%" }} onClick={toggleCompact} title={compact ? "Show names" : "Icons only"}>
            <span style={{ display: "inline-block", transform: compact ? "none" : "rotate(180deg)" }}>»</span><span className="lbl">Collapse</span></button>
        </div>
      </aside>
      <main className="content">{children}</main>
    </div>
  );
}
