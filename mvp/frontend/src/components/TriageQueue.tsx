"use client";

import { useEffect, useState } from "react";
import type { OrderFinding, PriorityTier } from "@/lib/types";

const vndFormatter = new Intl.NumberFormat("vi-VN");

function formatVnd(value: number): string {
  return `${vndFormatter.format(Math.round(value))} ₫`;
}

const TIER_ORDER: Record<PriorityTier, number> = {
  P0: 0,
  P1: 1,
  P2: 2,
  P3: 3,
  NONE: 4,
};

const QUICK_JUMP_DEMOS = [
  { orderId: "ORD-00047", merchantId: "MCH-018", label: "ORD-00047 (COD J&T)" },
  { orderId: "ORD-00373", merchantId: "MCH-011", label: "ORD-00373 (Trừ 2 lần P0)" },
  { orderId: "ORD-02186", merchantId: "MCH-018", label: "ORD-02186 (Đang chờ)" },
  { orderId: "ORD-00219", merchantId: "MCH-015", label: "ORD-00219 (Gắn nhầm mã HKD)" },
];

const ROOT_CAUSE_LABELS: Record<string, string> = {
  FEE_NOT_ACCRUED: "Chưa hạch toán phí cổng",
  FEE_OVERCHARGE: "Phí cao hơn hợp đồng",
  STALE_FEE_SCHEDULE: "Nội bộ đang dùng biểu phí cũ",
  SETTLEMENT_LATE: "Payout quá hạn",
  REFUND_NOT_SYNCED: "Đã hoàn tiền nhưng sổ chưa đảo",
  COD_NOT_REMITTED: "COD đã thu nhưng chưa nộp về",
  TRANSFER_UNMATCHED: "Báo có chưa gắn được vào đơn",
  DUPLICATE_CAPTURE: "Bị trừ tiền hai lần",
  PARTIAL_PAYMENT: "Khách thanh toán thiếu",
  PLATFORM_SUBSIDY_MISSING: "Chưa ghi trợ giá sàn",
  COMMISSION_NOT_ACCRUED: "Chưa hạch toán hoa hồng sàn",
  PROVIDER_HOLD: "Nhà cung cấp đang giữ tiền",
  SHIPPING_OMITTED: "Payout thiếu tiền ship",
  CHARGEBACK: "Bị ghi nợ tranh chấp thẻ",
  CANCEL_NOT_REFUNDED: "Đơn hủy nhưng chưa hoàn khách",
  ORDER_MAPPING_ERROR: "Gắn nhầm mã đơn",
  FALSE_PAYMENT_SUCCESS: "POS báo thành công nhưng không có tiền",
  CASH_DRAWER_SHORT: "Tiền mặt cuối ca bị thiếu",
  WITHHOLDING_NOT_ACCRUED: "Chưa ghi khoản khấu trừ trên payout",
  PAYOUT_NETTING: "Bị phạt payout dù giao đúng hạn",
};

function priorityBadgeClass(tier: PriorityTier): string {
  switch (tier) {
    case "P0":
      return "bg-red-100 text-red-800 border-red-200";
    case "P1":
      return "bg-amber-100 text-amber-800 border-amber-200";
    case "P2":
      return "bg-blue-50 text-blue-800 border-blue-200";
    case "P3":
      return "bg-slate-100 text-slate-700 border-slate-200";
    default:
      return "bg-slate-50 text-slate-600 border-slate-200";
  }
}

export interface TriageQueueProps {
  orders: OrderFinding[];
  onlyExceptions: boolean;
  onToggleOnlyExceptions: (next: boolean) => void;
  onSelectOrder: (orderId: string, merchantIdHint?: string) => void;
  compact?: boolean;
  hideDemoBar?: boolean;
}

