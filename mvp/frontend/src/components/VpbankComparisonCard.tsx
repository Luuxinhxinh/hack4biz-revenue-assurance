"use client";

import type { AiLanguage, VpbankAlternative } from "@/lib/types";

export interface VpbankComparisonCardProps {
  alternatives: VpbankAlternative[];
  pricingPolicyNote: string;
  language: AiLanguage;
  compact?: boolean;
}

function humanizeCopy(text: string, compact: boolean): string {
  if (!compact) return text;
  return text
    .replace(/ORDER_MAPPING_ERROR/g, "gắn nhầm mã đơn")
    .replace(/TRANSFER_UNMATCHED/g, "chuyển khoản thiếu mã")
    .replace(/DUPLICATE_CAPTURE/g, "trừ tiền 2 lần");
}

export default function VpbankComparisonCard({
  alternatives,
  pricingPolicyNote,
  language,
  compact = false,
}: VpbankComparisonCardProps) {
  if (!alternatives || alternatives.length === 0) return null;

  return (
    <section
      aria-label="Giải pháp đề xuất từ VPBank"
      className="space-y-4 rounded-xl border border-slate-200 bg-white p-5"
    >
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-base font-semibold text-slate-900">
          {language === "en"
            ? "Recommended VPBank Solutions"
            : "Giải pháp đề xuất từ VPBank"}
        </h3>
        <span className="rounded-full bg-[#e6f4ec] px-2.5 py-0.5 text-[11px] font-medium text-[#006837]">
          VPBank SME
        </span>
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {alternatives.map((alt) => (
          <article
            key={alt.vpbank_product}
            className="flex h-full flex-col justify-between rounded-xl border border-slate-200 bg-slate-50/50 p-4"
          >
            <div className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h4 className="text-sm font-bold text-[#006837]">
                  VPBank {alt.vpbank_product}
                </h4>
                <div className="flex flex-wrap gap-1">
                  {alt.mapped_sandbox_rails.map((rail) => (
                    <span
                      key={rail}
                      className="rounded bg-white px-2 py-0.5 font-mono text-[10px] font-medium text-slate-600 ring-1 ring-slate-200"
                    >
                      {rail}
                    </span>
                  ))}
                </div>
              </div>

              <dl className="space-y-2 text-xs leading-relaxed text-slate-700">
                <div>
                  <dt className="inline font-semibold text-slate-900">
                    {language === "en" ? "Replaces: " : "Thay thế: "}
                  </dt>
                  <dd className="inline">
                    {humanizeCopy(alt.comparison_with_top_choice, compact)}
                  </dd>
                </div>
                <div>
                  <dt className="inline font-semibold text-[#006837]">
                    {language === "en" ? "Key benefit: " : "Lợi ích chính: "}
                  </dt>
                  <dd className="inline">
                    {humanizeCopy(alt.what_makes_vpbank_better, compact)}
                  </dd>
                </div>
                {alt.breakeven_text && (
                  <div className="rounded-md border border-emerald-200/80 bg-[#e6f4ec]/50 px-2.5 py-1.5 text-[11px] font-medium text-[#005a2f]">
                    {alt.breakeven_text}
                  </div>
                )}
                {!compact && (
                  <div className="text-slate-500">
                    <dt className="inline font-medium">
                      {language === "en" ? "Fee & SLA: " : "Phí & SLA: "}
                    </dt>
                    <dd className="inline">
                      {alt.illustrative_fee_note} {alt.illustrative_sla_note}
                    </dd>
                  </div>
                )}
              </dl>
            </div>
          </article>
        ))}
      </div>

      <p className="text-[11px] text-slate-400">
        {compact
          ? language === "en"
            ? "* Illustrative comparison — fees & SLAs follow VPBank's official published tariff (sandbox rates are never reused)."
            : "* Giả định minh họa — biểu phí & SLA xác nhận theo biểu phí công bố chính thức của VPBank khi đăng ký (không dùng phí giả lập)."
          : pricingPolicyNote}
      </p>
    </section>
  );
}
