"use client";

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
}

export default function TriageQueue({
  orders,
  onlyExceptions,
  onToggleOnlyExceptions,
  onSelectOrder,
}: TriageQueueProps) {
  const sortedOrders = [...orders].sort((a, b) => {
    const tierDiff =
      (TIER_ORDER[a.priority_tier] ?? 9) - (TIER_ORDER[b.priority_tier] ?? 9);
    if (tierDiff !== 0) return tierDiff;
    const expDiff =
      Math.abs(b.open_exposure_vnd) - Math.abs(a.open_exposure_vnd);
    if (expDiff !== 0) return expDiff;
    return a.order_id.localeCompare(b.order_id);
  });

  return (
    <section className="space-y-4">
      {/* Quick-Jump Demo Buttons */}
      <div className="rounded-xl border border-slate-200 bg-white p-4">
        <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
          Truy cập nhanh đơn mẫu (Quick-Jump Demo)
        </p>
        <div className="mt-2.5 flex flex-wrap gap-2">
          {QUICK_JUMP_DEMOS.map((item) => (
            <button
              key={item.orderId}
              type="button"
              onClick={() =>
                onSelectOrder.length >= 2
                  ? onSelectOrder(item.orderId, item.merchantId)
                  : onSelectOrder(item.orderId)
              }
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#008446]/30 bg-[#e6f4ec] px-3 py-1.5 text-xs font-medium text-[#006837] transition-colors hover:bg-[#008446] hover:text-white"
            >
              <span>{item.label}</span>
              <span className="rounded bg-white/70 px-1 py-0.2 font-mono text-[10px] text-slate-700">
                {item.merchantId}
              </span>
            </button>
          ))}
        </div>
      </div>

      {/* Queue Controls & Table */}
      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Hàng đợi xử lý ngoại lệ (ưu tiên tiền khách hàng P0 trước)
            </h2>
            <p className="text-xs text-slate-500">
              Hiển thị {sortedOrders.length} đơn hàng
            </p>
          </div>

          <div
            className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5"
            role="group"
            aria-label="Lọc đơn hàng"
          >
            <button
              type="button"
              onClick={() => onToggleOnlyExceptions(true)}
              className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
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
              className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
                !onlyExceptions
                  ? "bg-[#008446] text-white"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              Tất cả đơn
            </button>
          </div>
        </div>

        {sortedOrders.length === 0 ? (
          <p className="py-10 text-center text-sm text-slate-500">
            Không có đơn hàng nào khớp bộ lọc hiện tại.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                <tr>
                  <th className="py-2 pr-3">Ưu tiên</th>
                  <th className="py-2 pr-3">Mã đơn</th>
                  <th className="py-2 pr-3">Kênh / ĐVVC</th>
                  <th className="py-2 pr-3">Trạng thái nguyên nhân</th>
                  <th className="py-2 pr-3 text-right">Chênh lệch mở</th>
                  <th className="py-2 text-right">Hành động</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {sortedOrders.map((o) => {
                  const isTransit = o.root_cause_code === "IN_TRANSIT";
                  return (
                    <tr
                      key={o.order_id}
                      data-testid="triage-row"
                      className="hover:bg-slate-50"
                    >
                      <td className="py-3 pr-3">
                        <span
                          className={`inline-flex rounded border px-2 py-0.5 text-xs font-semibold ${priorityBadgeClass(o.priority_tier)}`}
                        >
                          {o.priority_tier}
                        </span>
                      </td>
                      <td className="py-3 pr-3 font-mono text-xs font-semibold text-slate-900">
                        {o.order_id}
                      </td>
                      <td className="py-3 pr-3 text-xs text-slate-600">
                        {o.channel_code}
                        {o.provider_code ? ` · ${o.provider_code}` : ""}
                      </td>
                      <td className="py-3 pr-3">
                        {isTransit ? (
                          <span className="inline-flex items-center rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-800">
                            Chờ — Chưa cần xử lý · IN_TRANSIT
                          </span>
                        ) : o.root_cause_code === "NONE" ? (
                          <span className="inline-flex items-center rounded-full border border-slate-200 bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                            Khớp hoàn toàn · NONE
                          </span>
                        ) : (
                          <div>
                            <span className="font-mono text-xs font-semibold text-slate-800">
                              {o.root_cause_code}
                            </span>
                            <p className="text-xs text-slate-500">
                              {o.reason_detail}
                            </p>
                          </div>
                        )}
                      </td>
                      <td
                        className={`py-3 pr-3 text-right font-semibold tabular-nums ${
                          o.open_exposure_vnd < 0
                            ? "text-red-700"
                            : o.open_exposure_vnd > 0
                              ? "text-amber-700"
                              : "text-slate-500"
                        }`}
                      >
                        {formatVnd(o.open_exposure_vnd)}
                      </td>
                      <td className="py-3 text-right">
                        <button
                          type="button"
                          onClick={() => onSelectOrder(o.order_id)}
                          className="rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:border-[#008446] hover:text-[#008446]"
                        >
                          Xem chi tiết
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}