export default function TriageQueue({
  orders,
  onlyExceptions,
  onToggleOnlyExceptions,
  onSelectOrder,
  compact = false,
  hideDemoBar = false,
}: TriageQueueProps) {
  const [showAllRows, setShowAllRows] = useState(!compact);

  useEffect(() => {
    setShowAllRows(!compact);
  }, [compact]);

  const sortedOrders = [...orders].sort((a, b) => {
    const tierDiff =
      (TIER_ORDER[a.priority_tier] ?? 9) - (TIER_ORDER[b.priority_tier] ?? 9);
    if (tierDiff !== 0) return tierDiff;
    const expDiff =
      Math.abs(b.open_exposure_vnd) - Math.abs(a.open_exposure_vnd);
    if (expDiff !== 0) return expDiff;
    return a.order_id.localeCompare(b.order_id);
  });

  const visibleOrders = showAllRows ? sortedOrders : sortedOrders.slice(0, 6);

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5">
      {/* Header + Filter */}
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-slate-900">
            Đơn hàng cần kiểm tra ({sortedOrders.length})
          </h2>
        </div>

        <div
          className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5"
          role="group"
          aria-label="Lọc đơn hàng"
        >
          <button
            type="button"
            onClick={() => onToggleOnlyExceptions(true)}
            className={`rounded-md px-3 py-1 text-xs font-medium transition-colors ${
              onlyExceptions
                ? "bg-[#008446] text-white"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            Chỉ đơn có lỗi
          </button>
          <button
            type="button"
            onClick={() => onToggleOnlyExceptions(false)}
            className={`rounded-md px-3 py-1 text-xs font-medium transition-colors ${
              !onlyExceptions
                ? "bg-[#008446] text-white"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            Tất cả đơn
          </button>
        </div>
      </div>

      {/* Subtle 1-line sample shortcuts (hidden when embedded in single-merchant portal) */}
      {!hideDemoBar && (
        <div className="mb-4 flex flex-wrap items-center gap-1.5 border-b border-slate-100 pb-3 text-[11px]">
          <span className="mr-1 text-slate-400">Mẫu nhanh:</span>
          {QUICK_JUMP_DEMOS.map((item) => (
            <button
              key={item.orderId}
              type="button"
              onClick={() =>
                onSelectOrder.length >= 2
                  ? onSelectOrder(item.orderId, item.merchantId)
                  : onSelectOrder(item.orderId)
              }
              className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 font-medium text-slate-600 transition-colors hover:border-[#008446] hover:bg-[#e6f4ec] hover:text-[#006837]"
            >
              {item.label}
            </button>
          ))}
        </div>
      )}

      {sortedOrders.length === 0 ? (
        <p className="py-10 text-center text-sm text-slate-500">
          Không có đơn hàng nào cần xử lý.
        </p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 text-xs font-medium text-slate-500">
              <tr>
                <th className="py-2 pr-3">Mức độ</th>
                <th className="py-2 pr-3">Mã đơn</th>
                <th className="py-2 pr-3">Kênh thu</th>
                <th className="py-2 pr-3">Vấn đề phát hiện</th>
                <th className="py-2 pr-3 text-right">Chênh lệch</th>
                <th className="py-2 text-right">Chi tiết</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {visibleOrders.map((o) => {
                const isTransit = o.root_cause_code === "IN_TRANSIT";
                return (
                  <tr
                    key={o.order_id}
                    data-testid="triage-row"
                    className="hover:bg-slate-50"
                  >
                    <td className="py-2.5 pr-3">
                      <span
                        className={`inline-flex rounded border px-2 py-0.5 text-xs font-semibold ${priorityBadgeClass(o.priority_tier)}`}
                      >
                        {o.priority_tier}
                      </span>
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-xs font-semibold text-slate-900">
                      {o.order_id}
                    </td>
                    <td className="py-2.5 pr-3 text-xs text-slate-600">
                      {o.channel_code}
                      {o.provider_code ? ` · ${o.provider_code}` : ""}
                    </td>
                    <td className="py-2.5 pr-3 text-xs">
                      {isTransit ? (
                        <span className="inline-flex items-center rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 font-medium text-emerald-800">
                          Chờ — Chưa cần xử lý
                        </span>
                      ) : o.root_cause_code === "NONE" ? (
                        <span className="inline-flex items-center rounded-full border border-slate-200 bg-slate-100 px-2.5 py-0.5 font-medium text-slate-700">
                          Đã khớp
                        </span>
                      ) : (
                        <div>
                          <span className="font-medium text-slate-800">
                            {ROOT_CAUSE_LABELS[o.root_cause_code] ??
                              o.root_cause_code}
                          </span>
                          {!compact && (
                            <p className="mt-0.5 text-slate-500">
                              {o.reason_detail}
                            </p>
                          )}
                        </div>
                      )}
                    </td>
                    <td
                      className={`py-2.5 pr-3 text-right font-semibold tabular-nums text-xs ${
                        o.open_exposure_vnd < 0
                          ? "text-red-700"
                          : o.open_exposure_vnd > 0
                            ? "text-amber-700"
                            : "text-slate-500"
                      }`}
                    >
                      {formatVnd(o.open_exposure_vnd)}
                    </td>
                    <td className="py-2.5 text-right">
                      <button
                        type="button"
                        onClick={() => onSelectOrder(o.order_id)}
                        className="rounded-md border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:border-[#008446] hover:text-[#008446]"
                      >
                        Xem
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>

          {sortedOrders.length > 6 && (
            <div className="mt-3 flex justify-center border-t border-slate-100 pt-3">
              <button
                type="button"
                onClick={() => setShowAllRows((v) => !v)}
                className="text-xs font-medium text-[#008446] hover:underline"
              >
                {showAllRows
                  ? "Thu gọn (6 đơn ưu tiên)"
                  : `Xem tất cả ${sortedOrders.length} đơn`}
              </button>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
