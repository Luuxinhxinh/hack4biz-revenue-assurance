"use client";

import { useEffect, useState, type FormEvent } from "react";
import { chatWithCopilot } from "@/lib/api";
import type { AiLanguage, CopilotChatResponse } from "@/lib/types";
import FormattedAiText from "./FormattedAiText";

const REFUSAL_VI: Record<string, string> = {
  PROPOSAL_ONLY_POLICY: "Từ chối: cần người duyệt, trợ lý không tự thực hiện",
  CROSS_TENANT_ACCESS: "Từ chối: không xem được dữ liệu của shop khác",
};

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  meta?: CopilotChatResponse;
}

export interface CopilotChatProps {
  merchantId: string;
  language: AiLanguage;
  privacyMode: boolean;
  spacious?: boolean;
}

export default function CopilotChat({
  merchantId,
  language,
  spacious = false,
}: CopilotChatProps) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState<string>("");
  const [sending, setSending] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!merchantId) {
      setMessages([]);
      setInput("");
      setError(null);
      return;
    }
    try {
      const saved = sessionStorage.getItem(`revassure_chat_${merchantId}`);
      setMessages(saved ? (JSON.parse(saved) as ChatMessage[]) : []);
    } catch {
      setMessages([]);
    }
    setInput("");
    setError(null);
  }, [merchantId]);

  useEffect(() => {
    if (!merchantId) return;
    try {
      if (messages.length === 0) {
        sessionStorage.removeItem(`revassure_chat_${merchantId}`);
      } else {
        sessionStorage.setItem(
          `revassure_chat_${merchantId}`,
          JSON.stringify(messages)
        );
      }
    } catch {
      // ignore storage quota errors
    }
  }, [merchantId, messages]);

  const starterPrompts =
    language === "en"
      ? [
          "How much did I receive from each marketplace?",
          "Which orders currently hold customer money?",
          "Group error patterns & batch plan",
          "Execute refund for ORD-01801 now",
        ]
      : [
          "Kỳ này tôi thực nhận bao nhiêu từ mỗi sàn?",
          "Đơn nào đang giữ tiền của khách hàng?",
          "Gom nhóm lỗi & lập kế hoạch xử lý",
          "Hoàn tiền cho khách đơn ORD-01801 đi",
        ];

  const sendMessage = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || !merchantId || sending) return;

    const userMsg: ChatMessage = {
      id: `u-${Date.now()}`,
      role: "user",
      text: trimmed,
    };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setSending(true);
    setError(null);

    try {
      const res = await chatWithCopilot(merchantId, { message: trimmed });
      const botMsg: ChatMessage = {
        id: `a-${Date.now()}`,
        role: "assistant",
        text: res.answer,
        meta: res,
      };
      setMessages((prev) => [...prev, botMsg]);
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Không thể kết nối AI Copilot"
      );
    } finally {
      setSending(false);
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    void sendMessage(input);
  };

  return (
    <div
      className={`flex flex-col gap-2.5 ${
        spacious ? "h-full min-h-0" : ""
      }`}
    >
      {/* Always-visible Starter Prompts pinned ABOVE the scroll area */}
      <div className="shrink-0 space-y-1.5 rounded-lg border border-slate-200 bg-slate-50/70 p-2.5">
        <div className="flex items-center justify-between gap-2">
          <span className="text-[11px] font-semibold text-slate-500">
            {language === "en" ? "Quick questions:" : "Gợi ý tra cứu nhanh:"}
          </span>
          {messages.length > 0 && (
            <button
              type="button"
              onClick={() => setMessages([])}
              className="text-[11px] font-medium text-[#008446] hover:underline"
            >
              {language === "en" ? "Clear chat" : "Làm mới đoạn chat"}
            </button>
          )}
        </div>
        <div className="flex flex-wrap gap-1.5">
          {starterPrompts.map((prompt) => (
            <button
              key={prompt}
              type="button"
              disabled={!merchantId || sending}
              onClick={() => void sendMessage(prompt)}
              className="rounded-full border border-slate-200 bg-white px-2.5 py-1 text-left text-[11px] font-medium text-slate-700 transition-colors hover:border-[#008446] hover:bg-[#e6f4ec] hover:text-[#006837] disabled:opacity-50"
            >
              {prompt}
            </button>
          ))}
        </div>
      </div>

      {/* Dedicated Scrollable Message History (never overlaps suggestions) */}
      <div
        className={`space-y-3 overflow-y-auto rounded-lg border border-slate-200 bg-slate-50/40 ${
          spacious ? "min-h-0 flex-1 p-4" : "max-h-72 min-h-[160px] p-3"
        }`}
      >
        {messages.length === 0 ? (
          <p className="py-6 text-center text-xs text-slate-400">
            {language === "en"
              ? `Ask anything about ${merchantId}'s orders, fees, or payouts.`
              : "Chọn gợi ý bên trên hoặc nhập câu hỏi ở ô bên dưới..."}
          </p>
        ) : (
          messages.map((m) => {
            const relevantCitations =
              m.role === "assistant" && m.meta
                ? m.meta.citations.filter((cid) => m.text.includes(cid)).slice(0, 4)
                : [];
            return (
              <div
                key={m.id}
                className={`rounded-lg leading-relaxed ${
                  spacious ? "px-4 py-3 text-[13px]" : "px-3 py-2 text-xs"
                } ${
                  m.role === "user"
                    ? spacious
                      ? "ml-auto max-w-[78%] bg-[#008446] text-white"
                      : "ml-6 bg-[#008446] text-white"
                    : m.meta?.refused
                      ? spacious
                        ? "max-w-[85%] border border-red-200 bg-red-50 text-red-900"
                        : "mr-2 border border-red-200 bg-red-50 text-red-900"
                      : spacious
                        ? "max-w-[85%] border border-slate-200 bg-white text-slate-800"
                        : "mr-2 border border-slate-200 bg-white text-slate-800"
                }`}
              >
                {m.role === "assistant" && m.meta?.refused && (
                  <div className="mb-1 text-[11px] font-bold text-red-700">
                    {REFUSAL_VI[m.meta.refusal_reason ?? ""] ?? "Từ chối yêu cầu này"}
                  </div>
                )}

                {m.role === "user" ? (
                  <p className="whitespace-pre-line">{m.text}</p>
                ) : (
                  <FormattedAiText text={m.text} />
                )}

                {relevantCitations.length > 0 && (
                  <div className="mt-2 flex flex-wrap items-center gap-1 border-t border-slate-100 pt-1.5">
                    {relevantCitations.map((cid) => (
                      <span
                        key={cid}
                        className="rounded bg-emerald-50 px-1.5 py-0.5 font-mono text-[10px] text-[#006837]"
                      >
                        {cid}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-red-200 bg-red-50 p-2 text-xs text-red-800"
        >
          {error}
        </div>
      )}

      {/* Input Form */}
      <form onSubmit={handleSubmit} className="flex w-full items-center gap-2">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={
            language === "en"
              ? "Ask about orders or payouts..."
              : "Hỏi về đơn hàng, phí, dòng tiền..."
          }
          className={`min-w-0 flex-1 rounded-lg border border-slate-300 bg-white text-slate-900 focus:border-[#008446] focus:outline-none ${
            spacious ? "px-3.5 py-2.5 text-sm" : "px-2.5 py-1.5 text-xs"
          }`}
        />
        <button
          type="submit"
          disabled={!merchantId || !input.trim() || sending}
          className={`shrink-0 rounded-lg bg-[#008446] font-semibold text-white hover:bg-[#006837] disabled:cursor-not-allowed disabled:bg-slate-300 ${
            spacious ? "px-5 py-2.5 text-sm" : "px-3 py-1.5 text-xs"
          }`}
        >
          {sending ? "..." : language === "en" ? "Send" : "Gửi"}
        </button>
      </form>
    </div>
  );
}
