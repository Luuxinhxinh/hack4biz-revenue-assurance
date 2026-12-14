"use client";

import type { AiLanguage, VpbankAlternative } from "@/lib/types";

export interface VpbankComparisonCardProps {
  alternatives: VpbankAlternative[];
  pricingPolicyNote: string;
  language: AiLanguage;
}

export default function VpbankComparisonCard({
  alternatives,
  pricingPolicyNote,
  language,
}: VpbankComparisonCardProps) {
  if (!alternatives || alternatives.length === 0) return null;

  return (
    <section
      aria-label="Phương án thay thế VPBank (§6.3)"
      className="space-y-4 rounded-xl border border-emerald-200 bg-white p-5 shadow-sm"
    >
      <div className="flex flex-wrap items-start justify-between gap-2 border-b border-slate-100 pb-3">
        <div>
          <h3 className="text-base font-semibold text-slate-900">
            {language === "en"
              ? "VPBank Alternative Comparison (§6.3)"
              : "Phương án thay thế từ VPBank (§6.3)"}
          </h3>
          <p className="mt-0.5 text-xs text-slate-600">
            {language === "en"
              ? "Honest mapping from non-VPBank rails using official product snapshot only (sandbox contract fees are never reused)."
              : "Đối chiếu trung thực từ các kênh ngoài VPBank dựa trên snapshot sản phẩm chính thức (tuyệt đối không dùng lại biểu phí sandbox)."}
          </p>
        </div>
        <span className="rounded-full bg-[#e6f4ec] px-2.5 py-0.5 text-[11px] font-semibold text-[#006837]">
          §6.3 Verified Guardrail
        </span>
      </div>

      {/* Mandatory Disclosure Banner */}
      <div
        role="note"
        className="rounded-lg border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-950"
      >
        {pricingPolicyNote}
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {alternatives.map((alt) => (
          <article
            key={alt.vpbank_product}
            className="flex flex-col justify-between rounded-xl border border-slate-200 bg-slate-50/70 p-4"
          >
            <div>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h4 className="text-sm font-bold text-[#006837]">
                  VPBank {alt.vpbank_product}
                </h4>
                <div className="flex flex-wrap gap-1">
                  {alt.mapped_sandbox_rails.map((rail) => (
                    <span
                      key={rail}
                      className="rounded bg-white px-2 py-0.5 font-mono text-[10px] font-medium text-slate-700 ring-1 ring-slate-200"
                    >
                      {rail}
                    </span>
                  ))}
                </div>
              </div>

              <div className="mt-3 space-y-2 text-xs leading-relaxed text-slate-700">
                <p>
                  <strong className="text-slate-900">
                    {language === "en"
                      ? "Comparison with current setup: "
                      : "So sánh với cấu hình hiện tại: "}
                  </strong>
                  {alt.comparison_with_top_choice}
                </p>
                <p>
                  <strong className="text-[#006837]">
                    {language === "en"
                      ? "What makes VPBank better: "
                      : "Điều kiện giúp VPBank vượt trội: "}
                  </strong>
                  {alt.what_makes_vpbank_better}
                </p>
                <p className="text-slate-600">
                  <strong>
                    {language === "en" ? "Fee & SLA note: " : "Phí & SLA: "}
                  </strong>
                  {alt.illustrative_fee_note} {alt.illustrative_sla_note}
                </p>
              </div>
            </div>

            <div className="mt-3 border-t border-slate-200 pt-2.5 text-[11px] text-amber-900">
              <p className="font-medium">{alt.pricing_disclosure}</p>
              <p className="mt-0.5 text-slate-500">
                Source: {alt.snapshot_source} · Sandbox fee reused:{" "}
                {alt.uses_sandbox_contract_fee ? "YES" : "NO"}
              </p>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}
