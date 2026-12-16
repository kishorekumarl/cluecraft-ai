"use client";

import React, { useEffect, useState } from "react";
import { LogIn, LogOut, Sparkles, UserPlus } from "lucide-react";
import { DemoUser, getDemoUsers } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { cn } from "@/lib/utils";

export function AuthPanel() {
  const { user, login, register, selectDemoUser, logout } = useAuth();
  const [tab, setTab] = useState<"login" | "register">("login");
  const [demoUsers, setDemoUsers] = useState<DemoUser[]>([]);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [gradeLevel, setGradeLevel] = useState<6 | 7 | 8>(7);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    getDemoUsers()
      .then((rows) => {
        if (active) {
          setDemoUsers(rows);
          if (!user && rows.length > 0) {
            selectDemoUser(rows[0]);
          }
        }
      })
      .catch(() => {
        // Backend may be offline during static checks.
      });
    return () => {
      active = false;
    };
  }, [user, selectDemoUser]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      if (tab === "login") {
        await login(email, password);
      } else {
        await register({
          email,
          full_name: fullName,
          grade_level: gradeLevel,
          password,
        });
      }
      setPassword("");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
      {/* Quick Demo Login Strip */}
      <div className="mb-5 rounded-xl border border-amber-200 bg-amber-50/60 p-3.5">
        <div className="mb-2 flex items-center justify-between gap-2">
          <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-amber-900">
            <Sparkles className="h-3.5 w-3.5 text-amber-600" />
            Quick Demo Login (Grades 6–8)
          </div>
          {user && (
            <button
              type="button"
              onClick={logout}
              className="inline-flex items-center gap-1 rounded-lg bg-white px-2.5 py-1 text-xs font-medium text-slate-600 ring-1 ring-slate-200 transition hover:bg-slate-50"
            >
              <LogOut className="h-3 w-3" />
              Sign Out
            </button>
          )}
        </div>
        <div className="grid gap-2 sm:grid-cols-3">
          {demoUsers.map((demo) => {
            const active = user?.id === demo.id;
            return (
              <button
                key={demo.id}
                type="button"
                onClick={() => selectDemoUser(demo)}
                className={cn(
                  "flex items-center justify-between rounded-lg border px-3 py-2 text-left text-xs transition",
                  active
                    ? "border-indigo-600 bg-indigo-50 font-semibold text-indigo-900 ring-1 ring-indigo-600/20"
                    : "border-slate-200 bg-white text-slate-700 hover:border-slate-300"
                )}
              >
                <span className="truncate">{demo.full_name}</span>
                <span className="ml-2 shrink-0 rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-bold text-slate-700">
                  G{demo.grade_level}
                </span>
              </button>
            );
          })}
        </div>
      </div>

      {/* Sign Up / Log In Form */}
      <div className="flex items-center justify-between border-b border-slate-200 pb-3">
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => {
              setTab("login");
              setError(null);
            }}
            className={cn(
              "inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition",
              tab === "login"
                ? "bg-indigo-600 text-white"
                : "bg-slate-100 text-slate-600 hover:bg-slate-200"
            )}
          >
            <LogIn className="h-3.5 w-3.5" />
            Log In
          </button>
          <button
            type="button"
            onClick={() => {
              setTab("register");
              setError(null);
            }}
            className={cn(
              "inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition",
              tab === "register"
                ? "bg-indigo-600 text-white"
                : "bg-slate-100 text-slate-600 hover:bg-slate-200"
            )}
          >
            <UserPlus className="h-3.5 w-3.5" />
            Sign Up
          </button>
        </div>
        {user && (
          <span className="text-xs text-slate-500">
            Active: <strong className="text-slate-800">{user.full_name}</strong>{" "}
            (Grade {user.grade_level})
          </span>
        )}
      </div>

      <form onSubmit={handleSubmit} className="mt-4 grid gap-3 sm:grid-cols-2">
        {tab === "register" && (
          <>
            <input
              type="text"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="Full Name"
              className="rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none"
            />
            <select
              value={gradeLevel}
              onChange={(e) =>
                setGradeLevel(Number(e.target.value) as 6 | 7 | 8)
              }
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none"
            >
              <option value={6}>Grade 6</option>
              <option value={7}>Grade 7</option>
              <option value={8}>Grade 8</option>
            </select>
          </>
        )}

        <input
          type="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="student@cluecraft.edu"
          className="rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none"
        />
        <input
          type="password"
          required
          minLength={tab === "register" ? 6 : 1}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          placeholder={tab === "register" ? "Password (min 6 chars)" : "Password"}
          className="rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none"
        />

        {error && (
          <div className="sm:col-span-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
            {error}
          </div>
        )}

        <div className="sm:col-span-2 flex justify-end">
          <button
            type="submit"
            disabled={submitting}
            className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-indigo-700 disabled:opacity-50"
          >
            {submitting
              ? "Please wait..."
              : tab === "login"
                ? "Log In"
                : "Create Student Account"}
          </button>
        </div>
      </form>
    </section>
  );
}
