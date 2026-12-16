"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  Award,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  RotateCcw,
  Sparkles,
  XCircle,
} from "lucide-react";
import { MathMarkdown } from "@/components/MathMarkdown";
import {
  MockExamResultResponse,
  sendTutorMessage,
  submitMockExam,
} from "@/lib/api";
import { cn } from "@/lib/utils";

function getBenchmarkBadge(score: number): { label: string; style: string } {
  if (score >= 18) {
    return {
      label: "Distinction (18+)",
      style: "bg-emerald-100 text-emerald-800 border-emerald-300",
    };
  }
  if (score >= 15) {
    return {
      label: "Honor Roll (15+)",
      style: "bg-indigo-100 text-indigo-800 border-indigo-300",
    };
  }
  if (score >= 10) {
    return {
      label: "Achievement Roll",
      style: "bg-amber-100 text-amber-800 border-amber-300",
    };
  }
  return {
    label: "Completed",
    style: "bg-slate-100 text-slate-700 border-slate-200",
  };
}

export default function MockExamResultsPage() {
  const params = useParams<{ sessionId: string }>();
  const sessionId = params.sessionId;

  const [result, setResult] = useState<MockExamResultResponse | null>(null);
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [aiReplies, setAiReplies] = useState<Record<string, string>>({});
  const [askingId, setAskingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (typeof window !== "undefined") {
      const cached = sessionStorage.getItem(
        `cluecraft:mock-result:${sessionId}`
      );
      if (cached) {
        try {
          setResult(JSON.parse(cached) as MockExamResultResponse);
          return;
        } catch {
          // Fall back to API.
        }
      }
    }
    submitMockExam(sessionId)
      .then(setResult)
      .catch((err: unknown) => {
        setError(
          err instanceof Error ? err.message : "Failed to load exam results."
        );
      });
  }, [sessionId]);

  async function handleAskTutor(questionId: string, studentAnswer: string) {
    setAskingId(questionId);
    try {
      const res = await sendTutorMessage({
        session_id: sessionId,
        question_id: questionId,
        student_message:
          "Please explain how to solve this AMC 8 problem step by step.",
        current_draft_answer: studentAnswer || null,
      });
      setAiReplies((prev) => ({ ...prev, [questionId]: res.reply_markdown }));
    } catch (err: unknown) {
      setAiReplies((prev) => ({
        ...prev,
        [questionId]:
          err instanceof Error ? err.message : "Could not reach AI Tutor.",
      }));
    } finally {
      setAskingId(null);
    }
  }

  if (error) {
    return (
      <main className="mx-auto flex min-h-screen max-w-xl items-center justify-center px-4">
        <div className="rounded-2xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-700">
          {error}
        </div>
      </main>
    );
  }

  if (!result) {
    return (
      <main className="flex min-h-screen items-center justify-center text-sm text-slate-500">
        Loading AMC 8 score report...
      </main>
    );
  }

  const badge = getBenchmarkBadge(result.total_score);
  const mins = Math.floor(result.time_taken_seconds / 60);
  const secs = result.time_taken_seconds % 60;

  return (
    <main className="mx-auto min-h-screen max-w-4xl px-4 py-10 sm:px-6">
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-200 pb-6">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-indigo-100 text-indigo-700">
              <Award className="h-6 w-6" />
            </div>
            <div>
              <h1 className="text-2xl font-bold text-slate-900">
                AMC 8 Mock Exam Results
              </h1>
              <span
                className={cn(
                  "mt-1 inline-flex rounded-full border px-3 py-0.5 text-xs font-semibold",
                  badge.style
                )}
              >
                {badge.label}
              </span>
            </div>
          </div>

          <Link
            href="/"
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700"
          >
            <RotateCcw className="h-4 w-4" />
            Back to Home
          </Link>
        </div>

        {/* Score Summary */}
        <div className="mt-6 grid gap-4 sm:grid-cols-4">
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
            <div className="text-xs font-semibold uppercase text-slate-500">
              Official Score
            </div>
            <div className="mt-1 text-3xl font-bold text-indigo-600">
              {result.total_score}{" "}
              <span className="text-base font-medium text-slate-400">
                / {result.max_score}
              </span>
            </div>
          </div>
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
            <div className="text-xs font-semibold uppercase text-slate-500">
              Answered
            </div>
            <div className="mt-1 text-2xl font-bold text-slate-900">
              {result.answered_count}
            </div>
          </div>
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
            <div className="text-xs font-semibold uppercase text-slate-500">
              Left Blank
            </div>
            <div className="mt-1 text-2xl font-bold text-slate-900">
              {result.blank_count}
            </div>
          </div>
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
            <div className="text-xs font-semibold uppercase text-slate-500">
              Time Used
            </div>
            <div className="mt-1 text-2xl font-bold text-slate-900">
              {mins}m {secs}s
            </div>
          </div>
        </div>

        {/* Topic Breakdown */}
        <section className="mt-8">
          <h2 className="mb-3 text-sm font-semibold uppercase tracking-wider text-slate-700">
            Topic Accuracy
          </h2>
          <div className="grid gap-3 sm:grid-cols-2">
            {result.topic_breakdown.map((t) => (
              <div
                key={t.topic}
                className="rounded-xl border border-slate-200 p-3.5"
              >
                <div className="flex justify-between text-xs font-semibold">
                  <span className="text-slate-800">{t.topic}</span>
                  <span className="text-slate-600">
                    {t.correct}/{t.total} ({Math.round(t.accuracy * 100)}%)
                  </span>
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* Question-by-Question Review */}
        <section className="mt-8">
          <h2 className="mb-3 text-sm font-semibold uppercase tracking-wider text-slate-700">
            Question-by-Question Review
          </h2>
          <div className="space-y-3">
            {result.review_items.map((item) => {
              const isOpen = expandedId === item.question_id;
              return (
                <div
                  key={item.question_id}
                  className="rounded-xl border border-slate-200 bg-white"
                >
                  <button
                    type="button"
                    onClick={() =>
                      setExpandedId(isOpen ? null : item.question_id)
                    }
                    className="flex w-full items-center justify-between px-4 py-3 text-left"
                  >
                    <div className="flex items-center gap-3">
                      {item.is_correct ? (
                        <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                      ) : (
                        <XCircle className="h-4 w-4 text-rose-500" />
                      )}
                      <span className="text-sm font-semibold text-slate-900">
                        Problem {item.question_number} · {item.topic}
                      </span>
                      <span className="text-xs text-slate-500">
                        Your answer: {item.student_answer || "Blank"} · Correct:{" "}
                        {item.correct_answer}
                      </span>
                    </div>
                    {isOpen ? (
                      <ChevronUp className="h-4 w-4 text-slate-400" />
                    ) : (
                      <ChevronDown className="h-4 w-4 text-slate-400" />
                    )}
                  </button>

                  {isOpen && (
                    <div className="border-t border-slate-100 bg-slate-50/60 p-4 text-sm">
                      <MathMarkdown content={item.prompt_latex} />
                      <div className="mt-3 space-y-1.5">
                        <div className="text-xs font-semibold uppercase text-slate-500">
                          Solution Steps
                        </div>
                        {item.solution_steps.map((step, idx) => (
                          <MathMarkdown
                            key={idx}
                            content={`${idx + 1}. ${step}`}
                            className="text-xs text-slate-700"
                          />
                        ))}
                      </div>

                      <div className="mt-4">
                        <button
                          type="button"
                          disabled={askingId === item.question_id}
                          onClick={() =>
                            handleAskTutor(
                              item.question_id,
                              item.student_answer
                            )
                          }
                          className="inline-flex items-center gap-1.5 rounded-lg bg-amber-100 px-3 py-1.5 text-xs font-semibold text-amber-900 hover:bg-amber-200 disabled:opacity-50"
                        >
                          <Sparkles className="h-3.5 w-3.5" />
                          {askingId === item.question_id
                            ? "Asking ClueCraft AI..."
                            : "Ask ClueCraft AI Tutor to Explain"}
                        </button>
                        {aiReplies[item.question_id] && (
                          <div className="mt-3 rounded-xl border border-amber-200 bg-white p-3.5">
                            <MathMarkdown
                              content={aiReplies[item.question_id]}
                              className="text-xs"
                            />
                          </div>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </section>
      </div>
    </main>
  );
}
