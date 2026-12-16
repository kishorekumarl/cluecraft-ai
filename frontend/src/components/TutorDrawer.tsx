"use client";

import React, { useEffect, useState } from "react";
import {
  CheckCircle2,
  ChevronRight,
  Lock,
  Send,
  Sparkles,
  XCircle,
} from "lucide-react";
import {
  getTutorHistory,
  sendTutorMessage,
  SessionMode,
  TutorHistoryMessage,
} from "@/lib/api";
import { MathMarkdown } from "@/components/MathMarkdown";
import { cn } from "@/lib/utils";

interface TutorDrawerProps {
  sessionId: string;
  questionId: string;
  gradeLevel: 6 | 7 | 8;
  mode: SessionMode;
  currentDraftAnswer: string;
  isOpen: boolean;
  onToggle: () => void;
  onHintUsed: () => void;
}

interface ChatItem {
  id: string;
  role: "USER" | "ASSISTANT";
  content: string;
  hint_level: number;
  step_verified?: boolean | null;
}

const CLUE_TIERS = [
  { level: 1, label: "Clue 1: Nudge" },
  { level: 2, label: "Clue 2: First Step" },
  { level: 3, label: "Clue 3: Worked Example" },
];

export function TutorDrawer({
  sessionId,
  questionId,
  gradeLevel,
  mode,
  currentDraftAnswer,
  isOpen,
  onToggle,
  onHintUsed,
}: TutorDrawerProps) {
  const [messages, setMessages] = useState<ChatItem[]>([]);
  const [input, setInput] = useState("");
  const [hintLevel, setHintLevel] = useState<number>(0);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (mode === "ASSESSMENT") {
      setMessages([]);
      setHintLevel(0);
      return;
    }

    let active = true;
    getTutorHistory(sessionId, questionId)
      .then((rows: TutorHistoryMessage[]) => {
        if (!active) return;
        setMessages(
          rows.map((r) => ({
            id: r.id,
            role: r.role,
            content: r.content,
            hint_level: r.hint_level,
          }))
        );
        const maxHint = rows.reduce(
          (acc, r) => (r.role === "ASSISTANT" ? Math.max(acc, r.hint_level) : acc),
          0
        );
        setHintLevel(maxHint);
      })
      .catch(() => {
        // Ignore history fetch errors on fresh questions.
      });
    return () => {
      active = false;
    };
  }, [sessionId, questionId, mode]);

  async function handleSend(text: string) {
    const trimmed = text.trim();
    if (!trimmed || sending || mode === "ASSESSMENT") return;

    setSending(true);
    setError(null);
    setInput("");

    const optimisticUser: ChatItem = {
      id: `local-user-${Date.now()}`,
      role: "USER",
      content: trimmed,
      hint_level: 0,
    };
    setMessages((prev) => [...prev, optimisticUser]);

    try {
      const res = await sendTutorMessage({
        session_id: sessionId,
        question_id: questionId,
        student_message: trimmed,
        current_draft_answer: currentDraftAnswer || null,
      });

      setHintLevel(res.hint_level);
      onHintUsed();

      setMessages((prev) => [
        ...prev,
        {
          id: `local-assistant-${Date.now()}`,
          role: "ASSISTANT",
          content: res.reply_markdown,
          hint_level: res.hint_level,
          step_verified: res.step_verified,
        },
      ]);
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Failed to reach ClueCraft AI Tutor."
      );
    } finally {
      setSending(false);
    }
  }

  if (!isOpen) {
    return (
      <button
        type="button"
        onClick={onToggle}
        className="flex items-center gap-2 self-start rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-sm font-semibold text-amber-800 shadow-sm transition hover:bg-amber-100"
      >
        <Sparkles className="h-4 w-4" />
        Open ClueCraft AI Tutor
      </button>
    );
  }

  const starterChips = [
    "Give me a starting clue",
    "Check my current step",
    `Explain this concept for Grade ${gradeLevel}`,
  ];

  return (
    <aside className="flex h-full flex-col rounded-2xl border border-slate-200 bg-white shadow-sm">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
        <div className="flex items-center gap-2">
          <div className="rounded-lg bg-amber-100 p-1.5 text-amber-700">
            <Sparkles className="h-4 w-4" />
          </div>
          <div>
            <h2 className="text-sm font-semibold text-slate-900">
              ClueCraft AI Tutor
            </h2>
            <p className="text-xs text-slate-500">
              {mode === "ASSESSMENT"
                ? "Locked during Assessment"
                : `Grade ${gradeLevel} Socratic Guide`}
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={onToggle}
          className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-100 hover:text-slate-700"
          title="Collapse Tutor Drawer"
        >
          <ChevronRight className="h-4 w-4" />
        </button>
      </div>

      {mode === "ASSESSMENT" ? (
        <div className="flex flex-1 flex-col items-center justify-center p-6 text-center">
          <div className="mb-3 rounded-full bg-slate-100 p-3 text-slate-500">
            <Lock className="h-6 w-6" />
          </div>
          <span className="inline-flex rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-700">
            Assessment Mode Active
          </span>
          <p className="mt-3 max-w-xs text-sm text-slate-500">
            AI clues are disabled during Assessment Mode so you can test your
            independent mastery.
          </p>
        </div>
      ) : (
        <>
          {/* Clue Tier Indicator */}
          <div className="border-b border-slate-100 bg-slate-50/70 px-4 py-2.5">
            <div className="flex flex-wrap gap-1.5">
              {CLUE_TIERS.map((tier) => {
                const active = hintLevel >= tier.level;
                return (
                  <span
                    key={tier.level}
                    className={cn(
                      "rounded-full px-2.5 py-0.5 text-[11px] font-semibold transition",
                      active
                        ? "bg-amber-100 text-amber-800 ring-1 ring-amber-300"
                        : "bg-white text-slate-400 ring-1 ring-slate-200"
                    )}
                  >
                    {tier.label}
                  </span>
                );
              })}
            </div>
          </div>

          {/* Messages */}
          <div className="flex-1 space-y-3 overflow-y-auto p-4">
            {messages.length === 0 && (
              <div className="rounded-xl border border-dashed border-amber-200 bg-amber-50/50 p-3.5 text-xs text-amber-900">
                Stuck on a step? Ask for a clue or share your current work—I&apos;ll
                guide you without spoiling the answer.
              </div>
            )}

            {messages.map((msg) => (
              <div
                key={msg.id}
                className={cn(
                  "rounded-xl px-3.5 py-2.5 text-sm",
                  msg.role === "USER"
                    ? "ml-6 bg-indigo-600 text-white"
                    : "mr-4 border border-slate-200 bg-slate-50 text-slate-800"
                )}
              >
                {msg.role === "USER" ? (
                  <p className="whitespace-pre-wrap">{msg.content}</p>
                ) : (
                  <div>
                    <div className="mb-1.5 flex items-center gap-2">
                      <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-semibold text-amber-800">
                        Clue {msg.hint_level}
                      </span>
                      {msg.step_verified === true && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-semibold text-emerald-800">
                          <CheckCircle2 className="h-3 w-3" />
                          Step Validated
                        </span>
                      )}
                      {msg.step_verified === false && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-rose-100 px-2 py-0.5 text-[10px] font-semibold text-rose-800">
                          <XCircle className="h-3 w-3" />
                          Check Step
                        </span>
                      )}
                    </div>
                    <MathMarkdown content={msg.content} className="text-sm" />
                  </div>
                )}
              </div>
            ))}

            {sending && (
              <div className="mr-4 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs text-slate-500">
                Thinking through your clue...
              </div>
            )}
          </div>

          {/* Starter Chips & Input */}
          <div className="border-t border-slate-200 p-3">
            <div className="mb-2.5 flex flex-wrap gap-1.5">
              {starterChips.map((chip) => (
                <button
                  key={chip}
                  type="button"
                  disabled={sending}
                  onClick={() => handleSend(chip)}
                  className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700 transition hover:border-amber-300 hover:bg-amber-50 hover:text-amber-900 disabled:opacity-50"
                >
                  {chip}
                </button>
              ))}
            </div>

            {error && (
              <p className="mb-2 text-xs text-rose-600">{error}</p>
            )}

            <form
              onSubmit={(e) => {
                e.preventDefault();
                handleSend(input);
              }}
              className="flex items-center gap-2"
            >
              <input
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Ask a question or share a step..."
                className="flex-1 rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
              />
              <button
                type="submit"
                disabled={sending || !input.trim()}
                className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600 text-white transition hover:bg-indigo-700 disabled:opacity-50"
                aria-label="Send message"
              >
                <Send className="h-4 w-4" />
              </button>
            </form>
          </div>
        </>
      )}
    </aside>
  );
}
