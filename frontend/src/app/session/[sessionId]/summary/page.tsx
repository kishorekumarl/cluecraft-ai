"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Award, BarChart3, RotateCcw, Sparkles } from "lucide-react";
import { getSessionSummary, SessionSummaryResponse } from "@/lib/api";

export default function SessionSummaryPage() {
  const params = useParams<{ sessionId: string }>();
  const sessionId = params.sessionId;

  const [summary, setSummary] = useState<SessionSummaryResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    getSessionSummary(sessionId)
      .then((data) => {
        if (active) setSummary(data);
      })
      .catch((err: unknown) => {
        if (active) {
          setError(
            err instanceof Error ? err.message : "Failed to load session summary."
          );
        }
      });
    return () => {
      active = false;
    };
  }, [sessionId]);

  if (error) {
    return (
      <main className="mx-auto flex min-h-screen max-w-2xl flex-col items-center justify-center px-4">
        <div className="rounded-2xl border border-rose-200 bg-rose-50 p-6 text-center text-sm text-rose-700">
          {error}
        </div>
      </main>
    );
  }

  if (!summary) {
    return (
      <main className="flex min-h-screen items-center justify-center text-sm text-slate-500">
        Loading session analytics...
      </main>
    );
  }

  const accuracyPct = Math.round(summary.overall_accuracy * 100);

  return (
    <main className="mx-auto min-h-screen max-w-4xl px-4 py-12 sm:px-6">
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-200 pb-6">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-emerald-100 text-emerald-700">
              <Award className="h-6 w-6" />
            </div>
            <div>
              <h1 className="text-2xl font-bold text-slate-900">
                Session Complete
              </h1>
              <p className="text-sm text-slate-500">
                {summary.subject === "AMC_MATH"
                  ? "AMC 8 Math"
                  : summary.subject === "ELA"
                    ? "ELA"
                    : summary.subject === "SCIENCE"
                      ? "Science"
                      : "Social Studies"}{" "}
                ·{" "}
                {summary.mode === "PRACTICE" ? "Practice Mode" : "Assessment Mode"}
              </p>
            </div>
          </div>

          <Link
            href="/"
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700"
          >
            <RotateCcw className="h-4 w-4" />
            Start Another Session
          </Link>
        </div>

        {/* Key Metrics */}
        <div className="mt-6 grid gap-4 sm:grid-cols-4">
          <div className="rounded-xl border border-indigo-200 bg-indigo-50 p-4">
            <div className="text-xs font-semibold uppercase tracking-wider text-indigo-600">
              XP Earned
            </div>
            <div className="mt-1 text-3xl font-bold text-indigo-700">
              +{summary.total_correct * 15 + (summary.total_answered - summary.total_correct) * 5 + (summary.status === "COMPLETED" ? 25 : 0)} XP
            </div>
            <div className="mt-1 text-xs text-indigo-600/80">
              Session effort &amp; mastery
            </div>
          </div>
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
            <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Overall Accuracy
            </div>
            <div className="mt-1 text-3xl font-bold text-emerald-600">
              {accuracyPct}%
            </div>
            <div className="mt-1 text-xs text-slate-500">
              {summary.total_correct} of {summary.total_answered} correct
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
            <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Avg Difficulty Reached
            </div>
            <div className="mt-1 text-3xl font-bold text-indigo-600">
              {summary.average_difficulty.toFixed(1)}{" "}
              <span className="text-base font-medium text-slate-400">/ 5</span>
            </div>
            <div className="mt-1 text-xs text-slate-500">
              Adaptive difficulty progression
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
            <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
              <Sparkles className="h-3.5 w-3.5 text-amber-600" />
              AI Clues Used
            </div>
            <div className="mt-1 text-3xl font-bold text-amber-600">
              {summary.total_hints_used}
            </div>
            <div className="mt-1 text-xs text-slate-500">
              Total Socratic hints requested
            </div>
          </div>
        </div>

        {/* Topic-by-Topic Breakdown */}
        <section className="mt-8">
          <div className="mb-3 flex items-center gap-2">
            <BarChart3 className="h-4 w-4 text-indigo-600" />
            <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-700">
              Topic Breakdown
            </h2>
          </div>
          <div className="space-y-3">
            {summary.accuracy_by_topic.map((item) => {
              const pct = Math.round(item.accuracy * 100);
              return (
                <div
                  key={item.topic}
                  className="rounded-xl border border-slate-200 p-4"
                >
                  <div className="flex items-center justify-between text-sm">
                    <span className="font-semibold text-slate-900">
                      {item.topic}
                    </span>
                    <span className="font-semibold text-slate-700">
                      {item.correct}/{item.answered} ({pct}%)
                    </span>
                  </div>
                  <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-100">
                    <div
                      className="h-full rounded-full bg-indigo-600"
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      </div>
    </main>
  );
}
