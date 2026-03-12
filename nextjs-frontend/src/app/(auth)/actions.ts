"use server";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";

export async function createSession(token: string) {
  const cookieStore = await cookies();
  cookieStore.set("aetherix_session", token, {
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    sameSite: "lax",
    path: "/",
    maxAge: 60 * 60 * 24 * 7, // 1 week
  });
  
  redirect("/dashboard");
}

export async function destroySession() {
  const cookieStore = await cookies();
  cookieStore.delete("aetherix_session");
  redirect("/login");
}
