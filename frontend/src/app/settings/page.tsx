"use client";
import { useEffect, useState } from "react";
import { api, auth } from "@/lib/api";
import type { Profile } from "@/lib/types";
import Icon from "@/components/Icon";
import { Spinner } from "@/components/ui";
import LocationPicker from "@/components/LocationPicker";
import PortalLogo from "@/components/PortalLogo";

const list = (v: string[]) => (v || []).join(", ");
const parse = (s: string) => s.split(",").map((x) => x.trim()).filter(Boolean);
const SOURCES = ["remoteok", "remotive", "arbeitnow", "adzuna"];

function Section({ title, desc, children }: { title: string; desc?: string; children: React.ReactNode }) {
  return <div className="card"><h2 style={{ marginBottom: 2 }}>{title}</h2>{desc && <p className="help" style={{ marginTop: 0, marginBottom: 14 }}>{desc}</p>}{children}</div>;
}

export default function Settings() {
  const [p, setP] = useState<Profile | null>(null);
  const [roles, setRoles] = useState(""); const [locs, setLocs] = useState("");
  const [excl, setExcl] = useState(""); const [comps, setComps] = useState("");
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const [warns, setWarns] = useState<string[]>([]);
  const [resumes, setResumes] = useState<{ id: number; name: string; chars: number; is_default: boolean; warnings: string[] }[]>([]);
  const [newName, setNewName] = useState("");
  const [portals, setPortals] = useState<{ name: string; label: string; connected: boolean; verified: boolean; connecting: boolean; verifying?: boolean; queued?: boolean; error?: string | null }[]>([]);
  const loadPortals = () => api("/portals").then((d) => setPortals(d.portals)).catch(() => {});
  useEffect(() => { loadPortals(); const t = setInterval(loadPortals, 3000); return () => clearInterval(t); }, []);
  const loadResumes = () => api("/resumes").then(setResumes).catch(() => {});

  useEffect(() => { api("/profile").then((d: Profile) => {
    setP(d); setRoles(list(d.target_roles)); setLocs(list(d.locations)); setExcl(list(d.exclude_keywords));
    setComps((d.companies || []).map((c) => c.ats + ":" + c.slug).join(", ")); loadResumes(); }); }, []);
  if (!p) return <Spinner />;
  const f = (k: keyof Profile) => (e: any) => setP({ ...p, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });
  const num = (k: keyof Profile) => (e: any) => setP({ ...p, [k]: Number(e.target.value) });

  async function save() {
    setErr(""); setWarns([]);
    const companies = parse(comps).map((s) => { const [ats, slug] = s.split(":"); return { ats: ats.trim(), slug: (slug || "").trim() }; }).filter((c) => c.slug);
    try {
      const r = await api("/profile", { method: "PUT", body: { ...p, target_roles: parse(roles), locations: p!.locations || [], exclude_keywords: parse(excl), companies,
        answers: (p!.answers || []).filter((a) => a.match.trim() || a.value.trim()) } });
      setWarns(r.warnings || []); setMsg("Saved"); setTimeout(() => setMsg(""), 2500); loadResumes();
    } catch (e: any) { setErr(e.message); window.scrollTo({ top: 0, behavior: "smooth" }); }
  }
  async function upload(e: any) {
    setErr(""); const fd = new FormData(); fd.append("file", e.target.files[0]);
    try {
      const r = await api("/profile/resume", { method: "POST", body: fd });
      setP({ ...p!, base_resume: r.text }); setWarns(r.warnings || []); setMsg("Resume read (" + r.chars + " characters) and saved as your default."); loadResumes();
    } catch (e: any) { setErr(e.message); }
    e.target.value = "";
  }
  async function addResume(e: any) {
    setErr(""); const fd = new FormData(); fd.append("file", e.target.files[0]); fd.append("name", newName);
    try { const r = await api("/resumes", { method: "POST", body: fd }); setNewName(""); setWarns(r.warnings || []); setMsg("Resume added"); loadResumes(); }
    catch (e: any) { setErr(e.message); }
    e.target.value = "";
  }
  async function exportData() {
    const res = await fetch("/api/export", { headers: { Authorization: "Bearer " + auth.token() } });
    const url = URL.createObjectURL(await res.blob());
    const a = document.createElement("a"); a.href = url; a.download = "job-portal-data.json"; a.click();
  }
  const toggleSrc = (s: string) => setP({ ...p, sources: p.sources.includes(s) ? p.sources.filter((x) => x !== s) : [...p.sources, s] });
  const L = ({ children }: { children: React.ReactNode }) => <label className="f">{children}</label>;

  return (
    <>
      <div className="page-head"><div><h1>Settings</h1><p className="sub">Tell the automation who you are and what to look for</p></div>
        <div className="row">{msg && <span className="chip ok">{msg}</span>}
          <span className={"chip " + (p.llm ? "ok" : "warn")}><Icon name="sparkle" size={12} /> {p.llm ? "AI: " + p.llm : "Basic tailoring (no AI key)"}</span>
          <button className="btn" onClick={exportData}><Icon name="download" size={15} />Export my data</button>
          <button className="btn btn-primary" onClick={save}><Icon name="check" size={15} />Save changes</button></div></div>
      {err && <div className="alert err" style={{ marginBottom: 14 }}>{err}</div>}
      {warns.length > 0 && <div className="alert" style={{ marginBottom: 14, borderColor: "var(--amber)" }}>{warns.map((w) => <div key={w}>⚠ {w}</div>)}</div>}
      <div className="grid2">
        <div className="stack">
          <Section title="Profile" desc="Used to fill application forms.">
            <L>Full name</L><input value={p.name} onChange={f("name")} />
            <div className="grid2"><div><L>Email</L><input value={p.email} onChange={f("email")} /></div><div><L>Phone</L><input value={p.phone} onChange={f("phone")} /></div></div>
            <L>Location</L><input value={p.location} onChange={f("location")} />
            <div className="grid2"><div><L>LinkedIn URL</L><input value={p.links?.linkedin || ""} onChange={(e) => setP({ ...p, links: { ...p.links, linkedin: e.target.value } })} /></div>
              <div><L>GitHub URL</L><input value={p.links?.github || ""} onChange={(e) => setP({ ...p, links: { ...p.links, github: e.target.value } })} /></div></div>
          </Section>
          <Section title="Resume library" desc="Keep one resume per role (name them, e.g. “QA Automation”, “Backend”). For each job the app picks the best-fitting resume, then tailors it. Identical resumes are rejected.">
            {resumes.map((r) => (
              <div className="row spread" key={r.id} style={{ padding: "8px 0", borderBottom: "1px solid var(--border)" }}>
                <div><b>{r.name}</b> {r.is_default && <span className="chip ok">default</span>}
                  <div className="muted small">{r.chars.toLocaleString()} characters{r.warnings.length ? " · ⚠ " + r.warnings[0] : ""}</div></div>
                <div className="row" style={{ gap: 6 }}>
                  {!r.is_default && <button className="btn btn-sm" onClick={() => api("/resumes/" + r.id, { method: "PATCH", body: { is_default: true } }).then(() => { loadResumes(); api("/profile").then(setP); }).catch((e) => setErr(e.message))}>Make default</button>}
                  <button className="btn btn-sm btn-danger" onClick={() => confirm("Delete this resume?") && api("/resumes/" + r.id, { method: "DELETE" }).then(loadResumes).catch((e) => setErr(e.message))}>Delete</button></div>
              </div>))}
            {!resumes.length && <p className="muted small">No resumes yet.</p>}
            <label className="f">Add another resume</label>
            <div className="row" style={{ flexWrap: "nowrap" }}><input placeholder="Name, e.g. QA Automation" value={newName} onChange={(e) => setNewName(e.target.value)} />
              <input type="file" accept=".pdf,.docx,.txt,.md" onChange={addResume} /></div>
          </Section>
          <Section title="Default resume text" desc="Upload a PDF, DOCX or text file, or edit below. Use “# Name”, “## Section” and “- bullet” lines. AI only rewrites facts found here.">
            <input type="file" accept=".pdf,.docx,.txt,.md" onChange={upload} />
            <textarea style={{ minHeight: 300, marginTop: 10 }} value={p.base_resume} onChange={f("base_resume")} />
          </Section>
        </div>
        <div className="stack">
          <Section title="What to search for">
            <L>Target roles (comma separated)</L><input value={roles} onChange={(e) => setRoles(e.target.value)} placeholder="Python Developer, Backend Engineer" />
            <L>Where do you want to work?</L>
            <LocationPicker value={p.locations || []} onChange={(v) => setP({ ...p, locations: v })} />
            <p className="help">Only jobs in these places are kept and applied to. Pick “Remote” for remote work; remote jobs limited to another country (e.g. “Remote – USA”) are skipped unless you pick that country.</p>
            <label className="check"><input type="checkbox" checked={!!p.include_unknown_location} onChange={f("include_unknown_location")} />Also keep jobs that don’t list a location</label>
            <L>Skip titles containing</L><input value={excl} onChange={(e) => setExcl(e.target.value)} placeholder="intern, director" />
            <L>Company career pages</L><input value={comps} onChange={(e) => setComps(e.target.value)} placeholder="greenhouse:gitlab, lever:netflix, ashby:ramp" />
            <p className="help">Format is <code>ats:slug</code>, taken from the company’s jobs URL.</p>
            <L>Job boards</L>
            <div className="row" style={{ gap: 16 }}>{SOURCES.map((s) => <label key={s} className="check" style={{ margin: 0 }}><input type="checkbox" checked={p.sources.includes(s)} onChange={() => toggleSrc(s)} />{s}</label>)}</div>
            {p.sources.includes("adzuna") && <div className="grid3"><div><L>Adzuna app id</L><input value={p.adzuna_id} onChange={f("adzuna_id")} /></div>
              <div><L>Adzuna key</L><input value={p.adzuna_key} onChange={f("adzuna_key")} /></div><div><L>Country</L><input value={p.adzuna_country} onChange={f("adzuna_country")} /></div></div>}
          </Section>
          <Section title="Job portals: LinkedIn, Naukri, Indeed" desc="The bot searches these for your roles and places, then applies by itself, with no links to paste. Click Connect, log in yourself in the window that opens, and close it. The app never sees your password.">
            <div className="row" style={{ marginBottom: 6 }}>
              <button className="btn btn-primary btn-sm" disabled={portals.every((q) => q.connected) || portals.some((q) => q.connecting)}
                onClick={() => api("/portals/connect-all", { method: "POST" }).then(loadPortals).catch((e) => setErr(e.message))}>Connect all portals</button>
              <button className="btn btn-sm" onClick={() => api("/portals/verify", { method: "POST" }).then(loadPortals)}>Re-check connections</button>
              <span className="muted small">Connect opens each login window in turn. After you close one, I check that you are really logged in.</span></div>
            {portals.map((q) => (
              <div className="row spread" key={q.name} style={{ padding: "8px 0", borderBottom: "1px solid var(--border)" }}>
                <div className="row" style={{ flexWrap: "nowrap", gap: 10 }}><PortalLogo name={q.name} label={q.label} size={28} /><div><b>{q.label}</b> {q.connecting ? <span className="chip warn">waiting for you to log in…</span> : q.verifying ? <span className="chip warn">checking login…</span> : q.queued ? <span className="chip">next in line</span>
                  : q.connected ? <span className="chip ok">connected{q.verified ? "" : " (unverified)"}</span> : <span className="chip">not connected</span>}
                  {q.error && <div className="small" style={{ color: "var(--red)", marginTop: 2 }}>{q.error}</div>}</div></div>
                <div className="row" style={{ gap: 6 }}>
                  <button className="btn btn-sm" disabled={q.connecting} onClick={() => api(`/portals/${q.name}/connect`, { method: "POST" }).then(loadPortals).catch((e) => setErr(e.message))}>{q.connected ? "Reconnect" : "Connect"}</button>
                  {q.connected && <button className="btn btn-sm btn-danger" onClick={() => api(`/portals/${q.name}/disconnect`, { method: "POST" }).then(loadPortals)}>Disconnect</button>}</div>
              </div>))}
            <label className="check"><input type="checkbox" checked={p.portal_search !== false} onChange={f("portal_search")} />Search connected portals automatically</label>
            <p className="help">A login window opens on the computer running this app. Risks: these sites’ terms forbid automation and may restrict your account. The bot is capped at 15 applications a day, pauses like a person, and stops at any CAPTCHA or security check. Keep “Dry run” on until you have watched it fill forms correctly.</p>
          </Section>
          <Section title="Automation" desc="Runs in the background while the backend is running.">
            <label className="check" style={{ marginTop: 0 }}><input type="checkbox" checked={p.scheduler_on} onChange={f("scheduler_on")} />Search for jobs automatically</label>
            <div className="grid3"><div><L>Every (minutes)</L><input type="number" value={p.schedule_minutes} onChange={num("schedule_minutes")} /></div>
              <div><L>Minimum match %</L><input type="number" value={p.min_score} onChange={num("min_score")} /></div>
              <div><L>Max per run</L><input type="number" value={p.max_per_run} onChange={num("max_per_run")} /></div></div>
            <L>Apply mode</L>
            <select value={p.apply_mode} onChange={f("apply_mode")}><option value="review">Review: I approve each application</option>
              <option value="auto">Auto: submit Greenhouse / Lever applications</option></select>
            <label className="check"><input type="checkbox" checked={p.dry_run} onChange={f("dry_run")} />Dry run: fill forms but don’t submit (recommended at first)</label>
          </Section>
          <Section title="Screening answers" desc="Employers ask required questions (work authorisation, sponsorship, notice period…). Add the text that appears in the question and your answer. Auto-apply fills matching questions; any question without a saved answer stops the application and is listed for you.">
            {(p.answers || []).map((a, i) => (
              <div className="row" key={i} style={{ flexWrap: "nowrap", marginBottom: 8 }}>
                <input placeholder="Question contains…" value={a.match} onChange={(e) => setP({ ...p, answers: p.answers.map((x, j) => j === i ? { ...x, match: e.target.value } : x) })} />
                <input placeholder="Your answer" value={a.value} onChange={(e) => setP({ ...p, answers: p.answers.map((x, j) => j === i ? { ...x, value: e.target.value } : x) })} />
                <button className="btn btn-ghost btn-danger btn-sm" onClick={() => setP({ ...p, answers: p.answers.filter((_, j) => j !== i) })}>✕</button>
              </div>))}
            <div className="row">
              <button className="btn btn-sm" onClick={() => setP({ ...p, answers: [...(p.answers || []), { match: "", value: "" }] })}>+ Add answer</button>
              <button className="btn btn-sm" onClick={() => setP({ ...p, answers: [...(p.answers || []), ...["authorized to work", "sponsorship", "notice period", "expected salary", "currently located", "relocate", "worked for", "family members"].filter((m) => !(p.answers || []).some((a) => a.match === m)).map((m) => ({ match: m, value: "" }))] })}>Add common questions</button>
            </div>
            <p className="help">Examples: “authorized to work” → Yes · “sponsorship” → No. Only add answers that are true for you; blank rows are ignored.</p>
          </Section>
          <Section title="Email status tracking" desc="Use a Gmail app password. Reads recent mail to update statuses and import job alerts. Stored only in your local database.">
            <div className="grid3"><div><L>IMAP host</L><input value={p.imap_host} onChange={f("imap_host")} /></div>
              <div><L>Email</L><input value={p.imap_user} onChange={f("imap_user")} /></div>
              <div><L>App password</L><input type="password" value={p.imap_password} onChange={f("imap_password")} /></div></div>
          </Section>
        </div>
      </div>
    </>
  );
}
