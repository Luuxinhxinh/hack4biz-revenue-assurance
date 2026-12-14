"use client";

import { useCallback, useEffect, useState } from "react";
import { getMerchantChannels } from "@/lib/api";
import type {
  AiLanguage,
  ChannelAction,
  MerchantChannelsResponse,
} from "@/lib/types";
import VpbankComparisonCard from "./VpbankComparisonCard";

const vndFormatter = new Intl.NumberFormat("vi-VN");

function formatVnd(value: number): string {
  return `${vndFormatter.format(Math.round(value))} ₫`;
}

const ACTION_BADGE_MAP: Record<ChannelAction, string> = {
  KEEP: "bg-[#e6f4ec] text-[#006837] border-emerald-200",
  CHANGE_PROVIDER: "bg-amber-50 text-amber-800 border-amber-200",
  DROP: "bg-red-50 text-red-700 border-red-200",
  ADD: "bg-sky-50 text-sky-700 border-sky-200",
};

export interface ChannelAdvisorViewProps {
  merchantId: string;
  language: AiLanguage;
}

export default function ChannelAdvisorView({
  merchantId,
  language,
}: ChannelAdvisorViewProps) {
  const [report, setReport] = useState<MerchantChannelsResponse | null>(null);
  const [useAiSummary, setUseAiSummary] = useState<boolean>(false);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const loadChannels = useCallback(
    async (mid: string, lang: AiLanguage, withAi: boolean) => {
      if (!mid) return;
      setLoading(true);
      setError(null);
      try {
        const res = await getMerchantChannels(mid, lang, withAi);
        setReport(res);
      } catch (err: unknown) {
        setError(
          err instanceof Error
            ? err.message
            : "Không thể tải phân tích kênh thu tiền"
        );
      } finally {
        setLoading(false);
      }
    },
    []
  );

  useEffect(() => {
    void loadChannels(merchantId, language, useAiSummary);
  }, [merchantId, language, useAiSummary, loadChannels]);

  if (!merchantId) {
    return null;
  }

  if (loading && !report) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
        {language === "en"
          ? "Analyzing channel KPIs and VPBank alternatives..."
          : "Đang phân tích hiệu quả từng kênh và đối chiếu giải pháp VPBank..."}
      </div>
    );
  }

  if (error) {
    return (
      <div
        role="alert"
        className="rounded-xl border border-red-200 bg-red-50 p-5 text-sm text-red-800"
      >
        {error}
      </div>
    );
  }

  if (!report) return null;

  return (
    <div className="space-y-6">
      {/* Header + AI Summary Card */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              {language === "en"
                ? `Channel Performance & Optimization — ${report.merchant_name}`
                : `Phân tích hiệu quả & Khuyến nghị kênh — ${report.merchant_name}`}
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              {report.merchant_id} ·{" "}
              {report.business_type === "household"
                ? "Hộ kinh doanh"
                : "Doanh nghiệp"}{" "}
              · Ngân hàng hiện tại: {report.current_bank || "—"}
            </p>
          </div>
          <div className="flex items-center gap-2">
            <span
              className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                report.llm_mode_used === "live"
                  ? "bg-[#e6f4ec] text-[#006837]"
                  : "bg-slate-100 text-slate-700"
              }`}
            >
              Mode: {report.llm_mode_used}
            </span>
            <button
              type="button"
              disabled={loading}
              onClick={() => setUseAiSummary(true)}
              className="rounded-lg bg-[#008446] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#006837] disabled:opacity-60"
            >
              {loading
                ? language === "en"
                  ? "Generating..."
                  : "Đang tóm tắt..."
                : language === "en"
                  ? "Summarize with Gemini AI"
                  : "Tóm tắt bằng Gemini AI"}
            </button>
          </div>
        </div>

        <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-3.5 text-sm text-slate-800">
          {report.ai_summary}
        </div>
      </section>

      {/* Per-Channel KPI Table */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h3 className="mb-3 text-sm font-semibold text-slate-900">
          {language === "en"
            ? "Channel & Provider Metrics"
            : "Chỉ số hiệu quả theo Kênh / Nhà cung cấp"}
        </h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 text-[11px] uppercase text-slate-500">
              <tr>
                <th className="py-2 pr-3">Kênh · Đối tác</th>
                <th className="py-2 pr-3 text-right">Số đơn</th>
                <th className="py-2 pr-3 text-right">GMV</th>
                <th className="py-2 pr-3 text-right">Tỷ lệ khớp</th>
                <th className="py-2 pr-3 text-right">Phí hiệu dụng</th>
                <th className="py-2 pr-3 text-right">Tốc độ (ngày LV)</th>
                <th className="py-2 text-right">Lệch đang mở</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {report.channel_metrics.map((m) => (
                <tr
                  key={`${m.channel_code}-${m.provider_code}-${m.method_code}`}
                  className="hover:bg-slate-50/80"
                >
                  <td className="py-2.5 pr-3">
                    <div className="font-semibold text-slate-900">
                      {m.channel_code} · {m.provider_code}
                    </div>
                    <div className="font-mono text-[11px] text-slate-500">
                      {m.method_code}
                    </div>
                  </td>
                  <td className="py-2.5 pr-3 text-right tabular-nums text-slate-700">
                    {m.orders}{" "}
                    {m.exception_orders > 0 && (
                      <span className="text-red-600">
                        ({m.exception_orders} lỗi)
                      </span>
                    )}
                  </td>
                  <td className="py-2.5 pr-3 text-right font-medium tabular-nums text-slate-900">
                    {formatVnd(m.gmv_vnd)}
                  </td>
                  <td className="py-2.5 pr-3 text-right tabular-nums text-slate-700">
                    {m.match_rate_pct}%
                  </td>
                  <td className="py-2.5 pr-3 text-right tabular-nums text-slate-700">
                    {m.effective_fee_pct}%
                  </td>
                  <td className="py-2.5 pr-3 text-right tabular-nums text-slate-700">
                    {m.avg_settlement_speed_bd}
                  </td>
                  <td
                    className={`py-2.5 text-right font-semibold tabular-nums ${
                      m.open_exposure_vnd > 0
                        ? "text-amber-700"
                        : m.open_exposure_vnd < 0
                          ? "text-red-700"
                          : "text-slate-600"
                    }`}
                  >
                    {formatVnd(m.open_exposure_vnd)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Actionable Recommendations */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h3 className="mb-3 text-sm font-semibold text-slate-900">
          {language === "en"
            ? "Channel Recommendations (Keep / Change / Add / Drop)"
            : "Khuyến nghị hành động theo kênh (Keep / Change / Add / Drop)"}
        </h3>
        <div className="space-y-2.5">
          {report.recommendations.map((rec, idx) => (
            <div
              key={`${rec.channel_code}-${rec.provider_code}-${rec.method_code}-${idx}`}
              className="flex flex-col gap-2 rounded-lg border border-slate-200 bg-slate-50/70 p-3.5 sm:flex-row sm:items-start sm:justify-between"
            >
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span
                    className={`rounded border px-2 py-0.5 text-[11px] font-bold ${ACTION_BADGE_MAP[rec.action]}`}
                  >
                    {rec.action}
                  </span>
                  <span className="text-xs font-semibold text-slate-900">
                    {rec.channel_code} · {rec.provider_code} ({rec.method_code})
                  </span>
                </div>
                <p className="text-xs leading-relaxed text-slate-700">
                  {rec.rationale}
                </p>
              </div>
              <div className="shrink-0 text-right text-[11px] text-slate-500 tabular-nums">
                <div>Khớp: {rec.match_rate_pct}%</div>
                <div>Phí: {rec.effective_fee_pct}%</div>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* §6.3 VPBank Alternative */}
      <VpbankComparisonCard
        alternatives={report.vpbank_alternatives}
        pricingPolicyNote={report.pricing_policy_note}
        language={language}
      />
    </div>
  );
}
