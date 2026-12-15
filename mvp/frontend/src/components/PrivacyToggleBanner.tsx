"use client";

import type { AiLanguage } from "@/lib/types";

export interface PrivacyToggleBannerProps {
  privacyMode: boolean;
  onToggle: (next: boolean) => void;
  language: AiLanguage;
  onLanguageChange: (lang: AiLanguage) => void;
}

export default function PrivacyToggleBanner({
  privacyMode,
  onToggle,
  language,
  onLanguageChange,
}: PrivacyToggleBannerProps) {
  return (
    <div
      className={`border-b px-6 py-2 text-xs transition-colors ${
        privacyMode
          ? "border-emerald-200 bg-emerald-50/80 text-emerald-950"
          : "border-amber-200 bg-amber-50/80 text-amber-950"
      }`}
    >
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 font-semibold ${
              privacyMode
                ? "bg-[#008446] text-white"
                : "bg-amber-600 text-white"
            }`}
          >
            {privacyMode
              ? "PDPL Privacy ON · Demo Mode"
              : "Privacy Banner Compact"}
          </span>
          <span className="text-slate-700">
            {privacyMode
              ? "Luật BVDLCN 91/2025/QH15: Tên, SĐT & địa chỉ người mua luôn được che ([MASKED_BUYER] / [MASKED_PHONE]) trước khi gửi Gemini & xuất khiếu nại."
              : "Backend vẫn luôn che PII ở lớp API/LLM; đang ẩn nhãn nhắc quay demo trên giao diện."}
          </span>
        </div>

        <div className="flex items-center gap-3">
          {/* Language Switcher */}
          <div
            className="inline-flex items-center rounded-lg border border-slate-300 bg-white p-0.5"
            role="group"
            aria-label="Ngôn ngữ AI & Tư vấn kênh"
          >
            <button
              type="button"
              onClick={() => onLanguageChange("vi")}
              aria-pressed={language === "vi"}
              className={`rounded-md px-2 py-0.5 text-[11px] font-semibold transition-colors ${
                language === "vi"
                  ? "bg-[#008446] text-white"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              VI
            </button>
            <button
              type="button"
              onClick={() => onLanguageChange("en")}
              aria-pressed={language === "en"}
              className={`rounded-md px-2 py-0.5 text-[11px] font-semibold transition-colors ${
                language === "en"
                  ? "bg-[#008446] text-white"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              EN
            </button>
          </div>

          {/* Privacy Mode Toggle */}
          <button
            type="button"
            role="switch"
            aria-checked={privacyMode}
            aria-label="Chế độ che PII quay Demo"
            onClick={() => onToggle(!privacyMode)}
            className={`inline-flex items-center gap-2 rounded-lg border px-2.5 py-1 text-[11px] font-semibold transition-colors ${
              privacyMode
                ? "border-[#008446] bg-white text-[#006837] hover:bg-emerald-50"
                : "border-amber-400 bg-white text-amber-800 hover:bg-amber-50"
            }`}
          >
            <span
              className={`h-2 w-2 rounded-full ${
                privacyMode ? "bg-[#008446]" : "bg-amber-500"
              }`}
            />
            {privacyMode ? "Che PII Demo: BẬT" : "Che PII Demo: TẮT"}
          </button>
        </div>
      </div>
    </div>
  );
}
