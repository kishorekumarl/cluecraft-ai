"use client";

import React from "react";
import { BlockMath, InlineMath } from "react-katex";
import { cn } from "@/lib/utils";

interface MathMarkdownProps {
  content: string;
  className?: string;
}

type Segment =
  | { type: "block-math"; value: string }
  | { type: "inline-math"; value: string }
  | { type: "text"; value: string };

function splitMathSegments(input: string): Segment[] {
  const segments: Segment[] = [];
  const pattern = /(\$\$[\s\S]+?\$\$|\$(?:\\.|[^$\n])+?\$)/g;
  let lastIndex = 0;
  let match: RegExpExecArray | null;

  while ((match = pattern.exec(input)) !== null) {
    if (match.index > lastIndex) {
      segments.push({
        type: "text",
        value: input.slice(lastIndex, match.index),
      });
    }
    const raw = match[0];
    if (raw.startsWith("$$") && raw.endsWith("$$")) {
      segments.push({ type: "block-math", value: raw.slice(2, -2).trim() });
    } else {
      segments.push({ type: "inline-math", value: raw.slice(1, -1).trim() });
    }
    lastIndex = pattern.lastIndex;
  }

  if (lastIndex < input.length) {
    segments.push({ type: "text", value: input.slice(lastIndex) });
  }
  return segments;
}

function renderInlineFormatting(text: string, keyPrefix: string): React.ReactNode[] {
  const parts = text.split(/(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g);
  return parts.map((part, idx) => {
    const key = `${keyPrefix}-${idx}`;
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return (
        <strong key={key} className="font-semibold text-slate-900">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
      return (
        <em key={key} className="italic">
          {part.slice(1, -1)}
        </em>
      );
    }
    if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
      return (
        <code
          key={key}
          className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[0.9em] text-indigo-700"
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    return <React.Fragment key={key}>{part}</React.Fragment>;
  });
}

export function MathMarkdown({ content, className }: MathMarkdownProps) {
  const paragraphs = content.split(/\n{2,}/);

  return (
    <div className={cn("space-y-3 leading-relaxed text-slate-800", className)}>
      {paragraphs.map((paragraph, pIdx) => {
        const segments = splitMathSegments(paragraph);
        return (
          <div key={pIdx} className="whitespace-pre-wrap">
            {segments.map((seg, sIdx) => {
              const key = `${pIdx}-${sIdx}`;
              if (seg.type === "block-math") {
                return (
                  <div key={key} className="my-2 overflow-x-auto py-1">
                    <BlockMath math={seg.value} />
                  </div>
                );
              }
              if (seg.type === "inline-math") {
                return (
                  <span key={key} className="mx-0.5 inline-block align-middle">
                    <InlineMath math={seg.value} />
                  </span>
                );
              }
              return (
                <React.Fragment key={key}>
                  {renderInlineFormatting(seg.value, key)}
                </React.Fragment>
              );
            })}
          </div>
        );
      })}
    </div>
  );
}
