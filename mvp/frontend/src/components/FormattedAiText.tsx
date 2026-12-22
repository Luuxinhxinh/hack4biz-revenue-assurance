"use client";

import type { ReactNode } from "react";
import { plainVi } from "@/lib/vi";

function renderInline(text: string): ReactNode[] {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return parts.map((part, i) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return (
        <strong key={i} className="font-semibold text-slate-900">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
      return (
        <code
          key={i}
          className="rounded bg-slate-100 px-1 py-0.5 font-mono text-[11px] text-slate-800"
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    return part;
  });
}

export interface FormattedAiTextProps {
  text: string;
}

export default function FormattedAiText({ text }: FormattedAiTextProps) {
  const lines = plainVi(text).split("\n");

  return (
    <div className="space-y-1.5 leading-relaxed">
      {lines.map((raw, idx) => {
        const expanded = raw.replace(/\t/g, "  ");
        const indentSpaces = expanded.match(/^(\s*)/)?.[1].length ?? 0;
        const line = expanded.trim();
        if (!line) return null;

        if (/^-{3,}$/.test(line)) {
          return <hr key={idx} className="my-2 border-slate-200" />;
        }

        const headingMatch = line.match(/^#{1,4}\s+(.+)$/);
        if (headingMatch) {
          return (
            <p
              key={idx}
              className="border-t border-slate-100 pt-2 text-[13px] font-bold text-[#006837] first:border-t-0 first:pt-0"
            >
              {renderInline(headingMatch[1])}
            </p>
          );
        }

        const numberedSectionMatch = line.match(/^(\d+\.)\s+(.+)$/);
        if (numberedSectionMatch && indentSpaces < 2) {
          return (
            <p
              key={idx}
              className="border-t border-slate-100 pt-2 text-[13px] font-bold text-[#006837] first:border-t-0 first:pt-0"
            >
              {numberedSectionMatch[1]} {renderInline(numberedSectionMatch[2])}
            </p>
          );
        }

        const bulletMatch = line.match(/^(?:[•*\-]|\d+\.)\s+(.+)$/);
        if (bulletMatch) {
          const content = bulletMatch[1];
          const isSubLevel = indentSpaces >= 2;
          const isGroupHeader =
            !isSubLevel &&
            /^\*\*[^*]+:?\*\*:?$/.test(content.trim());

          if (isGroupHeader) {
            return (
              <p
                key={idx}
                className="pt-1.5 text-[12px] font-semibold text-slate-900"
              >
                {renderInline(content)}
              </p>
            );
          }

          if (isSubLevel) {
            const subPad = indentSpaces >= 6 ? "pl-7" : "pl-4";
            return (
              <div
                key={idx}
                className={`ml-1.5 flex items-start gap-2 border-l-2 border-emerald-100 ${subPad}`}
              >
                <span className="mt-[1px] shrink-0 text-slate-400">–</span>
                <span className="min-w-0 flex-1 text-slate-700">
                  {renderInline(content)}
                </span>
              </div>
            );
          }

          const numPrefix = /^\d+\./.test(line) ? line.match(/^\d+\./)?.[0] : "•";
          return (
            <div key={idx} className="flex items-start gap-2 pl-1">
              <span className="mt-[1px] shrink-0 font-bold text-[#008446]">
                {numPrefix}
              </span>
              <span className="min-w-0 flex-1">{renderInline(content)}</span>
            </div>
          );
        }

        return <p key={idx}>{renderInline(line)}</p>;
      })}
    </div>
  );
}
