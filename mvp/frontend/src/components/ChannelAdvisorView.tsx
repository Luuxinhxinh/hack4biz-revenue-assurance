"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { getMerchantChannels } from "@/lib/api";
import type {
  AiLanguage,
  ChannelAction,
  ChannelRecommendation,
  MerchantChannelsResponse,
} from "@/lib/types";
import VpbankComparisonCard from "./VpbankComparisonCard";
import FormattedAiText from "./FormattedAiText";

const vndFormatter = new Intl.NumberFormat("vi-VN");

function formatVnd(value: number): string {
  return `${vndFormatter.format(Math.round(value))} ₫`;
}

const ACTION_BADGE_MAP: Record<ChannelAction, string> = {
  KEEP: "bg-[#e6f4ec] text-[#006837] border-emerald-200",
  MONITOR: "bg-slate-100 text-slate-700 border-slate-200",
  CHANGE_PROVIDER: "bg-amber-50 text-amber-800 border-amber-200",
  DROP: "bg-red-50 text-red-700 border-red-200",
  ADD: "bg-sky-50 text-sky-700 border-sky-200",
};

function actionLabel(action: ChannelAction, language: AiLanguage): string {
  if (language === "en") {
    switch (action) {
      case "KEEP":
        return "Keep";
      case "MONITOR":
        return "Monitor";
      case "CHANGE_PROVIDER":
        return "Switch";
      case "DROP":
        return "Drop";
      case "ADD":
        return "Add";
    }
  }
  switch (action) {
    case "KEEP":
      return "Giữ kênh";
    case "MONITOR":
      return "Theo dõi";
    case "CHANGE_PROVIDER":
      return "Đổi đối tác";
    case "DROP":
      return "Ngừng kênh";
    case "ADD":
      return "Bổ sung";
  }
}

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
  const activeRec = selectedKey ? recByKey.get(selectedKey) : null;

  return (
    <div className="space-y-5">
      {/* R12: Single decisive headline per merchant */}
      {report.headline && (
        <section className="rounded-xl border border-emerald-200 bg-[#e6f4ec]/50 px-5 py-4">
          <p className="text-[11px] font-bold uppercase tracking-wider text-[#006837]">
            {language === "en"
              ? "Primary Channel Recommendation"
              : "Kết luận khuyến nghị chính cho cửa hàng"}
          </p>
          <p className="mt-1 text-sm font-semibold text-slate-900">
            {report.headline.text}
          </p>
        </section>
      )}

      {/* Unified Channel Table + Action Badges */}
      <section className="rounded-xl border border-slate-200 bg-white p-5">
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
                <th className="py-2 pr-3 text-right">Về tiền</th>
                <th className="py-2 pr-3 text-right">Chênh lệch</th>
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
                        {m.channel_code} · {m.provider_code}
                      </span>
                    </td>
                    <td className="py-2.5 pr-3 text-right tabular-nums text-slate-700">
                      {m.orders}
                      {m.exception_orders > 0 && (
                        <span className="ml-1 text-red-600">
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
                    <td className="py-2.5 pr-3 text-right tabular-nums text-slate-600">
                      {m.avg_settlement_speed_bd} ngày
                    </td>
                    <td
                      className={`py-2.5 pr-3 text-right font-semibold tabular-nums ${
                        m.open_exposure_vnd > 0
                          ? "text-amber-700"
                          : m.open_exposure_vnd < 0
                            ? "text-red-700"
                            : "text-slate-500"
                      }`}
                    >
                      {m.open_exposure_vnd === 0
                        ? "—"
                        : formatVnd(m.open_exposure_vnd)}
                    </td>
                    <td className="py-2.5 text-right">
                      {rec && (
                        <span
                          className={`inline-block rounded border px-2 py-0.5 text-[11px] font-semibold ${ACTION_BADGE_MAP[rec.action]}`}
                        >
                          {actionLabel(rec.action, language)}
                        </span>
                      )}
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
                {activeRec.channel_code} · {activeRec.provider_code}:{" "}
              </strong>
              {activeRec.rationale}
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
        {!compact && report.recommendations.length > 0 && (
          <div className="mt-4 space-y-2 border-t border-slate-100 pt-4">
            {report.recommendations.map((rec, idx) => (
              <div
                key={`${rec.channel_code}-${rec.provider_code}-${idx}`}
                className="flex items-start justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50/60 p-3 text-xs"
              >
                <div>
                  <span
                    className={`mr-2 rounded border px-1.5 py-0.5 text-[10px] font-bold ${ACTION_BADGE_MAP[rec.action]}`}
                  >
                    {rec.action}
                  </span>
                  <span className="font-semibold text-slate-900">
                    {rec.channel_code} · {rec.provider_code}:
                  </span>{" "}
                  <span className="text-slate-700">{rec.rationale}</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* VPBank Solutions */}
      <VpbankComparisonCard
        alternatives={report.vpbank_alternatives}
        pricingPolicyNote={report.pricing_policy_note}
        language={language}
        compact={compact}
      />
    </div>
  );
}
