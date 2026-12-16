export const STATUS_COLOR: Record<string, string> = {
  found: "var(--muted)", tailored: "var(--amber)", ready: "var(--amber)", applied: "var(--primary)",
  viewed: "var(--blue)", interview: "var(--violet)", offer: "var(--green)", rejected: "var(--red)", failed: "#f97316",
};

export function Donut({ data, center, sub }: { data: { label: string; value: number; color: string }[]; center: string; sub: string }) {
  const total = data.reduce((a, d) => a + d.value, 0);
  const R = 52, C = 2 * Math.PI * R;
  let off = 0;
  return (
    <div className="row" style={{ gap: 22, flexWrap: "nowrap" }}>
      <svg width="140" height="140" viewBox="0 0 140 140" style={{ flex: "none" }}>
        <circle cx="70" cy="70" r={R} fill="none" stroke="var(--surface-2)" strokeWidth="16" />
        {total > 0 && data.filter((d) => d.value > 0).map((d) => {
          const len = (d.value / total) * C;
          const el = <circle key={d.label} cx="70" cy="70" r={R} fill="none" stroke={d.color} strokeWidth="16"
            strokeDasharray={`${Math.max(len - 2, 0)} ${C}`} strokeDashoffset={-off} transform="rotate(-90 70 70)" />;
          off += len;
          return el;
        })}
        <text x="70" y="68" textAnchor="middle" fontSize="26" fontWeight="650" fill="var(--text)">{center}</text>
        <text x="70" y="86" textAnchor="middle" fontSize="11" fill="var(--muted)">{sub}</text>
      </svg>
      <div style={{ display: "grid", gap: 6, minWidth: 0 }}>
        {data.map((d) => (
          <div key={d.label} className="row small" style={{ gap: 8, flexWrap: "nowrap" }}>
            <span style={{ width: 9, height: 9, borderRadius: 3, background: d.color, flex: "none" }} />
            <span style={{ color: "var(--text-2)" }}>{d.label}</span><b style={{ marginLeft: "auto", paddingLeft: 12 }}>{d.value}</b>
          </div>
        ))}
      </div>
    </div>
  );
}

export function AreaChart({ points }: { points: { label: string; value: number }[] }) {
  const W = 520, H = 150, pad = 8;
  const max = Math.max(1, ...points.map((p) => p.value));
  const x = (i: number) => pad + (i * (W - pad * 2)) / Math.max(points.length - 1, 1);
  const y = (v: number) => H - 22 - (v / max) * (H - 44);
  const line = points.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p.value).toFixed(1)}`).join(" ");
  const area = `${line} L${x(points.length - 1)},${H - 22} L${x(0)},${H - 22} Z`;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" style={{ display: "block" }}>
      <defs><linearGradient id="ag" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="var(--primary)" stopOpacity=".28" /><stop offset="1" stopColor="var(--primary)" stopOpacity="0" /></linearGradient></defs>
      {[0, 0.5, 1].map((t) => <line key={t} x1={pad} x2={W - pad} y1={y(max * t)} y2={y(max * t)} stroke="var(--border)" strokeDasharray="3 4" />)}
      <path d={area} fill="url(#ag)" />
      <path d={line} fill="none" stroke="var(--primary)" strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round" />
      {points.map((p, i) => p.value > 0 && <circle key={i} cx={x(i)} cy={y(p.value)} r="3.5" fill="var(--surface)" stroke="var(--primary)" strokeWidth="2"><title>{p.label}: {p.value}</title></circle>)}
      <text x={pad} y={H - 4} fontSize="10.5" fill="var(--muted)">{points[0]?.label}</text>
      <text x={W - pad} y={H - 4} fontSize="10.5" fill="var(--muted)" textAnchor="end">{points[points.length - 1]?.label}</text>
    </svg>
  );
}

export function Bars({ data }: { data: { label: string; value: number }[] }) {
  const max = Math.max(1, ...data.map((d) => d.value));
  if (!data.length) return <p className="muted small">No data yet.</p>;
  return (
    <div style={{ display: "grid", gap: 10 }}>
      {data.map((d) => (
        <div key={d.label}>
          <div className="row spread small" style={{ marginBottom: 3 }}><span style={{ color: "var(--text-2)" }}>{d.label}</span><b>{d.value}</b></div>
          <div style={{ height: 8, borderRadius: 99, background: "var(--surface-2)" }}>
            <div style={{ height: 8, borderRadius: 99, width: `${(d.value / max) * 100}%`, background: "linear-gradient(90deg,#6366f1,#8b5cf6)" }} />
          </div>
        </div>
      ))}
    </div>
  );
}
