"use client";
import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { api, openResume, STATUS_LABEL } from "@/lib/api";
import type { Application } from "@/lib/types";
import Icon from "@/components/Icon";
import { Avatar, Score, Spinner, StatusPill } from "@/components/ui";

type Tab = "resume" | "cover" | "desc";

export default function Detail() {
  const { id } = useParams();
  const router = useRouter();
  const [a, setA] = useState<Application | null>(null);
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState<{ t: string; ok: boolean } | null>(null);
  const [tab, setTab] = useState<Tab>("resume");
  const [resume, setResume] = useState("");
  const [cover, setCover] = useState("");
  const [desc, setDesc] = useState("");
  const [notes, setNotes] = useState("");
  const [qa, setQa] = useState<Record<string, string>>({});

  const set = (d: Application) => { setA(d); setResume(d.resume_text || ""); setCover(d.cover_letter || ""); setDesc(d.description || ""); setNotes(d.notes || ""); };
  useEffect(() => { api("/applications/" + id).then(set); }, [id]);

  async function act(name: string, fn: () => Promise<void>) {
    setBusy(name); setMsg(null);
    try { await fn(); } catch (e: any) { setMsg({ t: e.message, ok: false }); }
    setBusy("");
  }
  const patch = (body: any) => api<Application>("/applications/" + id, { method: "PATCH", body }).then(set);
  if (!a) return <Spinner />;
  const j = a.job;

  return (
    <>
      <a href="/" className="btn btn-ghost btn-sm" style={{ marginBottom: 12 }}><Icon name="back" size={15} />Back to board</a>
      <div className="card" style={{ marginBottom: 16 }}>
        <div className="row spread" style={{ alignItems: "flex-start" }}>
          <div className="row" style={{ gap: 16, flexWrap: "nowrap" }}>
            <Avatar name={j.company || j.title} large />
            <div><h1>{j.title}</h1>
              <div className="row small" style={{ marginTop: 6, gap: 8 }}>
                <span style={{ color: "var(--text-2)" }}>{j.company || "Company not listed"}{j.location ? " · " + j.location : ""}</span>
                <StatusPill status={a.status} /><Score value={j.score} /><span className="chip">{j.source.split(":")[0]}</span>
                {j.url && <a href={j.url} target="_blank" rel="noreferrer">Open job page <Icon name="external" size={12} /></a>}</div></div>
          </div>
          <div className="row">
            {a.auto_supported
              ? <button className="btn btn-primary" disabled={!!busy || a.applying || !a.has_resume} onClick={() => act("approve", async () => {
                  await api(`/applications/${id}/approve`, { method: "POST" });
                  setMsg({ t: "Applying… this can take a minute. You can leave this page.", ok: true });
                  for (let i = 0; i < 100; i++) {   // runs on the server; poll until it finishes
                    await new Promise((r) => setTimeout(r, 3000));
                    const d = await api<Application>("/applications/" + id);
                    if (!d.applying) { set(d); setMsg({ t: d.events?.[d.events.length - 1]?.message || "Done", ok: !d.last_error }); break; }
                  }
                })}>
                  <Icon name="send" size={15} />{busy === "approve" || a.applying ? "Applying…" : "Approve & auto-apply"}</button>
              : j.url && <a className="btn btn-primary" href={j.url} target="_blank" rel="noreferrer"><Icon name="external" size={15} />Apply on site</a>}
            <button className="btn btn-green" disabled={!!busy} onClick={() => act("applied", async () => set(await api(`/applications/${id}/mark-applied`, { method: "POST" })))}>
              <Icon name="check" size={15} />Mark applied</button>
          </div>
        </div>
      </div>
      {!!a.pending_questions?.length && (
        <div className="card" style={{ marginBottom: 16, borderColor: "var(--amber)" }}>
          <h2>Action needed: {a.pending_questions.length} question{a.pending_questions.length > 1 ? "s" : ""} from the employer</h2>
          <p className="help" style={{ marginTop: 0, marginBottom: 12 }}>The application form asks these and I won’t guess. Answer truthfully; for dropdown questions type the option, e.g. Yes or No. Your answers are saved in Settings and reused next time.</p>
          {a.pending_questions.map((q) => (
            <div key={q}><label className="f">{q}</label>
              <input value={qa[q] || ""} onChange={(e) => setQa({ ...qa, [q]: e.target.value })} /></div>))}
          <button className="btn btn-primary" style={{ marginTop: 14 }} disabled={!!busy || a.applying || a.pending_questions.some((q) => !(qa[q] || "").trim())}
            onClick={() => act("answers", async () => {
              await api(`/applications/${id}/answers`, { method: "POST", body: { answers: a.pending_questions!.map((q) => ({ question: q, value: qa[q] })) } });
              setMsg({ t: "Answers saved. Applying…", ok: true });
              for (let i = 0; i < 100; i++) {
                await new Promise((r) => setTimeout(r, 3000));
                const d = await api<Application>("/applications/" + id);
                if (!d.applying) { set(d); setQa({}); setMsg({ t: d.events?.[d.events.length - 1]?.message || "Done", ok: !d.last_error }); break; }
              }
            })}>{busy === "answers" || a.applying ? "Applying…" : "Save answers & apply"}</button>
        </div>)}
      {a.last_error && <div className="alert err" style={{ marginBottom: 12 }}>{a.last_error}</div>}
      {msg && <div className={"alert " + (msg.ok ? "ok" : "err")} style={{ marginBottom: 12 }}>{msg.t}</div>}

      <div className="grid2" style={{ gridTemplateColumns: "minmax(0,1.6fr) minmax(0,1fr)", alignItems: "start" }}>
        <div className="card">
          <div className="tabs">
            {([["resume", "Tailored resume"], ["cover", "Cover letter"], ["desc", "Job description"]] as [Tab, string][]).map(([k, l]) =>
              <button key={k} className={"tab" + (tab === k ? " active" : "")} onClick={() => setTab(k)}>{l}</button>)}
          </div>
          {tab === "resume" && <textarea style={{ minHeight: 420 }} value={resume} onChange={(e) => setResume(e.target.value)} />}
          {tab === "cover" && <textarea style={{ minHeight: 420 }} value={cover} onChange={(e) => setCover(e.target.value)} />}
          {tab === "desc" && <textarea style={{ minHeight: 420 }} value={desc} onChange={(e) => setDesc(e.target.value)}
            placeholder="Paste the job description here (needed for LinkedIn / Naukri / Indeed jobs), save, then re-tailor." />}
          <div className="row" style={{ marginTop: 12 }}>
            {tab !== "desc"
              ? <button className="btn" disabled={!!busy} onClick={() => act("save", () => patch({ resume_text: resume, cover_letter: cover }))}>Save &amp; rebuild PDF</button>
              : <button className="btn" disabled={!!busy} onClick={() => act("desc", () => patch({ description: desc }))}>Save description</button>}
            <button className="btn" disabled={!!busy} onClick={() => act("tailor", async () => set(await api(`/applications/${id}/tailor`, { method: "POST" })))}>
              <Icon name="sparkle" size={15} />{busy === "tailor" ? "Tailoring…" : "Re-tailor with AI"}</button>
            {a.has_resume && <button className="btn" onClick={() => openResume(a.id).catch((e) => setMsg({ t: e.message, ok: false }))}><Icon name="download" size={15} />Resume PDF</button>}
          </div>
        </div>

        <div className="stack">
          <div className="card"><h2>Status</h2>
            <select value={a.status} onChange={(e) => act("st", () => patch({ status: e.target.value }))}>
              {Object.entries(STATUS_LABEL).map(([s, l]) => <option key={s} value={s}>{l}</option>)}</select>
            <h2 style={{ marginTop: 16 }}>Notes</h2>
            <textarea style={{ minHeight: 80, fontFamily: "inherit", fontSize: 14 }} value={notes} placeholder="Recruiter name, salary, follow-up date…"
              onChange={(e) => setNotes(e.target.value)} onBlur={() => api("/applications/" + id, { method: "PATCH", body: { notes } })} />
          </div>
          <div className="card"><h2>Keyword match</h2>
            <div className="row" style={{ gap: 6 }}>
              {(a.matched || []).map((m) => <span key={m} className="chip ok">{m}</span>)}
              {(a.missing || []).map((m) => <span key={m} className="chip warn">{m}</span>)}
              {!a.matched?.length && !a.missing?.length && <span className="muted small">Add a job description to see matches.</span>}</div>
            <p className="help">Green: in your resume. Amber: in the job but not your resume.</p></div>
          <div className="card"><h2>Timeline</h2>
            <div className="timeline">{[...(a.events || [])].reverse().map((e, i) => (
              <div className="tl-item" key={i}>{e.message}<small>{new Date(e.ts + "Z").toLocaleString()}</small></div>))}</div></div>
          <button className="btn btn-danger btn-sm" style={{ justifySelf: "start" }} onClick={async () => { if (confirm("Delete this application?")) { await api("/applications/" + id, { method: "DELETE" }); router.push("/"); } }}>
            <Icon name="trash" size={14} />Delete application</button>
        </div>
      </div>
    </>
  );
}
