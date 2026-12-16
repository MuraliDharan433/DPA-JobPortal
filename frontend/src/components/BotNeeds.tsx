"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { NeedItem } from "@/lib/types";
import Icon from "./Icon";
import PortalLogo from "./PortalLogo";

type Portal = { name: string; label: string; connected: boolean; verified: boolean };

/** What the bot is waiting on you for. Portals appear as tiles; clicking one opens the connect page. */
export default function BotNeeds({ onToast }: { onToast: (m: string) => void }) {
  const [items, setItems] = useState<NeedItem[]>([]);
  const [portals, setPortals] = useState<Portal[]>([]);
  const [portalsOn, setPortalsOn] = useState(true);
  useEffect(() => {
    const load = () => {
      api<NeedItem[]>("/needs-attention").then(setItems).catch(() => {});
      api("/portals").then((d) => setPortals(d.portals)).catch(() => {});
      api("/profile").then((d) => setPortalsOn(d.portal_search !== false)).catch(() => {});
    };
    load(); const t = setInterval(load, 8000); return () => clearInterval(t);
  }, []);
  const others = items.filter((i) => i.kind !== "connect");       // connecting is done on the Profile page
  const open = portalsOn ? portals.filter((p) => !p.connected).length : 0;   // no nagging while portal search is off
  if (!others.length && !open) return null;
  return (
    <div className="card" style={{ marginBottom: 16 }}>
      <div className="row spread" style={{ marginBottom: 12 }}>
        <div className="row" style={{ gap: 8 }}><Icon name="bolt" size={16} /><h2 style={{ margin: 0 }}>Action needed</h2>
          <span className="chip warn">{others.length + (open ? 1 : 0)}</span></div>
      </div>

      {portalsOn && portals.length > 0 && (
        <div style={{ marginBottom: others.length ? 14 : 0 }}>
          <div className="row spread small" style={{ marginBottom: 8 }}>
            <b>Job portals</b><span className="muted">{portals.length - open} of {portals.length} connected · click one to connect</span></div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(150px, 1fr))", gap: 8 }}>
            {portals.map((p) => (
              <a key={p.name} href={`/profile#connect-${p.name}`} title={p.connected ? `${p.label} is connected` : `Connect ${p.label}`}
                style={{ display: "flex", alignItems: "center", gap: 10, padding: "8px 10px", border: "1px solid var(--border)", borderRadius: 10,
                  background: "var(--surface)", color: "inherit", textDecoration: "none" }}>
                <PortalLogo name={p.name} label={p.label} size={30} />
                <div style={{ minWidth: 0, lineHeight: 1.25 }}>
                  <div style={{ fontWeight: 600, fontSize: 13 }}>{p.label}</div>
                  <div className="small" style={{ color: p.connected ? "var(--green)" : "var(--amber)" }}>{p.connected ? "● Connected" : "○ Connect"}</div>
                </div>
              </a>))}
          </div>
        </div>)}

      {others.map((it) => (
        <div key={it.id} className="row spread" style={{ padding: "10px 0", borderTop: "1px solid var(--border)", flexWrap: "nowrap" }}>
          <div style={{ minWidth: 0 }}><b>{it.title}</b><div className="muted small">{it.message}</div></div>
          <button className="btn btn-sm" style={{ flex: "none" }} onClick={() => it.action.url && (window.location.href = it.action.url)}>{it.action.label}</button>
        </div>))}
    </div>
  );
}
