"use client";

import { useEffect, useState } from "react";
import type { MerchantOverview, NonSalesResponse } from "@/lib/types";

const vndFormatter = new Intl.NumberFormat("vi-VN");
const pctFormatter = new Intl.NumberFormat("vi-VN", {
  minimumFractionDigits: 1,
  maximumFractionDigits: 2,
});

function formatVnd(value: number): string {
  return `${vndFormatter.format(Math.round(value))} ₫`;
}

function isOwnerTopup(line: {
  category?: unknown;
  description?: unknown;
}): boolean {
  const hay = `${String(line.category ?? "")} ${String(line.description ?? "")}`.toUpperCase();
  return hay.includes("OWNER_TOPUP");
}

function detectNonSalesLabel(line: {
  category?: unknown;
  description?: unknown;
}): { code: string; label: string; isAml: boolean } {
  const hay = `${String(line.category ?? "")} ${String(line.description ?? "")}`.toUpperCase();
  if (hay.includes("OWNER_TOPUP")) {
    return {
      code: "OWNER_TOPUP",
      label: "Cảnh báo AML · Chủ hộ nộp tiền",
      isAml: true,
    };
  }
  if (hay.includes("INTEREST")) {
    return {
      code: "INTEREST",
      label: "Lãi tiền gửi ngân hàng",
      isAml: false,
    };
  }
  if (hay.includes("BANK_FEE")) {
    return {
      code: "BANK_FEE",
      label: "Phí dịch vụ ngân hàng",
      isAml: false,
    };
  }
  return {
    code: "NON_SALES",
    label: "Giao dịch ngoài doanh thu",
    isAml: false,
  };
}

export interface OverviewDashboardProps {
  overview: MerchantOverview;
  nonSales: NonSalesResponse | null;
  compact?: boolean;
}

