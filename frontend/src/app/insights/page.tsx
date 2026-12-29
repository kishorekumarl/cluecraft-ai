"use client";

import React, { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowLeft,
  Award,
  BarChart3,
  Clock,
  Download,
  Lightbulb,
  Play,
  ShieldCheck,
  Sparkles,
  Target,
} from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import {
  getInsightsCsvExportUrl,
  getStudentInsights,
  listDemoUsers,
  startTestSession,
  StudentInsightsResponse,
  Subject,
  SubjectStatusLabel,
  TopicMasteryTier,
} from "@/lib/api";
import { cn } from "@/lib/utils";

const SUBJECT_META: Record<
  Subject,
  { label: string; badgeClass: string; barClass: string }
> = {
  AMC_MATH: {
    label: "AMC 8 Math",
    badgeClass: "bg-indigo-100 text-indigo-800",
    barClass: "bg-indigo-600",
  },
  ELA: {
    label: "ELA Reading & Writing",
    badgeClass: "bg-amber-100 text-amber-800",
    barClass: "bg-amber-500",
  },
  SCIENCE: {
    label: "Science",
    badgeClass: "bg-emerald-100 text-emerald-800",
    barClass: "bg-emerald-600",
  },
  SOCIAL_STUDIES: {
    label: "Social Studies",
    badgeClass: "bg-sky-100 text-sky-800",
    barClass: "bg-sky-600",
  },
};

const STATUS_PILL: Record<SubjectStatusLabel, string> = {
  Strong: "bg-emerald-100 text-emerald-800 border-emerald-200",
  Developing: "bg-amber-100 text-amber-800 border-amber-200",
  "Needs Focus": "bg-rose-100 text-rose-800 border-rose-200",
  "Not Started": "bg-slate-100 text-slate-600 border-slate-200",
};

const TIER_PILL: Record<TopicMasteryTier, string> = {
  Mastered: "bg-emerald-100 text-emerald-800",
  Practicing: "bg-amber-100 text-amber-800",
  "Priority Focus": "bg-rose-100 text-rose-800",
};

const SUBJECT_FILTERS: { id: "ALL" | Subject; label: string }[] = [
  { id: "ALL", label: "All Subjects" },
  { id: "AMC_MATH", label: "AMC Math" },
  { id: "ELA", label: "ELA" },
  { id: "SCIENCE", label: "Science" },
  { id: "SOCIAL_STUDIES", label: "Social Studies" },
];

