"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  BarChart3,
  BookOpen,
  Calculator,
  Clock,
  Compass,
  Flame,
  FlaskConical,
  Globe,
  Lock,
  Search,
  Sparkles,
  Trophy,
} from "lucide-react";
import { AuthPanel } from "@/components/AuthPanel";
import { useAuth } from "@/context/AuthContext";
import {
  getReviewQueue,
  getStudentDashboard,
  getUserGamification,
  ReviewQueueResponse,
  SessionMode,
  startMockExam,
  startTestSession,
  StudentDashboardResponse,
  Subject,
  UserGamificationResponse,
} from "@/lib/api";
import { cn } from "@/lib/utils";

const SUBJECT_CARDS: {
  id: Subject;
  label: string;
  description: string;
  badgeClass: string;
  selectedClass: string;
  icon: React.ComponentType<{ className?: string }>;
}[] = [
  {
    id: "AMC_MATH",
    label: "AMC 8 Math",
    description:
      "Number Theory, Algebra, Geometry & Combinatorics with SymPy step checking.",
    badgeClass: "bg-indigo-100 text-indigo-700",
    selectedClass: "border-indigo-600 bg-indigo-50/70 ring-2 ring-indigo-600/20",
    icon: Calculator,
  },
  {
    id: "ELA",
    label: "English Language Arts",
    description:
      "Reading Comprehension, Vocabulary in Context & Grammar with paired passages.",
    badgeClass: "bg-amber-100 text-amber-700",
    selectedClass: "border-amber-500 bg-amber-50/70 ring-2 ring-amber-500/20",
    icon: BookOpen,
  },
  {
    id: "SCIENCE",
    label: "Middle School Science",
    description:
      "Earth, Life & Physical Science with experimental data & variable analysis.",
    badgeClass: "bg-emerald-100 text-emerald-700",
    selectedClass:
      "border-emerald-600 bg-emerald-50/70 ring-2 ring-emerald-600/20",
    icon: FlaskConical,
  },
  {
    id: "SOCIAL_STUDIES",
    label: "Social Studies",
    description:
      "History, Civics & Geography with primary source excerpts.",
    badgeClass: "bg-sky-100 text-sky-700",
    selectedClass: "border-sky-600 bg-sky-50/70 ring-2 ring-sky-600/20",
    icon: Globe,
  },
];

