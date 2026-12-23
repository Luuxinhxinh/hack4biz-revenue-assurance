"use client";

import { useEffect, useState } from "react";
import type {
  MerchantOverview,
  NonSalesBankLine,
  NonSalesResponse,
} from "@/lib/types";
import { formatDateVi, formatVnd, num } from "@/lib/vi";
import MoneyAtStake from "./MoneyAtStake";

const pctFormatter = new Intl.NumberFormat("vi-VN", {
  minimumFractionDigits: 1,
  maximumFractionDigits: 2,
});

const NON_SALES_LABELS: Record<string, string> = {
  OWNER_TOPUP: "Chủ shop nộp tiền, không phải doanh thu",
  INTEREST: "Lãi tiền gửi ngân hàng",
  BANK_FEE: "Phí dịch vụ ngân hàng",
};

function needsSourceCheck(line: NonSalesBankLine): boolean {
  return line.aml_signal === true || line.bank_category === "OWNER_TOPUP";
}

export interface OverviewDashboardProps {
  overview: MerchantOverview;
  nonSales: NonSalesResponse | null;
  compact?: boolean;
  periodLabel?: string;
}

export default function OverviewDashboard({
  overview,
  nonSales,
  compact = false,
  periodLabel = "Toàn kỳ",
}: OverviewDashboardProps) {
  const { summary } = overview;
  const ageing = summary.ageing_vnd;
  const bankLines = nonSales?.non_sales_bank_lines ?? [];
  const adjustments = nonSales?.period_adjustments ?? [];
  const tillShortages = nonSales?.unassigned_cash_shortages ?? [];
  const hasAmlLine = bankLines.some(needsSourceCheck);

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
      label: "Tổng giá trị đơn",
      value: formatVnd(summary.total_gmv_vnd),
      sub: "Gồm cả đơn hủy, chưa tính phí ship và giảm giá",
      accent: "text-slate-900",
    },
    {
      label: "Đáng lẽ nhận",
      value: formatVnd(summary.entitled_vnd),
      sub: `Sau phí và khấu trừ ${formatVnd(summary.total_deductions_vnd)}`,
      accent: "text-slate-900",
    },
    {
      label: "Đã nhận",
      value: formatVnd(summary.total_settled_vnd),
      sub: "Gồm tiền mặt và tiền vào tài khoản",
      accent: "text-[#006837]",
    },
  ];

  const sixGridKpis = [
    ...primaryKpis,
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
              {periodLabel}
            </span>
          </div>
          {compact && (
            <button
              type="button"
              onClick={() => setShowAllKpis((v) => !v)}
              className="text-xs font-medium text-[#008446] hover:underline"
            >
              {showAllKpis ? "Thu gọn" : "Xem đủ 6 chỉ số"}
            </button>
          )}
        </div>

        {!showAllKpis ? (
          <div className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
            {primaryKpis.map((card) => (
              <div
                key={card.label}
                className="flex h-full flex-col justify-between rounded-xl border border-slate-200 bg-white p-4"
              >
                <p className="text-xs font-medium text-slate-500">
                  {card.label}
                </p>
                <p
                  className={`mt-1.5 text-lg font-bold tabular-nums sm:text-2xl ${card.accent}`}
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
          </div>
        )}
      </section>

      <p className="text-xs text-slate-500">
        Đáng lẽ nhận = đã nhận + đang về + chưa nhận đủ − tiền của khách cần hoàn.
      </p>

      {/* Three separate amounts: never net the shop's money against customers' money */}
      <section className="grid grid-cols-1 gap-4 sm:grid-cols-3">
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
            {formatVnd(summary.in_transit_vnd ?? 0)}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            {summary.in_transit_orders ?? 0} đơn. Chưa cần làm gì, xem lại
            {summary.next_recheck_date
              ? ` ngày ${formatDateVi(summary.next_recheck_date)}`
              : " khi hết hạn chờ"}
            .
          </p>
        </div>

        <div
          data-testid="at-risk-card"
          className="rounded-xl border border-amber-200 bg-amber-50/50 p-4"
        >
          <div className="flex items-center justify-between gap-2">
            <p className="text-xs font-semibold text-amber-900">
              Tiền shop chưa nhận đủ
            </p>
            <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-semibold text-amber-800">
              Cần xử lý
            </span>
          </div>
          <p className="mt-1.5 text-xl font-bold text-amber-800 tabular-nums">
            {formatVnd(summary.positive_exposure_at_risk_vnd)}
          </p>
          <p className="mt-1 text-xs text-amber-900/75">
            Đã quá hạn, bị trừ sai hoặc chưa gắn được vào đơn.
          </p>
        </div>

        <div
          data-testid="customer-money-card"
          className="rounded-xl border border-red-200 bg-red-50/50 p-4"
        >
          <div className="flex items-center justify-between gap-2">
            <p className="text-xs font-semibold text-red-900">
              Tiền của khách cần hoàn
            </p>
            {summary.excess_customer_money_vnd > 0 && (
              <span className="rounded-full bg-red-100 px-2 py-0.5 text-[10px] font-semibold text-red-800">
                Ưu tiên số 1
              </span>
            )}
          </div>
          <p className="mt-1.5 text-xl font-bold text-red-800 tabular-nums">
            {formatVnd(summary.excess_customer_money_vnd)}
          </p>
          <p className="mt-1 text-xs text-red-900/75">
            {summary.excess_customer_money_vnd > 0
              ? "Shop đang giữ thừa của khách: trừ tiền hai lần, đơn hủy chưa hoàn."
              : "Shop không giữ thừa tiền của khách."}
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
                  <th className="py-2 pr-3 text-right">Tiền về sau</th>
                  <th className="py-2 pr-3 text-right">Tiền đang lệch</th>
                  <th className="py-2 pr-3 text-right">Đang về</th>
                  <th className="py-2 text-right">Tồn đọng &gt;30 ngày</th>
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
                      {ch.exceptions > 0 && (
                        <span className="ml-1 whitespace-nowrap text-red-700">({ch.exceptions} lỗi)</span>
                      )}
                    </td>
                    <td className="py-2 pr-3 text-right tabular-nums text-[#006837]">
                      {num(ch.match_rate_pct)}%
                    </td>
                    <td className="py-2 pr-3 text-right tabular-nums text-slate-700">
                      {num(ch.effective_fee_pct)}%
                    </td>
                    <td className="py-2 pr-3 text-right tabular-nums text-slate-700">
                      {ch.avg_settlement_speed_bd
                        ? `${num(ch.avg_settlement_speed_bd)} ngày làm việc`
                        : "Chưa có"}
                    </td>
                    <td className="py-2 pr-3 text-right tabular-nums">
                      <MoneyAtStake shopVnd={ch.at_risk_vnd} customerVnd={ch.customer_money_vnd} />
                    </td>
                    <td className="whitespace-nowrap py-2 pr-3 text-right tabular-nums text-slate-600">
                      {ch.in_transit_vnd ? formatVnd(ch.in_transit_vnd) : "—"}
                    </td>
                    <td className="whitespace-nowrap py-2 text-right tabular-nums font-medium text-red-700">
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
            Tính đến 02/12/2026 · Gồm cả tiền của khách:{" "}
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

      {tillShortages.length > 0 && (
        <section
          data-testid="unassigned-cash"
          className="rounded-xl border border-amber-200 bg-amber-50/50 p-4 text-xs text-amber-950"
        >
          <h3 className="text-sm font-semibold">Thiếu tiền mặt chưa rõ thuộc đơn nào</h3>
          <ul className="mt-2 space-y-1.5">
            {tillShortages.map((t) => (
              <li key={t.business_date}>
                <strong>
                  Quỹ ngày {formatDateVi(t.business_date)} thiếu{" "}
                  {formatVnd(Math.abs(t.variance_vnd))}
                </strong>{" "}
                (sổ ghi {formatVnd(t.expected_cash_vnd)}, đếm được{" "}
                {formatVnd(t.counted_cash_vnd)}).{" "}
                {t.candidate_order_ids.length > 0
                  ? `Ngày này có ${t.candidate_order_ids.length} đơn tiền mặt (${t.candidate_order_ids.join(", ")}), cần kiểm tra lại ca thu ngân.`
                  : "Ngày này không có đơn tiền mặt nào, cần kiểm tra lại ca thu ngân."}
              </li>
            ))}
          </ul>
        </section>
      )}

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
            {summary.period_adjustments_vnd !== 0 && (
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 font-medium text-slate-700 tabular-nums">
                Đối tác cấn trừ ngoài đơn: {formatVnd(summary.period_adjustments_vnd)}
              </span>
            )}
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
              const code = line.bank_category ?? "";
              const aml = needsSourceCheck(line);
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
                    {aml && (
                      <span className="rounded bg-red-100 px-1.5 py-0.5 text-[10px] font-semibold text-red-800">
                        Cần kiểm tra nguồn tiền (phòng chống rửa tiền)
                      </span>
                    )}
                    <span
                      className={`font-medium ${
                        aml ? "text-red-800" : "text-slate-800"
                      }`}
                    >
                      {NON_SALES_LABELS[code] ?? "Giao dịch ngoài doanh thu"}
                    </span>
                    <span className="text-slate-500">
                      {line.description ?? ""}
                      {line.value_date ? ` · ${formatDateVi(line.value_date)}` : ""}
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
                  <span className="font-medium text-slate-800">
                    {adj.provider_code ?? "Đối tác"} cấn trừ ngoài đơn
                  </span>{" "}
                  <span className="text-slate-500">
                    {[adj.description, adj.settlement_id, adj.settlement_date && formatDateVi(adj.settlement_date)]
                      .filter(Boolean)
                      .join(" · ")}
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
