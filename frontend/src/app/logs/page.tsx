"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { LogEntry } from "@/lib/types";
import { Spinner } from "@/components/ui";
import { EmptyArt } from "@/components/art";

export default function Logs() {
  const [logs, setLogs] = useState<LogEntry[] | null>(null);
  useEffect(() => { const f = () => api("/logs").then(setLogs); f(); const t = setInterval(f, 10000); return () => clearInterval(t); }, []);
  if (!logs) return <Spinner />;
  return (
    <>
      <div className="page-head"><div><h1>Activity</h1><p className="sub">What the background automation did for you</p></div></div>
      {!logs.length ? <div className="card empty"><EmptyArt /><h2>No activity yet</h2><p>Runs appear here after your first job search or email sync.</p></div> : (
        <div className="card flush"><table><thead><tr><th style={{ width: 190 }}>Time</th><th style={{ width: 110 }}>Task</th><th>Result</th></tr></thead>
          <tbody>{logs.map((l, i) => (<tr key={i}><td className="muted">{new Date(l.ts + "Z").toLocaleString()}</td>
            <td><span className="chip">{l.kind}</span></td><td>{l.message}</td></tr>))}</tbody></table></div>
      )}
    </>
  );
}