export default function HomePage() {
  const router = useRouter();
  const { user } = useAuth();

  const [subject, setSubject] = useState<Subject>("AMC_MATH");
  const [mode, setMode] = useState<SessionMode>("PRACTICE");
  const [starting, setStarting] = useState(false);
  const [startingMock, setStartingMock] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [dashboard, setDashboard] = useState<StudentDashboardResponse | null>(
    null
  );
  const [reviewQueue, setReviewQueue] = useState<ReviewQueueResponse | null>(
    null
  );
  const [gamification, setGamification] =
    useState<UserGamificationResponse | null>(null);

  useEffect(() => {
    if (!user) {
      setDashboard(null);
      return;
    }
    let active = true;
    getStudentDashboard(user.id)
      .then((data) => {
        if (active) setDashboard(data);
      })
      .catch(() => {
        if (active) setDashboard(null);
      });
    getReviewQueue(user.id)
      .then((data) => {
        if (active) setReviewQueue(data);
      })
      .catch(() => {
        if (active) setReviewQueue(null);
      });
    getUserGamification(user.id)
      .then((data) => {
        if (active) setGamification(data);
      })
      .catch(() => {
        if (active) setGamification(null);
      });
    return () => {
      active = false;
    };
  }, [user]);

  async function handleStartSession() {
    if (!user) return;
    setStarting(true);
    setError(null);
    try {
      const firstQuestion = await startTestSession({
        user_id: user.id,
        subject,
        mode,
      });

      if (typeof window !== "undefined") {
        sessionStorage.setItem(
          `cluecraft:session:${firstQuestion.session_id}`,
          JSON.stringify({
            question: firstQuestion,
            mode,
          })
        );
      }
      router.push(`/session/${firstQuestion.session_id}`);
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Failed to start test session."
      );
      setStarting(false);
    }
  }

  async function handleStartTargetedSession(
    targetSubject: Subject,
    targetMode: SessionMode,
    topicFilter?: string
  ) {
    if (!user) return;
    setStarting(true);
    setError(null);
    try {
      const firstQuestion = await startTestSession({
        user_id: user.id,
        subject: targetSubject,
        mode: targetMode,
        topic_filter: topicFilter ?? null,
      });

      if (typeof window !== "undefined") {
        sessionStorage.setItem(
          `cluecraft:session:${firstQuestion.session_id}`,
          JSON.stringify({
            question: firstQuestion,
            mode: targetMode,
          })
        );
      }
      router.push(`/session/${firstQuestion.session_id}`);
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Failed to start targeted session."
      );
      setStarting(false);
    }
  }

  async function handleStartMockExam() {
    if (!user) return;
    setStartingMock(true);
    setError(null);
    try {
      const state = await startMockExam(user.id);
      router.push(`/mock-exam/${state.session_id}`);
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Failed to start AMC 8 Mock Exam."
      );
      setStartingMock(false);
    }
  }

  return (
    <main className="mx-auto flex min-h-screen max-w-5xl flex-col gap-6 px-4 py-10 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-sm">
            <Search className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              ClueCraft AI
            </h1>
            <p className="text-sm text-slate-500">
              Adaptive Multi-Subject Portal (Grades 6–8)
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <Link
            href="/insights"
            className="inline-flex items-center gap-1.5 rounded-full border border-indigo-200 bg-indigo-50 px-3.5 py-1.5 text-xs font-semibold text-indigo-700 transition hover:bg-indigo-100"
          >
            <BarChart3 className="h-3.5 w-3.5" />
            Parent &amp; Teacher Report
          </Link>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-200 bg-amber-50 px-3 py-1 text-xs font-medium text-amber-800">
            <Compass className="h-3.5 w-3.5" />
            Socratic Clue Engine
          </span>
        </div>
      </div>

      {/* Student Auth & Quick Demo Login */}
      <AuthPanel />

      {/* Study Streak, XP & Achievement Badges Strip */}
      {user && gamification && (
        <section className="rounded-2xl border border-indigo-200 bg-white p-5 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex flex-wrap items-center gap-4">
              <div className="flex items-center gap-2 rounded-xl bg-indigo-50 px-3.5 py-2">
                <Trophy className="h-5 w-5 text-indigo-600" />
                <div>
                  <div className="text-xs font-semibold uppercase tracking-wider text-indigo-600">
                    Level {gamification.level}
                  </div>
                  <div className="text-sm font-bold text-slate-900">
                    {gamification.total_xp} XP
                  </div>
                </div>
              </div>

              <div className="w-44">
                <div className="flex justify-between text-[11px] font-medium text-slate-500">
                  <span>Next Level</span>
                  <span>
                    {gamification.xp_into_level}/{gamification.xp_for_next_level}{" "}
                    XP
                  </span>
                </div>
                <div className="mt-1 h-2 w-full overflow-hidden rounded-full bg-slate-100">
                  <div
                    className="h-full rounded-full bg-indigo-600 transition-all"
                    style={{
                      width: `${Math.min(
                        100,
                        (gamification.xp_into_level /
                          gamification.xp_for_next_level) *
                          100
                      )}%`,
                    }}
                  />
                </div>
              </div>

              <div className="inline-flex items-center gap-1.5 rounded-full border border-orange-200 bg-orange-50 px-3.5 py-1.5 text-xs font-bold text-orange-700">
                <Flame className="h-4 w-4 text-orange-500" />
                {gamification.current_streak} Day Streak
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {gamification.badges.map((b) => (
                <div
                  key={b.badge_code}
                  title={`${b.title}: ${b.description}`}
                  className={cn(
                    "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-semibold transition",
                    b.earned
                      ? "border-amber-300 bg-amber-50 text-amber-800"
                      : "border-slate-200 bg-slate-50 text-slate-400 opacity-60"
                  )}
                >
                  <Trophy className="h-3 w-3" />
                  {b.title}
                </div>
              ))}
            </div>
          </div>
        </section>
      )}

      {/* Recommended Focus: Missed Questions & Weak-Topic Drills */}
      {user &&
        reviewQueue &&
        (reviewQueue.missed_questions_count > 0 ||
          reviewQueue.weakest_topics.length > 0) && (
          <section className="rounded-2xl border border-amber-200 bg-amber-50/70 p-5 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-sm font-bold uppercase tracking-wider text-amber-900">
                  Recommended Focus
                </h2>
                <p className="text-xs text-amber-800">
                  Target your missed questions and lowest-accuracy topics with
                  the AI Tutor.
                </p>
              </div>
              {reviewQueue.missed_questions_count > 0 && (
                <button
                  type="button"
                  disabled={starting}
                  onClick={() =>
                    handleStartTargetedSession("AMC_MATH", "MISSED_REVIEW")
                  }
                  className="inline-flex items-center gap-2 rounded-xl bg-rose-600 px-4 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-rose-700 disabled:opacity-50"
                >
                  Retry Missed Questions ({reviewQueue.missed_questions_count}{" "}
                  due)
                </button>
              )}
            </div>

            {reviewQueue.weakest_topics.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-2">
                {reviewQueue.weakest_topics.map((wt) => (
                  <button
                    key={`${wt.subject}:${wt.topic}`}
                    type="button"
                    disabled={starting}
                    onClick={() =>
                      handleStartTargetedSession(
                        wt.subject,
                        "PRACTICE",
                        wt.topic
                      )
                    }
                    className="inline-flex items-center gap-1.5 rounded-full border border-amber-300 bg-white px-3.5 py-1.5 text-xs font-semibold text-slate-800 shadow-sm transition hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700 disabled:opacity-50"
                  >
                    Drill: {wt.topic} ({wt.accuracy_pct}%)
                  </button>
                ))}
              </div>
            )}
          </section>
        )}

      {/* Official Timed AMC 8 Mock Exam Banner */}
      <section className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-indigo-200 bg-gradient-to-r from-indigo-600 to-indigo-700 p-5 text-white shadow-sm">
        <div className="flex items-start gap-3.5">
          <div className="rounded-xl bg-white/15 p-2.5">
            <Clock className="h-6 w-6 text-white" />
          </div>
          <div>
            <h2 className="text-base font-bold">
              AMC 8 Timed Mock Exam (25 Qs • 40 Min)
            </h2>
            <p className="mt-0.5 text-xs text-indigo-100">
              Official competition format: 40-minute countdown, question flagging,
              +1/0 scoring, and post-exam AI review.
            </p>
          </div>
        </div>
        <button
          type="button"
          disabled={!user || startingMock}
          onClick={handleStartMockExam}
          className="rounded-xl bg-white px-5 py-2.5 text-sm font-semibold text-indigo-700 shadow-sm transition hover:bg-indigo-50 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {startingMock ? "Launching Exam..." : "Start AMC 8 Mock Exam"}
        </button>
      </section>

      {/* 4-Subject Selector & Mode Launch Card */}
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <div className="space-y-8">
          <section>
            <h2 className="mb-3 text-sm font-semibold uppercase tracking-wider text-slate-700">
              1. Select Subject
            </h2>
            <div className="grid gap-3 sm:grid-cols-2">
              {SUBJECT_CARDS.map((card) => {
                const Icon = card.icon;
                const isSelected = subject === card.id;
                return (
                  <button
                    key={card.id}
                    type="button"
                    onClick={() => setSubject(card.id)}
                    className={cn(
                      "flex items-start gap-3.5 rounded-xl border p-4 text-left transition-all",
                      isSelected
                        ? card.selectedClass
                        : "border-slate-200 bg-white hover:border-slate-300"
                    )}
                  >
                    <div className={cn("rounded-lg p-2.5", card.badgeClass)}>
                      <Icon className="h-5 w-5" />
                    </div>
                    <div>
                      <div className="font-semibold text-slate-900">
                        {card.label}
                      </div>
                      <p className="mt-0.5 text-xs text-slate-500">
                        {card.description}
                      </p>
                    </div>
                  </button>
                );
              })}
            </div>
          </section>

          <section>
            <h2 className="mb-3 text-sm font-semibold uppercase tracking-wider text-slate-700">
              2. Session Mode
            </h2>
            <div className="grid gap-3 sm:grid-cols-2">
              <button
                type="button"
                onClick={() => setMode("PRACTICE")}
                className={cn(
                  "flex items-start gap-3.5 rounded-xl border p-4 text-left transition-all",
                  mode === "PRACTICE"
                    ? "border-amber-500 bg-amber-50/60 ring-2 ring-amber-500/20"
                    : "border-slate-200 bg-white hover:border-slate-300"
                )}
              >
                <div className="rounded-lg bg-amber-100 p-2.5 text-amber-700">
                  <Sparkles className="h-5 w-5" />
                </div>
                <div>
                  <div className="font-semibold text-slate-900">
                    Practice Mode (AI Clues Enabled)
                  </div>
                  <p className="mt-0.5 text-xs text-slate-500">
                    Unlock progressive 3-tier Socratic clues without penalty.
                  </p>
                </div>
              </button>

              <button
                type="button"
                onClick={() => setMode("ASSESSMENT")}
                className={cn(
                  "flex items-start gap-3.5 rounded-xl border p-4 text-left transition-all",
                  mode === "ASSESSMENT"
                    ? "border-slate-700 bg-slate-100 ring-2 ring-slate-700/20"
                    : "border-slate-200 bg-white hover:border-slate-300"
                )}
              >
                <div className="rounded-lg bg-slate-200 p-2.5 text-slate-700">
                  <Lock className="h-5 w-5" />
                </div>
                <div>
                  <div className="font-semibold text-slate-900">
                    Assessment Mode (No AI Clues)
                  </div>
                  <p className="mt-0.5 text-xs text-slate-500">
                    Independent evaluation with the AI Tutor drawer locked.
                  </p>
                </div>
              </button>
            </div>
          </section>

          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
              {error}
            </div>
          )}

          <div className="flex items-center justify-between pt-1">
            <span className="text-xs text-slate-500">
              {user
                ? `Starting as ${user.full_name} (Grade ${user.grade_level})`
                : "Select a demo student or sign in above to begin."}
            </span>
            <button
              type="button"
              disabled={!user || starting}
              onClick={handleStartSession}
              className="inline-flex items-center justify-center rounded-xl bg-indigo-600 px-6 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {starting ? "Starting Session..." : "Start Session"}
            </button>
          </div>
        </div>
      </div>

      {/* Student Progress Dashboard Card */}
      {dashboard && (
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <BarChart3 className="h-4 w-4 text-indigo-600" />
              <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-700">
                Progress Dashboard — {dashboard.user.full_name}
              </h2>
            </div>
            <div className="flex items-center gap-3">
              <span className="text-xs text-slate-500">
                {dashboard.total_sessions_completed} completed ·{" "}
                {Math.round(dashboard.overall_accuracy * 100)}% overall accuracy
              </span>
              <Link
                href="/insights"
                className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 transition hover:bg-indigo-100"
              >
                <BarChart3 className="h-3.5 w-3.5" />
                Parent &amp; Teacher Report
              </Link>
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-4">
            {SUBJECT_CARDS.map((card) => {
              const peak =
                dashboard.highest_difficulty_by_subject[card.id] ?? 0;
              return (
                <div
                  key={card.id}
                  className="rounded-xl border border-slate-200 bg-slate-50 p-3.5"
                >
                  <span
                    className={cn(
                      "inline-flex rounded-full px-2 py-0.5 text-[10px] font-semibold",
                      card.badgeClass
                    )}
                  >
                    {card.label}
                  </span>
                  <div className="mt-2 text-lg font-bold text-slate-900">
                    {peak > 0 ? `Level ${peak}/5` : "Not started"}
                  </div>
                  <div className="text-[11px] text-slate-500">
                    Peak difficulty
                  </div>
                </div>
              );
            })}
          </div>

          {dashboard.recent_sessions.length > 0 && (
            <div className="mt-5">
              <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
                Recent Sessions
              </h3>
              <div className="divide-y divide-slate-100 rounded-xl border border-slate-200">
                {dashboard.recent_sessions.map((s) => (
                  <div
                    key={s.session_id}
                    className="flex items-center justify-between px-4 py-2.5 text-xs"
                  >
                    <div className="flex items-center gap-2.5">
                      <span className="font-semibold text-slate-800">
                        {s.subject}
                      </span>
                      <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] text-slate-600">
                        {s.mode}
                      </span>
                      <span className="text-slate-500">
                        {s.correct_count}/{s.answered_count} correct
                      </span>
                    </div>
                    <Link
                      href={`/session/${s.session_id}/summary`}
                      className="font-semibold text-indigo-600 hover:text-indigo-700"
                    >
                      View Summary →
                    </Link>
                  </div>
                ))}
              </div>
            </div>
          )}
        </section>
      )}
    </main>
  );
}
