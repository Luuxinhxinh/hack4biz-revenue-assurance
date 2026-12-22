"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { getMerchantChannels } from "@/lib/api";
import type {
  AiLanguage,
  ChannelRecommendation,
  MerchantChannelsResponse,
} from "@/lib/types";
import { formatVnd, num, railVi } from "@/lib/vi";
import ActionBadge from "./ActionBadge";
import ChannelRanking from "./ChannelRanking";
import MoneyAtStake from "./MoneyAtStake";
import VpbankComparisonCard from "./VpbankComparisonCard";
import FormattedAiText from "./FormattedAiText";

function cleanAiSummary(raw: string): string {
  return raw
    .replace(/\[ILLUSTRATIVE ASSUMPTION[\s\S]*$/i, "")
    .replace(/\[GIẢ ĐỊNH MINH HỌA[\s\S]*$/i, "")
    .trim();
}

export interface ChannelAdvisorViewProps {
  merchantId: string;
  language: AiLanguage;
  compact?: boolean;
}

export default function ChannelAdvisorView({
  merchantId,
  language,
  compact = false,
}: ChannelAdvisorViewProps) {
  const [report, setReport] = useState<MerchantChannelsResponse | null>(null);
  const [showAiBox, setShowAiBox] = useState<boolean>(false);
  const [showAllRows, setShowAllRows] = useState<boolean>(!compact);
  const [selectedKey, setSelectedKey] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setShowAllRows(!compact);
    setShowAiBox(false);
    setSelectedKey(null);
  }, [compact, merchantId]);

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
    void loadChannels(merchantId, language, false);
  }, [merchantId, language, loadChannels]);

  const recByKey = useMemo(() => {
    const map = new Map<string, ChannelRecommendation>();
    for (const r of report?.recommendations ?? []) {
      map.set(`${r.channel_code}|${r.provider_code}|${r.method_code}`, r);
    }
    return map;
  }, [report]);

  if (!merchantId) return null;

  if (loading && !report) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
        {language === "en"
          ? "Loading channel performance..."
          : "Đang tải hiệu quả kênh thu..."}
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

  const visibleMetrics = showAllRows
    ? report.channel_metrics
    : report.channel_metrics.slice(0, 5);
  const todo = report.recommendations.filter((r) => r.action !== "KEEP");
  const activeRec = selectedKey ? recByKey.get(selectedKey) : null;

  return (
    <div className="space-y-5">
      {/* R12: Single decisive headline per merchant */}
      {report.headline && (
        <section className="rounded-xl border border-emerald-200 bg-[#e6f4ec]/50 px-5 py-4">
          <p className="text-[11px] font-bold uppercase tracking-wider text-[#006837]">
            {language === "en"
              ? "Primary Channel Recommendation"
              : "Khuyến nghị chính"}
          </p>
          <p className="mt-1 text-sm font-semibold text-slate-900">
            {report.headline.text}
          </p>
        </section>
      )}

      {todo.length > 0 && (
        <section
          aria-label={language === "en" ? "What to do" : "Việc nên làm"}
          className="rounded-xl border border-slate-200 bg-white p-5"
        >
          <h2 className="text-base font-semibold text-slate-900">
            {language === "en" ? "What to do" : "Việc nên làm"}
          </h2>
          <ul className="mt-3 space-y-3 text-sm text-slate-700">
            {todo.map((rec) => (
              <li key={`${rec.channel_code}|${rec.provider_code}|${rec.method_code}`}>
                <p className="flex flex-wrap items-center gap-2 font-semibold text-slate-900">
                  <ActionBadge rec={rec} language={language} />
                  {railVi(rec.channel_code, rec.provider_code)}
                </p>
                <p className="mt-1">{rec.rationale}</p>
                {rec.next_step && <p className="mt-1 text-slate-900">{rec.next_step}</p>}
              </li>
            ))}
          </ul>
        </section>
      )}

      {/* Unified Channel Table + Action Badges */}
      <section
        aria-label={language === "en" ? "Payment channels" : "Hiệu quả kênh thu tiền"}
        className="rounded-xl border border-slate-200 bg-white p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              {language === "en"
                ? `Payment Channels — ${report.merchant_name}`
                : `Hiệu quả kênh thu tiền — ${report.merchant_name}`}
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              {language === "en" ? "Current bank" : "Ngân hàng hiện tại"}:{" "}
              <span className="font-medium text-slate-700">
                {report.current_bank || "—"}
              </span>
            </p>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={loading}
              onClick={() => {
                if (!showAiBox) {
                  setShowAiBox(true);
                  void loadChannels(merchantId, language, true);
                } else {
                  setShowAiBox(false);
                }
              }}
              className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-60"
            >
              {showAiBox
                ? language === "en"
                  ? "Hide AI summary"
                  : "Ẩn tóm tắt AI"
                : language === "en"
                  ? "AI Summary"
                  : "Tóm tắt AI"}
            </button>

            {report.channel_metrics.length > 5 && (
              <button
                type="button"
                onClick={() => setShowAllRows((v) => !v)}
                className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-[#008446] hover:bg-slate-50"
              >
                {showAllRows
                  ? language === "en"
                    ? "Top 5"
                    : "Thu gọn"
                  : language === "en"
                    ? `All ${report.channel_metrics.length} channels`
                    : `Tất cả ${report.channel_metrics.length} kênh`}
              </button>
            )}
          </div>
        </div>

        {showAiBox && report.ai_summary && (
          <div className="mb-4 max-h-64 overflow-y-auto rounded-lg border border-emerald-200 bg-emerald-50/40 px-4 py-3 text-xs text-slate-800">
            <FormattedAiText text={cleanAiSummary(report.ai_summary)} />
          </div>
        )}

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 text-[11px] font-medium text-slate-500">
              <tr>
                <th className="py-2 pr-3">Kênh thu</th>
                <th className="py-2 pr-3 text-right">Số đơn</th>
                <th className="py-2 pr-3 text-right">Doanh thu</th>
                <th className="py-2 pr-3 text-right">Tỷ lệ khớp</th>
                <th className="py-2 pr-3 text-right">Phí thực tế</th>
                <th className="py-2 pr-3 text-right">Tiền về sau</th>
                <th className="py-2 pr-3 text-right">Tiền đang lệch</th>
                <th className="py-2 text-right">Đề xuất</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {visibleMetrics.map((m) => {
                const key = `${m.channel_code}|${m.provider_code}|${m.method_code}`;
                const rec = recByKey.get(key);
                const isSelected = selectedKey === key;
                return (
                  <tr
                    key={key}
                    onClick={() => setSelectedKey(isSelected ? null : key)}
                    className={`cursor-pointer transition-colors ${
                      isSelected ? "bg-emerald-50/40" : "hover:bg-slate-50"
                    }`}
                  >
                    <td className="py-2.5 pr-3">
                      <span className="font-semibold text-slate-900">
                        {railVi(m.channel_code, m.provider_code)}
                      </span>
                    </td>
                    <td className="py-2.5 pr-3 text-right tabular-nums text-slate-700">
                      {m.orders}
                      {m.exception_orders > 0 && (
                        <span className="ml-1 whitespace-nowrap text-red-700">
                          ({m.exception_orders} lỗi)
                        </span>
                      )}
                    </td>
                    <td className="whitespace-nowrap py-2.5 pr-3 text-right font-medium tabular-nums text-slate-900">
                      {formatVnd(m.gmv_vnd)}
                    </td>
                    <td className="py-2.5 pr-3 text-right tabular-nums text-slate-700">
                      {num(m.match_rate_pct)}%
                    </td>
                    <td className="py-2.5 pr-3 text-right tabular-nums text-slate-700">
                      {num(m.effective_fee_pct)}%
                    </td>
                    <td
                      data-testid="payout-speed"
                      className="py-2.5 pr-3 text-right tabular-nums text-slate-600"
                    >
                      {m.speed_sample_orders === 0
                        ? "Chưa có"
                        : `${num(m.avg_settlement_speed_bd)} ngày làm việc`}
                    </td>
                    <td className="py-2.5 pr-3 text-right tabular-nums">
                      <MoneyAtStake
                        shopVnd={m.positive_exposure_vnd}
                        customerVnd={m.excess_customer_money_vnd}
                      />
                    </td>
                    <td className="py-2.5 text-right">
                      {rec && <ActionBadge rec={rec} language={language} />}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        {/* One-line rationale only when user clicks a channel row */}
        {activeRec && (
          <div className="mt-3 flex items-start justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs text-slate-700">
            <p>
              <strong className="text-slate-900">
                {railVi(activeRec.channel_code, activeRec.provider_code)}:{" "}
              </strong>
              {activeRec.rationale} {activeRec.next_step}
            </p>
            <button
              type="button"
              onClick={() => setSelectedKey(null)}
              className="shrink-0 text-slate-400 hover:text-slate-700"
            >
              ×
            </button>
          </div>
        )}

        {/* Full detailed list only in Full mode (compact = false) */}
        {!compact && (
          <div className="mt-4 space-y-2 border-t border-slate-100 pt-4">
            {report.recommendations.filter((r) => r.action === "KEEP").map((rec, idx) => (
              <div
                key={`${rec.channel_code}-${rec.provider_code}-${idx}`}
                className="flex items-start justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50/60 p-3 text-xs"
              >
                <div>
                  <ActionBadge rec={rec} language={language} />{" "}
                  <span className="font-semibold text-slate-900">
                    {railVi(rec.channel_code, rec.provider_code)}:
                  </span>{" "}
                  <span className="text-slate-700">{rec.rationale}</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      <ChannelRanking
        options={report.ranked_options ?? []}
        recommendations={report.recommendations}
        language={language}
      />

      {/* §6.3 VPBank comparison */}
      <VpbankComparisonCard
        alternatives={report.vpbank_alternatives}
        pricingPolicyNote={report.pricing_policy_note}
        language={language}
        compact={compact}
      />
    </div>
  );
}
