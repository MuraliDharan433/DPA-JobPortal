import Link from "next/link";
import type { Application } from "@/lib/types";
import { Avatar, Score } from "./ui";

export default function ApplicationCard({ a }: { a: Application }) {
  return (
    <Link className="item" href={"/applications/" + a.id}>
      <div className="top">
        <Avatar name={a.job.company || a.job.title} />
        <div style={{ minWidth: 0 }}>
          <div className="t">{a.job.title}</div>
          <div className="m">{a.job.company || "Company not listed"}{a.job.location ? " · " + a.job.location.split(",")[0] : ""}</div>
        </div>
      </div>
      <div className="tags">
        <Score value={a.job.score} />
        <span className="chip" title="Where this job was found (a company career page, a job board, a portal search, or your browser extension)">{a.job.source.split(":")[0].replace("-ext", " (saved by you)").replace("-bot", " (found by bot)").replace("-alert", " (email alert)")}</span>
        {a.pending_questions && a.pending_questions.length > 0 && <span className="chip warn" title="The employer’s form asks a question I can’t answer for you. Open it and type your answer once; it is saved for next time.">needs your answer</span>}
        {a.auto_supported && <span className="chip ok" title="The bot can fill and submit this application by itself">auto-apply</span>}
      </div>
    </Link>
  );
}
