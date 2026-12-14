"use client";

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
      label: "Tín hiệu AML · Chủ hộ nộp tiền",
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
    label: "Giao dịch phi doanh thu",
    isAml: false,
  };
}

export interface OverviewDashboardProps {
  overview: MerchantOverview;
  nonSales: NonSalesResponse | null;
}

export default function OverviewDashboard({
  overview,
  nonSales,
}: OverviewDashboardProps) {
  const { summary } = overview;
  const ageing = summary.ageing_vnd;
  const bankLines = nonSales?.non_sales_bank_lines ?? [];
  const adjustments = nonSales?.period_adjustments ?? [];

  const kpiCards = [
    {
      label: "Tỷ lệ khớp đối soát",
      value: `${pctFormatter.format(summary.match_rate_pct)}%`,
      sub: `${summary.clean_or_transit_orders}/${summary.total_orders} đơn khớp/đang chờ`,
      accent: "text-[#008446]",
    },
    {
      label: "Tổng GMV",
      value: formatVnd(summary.total_gmv_vnd),
      sub: `${summary.exception_orders} đơn ngoại lệ cần kiểm tra`,
      accent: "text-slate-900",
    },
    {
      label: "Thực nhận theo hợp đồng",
      value: formatVnd(summary.total_contractual_net_vnd),
      sub: `Khách phải trả: ${formatVnd(summary.total_customer_payable_vnd)}`,
      accent: "text-slate-900",
    },
    {
      label: "Thực tế đã về tài khoản",
      value: formatVnd(summary.total_settled_vnd),
      sub: `Tổng khấu trừ: ${formatVnd(summary.total_deductions_vnd)}`,
      accent: "text-[#006837]",
    },
    {
      label: "Tỷ lệ phí thực tế",
      value: `${pctFormatter.format(summary.effective_fee_pct)}%`,
      sub: "Tính trên số tiền khách thanh toán",
      accent: "text-slate-900",
    },
    {
      label: "Tốc độ đối soát TB",
      value: `${pctFormatter.format(summary.avg_settlement_speed_bd)} ngày LV`,
      sub: "Ngày làm việc (T+n)",
      accent: "text-slate-900",
    },
    {
      label: "Chênh lệch đang mở (ròng)",
      value: formatVnd(summary.net_open_exposure_vnd),
      sub: `Phải thu: ${formatVnd(summary.positive_exposure_at_risk_vnd)} · Dư tiền khách: ${formatVnd(summary.excess_customer_money_vnd)}`,
      accent:
        summary.net_open_exposure_vnd !== 0
          ? "text-amber-700"
          : "text-[#008446]",
    },
  ];

  const ageingBuckets = [
    { key: "0_7d", label: "0–7 ngày (0_7d)", value: ageing["0_7d"], tone: "bg-emerald-50 border-emerald-200 text-emerald-900" },
    { key: "8_30d", label: "8–30 ngày (8_30d)", value: ageing["8_30d"], tone: "bg-amber-50 border-amber-200 text-amber-900" },
    { key: "over_30d", label: "> 30 ngày (over_30d)", value: ageing.over_30d, tone: "bg-red-50 border-red-200 text-red-900" },
  ];

  return (
    <div className="space-y-6">
      {/* KPI Grid */}
      <section aria-label="Chỉ số tổng quan đối soát">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-base font-semibold text-slate-900">
            Tổng quan doanh thu &amp; đối soát ({overview.merchant.merchant_id})
          </h2>
          <span className="rounded-full bg-[#e6f4ec] px-2.5 py-0.5 text-xs font-medium text-[#006837]">
            {overview.merchant.business_type} · {overview.merchant.size_band}
          </span>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {kpiCards.map((card) => (
            <div
              key={card.label}
              className="rounded-xl border border-slate-200 bg-white p-4"
            >
              <p className="text-xs font-medium text-slate-500">{card.label}</p>
              <p
                className={`mt-1.5 text-xl font-bold tabular-nums ${card.accent}`}
              >
                {card.value}
              </p>
              <p className="mt-1 text-xs text-slate-500">{card.sub}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Ageing Buckets */}
      <section className="rounded-xl border border-slate-200 bg-white p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold text-slate-900">
            Phân tuổi khoản chênh lệch đang mở (Ageing)
          </h3>
          <span className="text-xs text-slate-500 tabular-nums">
            Tổng theo tuổi:{" "}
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
              className="mt-3 flex h-2 w-full overflow-hidden rounded-full bg-slate-100"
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

      {/* Separated Non-Sales & AML Section */}
      <section
        data-testid="non-sales-section"
        className="rounded-xl border border-amber-200 bg-amber-50/40 p-5"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-semibold text-slate-900">
              Dòng tiền phi doanh thu &amp; Tín hiệu AML (tách riêng khỏi GMV)
            </h3>
            <p className="mt-0.5 text-xs text-slate-600">
              Không cộng vào doanh thu bán hàng: OWNER_TOPUP, INTEREST, BANK_FEE
              và điều chỉnh kỳ trước (adjustment).
            </p>
          </div>
          <div className="flex gap-2 text-xs tabular-nums">
            <span className="rounded-full bg-white px-2.5 py-1 font-medium text-slate-700 border border-slate-200">
              Ghi có phi doanh thu: {formatVnd(summary.non_sales_credit_vnd)}
            </span>
            <span className="rounded-full bg-white px-2.5 py-1 font-medium text-slate-700 border border-slate-200">
              Phí NH: {formatVnd(summary.non_sales_bank_fee_vnd)}
            </span>
          </div>
        </div>

        <div className="mt-4 space-y-2">
          {bankLines.length === 0 && adjustments.length === 0 ? (
            <p className="rounded-lg border border-dashed border-slate-300 bg-white px-4 py-6 text-center text-xs text-slate-500">
              Không có giao dịch phi doanh thu hoặc điều chỉnh kỳ trong giai đoạn
              này.
            </p>
          ) : (
            <>
              {bankLines.map((line, idx) => {
                const meta = detectNonSalesLabel(line);
                const aml = isOwnerTopup(line) || meta.isAml;
                return (
                  <div
                    key={line.statement_line_id ?? `ns-${idx}`}
                    className={`flex flex-wrap items-center justify-between gap-3 rounded-lg border px-4 py-2.5 text-sm ${
                      aml
                        ? "border-red-300 bg-red-50"
                        : "border-slate-200 bg-white"
                    }`}
                  >
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span
                          className={`rounded px-2 py-0.5 font-mono text-[11px] font-semibold ${
                            aml
                              ? "bg-red-600 text-white"
                              : "bg-slate-100 text-slate-700"
                          }`}
                        >
                          {meta.code}
                        </span>
                        <span className="text-xs font-medium text-slate-700">
                          {meta.label}
                        </span>
                        {line.statement_line_id && (
                          <span className="font-mono text-[11px] text-slate-500">
                            {line.statement_line_id}
                          </span>
                        )}
                      </div>
                      <p className="mt-0.5 text-xs text-slate-600">
                        {line.description ?? "Không có diễn giải"}
                        {line.value_date ? ` · ${line.value_date}` : ""}
                      </p>
                    </div>
                    <span
                      className={`font-semibold tabular-nums ${
                        line.amount_vnd < 0 ? "text-slate-700" : aml ? "text-red-700" : "text-slate-900"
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
                  className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 bg-white px-4 py-2.5 text-sm"
                >
                  <div>
                    <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-semibold text-slate-700">
                      adjustment
                    </span>
                    <span className="ml-2 text-xs text-slate-600">
                      {adj.description ?? "Điều chỉnh kỳ đối soát trước"}
                    </span>
                  </div>
                  <span className="font-semibold tabular-nums text-slate-800">
                    {formatVnd(adj.amount_vnd)}
                  </span>
                </div>
              ))}
            </>
          )}
        </div>
      </section>
    </div>
  );
}
