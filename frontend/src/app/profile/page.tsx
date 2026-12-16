"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api, auth } from "@/lib/api";
import type { Profile, Stats } from "@/lib/types";
import Icon from "@/components/Icon";
import { Avatar, Spinner } from "@/components/ui";
import PortalLogo from "@/components/PortalLogo";

type Resume = { id: number; name: string; chars: number; is_default: boolean };
type Portal = { name: string; label: string; connected: boolean; verified: boolean; connecting: boolean; verifying?: boolean; queued?: boolean; error?: string | null };

function Row({ k, children }: { k: string; children: React.ReactNode }) {
  return <div className="row spread" style={{ padding: "8px 0", borderBottom: "1px solid var(--border)", alignItems: "flex-start", flexWrap: "nowrap" }}>
    <span className="muted" style={{ flex: "none", width: 150 }}>{k}</span><span style={{ textAlign: "right", minWidth: 0 }}>{children}</span></div>;
}
const Chips = ({ items, empty }: { items?: string[]; empty: string }) =>
  items && items.length ? <span className="row" style={{ gap: 6, justifyContent: "flex-end" }}>{items.map((i) => <span key={i} className="chip">{i}</span>)}</span> : <span className="muted">{empty}</span>;

export default function ProfilePage() {
  const [p, setP] = useState<Profile | null>(null);
  const [stats, setStats] = useState<Stats | null>(null);
  const [resumes, setResumes] = useState<Resume[]>([]);
  const [portals, setPortals] = useState<Portal[]>([]);

  useEffect(() => {
    api<Profile>("/profile").then(setP);
    api<Stats>("/stats").then(setStats);
    api<Resume[]>("/resumes").then(setResumes).catch(() => {});
    const load = () => api("/portals").then((d) => setPortals(d.portals)).catch(() => {});
    load(); const t = setInterval(load, 3000); return () => clearInterval(t);
  }, []);
  useEffect(() => {   // arriving from a "connect" prompt: scroll to the connect section
    const h = window.location.hash.slice(1);       // #connect or #connect-<portal>
    if (p && h.startsWith("connect")) {
      setFocus(h.replace("connect-", ""));
      setTimeout(() => document.getElementById(h)?.scrollIntoView({ behavior: "smooth", block: "center" }), 150);
    }
  }, [p]);
  const [focus, setFocus] = useState("");
  const reload = () => api("/portals").then((d) => setPortals(d.portals)).catch(() => {});
  if (!p) return <Spinner />;

  const by = stats?.by_status || {};
  const n = (...k: string[]) => k.reduce((a, s) => a + (by[s] || 0), 0);
  const total = n(...Object.keys(by));
  const applied = n("applied", "viewed", "interview", "offer", "rejected");
  const replies = n("viewed", "interview", "offer", "rejected");
  const rate = applied ? Math.round((n("interview", "offer") / applied) * 100) : 0;
  const complete = [p.name, p.email, p.phone, p.location, p.base_resume, p.target_roles?.length, p.locations?.length, p.links?.linkedin];
  const pct = Math.round((complete.filter(Boolean).length / complete.length) * 100);
  const missing = [!p.phone && "phone", !p.location && "location", !p.links?.linkedin && "LinkedIn link", !p.base_resume && "resume", !p.target_roles?.length && "target roles"].filter(Boolean);

  return (
    <>
      <div className="card" style={{ marginBottom: 16 }}>
        <div className="row spread" style={{ alignItems: "flex-start" }}>
          <div className="row" style={{ gap: 18, flexWrap: "nowrap" }}>
            <Avatar name={p.name || p.email} large />
            <div>
              <h1>{p.name || "Your name"}</h1>
              <div className="row small" style={{ gap: 14, marginTop: 6, color: "var(--text-2)" }}>
                <span>✉ {p.email || "no email"}</span><span>☎ {p.phone || "no phone"}</span><span>📍 {p.location || "no location"}</span></div>
              <div className="row" style={{ gap: 8, marginTop: 8 }}>
                {p.links?.linkedin && <a className="chip" href={p.links.linkedin} target="_blank" rel="noreferrer">LinkedIn ↗</a>}
                {p.links?.github && <a className="chip" href={p.links.github} target="_blank" rel="noreferrer">GitHub ↗</a>}
                {!p.links?.linkedin && !p.links?.github && <span className="muted small">No profile links added</span>}</div>
            </div>
          </div>
          <div className="row"><Link className="btn btn-primary" href="/settings"><Icon name="settings" size={15} />Edit profile</Link></div>
        </div>
        <div style={{ marginTop: 16 }}>
          <div className="row spread small" style={{ marginBottom: 4 }}><span>Profile completeness</span><b>{pct}%</b></div>
          <div style={{ height: 8, borderRadius: 99, background: "var(--surface-2)" }}><div style={{ height: 8, borderRadius: 99, width: pct + "%", background: "linear-gradient(90deg,#6366f1,#8b5cf6)" }} /></div>
          {missing.length > 0 && <p className="help">Add your {missing.join(", ")} to reach 100%.</p>}
        </div>
      </div>

      <div className="stats">
        <div className="card stat"><div className="ico g1"><Icon name="jobs" /></div><div><b>{total}</b><span>Applications tracked</span></div></div>
        <div className="card stat"><div className="ico g3"><Icon name="send" /></div><div><b>{applied}</b><span>Applied</span></div></div>
        <div className="card stat"><div className="ico g2"><Icon name="clock" /></div><div><b>{replies}</b><span>Got a response</span></div></div>
        <div className="card stat"><div className="ico g4"><Icon name="star" /></div><div><b>{rate}%</b><span>Interview / offer rate</span></div></div>
      </div>

      <div className="grid2">
        <div className="stack">
          <div className="card"><h2>Job preferences</h2>
            <Row k="Target roles"><Chips items={p.target_roles} empty="none set" /></Row>
            <Row k="Locations"><Chips items={p.locations} empty="anywhere" /></Row>
            <Row k="Skip titles containing"><Chips items={p.exclude_keywords} empty="none" /></Row>
            <Row k="Company career pages"><Chips items={(p.companies || []).map((c) => c.ats + ":" + c.slug)} empty="none" /></Row>
            <Row k="Minimum match">{p.min_score}%</Row>
            <Row k="Searches">{p.scheduler_on ? `every ${p.schedule_minutes} min, up to ${p.max_per_run} per run` : "off"}</Row>
            <Row k="Apply mode">{p.apply_mode === "auto" ? "Automatic" : "I approve each one"}{p.dry_run ? " · dry run (nothing is sent)" : " · live"}</Row>
          </div>
          <div className="card"><h2>Resumes ({resumes.length})</h2>
            {resumes.map((r) => (
              <Row k={r.name}>{r.is_default && <span className="chip ok">default</span>} <span className="muted small">{r.chars.toLocaleString()} characters</span></Row>))}
            {!resumes.length && <p className="muted small">No resume yet.</p>}
            <p className="help"><Link href="/settings">Manage resumes</Link></p>
          </div>
        </div>

        <div className="stack">
          <div className="card" id="connect" style={{ borderColor: portals.some((q) => !q.connected) ? "var(--amber)" : undefined }}>
            <div className="row spread"><h2 style={{ margin: 0 }}>Connect your job portals</h2>
              <div className="row" style={{ gap: 6 }}>
                <button className="btn btn-sm btn-primary" disabled={portals.every((q) => q.connected) || portals.some((q) => q.connecting)}
                  onClick={() => api("/portals/connect-all", { method: "POST" }).then(reload)}>Connect all</button>
                <button className="btn btn-sm" onClick={() => api("/portals/verify", { method: "POST" }).then(reload)}>Re-check</button></div></div>
            <p className="help" style={{ marginTop: 4 }}>Click Connect, log in yourself in the window that opens, then close it. I then check that you are really logged in. I never see your password.</p>
            {portals.map((q) => (
              <div className="row spread" key={q.name} id={"connect-" + q.name} style={{ padding: "8px 0", borderTop: "1px solid var(--border)", flexWrap: "nowrap", scrollMarginTop: 80,
                background: focus === q.name ? "var(--primary-soft)" : undefined, borderRadius: 6 }}>
                <div className="row" style={{ minWidth: 0, flexWrap: "nowrap", gap: 12 }}><PortalLogo name={q.name} label={q.label} size={34} /><div style={{ minWidth: 0 }}><b>{q.label}</b>{" "}
                  {q.connecting ? <span className="chip warn">waiting for you to log in…</span> : q.verifying ? <span className="chip warn">checking login…</span>
                    : q.queued ? <span className="chip">next in line</span>
                    : q.connected ? <span className={"chip " + (q.verified ? "ok" : "warn")}>{q.verified ? "connected" : "connected, not confirmed"}</span> : <span className="chip">not connected</span>}
                  {q.error && <div className="small" style={{ color: "var(--red)", marginTop: 2 }}>{q.error}</div>}</div></div>
                <div className="row" style={{ gap: 6, flex: "none" }}>
                  <button className="btn btn-sm" disabled={q.connecting} onClick={() => api(`/portals/${q.name}/connect`, { method: "POST" }).then(reload)}>{q.connected ? "Reconnect" : "Connect"}</button>
                  {q.connected && <button className="btn btn-sm btn-danger" onClick={() => api(`/portals/${q.name}/disconnect`, { method: "POST" }).then(reload)}>Disconnect</button>}</div>
              </div>))}
          </div>
          <div className="card"><h2>Other accounts</h2>
            <Row k="Email tracking">{p.imap_user ? <span className="chip ok">{p.imap_user}</span> : <span className="chip">not set up · <Link href="/settings">set up</Link></span>}</Row>
            <Row k="AI tailoring">{p.llm ? <span className="chip ok">{p.llm}</span> : <span className="chip warn">basic only</span>}</Row>
          </div>
          <div className="card"><h2>Saved screening answers ({(p.answers || []).filter((a) => a.value).length})</h2>
            {(p.answers || []).filter((a) => a.value).slice(0, 8).map((a, i) => <Row key={i} k={a.match.slice(0, 40)}>{a.value}</Row>)}
            {!(p.answers || []).some((a) => a.value) && <p className="muted small">None yet. They are saved the first time an employer asks.</p>}
          </div>
          <div className="card"><h2>Account</h2>
            <Row k="Login email">{auth.email()}</Row>
            <Row k="Your data">Stored locally on this computer</Row>
            <div className="row" style={{ marginTop: 12 }}>
              <button className="btn" onClick={async () => {
                const res = await fetch("/api/export", { headers: { Authorization: "Bearer " + auth.token() } });
                const a = document.createElement("a"); a.href = URL.createObjectURL(await res.blob()); a.download = "job-portal-data.json"; a.click(); }}>
                <Icon name="download" size={15} />Export my data</button>
              <button className="btn btn-danger" onClick={() => { auth.clear(); window.location.href = "/login"; }}><Icon name="logout" size={15} />Log out</button></div>
          </div>
        </div>
      </div>
    </>
  );
}
