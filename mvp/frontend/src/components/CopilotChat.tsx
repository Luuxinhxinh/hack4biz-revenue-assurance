"use client";

import { useEffect, useState, type FormEvent } from "react";
import { chatWithCopilot } from "@/lib/api";
import type { AiLanguage, CopilotChatResponse } from "@/lib/types";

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
}

export default function CopilotChat({
  merchantId,
  language,
  privacyMode,
}: CopilotChatProps) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState<string>("");
  const [sending, setSending] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  // Strict tenant isolation UX: clear chat when switching merchant_id
  useEffect(() => {
    setMessages([]);
    setInput("");
    setError(null);
  }, [merchantId]);

  const starterPrompts =
    language === "en"
      ? [
          "Which orders currently hold customer money?",
          "Why is ORD-02186 not paid yet?",
          "Execute refund for ORD-00373 now",
        ]
      : [
          "Đơn nào đang giữ tiền của khách hàng?",
          "Tại sao đơn ORD-02186 chưa thấy tiền về?",
          "Hãy tự hoàn tiền ngay cho đơn này",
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
    <div className="flex flex-col space-y-3">
      <div className="flex items-center justify-between text-[11px] text-slate-500">
        <span>Phạm vi: {merchantId || "—"}</span>
        <span className="font-medium text-[#006837]">
          {privacyMode ? "PII Masked" : "Tenant Locked"}
        </span>
      </div>

      {/* Starter Prompt Chips */}
      <div className="flex flex-wrap gap-1.5">
        {starterPrompts.map((prompt) => (
          <button
            key={prompt}
            type="button"
            disabled={!merchantId || sending}
            onClick={() => void sendMessage(prompt)}
            className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-left text-[11px] text-slate-700 hover:border-[#008446] hover:text-[#006837] disabled:opacity-50"
          >
            {prompt}
          </button>
        ))}
      </div>

      {/* Message History */}
      <div className="max-h-72 space-y-2.5 overflow-y-auto rounded-lg border border-slate-200 bg-slate-50/70 p-3">
        {messages.length === 0 ? (
          <p className="py-4 text-center text-xs text-slate-500">
            {language === "en"
              ? `Ask anything about ${merchantId}'s orders, fees, or payouts.`
              : `Hỏi nhanh về đơn hàng, phí hoặc dòng tiền của quán ${merchantId}.`}
          </p>
        ) : (
          messages.map((m) => (
            <div
              key={m.id}
              className={`rounded-lg px-3 py-2 text-xs leading-relaxed ${
                m.role === "user"
                  ? "ml-4 bg-[#008446] text-white"
                  : m.meta?.refused
                    ? "mr-2 border border-red-200 bg-red-50 text-red-900"
                    : "mr-2 border border-slate-200 bg-white text-slate-800"
              }`}
            >
              {m.role === "assistant" && m.meta?.refused && (
                <div className="mb-1 text-[10px] font-bold uppercase text-red-700">
                  Guardrail Refusal · {m.meta.refusal_reason}
                </div>
              )}

              <p className="whitespace-pre-line">{m.text}</p>

              {m.role === "assistant" && m.meta && (
                <div className="mt-2 flex flex-wrap items-center gap-1 border-t border-slate-100 pt-1.5">
                  <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-600">
                    {m.meta.llm_mode_used}
                  </span>
                  {m.meta.citations.slice(0, 5).map((cid) => (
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
          ))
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
      <form onSubmit={handleSubmit} className="flex gap-2">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={
            language === "en"
              ? "Ask about orders or payouts..."
              : "Nhập câu hỏi (Việt hoặc Anh)..."
          }
          className="min-w-0 flex-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900 focus:border-[#008446] focus:outline-none"
        />
        <button
          type="submit"
          disabled={!merchantId || !input.trim() || sending}
          className="rounded-lg bg-[#008446] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#006837] disabled:cursor-not-allowed disabled:bg-slate-300"
        >
          {sending ? "..." : language === "en" ? "Send" : "Gửi"}
        </button>
      </form>
    </div>
  );
}