export default function InsightsPage() {
  const router = useRouter();
  const { user } = useAuth();
  const [insights, setInsights] = useState<StudentInsightsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [subjectFilter, setSubjectFilter] = useState<"ALL" | Subject>("ALL");
  const [launchingTopic, setLaunchingTopic] = useState<string | null>(null);

  useEffect(() => {
    if (!user) {
      setLoading(false);
      return;
    }

    let cancelled = false;
    setLoading(true);
    setError(null);

    getStudentInsights(user.id)
      .then((data) => {
        if (!cancelled) setInsights(data);
      })
      .catch(async (err) => {
        if (cancelled) return;
        const msg = err instanceof Error ? err.message : "";
        if (msg.toLowerCase().includes("not found") || msg.includes("404")) {
          try {
            const demos = await listDemoUsers();
            if (demos.length > 0) {
              const fallbackData = await getStudentInsights(demos[0].id);
              if (!cancelled) {
                setInsights(fallbackData);
                return;
              }
            }
          } catch {
            // Fall through to error display
          }
        }
        if (!cancelled) {
          setError(msg || "Failed to load insights.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [user]);

  const filteredTopics = useMemo(() => {
    if (!insights) return [];
    if (subjectFilter === "ALL") return insights.topic_diagnostics;
    return insights.topic_diagnostics.filter(
      (t) => t.subject === subjectFilter
    );
  }, [insights, subjectFilter]);

  const totalHintCount = useMemo(() => {
    if (!insights) return 0;
    return insights.hint_distribution.reduce((sum, h) => sum + h.count, 0);
  }, [insights]);

  async function handlePracticeTopic(subject: Subject, topic: string) {
    if (!user) return;
    const key = `${subject}:${topic}`;
    setLaunchingTopic(key);
    try {
      const res = await startTestSession({
        user_id: user.id,
        subject,
        mode: "PRACTICE",
        topic_filter: topic,
      });
      router.push(`/session/${res.session_id}`);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not start practice session."
      );
      setLaunchingTopic(null);
    }
  }

  if (loading) {
    return (
      <main className="mx-auto flex min-h-screen max-w-6xl items-center justify-center px-4 py-12">
        <div className="rounded-2xl border border-slate-200 bg-white px-8 py-6 text-sm text-slate-600 shadow-sm">
          Loading Parent &amp; Teacher Insights...
        </div>
      </main>
    );
  }

  if (!user) {
    return (
      <main className="mx-auto flex min-h-screen max-w-3xl flex-col items-center justify-center gap-4 px-4 py-12 text-center">
        <div className="rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
          <BarChart3 className="mx-auto h-10 w-10 text-indigo-600" />
          <h1 className="mt-3 text-xl font-bold text-slate-900">
            Parent &amp; Teacher Insights
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Please select or sign in to a student profile on the portal home
            page first.
          </p>
          <Link
            href="/"
            className="mt-5 inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-indigo-700"
          >
            <ArrowLeft className="h-4 w-4" />
            Back to Portal
          </Link>
        </div>
      </main>
    );
  }

  return (
    <main className="mx-auto flex min-h-screen max-w-6xl flex-col gap-6 px-4 py-8 sm:px-6 lg:px-8">
      {/* Header Bar */}
      <header className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-center gap-3">
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2 text-xs font-semibold text-slate-700 transition hover:bg-slate-100"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Portal
          </Link>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-xl font-bold text-slate-900">
                {insights?.full_name ?? user.full_name}
              </h1>
              <span className="rounded-full bg-indigo-100 px-2.5 py-0.5 text-xs font-semibold text-indigo-800">
                Grade {insights?.grade_level ?? user.grade_level}
              </span>
            </div>
            <p className="text-xs text-slate-500">
              Parent &amp; Teacher Insights Report
            </p>
          </div>
        </div>

        <a
          href={getInsightsCsvExportUrl(user.id)}
          download
          className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700"
        >
          <Download className="h-4 w-4" />
          Download CSV Report
        </a>
      </header>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {insights && (
        <>
          {/* Top 4 KPI Cards */}
          <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-slate-500">
                <span>Overall Accuracy</span>
                <Target className="h-4 w-4 text-indigo-600" />
              </div>
              <div className="mt-2 text-3xl font-bold text-slate-900">
                {insights.overall_accuracy_pct}%
              </div>
              <div className="mt-1 text-xs text-slate-500">
                Across {insights.total_questions_answered} answered questions
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-slate-500">
                <span>Independent Solve Rate</span>
                <ShieldCheck className="h-4 w-4 text-emerald-600" />
              </div>
              <div className="mt-2 text-3xl font-bold text-slate-900">
                {insights.unassisted_solve_rate_pct}%
              </div>
              <div className="mt-1 text-xs text-slate-500">
                Correct answers solved with 0 Hints
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-slate-500">
                <span>Average Pace</span>
                <Clock className="h-4 w-4 text-amber-600" />
              </div>
              <div className="mt-2 text-3xl font-bold text-slate-900">
                {insights.avg_time_per_question_seconds}s
              </div>
              <div className="mt-1 text-xs text-slate-500">
                Seconds per question
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-slate-500">
                <span>Best AMC 8 Mock</span>
                <Award className="h-4 w-4 text-indigo-600" />
              </div>
              <div className="mt-2 text-3xl font-bold text-slate-900">
                {insights.mock_exam_best_score !== null
                  ? `${insights.mock_exam_best_score} / 25`
                  : "—"}
              </div>
              <div className="mt-1 text-xs text-slate-500">
                {insights.mock_exam_best_score !== null
                  ? "Highest completed mock score"
                  : "No completed mock exams yet"}
              </div>
            </div>
          </section>

          {/* Actionable Study Recommendations Banner */}
          <section className="rounded-2xl border border-amber-200 bg-amber-50/70 p-5 shadow-sm">
            <div className="mb-3 flex items-center gap-2">
              <Lightbulb className="h-4 w-4 text-amber-700" />
              <h2 className="text-sm font-semibold uppercase tracking-wider text-amber-900">
                Actionable Study Recommendations
              </h2>
            </div>
            <ul className="grid gap-2.5 sm:grid-cols-2">
              {insights.recommendations.map((rec, idx) => (
                <li
                  key={idx}
                  className="flex items-start gap-2.5 rounded-xl border border-amber-200/80 bg-white p-3.5 text-sm text-slate-700"
                >
                  <span className="mt-0.5 inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-amber-100 text-xs font-bold text-amber-800">
                    {idx + 1}
                  </span>
                  <span>{rec}</span>
                </li>
              ))}
            </ul>
          </section>

          {/* 4-Subject Mastery Cards */}
          <section>
            <h2 className="mb-3 text-sm font-semibold uppercase tracking-wider text-slate-700">
              Subject Mastery Breakdown
            </h2>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {insights.subject_breakdown.map((subj) => {
                const meta = SUBJECT_META[subj.subject];
                return (
                  <div
                    key={subj.subject}
                    className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
                  >
                    <div>
                      <div className="flex items-center justify-between gap-2">
                        <span
                          className={cn(
                            "rounded-full px-2.5 py-0.5 text-[11px] font-semibold",
                            meta.badgeClass
                          )}
                        >
                          {meta.label}
                        </span>
                        <span
                          className={cn(
                            "rounded-full border px-2 py-0.5 text-[11px] font-semibold",
                            STATUS_PILL[subj.status_label]
                          )}
                        >
                          {subj.status_label}
                        </span>
                      </div>

                      <div className="mt-4 flex items-baseline justify-between">
                        <span className="text-2xl font-bold text-slate-900">
                          {subj.accuracy_pct}%
                        </span>
                        <span className="text-xs text-slate-500">
                          {subj.correct_count}/{subj.attempted_count} correct
                        </span>
                      </div>

                      <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-100">
                        <div
                          className={cn("h-full rounded-full", meta.barClass)}
                          style={{ width: `${subj.accuracy_pct}%` }}
                        />
                      </div>
                    </div>

                    <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3 text-xs text-slate-500">
                      <span>
                        Peak:{" "}
                        <strong className="text-slate-700">
                          {subj.peak_difficulty > 0
                            ? `Lvl ${subj.peak_difficulty}/5`
                            : "—"}
                        </strong>
                      </span>
                      <span>
                        Avg Clues:{" "}
                        <strong className="text-slate-700">
                          {subj.avg_hints_used}
                        </strong>
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          </section>

          {/* AI Clue Usage Breakdown */}
          <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="mb-4 flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-indigo-600" />
              <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-700">
                AI Clue Usage Breakdown
              </h2>
            </div>

            {totalHintCount === 0 ? (
              <p className="text-sm text-slate-500">
                No answered questions yet. Complete a practice or mock session
                to see clue dependency.
              </p>
            ) : (
              <div className="space-y-3">
                <div className="flex h-4 w-full overflow-hidden rounded-full bg-slate-100">
                  {insights.hint_distribution.map((bucket, idx) => {
                    const pct = (bucket.count / totalHintCount) * 100;
                    const colors = [
                      "bg-emerald-500",
                      "bg-sky-500",
                      "bg-amber-500",
                      "bg-rose-500",
                    ];
                    if (pct === 0) return null;
                    return (
                      <div
                        key={bucket.hints_used}
                        className={colors[idx]}
                        style={{ width: `${pct}%` }}
                        title={`${bucket.label}: ${bucket.count} (${Math.round(pct)}%)`}
                      />
                    );
                  })}
                </div>

                <div className="grid gap-3 sm:grid-cols-4">
                  {insights.hint_distribution.map((bucket, idx) => {
                    const dotColors = [
                      "bg-emerald-500",
                      "bg-sky-500",
                      "bg-amber-500",
                      "bg-rose-500",
                    ];
                    return (
                      <div
                        key={bucket.hints_used}
                        className="rounded-xl border border-slate-200 bg-slate-50 p-3"
                      >
                        <div className="flex items-center gap-2 text-xs font-semibold text-slate-700">
                          <span
                            className={cn(
                              "h-2.5 w-2.5 rounded-full",
                              dotColors[idx]
                            )}
                          />
                          {bucket.label}
                        </div>
                        <div className="mt-1.5 flex items-baseline justify-between">
                          <span className="text-lg font-bold text-slate-900">
                            {bucket.count}
                          </span>
                          <span className="text-xs text-slate-500">
                            {bucket.accuracy_pct}% acc
                          </span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
          </section>

          {/* Topic-by-Topic Diagnostic Table */}
          <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-700">
                Topic-by-Topic Diagnostics
              </h2>
              <div className="flex flex-wrap gap-1.5">
                {SUBJECT_FILTERS.map((f) => (
                  <button
                    key={f.id}
                    type="button"
                    onClick={() => setSubjectFilter(f.id)}
                    className={cn(
                      "rounded-lg px-3 py-1.5 text-xs font-semibold transition",
                      subjectFilter === f.id
                        ? "bg-indigo-600 text-white"
                        : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                    )}
                  >
                    {f.label}
                  </button>
                ))}
              </div>
            </div>

            {filteredTopics.length === 0 ? (
              <p className="py-6 text-center text-sm text-slate-500">
                No topic attempts recorded for this filter yet.
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr className="border-b border-slate-200 text-xs uppercase tracking-wider text-slate-500">
                      <th className="pb-3 pr-4">Subject</th>
                      <th className="pb-3 pr-4">Topic</th>
                      <th className="pb-3 pr-4">Accuracy</th>
                      <th className="pb-3 pr-4">Independent vs Assisted</th>
                      <th className="pb-3 pr-4">Avg Pace</th>
                      <th className="pb-3 pr-4">Tier</th>
                      <th className="pb-3 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {filteredTopics.map((item) => {
                      const meta = SUBJECT_META[item.subject];
                      const assistedCorrect =
                        item.correct - item.unassisted_correct;
                      const key = `${item.subject}:${item.topic}`;
                      return (
                        <tr key={key} className="hover:bg-slate-50/70">
                          <td className="py-3.5 pr-4">
                            <span
                              className={cn(
                                "inline-flex rounded-full px-2.5 py-0.5 text-[11px] font-semibold",
                                meta.badgeClass
                              )}
                            >
                              {meta.label}
                            </span>
                          </td>
                          <td className="py-3.5 pr-4 font-medium text-slate-900">
                            {item.topic}
                          </td>
                          <td className="py-3.5 pr-4">
                            <div className="flex items-center gap-2">
                              <div className="h-2 w-20 overflow-hidden rounded-full bg-slate-100">
                                <div
                                  className={cn(
                                    "h-full rounded-full",
                                    meta.barClass
                                  )}
                                  style={{ width: `${item.accuracy_pct}%` }}
                                />
                              </div>
                              <span className="text-xs font-semibold text-slate-700">
                                {item.accuracy_pct}% ({item.correct}/
                                {item.attempted})
                              </span>
                            </div>
                          </td>
                          <td className="py-3.5 pr-4 text-xs text-slate-600">
                            {item.unassisted_correct} indep · {assistedCorrect}{" "}
                            assisted
                          </td>
                          <td className="py-3.5 pr-4 text-xs text-slate-600">
                            {item.avg_time_seconds}s
                          </td>
                          <td className="py-3.5 pr-4">
                            <span
                              className={cn(
                                "inline-flex rounded-full px-2.5 py-0.5 text-[11px] font-semibold",
                                TIER_PILL[item.mastery_tier]
                              )}
                            >
                              {item.mastery_tier}
                            </span>
                          </td>
                          <td className="py-3.5 text-right">
                            <button
                              type="button"
                              disabled={launchingTopic === key}
                              onClick={() =>
                                handlePracticeTopic(item.subject, item.topic)
                              }
                              className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 transition hover:bg-indigo-100 disabled:opacity-50"
                            >
                              <Play className="h-3 w-3" />
                              {launchingTopic === key
                                ? "Starting..."
                                : "Practice Topic"}
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </main>
  );
}
