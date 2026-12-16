"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import type { Job } from "@/lib/types";
import Icon from "@/components/Icon";
import { Avatar, Score, Spinner, StatusPill } from "@/components/ui";
import { EmptyArt } from "@/components/art";

export default function Jobs() {
  const [jobs, setJobs] = useState<Job[] | null>(null);
  const [q, setQ] = useState("");
  const [src, setSrc] = useState("");
  useEffect(() => { api("/jobs").then(setJobs); }, []);
  if (!jobs) return <Spinner />;
  const sources = Array.from(new Set(jobs.map((j) => j.source.split(":")[0])));
  const rows = jobs.filter((j) => (!src || j.source.startsWith(src)) && (j.title + " " + j.company).toLowerCase().includes(q.toLowerCase()));
  return (
    <>
      <div className="page-head"><div><h1>Jobs</h1><p className="sub">{jobs.length} jobs discovered for you, best matches first</p></div></div>
      <div className="toolbar">
        <div className="input-icon" style={{ width: 320 }}><Icon name="search" size={16} /><input placeholder="Search title or company" value={q} onChange={(e) => setQ(e.target.value)} /></div>
        <select style={{ width: 190 }} value={src} onChange={(e) => setSrc(e.target.value)}>
          <option value="">All sources</option>{sources.map((s) => <option key={s}>{s}</option>)}</select>
      </div>
      {!rows.length ? <div className="card empty"><EmptyArt /><h2>No jobs found</h2><p>Run a job search from the Board, or adjust your filters.</p></div> : (
        <div className="card flush"><table>
          <thead><tr><th>Role</th><th>Match</th><th>Location</th><th>Source</th><th>Status</th><th></th></tr></thead>
          <tbody>{rows.map((j) => (
            <tr key={j.id}>
              <td><div className="row" style={{ flexWrap: "nowrap" }}><Avatar name={j.company || j.title} />
                <div>{j.application_id ? <Link href={"/applications/" + j.application_id}><b>{j.title}</b></Link> : <b>{j.title}</b>}
                  <div className="muted small">{j.company || "—"}</div></div></div></td>
              <td><Score value={j.score} /></td><td className="muted">{j.location || "—"}</td>
              <td><span className="chip">{j.source.split(":")[0]}</span></td>
              <td>{j.status ? <StatusPill status={j.status} /> : <span className="muted">—</span>}</td>
              <td>{j.url && <a href={j.url} target="_blank" rel="noreferrer" className="btn btn-ghost btn-sm"><Icon name="external" size={14} /></a>}</td>
            </tr>))}</tbody></table></div>
      )}
    </>
  );
}
