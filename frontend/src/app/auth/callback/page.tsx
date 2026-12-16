"use client";
import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { auth } from "@/lib/api";

/** Landing page after Google/GitHub sign-in: the backend puts the token in the URL fragment. */
export default function Callback() {
  const router = useRouter();
  useEffect(() => {
    const h = new URLSearchParams(window.location.hash.slice(1));
    const token = h.get("token"), email = h.get("email");
    window.history.replaceState(null, "", window.location.pathname);
    if (token && email) { auth.save(token, email); router.replace("/"); }
    else router.replace("/login?error=Sign-in failed");
  }, [router]);
  return <p style={{ padding: 40 }}>Signing you in…</p>;
}
