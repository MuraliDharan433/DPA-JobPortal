import { STATUS_LABEL } from "@/lib/api";
import type { Status } from "@/lib/types";

const COLORS = ["#6366f1", "#0ea5e9", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6", "#ec4899", "#14b8a6"];

export function Avatar({ name, large }: { name: string; large?: boolean }) {
  const n = name || "?";
  let h = 0;
  for (const c of n) h = (h * 31 + c.charCodeAt(0)) >>> 0;
  return <div className={"avatar" + (large ? " lg" : "")} style={{ background: COLORS[h % COLORS.length] }}>{n[0].toUpperCase()}</div>;
}

export function StatusPill({ status }: { status: Status }) {
  return <span className="pill" data-s={status}>{STATUS_LABEL[status]}</span>;
}

export function Score({ value }: { value: number }) {
  const cls = value >= 70 ? "hi" : value >= 45 ? "mid" : "lo";
  return <span className={"score " + cls} title="Match score: how well this job fits you. 55% is the job title vs your target roles, 45% is how many of the job’s key skills appear in your resume. Jobs under your minimum match % (Settings) are ignored.">{Math.round(value)}% match</span>;
}

export function Spinner() {
  return <div><div className="skeleton" /><div className="skeleton" /><div className="skeleton" /></div>;
}
