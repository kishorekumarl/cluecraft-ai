"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import {
  AlertTriangle,
  ChevronLeft,
  ChevronRight,
  Clock,
  Eraser,
  Flag,
  Search,
} from "lucide-react";
import { MathMarkdown } from "@/components/MathMarkdown";
import {
  getMockExamState,
  MockExamSavedAnswer,
  MockExamStateResponse,
  saveMockExamAnswer,
  submitMockExam,
} from "@/lib/api";
import { cn } from "@/lib/utils";

function formatCountdown(totalSeconds: number): string {
  const clamped = Math.max(0, totalSeconds);
  const mins = Math.floor(clamped / 60);
  const secs = clamped % 60;
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

export default function MockExamPage() {
  const params = useParams<{ sessionId: string }>();
  const router = useRouter();
  const sessionId = params.sessionId;

  const [exam, setExam] = useState<MockExamStateResponse | null>(null);
  const [answers, setAnswers] = useState<Record<string, MockExamSavedAnswer>>({});
  const [currentIndex, setCurrentIndex] = useState(0);
  const [remainingSeconds, setRemainingSeconds] = useState<number>(2400);
  const [showConfirmModal, setShowConfirmModal] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const autoSubmittedRef = useRef(false);

  const handleFinalSubmit = useCallback(async () => {
    if (submitting) return;
    setSubmitting(true);
    setError(null);
    try {
      const result = await submitMockExam(sessionId);
      if (typeof window !== "undefined") {
        sessionStorage.setItem(
          `cluecraft:mock-result:${sessionId}`,
          JSON.stringify(result)
        );
      }
      router.push(`/mock-exam/${sessionId}/results`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to submit exam.");
      setSubmitting(false);
    }
  }, [sessionId, router, submitting]);

  useEffect(() => {
    let active = true;
    getMockExamState(sessionId)
      .then((data) => {
        if (!active) return;
        setExam(data);
        setAnswers(data.saved_answers);
        const expiresMs = new Date(data.expires_at).getTime();
        const serverMs = new Date(data.server_now).getTime();
        setRemainingSeconds(Math.max(0, Math.floor((expiresMs - serverMs) / 1000)));
      })
      .catch((err: unknown) => {
        if (active) {
          setError(err instanceof Error ? err.message : "Failed to load exam.");
        }
      });
    return () => {
      active = false;
    };
  }, [sessionId]);

  useEffect(() => {
    if (!exam) return;
    const timer = setInterval(() => {
      setRemainingSeconds((prev) => {
        if (prev <= 1) {
          clearInterval(timer);
          if (!autoSubmittedRef.current) {
            autoSubmittedRef.current = true;
            void handleFinalSubmit();
          }
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => clearInterval(timer);
  }, [exam, handleFinalSubmit]);

  async function updateAnswer(questionId: string, nextAnswer: string) {
    const prev = answers[questionId] ?? { student_answer: "", is_flagged: false };
    setAnswers((curr) => ({
      ...curr,
      [questionId]: { ...prev, student_answer: nextAnswer },
    }));
    try {
      await saveMockExamAnswer(sessionId, {
        question_id: questionId,
        student_answer: nextAnswer,
      });
    } catch {
      // Ignore transient auto-save errors; user can still submit.
    }
  }

  async function toggleFlag(questionId: string) {
    const prev = answers[questionId] ?? { student_answer: "", is_flagged: false };
    const nextFlag = !prev.is_flagged;
    setAnswers((curr) => ({
      ...curr,
      [questionId]: { ...prev, is_flagged: nextFlag },
    }));
    try {
      await saveMockExamAnswer(sessionId, {
        question_id: questionId,
        is_flagged: nextFlag,
      });
    } catch {
      // Ignore transient auto-save errors.
    }
  }

  if (error && !exam) {
    return (
      <main className="mx-auto flex min-h-screen max-w-xl items-center justify-center px-4">
        <div className="rounded-2xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-700">
          {error}
        </div>
      </main>
    );
  }

  if (!exam || exam.questions.length === 0) {
    return (
      <main className="flex min-h-screen items-center justify-center text-sm text-slate-500">
        Loading AMC 8 Mock Exam...
      </main>
    );
  }

  const currentQ = exam.questions[currentIndex];
  const currentSaved = answers[currentQ.question_id] ?? {
    student_answer: "",
    is_flagged: false,
  };

  const unansweredCount = exam.questions.filter(
    (q) => !(answers[q.question_id]?.student_answer ?? "").trim()
  ).length;
  const flaggedCount = exam.questions.filter(
    (q) => answers[q.question_id]?.is_flagged
  ).length;

  const isLowTime = remainingSeconds < 300;
  const isCriticalTime = remainingSeconds < 60;

  return (
    <div className="flex min-h-screen flex-col bg-slate-50">
      {/* Exam Header Bar */}
      <header className="sticky top-0 z-10 border-b border-slate-200 bg-white px-4 py-3 shadow-sm sm:px-6">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-white">
              <Search className="h-4 w-4" />
            </div>
            <div>
              <div className="text-sm font-bold text-slate-900">
                AMC 8 Timed Mock Exam
              </div>
              <div className="text-xs text-slate-500">
                Question {currentQ.question_number} of {exam.questions.length}
              </div>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <div
              className={cn(
                "inline-flex items-center gap-2 rounded-xl px-3.5 py-2 font-mono text-sm font-bold",
                isCriticalTime
                  ? "animate-pulse bg-rose-100 text-rose-700 ring-1 ring-rose-300"
                  : isLowTime
                    ? "bg-amber-100 text-amber-800 ring-1 ring-amber-300"
                    : "bg-slate-100 text-slate-800"
              )}
            >
              <Clock className="h-4 w-4" />
              {formatCountdown(remainingSeconds)}
            </div>

            <button
              type="button"
              onClick={() => setShowConfirmModal(true)}
              className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-indigo-700"
            >
              Submit Exam
            </button>
          </div>
        </div>

        {/* Question Palette Strip */}
        <div className="mx-auto mt-3 flex max-w-6xl flex-wrap gap-1.5">
          {exam.questions.map((q, idx) => {
            const saved = answers[q.question_id];
            const isAnswered = Boolean(saved?.student_answer?.trim());
            const isFlagged = Boolean(saved?.is_flagged);
            const isCurrent = idx === currentIndex;
            return (
              <button
                key={q.question_id}
                type="button"
                onClick={() => setCurrentIndex(idx)}
                className={cn(
                  "relative flex h-8 w-8 items-center justify-center rounded-lg text-xs font-semibold transition",
                  isAnswered
                    ? "bg-indigo-600 text-white"
                    : "bg-slate-100 text-slate-700 hover:bg-slate-200",
                  isCurrent && "ring-2 ring-indigo-600 ring-offset-1"
                )}
              >
                {q.question_number}
                {isFlagged && (
                  <span className="absolute -right-0.5 -top-0.5 h-2.5 w-2.5 rounded-full bg-amber-400 ring-2 ring-white" />
                )}
              </button>
            );
          })}
        </div>
      </header>

      {/* Main Single-Column Exam Workspace */}
      <main className="mx-auto w-full max-w-3xl flex-1 px-4 py-8 sm:px-6">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
          <div className="mb-4 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <span className="rounded-md bg-indigo-50 px-2.5 py-1 text-xs font-semibold text-indigo-700">
                Problem {currentQ.question_number}
              </span>
              <span className="rounded-md bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-600">
                {currentQ.topic}
              </span>
            </div>

            <button
              type="button"
              onClick={() => toggleFlag(currentQ.question_id)}
              className={cn(
                "inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold transition",
                currentSaved.is_flagged
                  ? "border-amber-300 bg-amber-50 text-amber-800"
                  : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
              )}
            >
              <Flag className="h-3.5 w-3.5" />
              {currentSaved.is_flagged ? "Flagged" : "Flag for Review"}
            </button>
          </div>

          <MathMarkdown
            content={currentQ.prompt_latex}
            className="text-base font-medium text-slate-900"
          />

          <div className="mt-6">
            {currentQ.question_type === "MULTIPLE_CHOICE" && currentQ.choices ? (
              <div className="space-y-2.5">
                {currentQ.choices.map((choice) => {
                  const isSelected = currentSaved.student_answer === choice.label;
                  return (
                    <button
                      key={choice.label}
                      type="button"
                      onClick={() =>
                        updateAnswer(currentQ.question_id, choice.label)
                      }
                      className={cn(
                        "flex w-full items-center gap-3.5 rounded-xl border p-3.5 text-left transition-all",
                        isSelected
                          ? "border-indigo-600 bg-indigo-50/70 ring-2 ring-indigo-600/20"
                          : "border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50"
                      )}
                    >
                      <span
                        className={cn(
                          "flex h-7 w-7 shrink-0 items-center justify-center rounded-lg text-xs font-bold",
                          isSelected
                            ? "bg-indigo-600 text-white"
                            : "bg-slate-100 text-slate-700"
                        )}
                      >
                        {choice.label}
                      </span>
                      <MathMarkdown
                        content={choice.text}
                        className="text-sm text-slate-800"
                      />
                    </button>
                  );
                })}
              </div>
            ) : (
              <input
                type="text"
                value={currentSaved.student_answer}
                onChange={(e) =>
                  updateAnswer(currentQ.question_id, e.target.value)
                }
                placeholder="Enter your numeric or symbolic answer"
                className="w-full rounded-xl border border-slate-200 px-4 py-3 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none"
              />
            )}

            {currentSaved.student_answer && (
              <button
                type="button"
                onClick={() => updateAnswer(currentQ.question_id, "")}
                className="mt-3 inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-slate-800"
              >
                <Eraser className="h-3.5 w-3.5" />
                Clear Selection
              </button>
            )}
          </div>

          {error && (
            <div className="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-700">
              {error}
            </div>
          )}

          {/* Previous / Next Navigation */}
          <div className="mt-8 flex items-center justify-between border-t border-slate-100 pt-4">
            <button
              type="button"
              disabled={currentIndex === 0}
              onClick={() => setCurrentIndex((i) => Math.max(0, i - 1))}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-40"
            >
              <ChevronLeft className="h-4 w-4" />
              Previous
            </button>

            <button
              type="button"
              disabled={currentIndex >= exam.questions.length - 1}
              onClick={() =>
                setCurrentIndex((i) =>
                  Math.min(exam.questions.length - 1, i + 1)
                )
              }
              className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-indigo-700 disabled:opacity-40"
            >
              Next
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
        </div>
      </main>

      {/* Submit Confirmation Modal */}
      {showConfirmModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 px-4">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl">
            <div className="flex items-center gap-3">
              <div className="rounded-full bg-amber-100 p-2.5 text-amber-700">
                <AlertTriangle className="h-5 w-5" />
              </div>
              <h3 className="text-base font-bold text-slate-900">
                Submit AMC 8 Mock Exam?
              </h3>
            </div>
            <p className="mt-3 text-sm text-slate-600">
              You have <strong>{unansweredCount}</strong> unanswered and{" "}
              <strong>{flaggedCount}</strong> flagged question(s). Once
              submitted, your exam will be scored immediately.
            </p>
            <div className="mt-6 flex justify-end gap-2.5">
              <button
                type="button"
                disabled={submitting}
                onClick={() => setShowConfirmModal(false)}
                className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                Continue Exam
              </button>
              <button
                type="button"
                disabled={submitting}
                onClick={handleFinalSubmit}
                className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                {submitting ? "Scoring..." : "Confirm Submit"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
