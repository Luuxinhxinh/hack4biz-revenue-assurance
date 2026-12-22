"use client";

import { useState } from "react";
import type { AiLanguage, OrderFinding } from "@/lib/types";
import AiExplainPanel from "./AiExplainPanel";
import CopilotChat from "./CopilotChat";

export interface FloatingAiBotProps {
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  mode: "copilot" | "explain";
  onModeChange: (mode: "copilot" | "explain") => void;
  merchantId: string;
  shopName: string;
  orders: OrderFinding[];
  selectedOrder: OrderFinding | null;
  language: AiLanguage;
  privacyMode: boolean;
}

export default function FloatingAiBot({
  isOpen,
  onOpenChange,
  mode,
  onModeChange,
  merchantId,
  shopName,
  orders,
  selectedOrder,
  language,
  privacyMode,
}: FloatingAiBotProps) {
  const [expanded, setExpanded] = useState(false);

  return (
    <>
      {!isOpen && (
        <button
          type="button"
          onClick={() => onOpenChange(true)}
          aria-label="Mở Trợ lý AI"
          className="fixed bottom-5 right-5 z-40 flex items-center gap-2.5 rounded-full bg-gradient-to-r from-[#006837] to-[#008446] px-4 py-3 text-sm font-semibold text-white shadow-[0_14px_34px_-10px_rgba(0,104,55,0.65)] transition-transform hover:-translate-y-0.5 hover:from-[#005a2f] hover:to-[#006837]"
        >
          <span className="relative flex h-3 w-3">
            <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-[#00e676] opacity-75" />
            <span className="relative inline-flex h-3 w-3 rounded-full bg-[#00b74f]" />
          </span>
          <svg viewBox="0 0 24 24" fill="none" className="h-5 w-5">
            <path
              d="M4 6a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H9l-5 3V6Z"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinejoin="round"
            />
          </svg>
          <span>Trợ lý đối soát</span>
        </button>
      )}

      <section
        aria-label="Cửa sổ Trợ lý AI"
        aria-hidden={!isOpen}
        className={`fixed bottom-4 right-4 z-40 flex flex-col overflow-hidden rounded-2xl border border-[#dce2df] bg-white shadow-[0_24px_60px_-15px_rgba(16,42,32,0.38)] transition-all ${
          !isOpen ? "hidden" : ""
        } ${
          expanded
            ? "h-[min(740px,calc(100vh-32px))] w-[min(760px,calc(100vw-32px))]"
            : "h-[min(650px,calc(100vh-40px))] w-[min(540px,calc(100vw-32px))]"
        }`}
      >
      {/* Bot Header */}
      <header className="flex shrink-0 items-center justify-between bg-gradient-to-r from-[#004a27] via-[#006837] to-[#008446] px-4 py-3 text-white">
        <div className="flex items-center gap-2.5">
          <span className="grid h-8 w-8 place-items-center rounded-full bg-white/15">
            <svg viewBox="0 0 24 24" fill="none" className="h-4 w-4">
              <path
                d="M4 6a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H9l-5 3V6Z"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinejoin="round"
              />
            </svg>
          </span>
          <div>
            <h2 className="text-sm font-bold leading-tight">
              Trợ lý đối soát
            </h2>
            <p className="text-[11px] text-emerald-100/85">
              {shopName} · Đã ẩn thông tin khách
            </p>
          </div>
        </div>

        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            aria-label={expanded ? "Thu nhỏ khung chat" : "Mở rộng khung chat"}
            title={expanded ? "Thu nhỏ" : "Mở rộng"}
            className="grid h-7 w-7 place-items-center rounded-md text-white/90 hover:bg-white/15"
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none">
              <path
                d="M9 4H4v5M15 20h5v-5M4 9l6-6M20 15l-6 6"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          </button>
          <button
            type="button"
            onClick={() => onOpenChange(false)}
            aria-label="Thu gọn về góc màn hình"
            title="Thu gọn"
            className="grid h-7 w-7 place-items-center rounded-md text-white/90 hover:bg-white/15"
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
              <path
                d="M5 12h14"
                stroke="currentColor"
                strokeWidth="2.2"
                strokeLinecap="round"
              />
            </svg>
          </button>
        </div>
      </header>

      {/* Mode Switcher */}
      <div className="shrink-0 border-b border-[#e9edeb] bg-[#fafbf9] px-4 py-2.5">
        <div
          role="tablist"
          aria-label="Chế độ Trợ lý AI"
          className="grid grid-cols-2 gap-1 rounded-lg border border-[#dce2df] bg-[#eef2f0] p-0.5"
        >
          <button
            type="button"
            role="tab"
            aria-selected={mode === "copilot"}
            onClick={() => onModeChange("copilot")}
            className={`rounded-md px-3 py-1.5 text-xs font-semibold transition-colors ${
              mode === "copilot"
                ? "bg-white text-[#008446] shadow-xs"
                : "text-[#657279] hover:text-[#253038]"
            }`}
          >
            Hỏi đáp nhanh
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={mode === "explain"}
            onClick={() => onModeChange("explain")}
            className={`rounded-md px-3 py-1.5 text-xs font-semibold transition-colors ${
              mode === "explain"
                ? "bg-white text-[#008446] shadow-xs"
                : "text-[#657279] hover:text-[#253038]"
            }`}
          >
            Phân tích đơn
          </button>
        </div>
      </div>

      {/* Body (keep both panels mounted to preserve history) */}
      <div
        className={`flex min-h-0 flex-1 flex-col p-4 ${
          mode === "explain" ? "overflow-y-auto" : "overflow-hidden"
        }`}
      >
        <div
          className={
            mode === "copilot" ? "flex min-h-0 flex-1 flex-col" : "hidden"
          }
        >
          <CopilotChat
            merchantId={merchantId}
            language={language}
            privacyMode={privacyMode}
            spacious={true}
          />
        </div>
        <div className={mode === "explain" ? "block" : "hidden"}>
          <AiExplainPanel
            merchantId={merchantId}
            orders={orders}
            selectedOrder={selectedOrder}
            language={language}
            privacyMode={privacyMode}
          />
        </div>
      </div>
    </section>
    </>
  );
}