export default function OverviewDashboard({
  overview,
  nonSales,
  compact = false,
}: OverviewDashboardProps) {
  const { summary } = overview;
  const ageing = summary.ageing_vnd;
  const bankLines = nonSales?.non_sales_bank_lines ?? [];
  const adjustments = nonSales?.period_adjustments ?? [];
  const hasAmlLine = bankLines.some((l) => isOwnerTopup(l));

  const [showAllKpis, setShowAllKpis] = useState(!compact);
  const [showNonSalesRows, setShowNonSalesRows] = useState(!compact || hasAmlLine);

  useEffect(() => {
    setShowAllKpis(!compact);
    setShowNonSalesRows(!compact || hasAmlLine);
  }, [compact, hasAmlLine, overview.merchant.merchant_id]);

  const primaryKpis = [
    {
      label: "Tỷ lệ khớp",
      value: `${pctFormatter.format(summary.match_rate_pct)}%`,
      sub: `${summary.clean_or_transit_orders}/${summary.total_orders} đơn khớp`,
      accent: "text-[#008446]",
    },
    {
      label: "Tổng doanh thu",
      value: formatVnd(summary.total_gmv_vnd),
      sub: `${summary.exception_orders} đơn cần kiểm tra`,
      accent: "text-slate-900",
    },
    {
      label: "Đã về tài khoản",
      value: formatVnd(summary.total_settled_vnd),
      sub: `Phí & khấu trừ: ${formatVnd(summary.total_deductions_vnd)}`,
      accent: "text-[#006837]",
    },
    {
      label: "Chênh lệch đang mở",
      value: formatVnd(summary.net_open_exposure_vnd),
      sub: `Phải thu: ${formatVnd(summary.positive_exposure_at_risk_vnd)} · Dư tiền khách: ${formatVnd(summary.excess_customer_money_vnd)}`,
      accent:
        summary.net_open_exposure_vnd !== 0
          ? "text-amber-700"
          : "text-[#008446]",
    },
  ];

  const sixGridKpis = [
    primaryKpis[0],
    primaryKpis[1],
    {
      label: "Thực nhận theo hợp đồng",
      value: formatVnd(summary.total_contractual_net_vnd),
      sub: `Khách trả: ${formatVnd(summary.total_customer_payable_vnd)}`,
      accent: "text-slate-900",
    },
    primaryKpis[2],
    {
      label: "Tỷ lệ phí thực tế",
      value: `${pctFormatter.format(summary.effective_fee_pct)}%`,
      sub: "Trên tổng tiền thanh toán",
      accent: "text-slate-900",
    },
    {
      label: "Tốc độ tiền về",
      value: `${pctFormatter.format(summary.avg_settlement_speed_bd)} ngày`,
      sub: "Trung bình ngày làm việc",
      accent: "text-slate-900",
    },
  ];

  const exposureBanner = primaryKpis[3];

  const ageingBuckets = [
    {
      key: "0_7d",
      label: "0–7 ngày",
      value: ageing["0_7d"],
      tone: "bg-emerald-50/70 border-emerald-200 text-emerald-900",
    },
    {
      key: "8_30d",
      label: "8–30 ngày",
      value: ageing["8_30d"],
      tone: "bg-amber-50/70 border-amber-200 text-amber-900",
    },
    {
      key: "over_30d",
      label: "> 30 ngày",
      value: ageing.over_30d,
      tone: "bg-red-50/70 border-red-200 text-red-900",
    },
  ];

  const totalNonSalesCount = bankLines.length + adjustments.length;

  return (
    <div className="space-y-5">
      {/* KPI Grid */}
      <section aria-label="Chỉ số tổng quan đối soát">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2.5">
            <h2 className="text-base font-semibold text-slate-900">
              Tổng quan dòng tiền
            </h2>
            <span className="rounded-full border border-slate-200 bg-white px-2.5 py-0.5 text-[11px] font-medium text-slate-600">
              Toàn kỳ: 01/09/2026 – 02/12/2026
            </span>
          </div>
          {compact && (
            <button
              type="button"
              onClick={() => setShowAllKpis((v) => !v)}
              className="text-xs font-medium text-[#008446] hover:underline"
            >
              {showAllKpis ? "Thu gọn" : "Xem đủ 7 chỉ số"}
            </button>
          )}
        </div>

        {!showAllKpis ? (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            {primaryKpis.map((card) => (
              <div
                key={card.label}
                className="flex h-full flex-col justify-between rounded-xl border border-slate-200 bg-white p-4"
              >
                <p className="text-xs font-medium text-slate-500">
                  {card.label}
                </p>
                <p
                  className={`mt-1.5 text-2xl font-bold tabular-nums ${card.accent}`}
                >
                  {card.value}
                </p>
                <p className="mt-1 text-xs text-slate-500">{card.sub}</p>
              </div>
            ))}
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {sixGridKpis.map((card) => (
              <div
                key={card.label}
                className="flex h-full flex-col justify-between rounded-xl border border-slate-200 bg-white p-4"
              >
                <p className="text-xs font-medium text-slate-500">
                  {card.label}
                </p>
                <p
                  className={`mt-1.5 text-xl font-bold tabular-nums ${card.accent}`}
                >
                  {card.value}
                </p>
                <p className="mt-1 text-xs text-slate-500">{card.sub}</p>
              </div>
            ))}
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:col-span-2 lg:col-span-3">
              <div>
                <p className="text-xs font-medium text-slate-600">
                  {exposureBanner.label}
                </p>
                <p className="mt-0.5 text-xs text-slate-500">
                  {exposureBanner.sub}
                </p>
              </div>
              <p
                className={`text-xl font-bold tabular-nums ${exposureBanner.accent}`}
              >
                {exposureBanner.value}
              </p>
            </div>
          </div>
        )}
      </section>

      {/* R13: Neutral IN_TRANSIT vs At-Risk separation cards */}
      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <div
          data-testid="in-transit-card"
          className="rounded-xl border border-slate-200 bg-slate-50/70 p-4"
        >
          <div className="flex items-center justify-between gap-2">
            <p className="text-xs font-semibold text-slate-700">
              Đang về, chưa đến hạn
            </p>
            <span className="rounded-full bg-slate-200/80 px-2 py-0.5 text-[10px] font-semibold text-slate-700">
              Không phải thất thoát
            </span>
          </div>
          <p className="mt-1.5 text-xl font-bold text-slate-900 tabular-nums">
            {summary.in_transit_orders ?? 0} đơn ·{" "}
            {formatVnd(summary.in_transit_vnd ?? 0)}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Không cần làm gì; hệ thống tự kiểm tra lại
            {summary.next_recheck_date ? ` ngày ${summary.next_recheck_date}` : " sau hạn ân hạn"}.
          </p>
        </div>

        <div className="rounded-xl border border-amber-200 bg-amber-50/50 p-4">
          <div className="flex items-center justify-between gap-2">
            <p className="text-xs font-semibold text-amber-900">
              Tiền đang gặp rủi ro
            </p>
            <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-semibold text-amber-800">
              Cần xử lý
            </span>
          </div>
          <p className="mt-1.5 text-xl font-bold text-amber-800 tabular-nums">
            {formatVnd(summary.positive_exposure_at_risk_vnd)}
          </p>
          <p className="mt-1 text-xs text-amber-900/75">
            Đang giữ thừa tiền khách (P0):{" "}
            <strong className="tabular-nums">
              {formatVnd(summary.excess_customer_money_vnd)}
            </strong>
          </p>
        </div>
      </section>

      {/* R13: Per-channel speed & ageing breakdown */}
      {overview.channels && overview.channels.length > 0 && (
        <section className="rounded-xl border border-slate-200 bg-white p-5">
          <h3 className="mb-3 text-sm font-semibold text-slate-900">
            Hiệu quả theo từng kênh
          </h3>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 text-[11px] font-medium text-slate-500">
                <tr>
                  <th className="py-2 pr-3">Kênh</th>
                  <th className="py-2 pr-3 text-right">Đơn</th>
                  <th className="py-2 pr-3 text-right">Khớp</th>
                  <th className="py-2 pr-3 text-right">Phí %</th>
                  <th className="py-2 pr-3 text-right">Tốc độ (T+n)</th>
                  <th className="py-2 pr-3 text-right">Đang về</th>
                  <th className="py-2 text-right">Tuổi nợ &gt;30 ngày</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {overview.channels.map((ch) => (
                  <tr key={ch.channel_code}>
                    <td className="py-2 pr-3 font-semibold text-slate-900">
                      {ch.channel_code}
                    </td>
                    <td className="py-2 pr-3 text-right tabular-nums text-slate-700">
                      {ch.orders}
                    </td>
                    <td className="py-2 pr-3 text-right tabular-nums text-[#006837]">
                      {ch.match_rate_pct}%
                    </td>
                    <td className="py-2 pr-3 text-right tabular-nums text-slate-700">
                      {ch.effective_fee_pct}%
                    </td>
                    <td className="py-2 pr-3 text-right tabular-nums text-slate-700">
                      {ch.avg_settlement_speed_bd ?? 0} ngày LV
                    </td>
                    <td className="py-2 pr-3 text-right tabular-nums text-slate-600">
                      {ch.in_transit_vnd ? formatVnd(ch.in_transit_vnd) : "—"}
                    </td>
                    <td className="py-2 text-right tabular-nums font-medium text-red-700">
                      {ch.ageing_vnd?.over_30d
                        ? formatVnd(ch.ageing_vnd.over_30d)
                        : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* Ageing Buckets */}
      <section className="rounded-xl border border-slate-200 bg-white p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold text-slate-900">
            Thời gian tồn đọng khoản lệch
          </h3>
          <span className="text-xs text-slate-500 tabular-nums">
            Tính đến 02/12/2026 · Tổng:{" "}
            {formatVnd(ageing["0_7d"] + ageing["8_30d"] + ageing.over_30d)}
          </span>
        </div>
        {(() => {
          const totalAgeing =
            ageing["0_7d"] + ageing["8_30d"] + ageing.over_30d;
          if (totalAgeing <= 0) return null;
          const p1 = (ageing["0_7d"] / totalAgeing) * 100;
          const p2 = (ageing["8_30d"] / totalAgeing) * 100;
          const p3 = (ageing.over_30d / totalAgeing) * 100;
          return (
            <div
              className="mt-3 flex h-1.5 w-full overflow-hidden rounded-full bg-slate-100"
              aria-hidden="true"
            >
              {p1 > 0 && (
                <div className="bg-emerald-500" style={{ width: `${p1}%` }} />
              )}
              {p2 > 0 && (
                <div className="bg-amber-500" style={{ width: `${p2}%` }} />
              )}
              {p3 > 0 && (
                <div className="bg-red-500" style={{ width: `${p3}%` }} />
              )}
            </div>
          );
        })()}
        <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-3">
          {ageingBuckets.map((b) => (
            <div
              key={b.key}
              className={`rounded-lg border px-4 py-3 ${b.tone}`}
            >
              <p className="text-xs font-medium">{b.label}</p>
              <p className="mt-1 text-lg font-bold tabular-nums">
                {formatVnd(b.value)}
              </p>
            </div>
          ))}
        </div>
      </section>

      {/* Non-Sales Cashflow (quiet card by default unless AML flagged) */}
      <section
        data-testid="non-sales-section"
        className={`rounded-xl border p-4 ${
          hasAmlLine
            ? "border-red-200 bg-red-50/40"
            : "border-slate-200 bg-white"
        }`}
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2.5 text-xs">
            <h3 className="text-sm font-semibold text-slate-900">
              Giao dịch ngoài bán hàng
            </h3>
            <span className="rounded-full bg-slate-100 px-2.5 py-0.5 font-medium text-slate-700 tabular-nums">
              Thu khác: {formatVnd(summary.non_sales_credit_vnd)}
            </span>
            <span className="rounded-full bg-slate-100 px-2.5 py-0.5 font-medium text-slate-700 tabular-nums">
              Phí NH: {formatVnd(summary.non_sales_bank_fee_vnd)}
            </span>
          </div>

          {totalNonSalesCount > 0 && (
            <button
              type="button"
              onClick={() => setShowNonSalesRows((v) => !v)}
              className="text-xs font-medium text-[#008446] hover:underline"
            >
              {showNonSalesRows
                ? "Ẩn chi tiết"
                : `Xem ${totalNonSalesCount} giao dịch`}
            </button>
          )}
        </div>

        {showNonSalesRows && totalNonSalesCount > 0 && (
          <div className="mt-3 space-y-2 border-t border-slate-100 pt-3">
            {bankLines.map((line, idx) => {
              const meta = detectNonSalesLabel(line);
              const aml = isOwnerTopup(line) || meta.isAml;
              return (
                <div
                  key={line.statement_line_id ?? `ns-${idx}`}
                  className={`flex flex-wrap items-center justify-between gap-3 rounded-lg border px-3.5 py-2 text-xs ${
                    aml
                      ? "border-red-300 bg-red-50"
                      : "border-slate-200 bg-slate-50/60"
                  }`}
                >
                  <div className="flex flex-wrap items-center gap-2">
                    {!compact && (
                      <span className="rounded bg-slate-200/70 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-slate-700">
                        {meta.code}
                      </span>
                    )}
                    <span
                      className={`font-medium ${
                        aml ? "text-red-800" : "text-slate-800"
                      }`}
                    >
                      {meta.label}
                    </span>
                    <span className="text-slate-500">
                      {line.description ?? ""}
                      {line.value_date ? ` · ${line.value_date}` : ""}
                    </span>
                  </div>
                  <span
                    className={`font-semibold tabular-nums ${
                      aml ? "text-red-700" : "text-slate-800"
                    }`}
                  >
                    {formatVnd(line.amount_vnd)}
                  </span>
                </div>
              );
            })}

            {adjustments.map((adj, idx) => (
              <div
                key={`adj-${idx}`}
                className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50/60 px-3.5 py-2 text-xs"
              >
                <div>
                  {!compact && (
                    <span className="mr-2 rounded bg-slate-200/70 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-slate-700">
                      adjustment
                    </span>
                  )}
                  <span className="text-slate-700">
                    {adj.description ?? "Điều chỉnh kỳ đối soát trước"}
                  </span>
                </div>
                <span className="font-semibold tabular-nums text-slate-800">
                  {formatVnd(adj.amount_vnd)}
                </span>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
