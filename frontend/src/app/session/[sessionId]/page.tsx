"use client";

import React, { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import {
  ArrowRight,
  BookOpen,
  CheckCircle2,
  Search,
  XCircle,
} from "lucide-react";
import {
  QuestionResponse,
  SessionMode,
  submitAnswer,
  SubmitAnswerResponse,
} from "@/lib/api";
import { MathMarkdown } from "@/components/MathMarkdown";
import { TutorDrawer } from "@/components/TutorDrawer";
import { cn } from "@/lib/utils";

const TOTAL_QUESTIONS = 10;

export default function SessionWorkspacePage() {
  const params = useParams<{ sessionId: string }>();
  const router = useRouter();
  const sessionId = params.sessionId;

  const [question, setQuestion] = useState<QuestionResponse | null>(null);
  const [mode, setMode] = useState<SessionMode>("PRACTICE");
  const [selectedAnswer, setSelectedAnswer] = useState("");
  const [hintsUsed, setHintsUsed] = useState(0);
  const [questionStartTime, setQuestionStartTime] = useState<number>(Date.now());
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState<SubmitAnswerResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(true);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const raw = sessionStorage.getItem(`cluecraft:session:${sessionId}`);
    if (!raw) {
      router.replace("/");
      return;
    }
    try {
      const parsed = JSON.parse(raw) as {
        question: QuestionResponse;
        mode: SessionMode;
      };
      setQuestion(parsed.question);
      setMode(parsed.mode);
      setQuestionStartTime(Date.now());
    } catch {
      router.replace("/");
    }
  }, [sessionId, router]);

  // Keyboard shortcuts (1-5 or A-E) for MULTIPLE_CHOICE
  useEffect(() => {
    if (!question || question.question_type !== "MULTIPLE_CHOICE" || feedback) {
      return;
    }
    const choices = question.choices ?? [];
    function onKeyDown(e: KeyboardEvent) {
      const target = e.target as HTMLElement | null;
      if (target && (target.tagName === "INPUT" || target.tagName === "TEXTAREA")) {
        return;
      }
      const key = e.key.toUpperCase();
      if (/^[1-5]$/.test(key)) {
        const idx = Number(key) - 1;
        if (choices[idx]) {
          setSelectedAnswer(choices[idx].label);
        }
      } else if (/^[A-E]$/.test(key)) {
        const match = choices.find((c) => c.label.toUpperCase() === key);
        if (match) {
          setSelectedAnswer(match.label);
        }
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [question, feedback]);

  async function handleSubmit() {
    if (!question || !selectedAnswer.trim() || submitting) return;
    setSubmitting(true);
    setError(null);
    const elapsedSeconds = Math.max(
      1,
      Math.round((Date.now() - questionStartTime) / 1000)
    );

    try {
      const res = await submitAnswer({
        session_id: sessionId,
        question_id: question.question_id,
        student_answer: selectedAnswer.trim(),
        time_spent_seconds: elapsedSeconds,
        hints_used: hintsUsed,
      });
      setFeedback(res);
      if (res.next_question && typeof window !== "undefined") {
        sessionStorage.setItem(
          `cluecraft:session:${sessionId}`,
          JSON.stringify({
            question: res.next_question,
            mode,
          })
        );
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to submit answer.");
    } finally {
      setSubmitting(false);
    }
  }

  function handleNextQuestion() {
    if (!feedback) return;
    if (!feedback.next_question) {
      router.push(`/session/${sessionId}/summary`);
      return;
    }
    setQuestion(feedback.next_question);
    setFeedback(null);
    setSelectedAnswer("");
    setHintsUsed(0);
    setQuestionStartTime(Date.now());
  }

  if (!question) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm text-slate-500">
        Loading ClueCraft AI workspace...
      </div>
    );
  }

  const questionNumber = Math.min(
    TOTAL_QUESTIONS,
    question.session_progress.answered_count + 1
  );
  const currentDifficulty =
    feedback?.updated_difficulty ?? question.session_progress.current_difficulty;
  const paragraphs = question.passage
    ? question.passage.content.split(/\n{2,}/)
    : [];

  return (
    <div className="flex min-h-screen flex-col bg-slate-50">
      {/* Top Status Bar */}
      <header className="sticky top-0 z-10 border-b border-slate-200 bg-white/95 px-4 py-3 backdrop-blur sm:px-6">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-white">
              <Search className="h-4 w-4" />
            </div>
            <span className="font-bold tracking-tight text-slate-900">
              ClueCraft AI
            </span>
            <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-700">
              Grade {question.grade_level}
            </span>
            <span
              className={cn(
                "rounded-full px-2.5 py-0.5 text-xs font-semibold",
                question.subject === "AMC_MATH" &&
                  "bg-indigo-50 text-indigo-700",
                question.subject === "ELA" && "bg-amber-50 text-amber-700",
                question.subject === "SCIENCE" &&
                  "bg-emerald-50 text-emerald-700",
                question.subject === "SOCIAL_STUDIES" &&
                  "bg-sky-50 text-sky-700"
              )}
            >
              {question.subject === "AMC_MATH"
                ? "AMC 8 Math"
                : question.subject === "ELA"
                  ? "ELA"
                  : question.subject === "SCIENCE"
                    ? "Science"
                    : "Social Studies"}
            </span>
          </div>

          <div className="flex items-center gap-5">
            {/* Adaptive Difficulty Meter */}
            <div className="flex items-center gap-2">
              <span className="text-xs font-medium text-slate-500">
                Difficulty
              </span>
              <div className="flex items-center gap-1" title={`Level ${currentDifficulty} of 5`}>
                {[1, 2, 3, 4, 5].map((lvl) => (
                  <span
                    key={lvl}
                    className={cn(
                      "h-2.5 w-5 rounded-sm transition-colors",
                      lvl <= currentDifficulty ? "bg-indigo-600" : "bg-slate-200"
                    )}
                  />
                ))}
              </div>
              <span className="text-xs font-semibold text-slate-700">
                {currentDifficulty}/5
              </span>
            </div>

            <div className="text-xs font-semibold text-slate-700">
              Question {questionNumber} of {TOTAL_QUESTIONS}
            </div>
            <div className="rounded-lg bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-700">
              Score: {question.session_progress.correct_count}/
              {question.session_progress.answered_count}
            </div>
            {question.topic_filter && (
              <span className="rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-xs font-semibold text-indigo-700">
                Topic Drill: {question.topic_filter}
              </span>
            )}
            {question.mode === "MISSED_REVIEW" && (
              <span className="rounded-full border border-rose-200 bg-rose-50 px-2.5 py-1 text-xs font-semibold text-rose-700">
                Missed-Question Retry
              </span>
            )}
          </div>
        </div>
      </header>

      {/* Split-Screen Workspace */}
      <main className="mx-auto grid w-full max-w-7xl flex-1 grid-cols-1 gap-6 p-4 sm:p-6 lg:grid-cols-12">
        {/* Left Pane: Passage & Question */}
        <section
          className={cn(
            "flex flex-col gap-5",
            drawerOpen ? "lg:col-span-7" : "lg:col-span-10"
          )}
        >
          {question.passage && (
            <div className="max-h-72 overflow-y-auto rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="mb-3 flex items-center gap-2 text-indigo-700">
                <BookOpen className="h-4 w-4" />
                <h2 className="text-sm font-bold uppercase tracking-wide">
                  {question.passage.title}
                </h2>
              </div>
              <div className="space-y-3 text-sm leading-relaxed text-slate-700">
                {paragraphs.map((para, idx) => (
                  <p key={idx}>
                    <span className="mr-2 font-mono text-xs font-semibold text-slate-400">
                      ¶{idx + 1}
                    </span>
                    {para}
                  </p>
                ))}
              </div>
            </div>
          )}

          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="mb-4 flex items-center justify-between">
              <span className="rounded-md bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-600">
                {question.topic}
              </span>
              <span className="text-xs text-slate-400">
                {question.question_type === "MULTIPLE_CHOICE"
                  ? "Keys 1–5 or A–E"
                  : "Numeric / Symbolic Input"}
              </span>
            </div>

            <MathMarkdown
              content={question.prompt_latex}
              className="text-base font-medium text-slate-900"
            />

            {/* Answer Input */}
            <div className="mt-6">
              {question.question_type === "MULTIPLE_CHOICE" &&
              question.choices ? (
                <div className="space-y-2.5">
                  {question.choices.map((choice) => {
                    const isSelected = selectedAnswer === choice.label;
                    return (
                      <button
                        key={choice.label}
                        type="button"
                        disabled={Boolean(feedback)}
                        onClick={() => setSelectedAnswer(choice.label)}
                        className={cn(
                          "flex w-full items-center gap-3.5 rounded-xl border p-3.5 text-left transition-all",
                          isSelected
                            ? "border-indigo-600 bg-indigo-50/70 ring-2 ring-indigo-600/20"
                            : "border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50",
                          feedback && "cursor-default"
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
                <div className="space-y-2">
                  <input
                    type="text"
                    disabled={Boolean(feedback)}
                    value={selectedAnswer}
                    onChange={(e) => setSelectedAnswer(e.target.value)}
                    placeholder="Enter your numeric or symbolic answer (e.g. 42, 3/4, 3*sqrt(2))"
                    className="w-full rounded-xl border border-slate-200 px-4 py-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                  />
                  {selectedAnswer.trim() && (
                    <div className="rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-600">
                      Preview:{" "}
                      <MathMarkdown
                        content={`$${selectedAnswer.trim()}$`}
                        className="inline-block"
                      />
                    </div>
                  )}
                </div>
              )}
            </div>

            {error && (
              <div className="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm text-rose-700">
                {error}
              </div>
            )}

            {/* Submit or Post-Answer Feedback */}
            {!feedback ? (
              <div className="mt-6 flex justify-end">
                <button
                  type="button"
                  disabled={!selectedAnswer.trim() || submitting}
                  onClick={handleSubmit}
                  className="rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {submitting ? "Grading..." : "Submit Answer"}
                </button>
              </div>
            ) : (
              <div
                className={cn(
                  "mt-6 rounded-xl border p-4",
                  feedback.is_correct
                    ? "border-emerald-200 bg-emerald-50/70"
                    : "border-rose-200 bg-rose-50/70"
                )}
              >
                <div className="flex items-center gap-2">
                  {feedback.is_correct ? (
                    <CheckCircle2 className="h-5 w-5 text-emerald-600" />
                  ) : (
                    <XCircle className="h-5 w-5 text-rose-600" />
                  )}
                  <span
                    className={cn(
                      "text-sm font-bold",
                      feedback.is_correct ? "text-emerald-900" : "text-rose-900"
                    )}
                  >
                    {feedback.is_correct
                      ? "Correct!"
                      : `Not quite — Correct answer: ${feedback.correct_answer}`}
                  </span>
                </div>

                {feedback.explanation && (
                  <MathMarkdown
                    content={feedback.explanation}
                    className="mt-2 text-sm text-slate-700"
                  />
                )}

                <div className="mt-4 flex justify-end">
                  <button
                    type="button"
                    onClick={handleNextQuestion}
                    className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-indigo-700"
                  >
                    {feedback.next_question
                      ? "Next Question"
                      : "View Session Summary"}
                    <ArrowRight className="h-4 w-4" />
                  </button>
                </div>
              </div>
            )}
          </div>
        </section>

        {/* Right Pane: Collapsible ClueCraft AI Tutor */}
        <div
          className={cn(
            "lg:h-[calc(100vh-7.5rem)] lg:sticky lg:top-20",
            drawerOpen ? "lg:col-span-5" : "lg:col-span-2"
          )}
        >
          <TutorDrawer
            sessionId={sessionId}
            questionId={question.question_id}
            gradeLevel={question.grade_level}
            mode={mode}
            currentDraftAnswer={selectedAnswer}
            isOpen={drawerOpen}
            onToggle={() => setDrawerOpen((prev) => !prev)}
            onHintUsed={() => setHintsUsed((prev) => prev + 1)}
          />
        </div>
      </main>
    </div>
  );
}
