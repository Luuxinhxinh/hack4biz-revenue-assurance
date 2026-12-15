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
    <div className="border-b border-slate-200 bg-white/80 px-6 py-1.5 text-xs">
      <div className="mx-auto flex max-w-[1380px] flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[11px] font-medium ${
              privacyMode
                ? "bg-[#e6f4ec] text-[#006837]"
                : "bg-slate-100 text-slate-600"
            }`}
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                privacyMode ? "bg-[#008446]" : "bg-slate-400"
              }`}
            />
            {privacyMode ? "PDPL Privacy ON" : "Chế độ chuẩn"}
          </span>
          <span className="hidden text-slate-500 sm:inline">
            {language === "en"
              ? "Buyer PII is masked automatically"
              : "Đã ẩn thông tin định danh khách hàng"}
          </span>
        </div>

        <div className="flex items-center gap-2.5">
          <div
            className="inline-flex items-center rounded-md border border-slate-200 bg-slate-50 p-0.5"
            role="group"
            aria-label="Ngôn ngữ AI & Tư vấn kênh"
          >
            <button
              type="button"
              onClick={() => onLanguageChange("vi")}
              aria-pressed={language === "vi"}
              className={`rounded px-2 py-0.5 text-[11px] font-semibold transition-colors ${
                language === "vi"
                  ? "bg-white text-[#008446] shadow-sm"
                  : "text-slate-500 hover:text-slate-900"
              }`}
            >
              VI
            </button>
            <button
              type="button"
              onClick={() => onLanguageChange("en")}
              aria-pressed={language === "en"}
              className={`rounded px-2 py-0.5 text-[11px] font-semibold transition-colors ${
                language === "en"
                  ? "bg-white text-[#008446] shadow-sm"
                  : "text-slate-500 hover:text-slate-900"
              }`}
            >
              EN
            </button>
          </div>

          <button
            type="button"
            role="switch"
            aria-checked={privacyMode}
            aria-label="Chế độ che PII quay Demo"
            onClick={() => onToggle(!privacyMode)}
            className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-0.5 text-[11px] font-medium transition-colors ${
              privacyMode
                ? "border-emerald-200 bg-[#e6f4ec]/60 text-[#006837]"
                : "border-slate-200 bg-white text-slate-600"
            }`}
          >
            {privacyMode ? "Ẩn PII: Bật" : "Ẩn PII: Tắt"}
          </button>
        </div>
      </div>
    </div>
  );
}
