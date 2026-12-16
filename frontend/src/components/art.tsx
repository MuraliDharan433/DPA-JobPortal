/** Decorative SVG illustrations (no external images). */

export function HeroArt() {
  return (
    <svg className="hero-art" viewBox="0 0 320 170" fill="none" aria-hidden>
      <circle cx="260" cy="40" r="70" fill="#fff" opacity=".08" /><circle cx="300" cy="140" r="50" fill="#fff" opacity=".08" />
      <rect x="130" y="22" width="150" height="46" rx="10" fill="#fff" opacity=".95" />
      <circle cx="152" cy="45" r="11" fill="#6366f1" /><rect x="171" y="35" width="70" height="7" rx="3.5" fill="#cbd5e1" /><rect x="171" y="48" width="44" height="6" rx="3" fill="#e2e8f0" />
      <rect x="248" y="38" width="22" height="14" rx="7" fill="#d1fae5" />
      <rect x="100" y="80" width="170" height="46" rx="10" fill="#fff" opacity=".9" />
      <circle cx="122" cy="103" r="11" fill="#0ea5e9" /><rect x="141" y="93" width="80" height="7" rx="3.5" fill="#cbd5e1" /><rect x="141" y="106" width="50" height="6" rx="3" fill="#e2e8f0" />
      <rect x="232" y="96" width="26" height="14" rx="7" fill="#ede9fe" />
      <rect x="160" y="136" width="130" height="30" rx="9" fill="#fff" opacity=".8" />
      <circle cx="178" cy="151" r="8" fill="#f59e0b" /><rect x="193" y="146" width="60" height="6" rx="3" fill="#cbd5e1" />
      <path d="M20 150 L52 112 L72 132 L108 84" stroke="#fff" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" opacity=".9" />
      <circle cx="108" cy="84" r="6" fill="#fff" />
    </svg>
  );
}

export function EmptyArt() {
  return (
    <svg width="150" height="110" viewBox="0 0 150 110" fill="none" aria-hidden style={{ margin: "0 auto 8px", display: "block" }}>
      <ellipse cx="75" cy="98" rx="52" ry="8" fill="var(--surface-2)" />
      <rect x="28" y="34" width="94" height="58" rx="10" fill="var(--primary-soft)" stroke="var(--primary)" strokeWidth="2" />
      <path d="M58 34v-6a7 7 0 0 1 7-7h20a7 7 0 0 1 7 7v6" stroke="var(--primary)" strokeWidth="2" />
      <rect x="28" y="56" width="94" height="4" fill="var(--primary)" opacity=".25" /><rect x="67" y="52" width="16" height="12" rx="3" fill="var(--primary)" />
      <circle cx="120" cy="30" r="3" fill="var(--amber)" /><circle cx="30" cy="22" r="2.5" fill="var(--green)" /><path d="M128 52l4 4m0-4l-4 4" stroke="var(--violet)" strokeWidth="2" strokeLinecap="round" />
    </svg>
  );
}

export function Logo({ size = 30 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden>
      <defs><linearGradient id="lg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#6366f1" /><stop offset="1" stopColor="#a855f7" /></linearGradient></defs>
      <rect width="32" height="32" rx="9" fill="url(#lg)" />
      <path d="M9 17l5 5 9-11" stroke="#fff" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" fill="none" />
    </svg>
  );
}
