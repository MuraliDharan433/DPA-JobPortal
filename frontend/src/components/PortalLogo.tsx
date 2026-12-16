"use client";
import { useState } from "react";

const DOMAIN: Record<string, string> = {
  linkedin: "linkedin.com", naukri: "naukri.com", indeed: "indeed.com", foundit: "foundit.in", glassdoor: "glassdoor.com",
  shine: "shine.com", timesjobs: "timesjobs.com", instahyre: "instahyre.com", wellfound: "wellfound.com", hirist: "hirist.tech",
};
const FALLBACK: Record<string, string> = {
  linkedin: "#0a66c2", naukri: "#4a90e2", indeed: "#2557a7", foundit: "#6b3fa0", glassdoor: "#0caa41",
  shine: "#f5a623", timesjobs: "#d0021b", instahyre: "#2a9d8f", wellfound: "#52525b", hirist: "#e4572e",
};

/** A portal's real logo (its site icon). Falls back to a coloured letter tile if the icon can't be loaded. */
export default function PortalLogo({ name, label, size = 32 }: { name: string; label: string; size?: number }) {
  const [failed, setFailed] = useState(false);
  const box = { width: size, height: size, borderRadius: Math.round(size * 0.26), flex: "none" as const };
  if (failed || !DOMAIN[name]) {
    return <div style={{ ...box, background: FALLBACK[name] || "#6366f1", color: "#fff", display: "grid", placeItems: "center", fontWeight: 700, fontSize: size * 0.42 }}>{label[0]}</div>;
  }
  return (
    <div style={{ ...box, background: "#fff", border: "1px solid var(--border)", display: "grid", placeItems: "center", overflow: "hidden" }}>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={`https://www.google.com/s2/favicons?domain=${DOMAIN[name]}&sz=64`} alt={label} width={size * 0.7} height={size * 0.7}
        style={{ display: "block" }} onError={() => setFailed(true)} />
    </div>
  );
}
