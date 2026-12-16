"use client";
import { useState } from "react";

const GROUPS: { title: string; items: string[] }[] = [
  { title: "Work style", items: ["Remote"] },
  { title: "India", items: ["India", "Chennai", "Bengaluru", "Hyderabad", "Pune", "Mumbai", "Delhi NCR", "Gurugram", "Noida", "Kolkata", "Kochi", "Coimbatore", "Ahmedabad"] },
  { title: "Abroad", items: ["United States", "United Kingdom", "Canada", "Germany", "Singapore", "UAE", "Australia", "Europe"] },
];

/** Pick the places you want jobs from. Only these are kept; everything else is ignored. */
export default function LocationPicker({ value, onChange }: { value: string[]; onChange: (v: string[]) => void }) {
  const [text, setText] = useState("");
  const has = (x: string) => value.some((v) => v.toLowerCase() === x.toLowerCase());
  const toggle = (x: string) => onChange(has(x) ? value.filter((v) => v.toLowerCase() !== x.toLowerCase()) : [...value, x]);
  const add = () => { const t = text.trim(); if (t && !has(t)) onChange([...value, t]); setText(""); };
  const known = new Set(GROUPS.flatMap((g) => g.items.map((i) => i.toLowerCase())));
  return (
    <div>
      <div className="row" style={{ gap: 6, minHeight: 34, marginBottom: 10 }}>
        {value.length === 0 && <span className="muted small">Nothing selected: jobs from anywhere will be kept.</span>}
        {value.map((v) => (
          <span key={v} className="chip ok" style={{ cursor: "pointer", padding: "3px 10px" }} onClick={() => toggle(v)} title="Click to remove">{v} ✕</span>))}
      </div>
      {GROUPS.map((g) => (
        <div key={g.title} style={{ marginBottom: 8 }}>
          <div className="muted small" style={{ marginBottom: 4 }}>{g.title}</div>
          <div className="row" style={{ gap: 6 }}>
            {g.items.map((i) => (
              <button type="button" key={i} className={"btn btn-sm" + (has(i) ? " btn-primary" : "")} onClick={() => toggle(i)}>{has(i) ? "✓ " : ""}{i}</button>))}
          </div>
        </div>))}
      {value.filter((v) => !known.has(v.toLowerCase())).length > 0 && <div className="muted small">Custom places are included above.</div>}
      <div className="row" style={{ flexWrap: "nowrap", marginTop: 6 }}>
        <input placeholder="Another city or country…" value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); add(); } }} />
        <button type="button" className="btn" onClick={add} disabled={!text.trim()}>Add</button>
      </div>
    </div>
  );
}
