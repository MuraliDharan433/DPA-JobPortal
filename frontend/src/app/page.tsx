"use client";
import { useEffect, useState, useCallback } from "react";
import { api, COLUMNS, STATUS_LABEL } from "@/lib/api";
import type { Application, Stats, Profile } from "@/lib/types";
import ApplicationCard from "@/components/ApplicationCard";
import BotNeeds from "@/components/BotNeeds";
import Icon from "@/components/Icon";
import { Spinner } from "@/components/ui";
import { AreaChart, Bars, Donut, STATUS_COLOR } from "@/components/charts";
import { EmptyArt, HeroArt } from "@/components/art";

function greeting() { const h = new Date().getHours(); return h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening"; }

export default function Board() {
  const [apps, setApps] = useState<Application[] | null>(null);
  const [stats, setStats] = useState<Stats | null>(null);
  const [name, setName] = useState("");
  const [busy, setBusy] = useState("");
  const [toast, setToast] = useState("");
  const [link, setLink] = useState("");

  const load = useCallback(async () => {
    const [a, s] = await Promise.all([api("/applications"), api("/stats")]);
    setApps(a); setStats(s);
  }, []);
  useEffect(() => {
    load(); api<Profile>("/profile").then((p) => setName((p.name || "").split(" ")[0]));
    const t = setInterval(load, 15000); return () => clearInterval(t);
  }, [load]);

  async function search() {
    setBusy("discover");
    try {
      await api("/run/discover", { method: "POST" });
      setToast("Searching for jobs… new matches will appear on the board.");
      // The search runs in the background on the server; poll until it finishes.
      for (let i = 0; i < 120; i++) {
        await new Promise((r) => setTimeout(r, 3000));
        await load();
        if (!(await api("/run/status")).running) break;
      }
      const logs = await api("/logs");
      setToast(logs[0]?.message || "Search finished.");
    } catch (e: any) { setToast("Error: " + e.message); }
    setBusy("");
  }
  async function syncMail() {
    setBusy("mail");
    try { const r = await api("/run/mail", { method: "POST" }); setToast(r.skipped ? "Add your email details in Settings first." : "Email sync finished."); await load(); }
    catch (e: any) { setToast("Error: " + e.message); }
    setBusy("");
  }
  async function addLink() {
    if (!link) return;
    setBusy("link");
    try { const r = await api("/jobs/add-link", { method: "POST", body: { url: link } }); setLink(""); setToast(r.duplicate ? r.message : "Job added to your board"); await load(); }
    catch (e: any) { setToast("Error: " + e.message); }
    setBusy("");
  }

  const by = stats?.by_status || {};
  const n = (...k: string[]) => k.reduce((a, s) => a + (by[s] || 0), 0);
  const total = n(...Object.keys(by));
  const donut = ["found", "ready", "applied", "viewed", "interview", "offer", "rejected", "failed"]
    .map((s) => ({ label: STATUS_LABEL[s as keyof typeof STATUS_LABEL], value: s === "found" ? n("found", "tailored") : n(s), color: STATUS_COLOR[s] }));
  const sources = Object.entries(stats?.by_source || {}).map(([label, value]) => ({ label, value })).sort((a, b) => b.value - a.value).slice(0, 6);
  const days = (stats?.daily || []).map((d) => ({ label: new Date(d.date).toLocaleDateString(undefined, { month: "short", day: "numeric" }), value: d.count }));
  const next = stats?.next_runs?.pipeline;

  return (
    <>
      <section className="hero">
        <h1>{greeting()}{name ? ", " + name : ""} 👋</h1>
        <p>{apps ? `You are tracking ${total} application${total === 1 ? "" : "s"}. ${n("ready")} waiting for your approval.${apps.filter((x) => x.pending_questions?.length).length ? ` ${apps.filter((x) => x.pending_questions?.length).length} need your answers.` : ""}` : "Loading your applications…"}
          {next && <> Next automatic search: <b>{new Date(next).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}</b>.</>}</p>
        <div className="actions">
          <button className="btn btn-white" disabled={!!busy} onClick={search}>
            <Icon name="play" size={15} />{busy === "discover" ? "Searching…" : "Find jobs now"}</button>
          <button className="btn btn-glass" disabled={!!busy} onClick={syncMail}>
            <Icon name="mail" size={15} />{busy === "mail" ? "Syncing…" : "Sync email status"}</button>
        </div>
        <HeroArt />
      </section>

      <BotNeeds onToast={setToast} />

      <div className="stats">
        <div className="card stat"><div className="ico g1"><Icon name="jobs" /></div><div><b>{total}</b><span>Applications tracked</span></div></div>
        <div className="card stat"><div className="ico g2"><Icon name="clock" /></div><div><b>{n("ready")}</b><span>Awaiting your approval</span></div></div>
        <div className="card stat"><div className="ico g3"><Icon name="send" /></div><div><b>{n("applied", "viewed", "interview")}</b><span>Applied &amp; in progress</span></div></div>
        <div className="card stat"><div className="ico g4"><Icon name="star" /></div><div><b>{n("offer")}</b><span>Offers</span></div></div>
      </div>

      <div className="charts">
        <div className="card"><div className="chart-title"><h2>New applications, last 14 days</h2><span className="muted small">{stats?.total_jobs ?? 0} jobs seen</span></div>
          <AreaChart points={days.length ? days : [{ label: "", value: 0 }, { label: "", value: 0 }]} /></div>
        <div className="card"><div className="chart-title"><h2>Pipeline</h2></div><Donut data={donut} center={String(total)} sub="total" /></div>
        <div className="card"><div className="chart-title"><h2>Top sources</h2></div><Bars data={sources} /></div>
      </div>

      <div className="toolbar">
        <div className="input-icon" style={{ flex: "1 1 340px", maxWidth: 560 }}>
          <Icon name="link" size={16} />
          <input placeholder="Paste a job link (LinkedIn, Naukri, Indeed or a career page)…" value={link}
            onChange={(e) => setLink(e.target.value)} onKeyDown={(e) => e.key === "Enter" && addLink()} />
        </div>
        <button className="btn btn-primary" disabled={!!busy || !link} onClick={addLink}>{busy === "link" ? "Adding…" : "Add job"}</button>
      </div>

      <details className="small muted" style={{ marginBottom: 12 }}>
        <summary style={{ cursor: "pointer" }}>What do the numbers and tags on the cards mean?</summary>
        <div style={{ marginTop: 6, lineHeight: 1.7 }}>
          <b>% match</b>: how well the job fits you (job title vs your target roles, plus your resume’s skills vs the job’s key skills). Higher means a better fit, and only jobs above your minimum are kept.<br />
          <b>Source tag</b>: where the job was found (career page, job board, portal search, or saved by you).<br />
          <b>auto-apply</b>: the bot can submit this one itself. <b>needs your answer</b>: the form has a question only you can answer.<br />
          <b>Columns</b>: Found → Ready to apply → Applied → Viewed → Interview → Offer (or Rejected). Email replies move them automatically.
        </div>
      </details>
      {!apps ? <Spinner /> : total === 0 ? (
        <div className="card empty"><EmptyArt /><h2>No applications yet</h2>
          <p style={{ maxWidth: 440, margin: "0 auto 16px" }}>Add your resume and target roles in Settings, then press “Find jobs now”. You can also paste any job link above or use the Chrome extension.</p>
          <a className="btn btn-primary" href="/settings">Set up your profile</a></div>
      ) : (
        <div className="board">
          {COLUMNS.map((c) => {
            const items = apps.filter((a) => a.status === c || (c === "found" && a.status === "tailored"));
            return (
              <div className="col" key={c}>
                <div className="col-head"><span><i className="dot" style={{ background: STATUS_COLOR[c] }} />{STATUS_LABEL[c]}</span><span className="n">{items.length}</span></div>
                {items.map((a) => <ApplicationCard key={a.id} a={a} />)}
                {!items.length && <div className="none">Nothing here</div>}
              </div>
            );
          })}
        </div>
      )}
      {toast && <div className="toast" onClick={() => setToast("")}>{toast}</div>}
    </>
  );
}
