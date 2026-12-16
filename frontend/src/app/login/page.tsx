"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api, auth } from "@/lib/api";
import Icon from "@/components/Icon";
import { Logo } from "@/components/art";

const BRAND: Record<string, string> = { google: "Google", github: "GitHub" };
const GLYPH: Record<string, string> = {
  google: "M21.6 12.2c0-.7-.1-1.3-.2-1.9H12v3.6h5.4a4.6 4.6 0 0 1-2 3v2.5h3.2c1.9-1.7 3-4.3 3-7.2zM12 22c2.7 0 5-.9 6.6-2.4l-3.2-2.5c-.9.6-2 1-3.4 1-2.6 0-4.8-1.8-5.6-4.1H3.1v2.600A10 10 0 0 0 12 22zM6.4 14c-.2-.6-.3-1.3-.3-2s.1-1.4.3-2V7.400H3.100a10 10 0 0 0 0 9.200zM12 5.900c1.500 0 2.800.5 3.800 1.500l2.900-2.900A10 10 0 0 0 3.100 7.400L6.400 10c.8-2.300 3-4.100 5.600-4.100z",
  github: "M12 2a10 10 0 0 0-3.200 19.500c.5.1.7-.2.7-.5v-1.700c-2.800.6-3.400-1.200-3.400-1.200-.5-1.200-1.100-1.500-1.100-1.500-.9-.6.1-.6.1-.6 1 .1 1.500 1 1.500 1 .9 1.500 2.400 1.100 3 .8.1-.7.4-1.100.7-1.300-2.200-.3-4.600-1.100-4.600-5 0-1.100.4-2 1-2.700-.1-.3-.5-1.300.1-2.700 0 0 .8-.3 2.800 1a9.600 9.600 0 0 1 5 0c1.900-1.300 2.800-1 2.800-1 .6 1.400.2 2.400.1 2.700.6.700 1 1.600 1 2.700 0 3.900-2.400 4.700-4.600 5 .4.3.7.9.7 1.800v2.700c0 .3.2.6.7.5A10 10 0 0 0 12 2z",
};

export default function Login() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [providers, setProviders] = useState<string[]>([]);

  useEffect(() => {
    if (auth.token()) { router.replace("/"); return; }
    api<string[]>("/auth/providers").then(setProviders).catch(() => {});
    const e = new URLSearchParams(window.location.search).get("error");
    if (e) setErr(e);
  }, [router]);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setErr(""); setBusy(true);
    try {
      const r = await api(`/auth/${mode}`, { method: "POST", body: { name, email, password } });
      auth.save(r.token, r.user.email);
      router.replace(mode === "register" ? "/settings" : "/");
    } catch (e: any) { setErr(e.message); }
    setBusy(false);
  }

  return (
    <div className="login">
      <div className="login-art">
        <div className="row" style={{ gap: 12 }}><Logo size={36} /><b style={{ fontSize: 18 }}>Job Portal</b></div>
        <h2>Apply smarter. Track every application in one place.</h2>
        <ul>
          <li><Icon name="check" />Finds new roles on a schedule, from company career pages and job boards</li>
          <li><Icon name="check" />Tailors your resume and cover letter for each role</li>
          <li><Icon name="check" />Reads your email to update Applied, Interview and Offer for you</li>
        </ul>
        <div style={{ display: "grid", gap: 12, marginTop: 6 }}>
          <div className="mock"><Logo size={30} /><div><b>Backend Engineer</b><small>Acme · Remote</small></div><span className="pill" data-s="interview">Interview</span></div>
          <div className="mock"><Logo size={30} /><div><b>Python Developer</b><small>Globex · Pune</small></div><span className="pill" data-s="applied">Applied</span></div>
          <div className="mock"><Logo size={30} /><div><b>Platform Engineer</b><small>Initech · Bengaluru</small></div><span className="pill" data-s="offer">Offer</span></div>
        </div>
      </div>
      <div className="login-form">
        <form onSubmit={submit} className="login-box">
          <h1>{mode === "login" ? "Welcome back" : "Create your account"}</h1>
          <p className="sub" style={{ marginBottom: 20 }}>{mode === "login" ? "Log in to see your applications." : "Your applications and resume stay private to you."}</p>
          {providers.length > 0 && <>
            <div className="social">{providers.map((p) => (
              <a key={p} className="btn btn-social" href={`/api/auth/${p}/login`}>
                <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor"><path d={GLYPH[p]} /></svg>Continue with {BRAND[p]}</a>))}</div>
            <div className="divider">or use email</div></>}
          {mode === "register" && <><label className="f">Full name</label><input value={name} onChange={(e) => setName(e.target.value)} /></>}
          <label className="f">Email</label><input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
          <label className="f">Password{mode === "register" && " (min 8 characters)"}</label>
          <input type="password" required minLength={mode === "register" ? 8 : 1} value={password} onChange={(e) => setPassword(e.target.value)} />
          {err && <div className="alert err" style={{ marginTop: 14 }}>{err}</div>}
          <button className="btn btn-primary btn-block" style={{ marginTop: 18, padding: "10px" }} disabled={busy}>{busy ? "Please wait…" : mode === "login" ? "Log in" : "Create account"}</button>
          <p className="small" style={{ textAlign: "center", marginTop: 16 }}>
            <a href="#" onClick={(e) => { e.preventDefault(); setErr(""); setMode(mode === "login" ? "register" : "login"); }}>
              {mode === "login" ? "New here? Create an account" : "Have an account? Log in"}</a></p>
        </form>
      </div>
    </div>
  );
}
