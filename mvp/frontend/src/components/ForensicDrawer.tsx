"use client";

import type { OrderFinding } from "@/lib/types";

const vndFormatter = new Intl.NumberFormat("vi-VN");

function formatVnd(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  return `${vndFormatter.format(Math.round(value))} ₫`;
}

export interface ForensicDrawerProps {
  order: OrderFinding | null;
  onClose: () => void;
  onCreateProposal: (order: OrderFinding) => void;
}

export default function ForensicDrawer({
  order,
  onClose,
  onCreateProposal,
}: ForensicDrawerProps) {
  if (!order) return null;

  const isNonActionable =
    order.root_cause_code === "IN_TRANSIT" ||
    order.root_cause_code === "NONE";

  const breakdown = order.breakdown;
  const auditGroups = [
    { label: "Hợp đồng (CTR)", ids: order.audit_ids.contract_id ? [order.audit_ids.contract_id] : [] },
    { label: "Thanh toán (PAY)", ids: order.audit_ids.payment_ids },
    { label: "Thanh toán gắn nhầm (PAY)", ids: order.audit_ids.mislinked_payment_ids },
    { label: "Đối soát (STL)", ids: order.audit_ids.settlement_ids },
    { label: "Sao kê NH (BNK)", ids: order.audit_ids.statement_line_ids },
    { label: "Vận đơn (SHP)", ids: order.audit_ids.shipment_ids },
    { label: "Bút toán (JNL)", ids: order.audit_ids.journal_ids },
    { label: "Hỗ trợ (TKT)", ids: order.audit_ids.ticket_ids },
  ].filter((g) => g.ids.length > 0);

  return (
    <div
      className="fixed inset-0 z-40 flex justify-end bg-slate-900/40"
      role="dialog"
      aria-modal="true"
      aria-label={`Chi tiết đối soát ${order.order_id}`}
    >
      <div className="flex h-full w-full max-w-xl flex-col bg-white shadow-xl">
        {/* Header */}
        <div className="flex items-start justify-between border-b border-slate-200 px-6 py-4">
          <div>
            <div className="flex items-center gap-2">
              <h2 className="font-mono text-base font-bold text-slate-900">
                {order.order_id}
              </h2>
              <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-700">
                {order.priority_tier}
              </span>
              <span className="rounded bg-[#e6f4ec] px-2 py-0.5 text-xs font-medium text-[#006837]">
                {order.root_cause_code}
              </span>
            </div>
            <p className="mt-1 text-xs text-slate-500">
              {order.channel_code}
              {order.provider_code ? ` · ${order.provider_code}` : ""} · Trạng
              thái giao: {order.fulfillment_status}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
          >
            Đóng
          </button>
        </div>

        {/* Scrollable Body */}
        <div className="flex-1 space-y-5 overflow-y-auto px-6 py-5">
          {/* PDPL Notice */}
          <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs text-emerald-900">
            <strong>Bảo vệ dữ liệu PDPL (Luật 91/2025/QH15):</strong> Thông tin
            người mua (tên, SĐT, địa chỉ) đã được ẩn danh trước khi hiển thị.
          </div>

          {/* Summary & Reason */}
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm">
            <p className="font-medium text-slate-900">{order.reason_detail}</p>
            <p className="mt-1 text-xs text-slate-600">
              Đề xuất: {order.proposed_action}
            </p>
            {order.expected_payout_date && (
              <p className="mt-2 text-xs text-slate-500">
                Ngày về dự kiến: {order.expected_payout_date}
                {order.grace_deadline_date
                  ? ` · Hạn ân hạn: ${order.grace_deadline_date}`
                  : ""}
                {order.days_overdue > 0
                  ? ` · Quá hạn ${order.days_overdue} ngày`
                  : ""}
              </p>
            )}
          </div>

          {/* Appendix A Breakdown */}
          <div>
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
              Chi tiết khấu trừ (Phụ lục A)
            </h3>
            <div className="divide-y divide-slate-100 rounded-lg border border-slate-200 text-sm">
              <div className="flex justify-between px-4 py-2">
                <span className="text-slate-600">GMV đơn hàng</span>
                <span className="font-medium tabular-nums">
                  {formatVnd(order.gmv_vnd)}
                </span>
              </div>
              <div className="flex justify-between px-4 py-2">
                <span className="text-slate-600">Khách phải trả</span>
                <span className="font-medium tabular-nums">
                  {formatVnd(order.customer_payable_vnd)}
                </span>
              </div>
              {breakdown && (
                <>
                  <div className="flex justify-between px-4 py-2">
                    <span className="text-slate-600">Phí xử lý thanh toán</span>
                    <span className="tabular-nums text-slate-700">
                      -{formatVnd(breakdown.processing_fee_vnd)}
                    </span>
                  </div>
                  <div className="flex justify-between px-4 py-2">
                    <span className="text-slate-600">Hoa hồng nền tảng</span>
                    <span className="tabular-nums text-slate-700">
                      -{formatVnd(breakdown.commission_vnd)}
                    </span>
                  </div>
                  <div className="flex justify-between px-4 py-2">
                    <span className="text-slate-600">Thuế khấu trừ tại nguồn</span>
                    <span className="tabular-nums text-slate-700">
                      -{formatVnd(breakdown.withholding_vnd)}
                    </span>
                  </div>
                  <div className="flex justify-between px-4 py-2">
                    <span className="text-slate-600">Phí vận chuyển shop chịu</span>
                    <span className="tabular-nums text-slate-700">
                      -{formatVnd(breakdown.shipping_merchant_vnd)}
                    </span>
                  </div>
                </>
              )}
              <div className="flex justify-between bg-slate-50 px-4 py-2.5 font-semibold">
                <span className="text-slate-900">Thực nhận theo hợp đồng</span>
                <span className="tabular-nums text-[#006837]">
                  {formatVnd(order.contractual_net_vnd)}
                </span>
              </div>
              <div className="flex justify-between px-4 py-2">
                <span className="text-slate-600">Thực tế đã về tài khoản</span>
                <span className="font-medium tabular-nums">
                  {formatVnd(order.actual_settled_vnd)}
                </span>
              </div>
              <div className="flex justify-between px-4 py-2.5 font-semibold">
                <span className="text-slate-900">Chênh lệch đang mở</span>
                <span
                  className={`tabular-nums ${
                    order.open_exposure_vnd < 0
                      ? "text-red-700"
                      : order.open_exposure_vnd > 0
                        ? "text-amber-700"
                        : "text-slate-700"
                  }`}
                >
                  {formatVnd(order.open_exposure_vnd)}
                </span>
              </div>
            </div>
          </div>

          {/* Linked Audit IDs */}
          <div>
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
              Mã chứng từ đối soát liên kết
            </h3>
            <div className="space-y-2 rounded-lg border border-slate-200 p-4">
              {auditGroups.map((g) => (
                <div
                  key={g.label}
                  className="flex flex-wrap items-center justify-between gap-2 text-xs"
                >
                  <span className="text-slate-500">{g.label}</span>
                  <div className="flex flex-wrap gap-1.5">
                    {g.ids.map((id) => (
                      <span
                        key={id}
                        className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-medium text-slate-800"
                      >
                        {id}
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Footer Action */}
        <div className="border-t border-slate-200 bg-slate-50 px-6 py-4">
          {isNonActionable && (
            <p className="mb-2.5 rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-900">
              {order.root_cause_code === "IN_TRANSIT"
                ? "Chờ — Chưa cần xử lý: đơn hàng chưa đến hạn đối soát (IN_TRANSIT), hệ thống khóa tạo đề xuất để tránh gửi khiếu nại nhầm."
                : "Đơn hàng đã khớp hoàn toàn (NONE), không cần tạo đề xuất xử lý."}
            </p>
          )}
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              Đóng
            </button>
            <button
              type="button"
              disabled={isNonActionable}
              onClick={() => onCreateProposal(order)}
              className="rounded-lg bg-[#008446] px-4 py-2 text-sm font-medium text-white hover:bg-[#006837] disabled:cursor-not-allowed disabled:bg-slate-300 disabled:text-slate-600"
            >
              Tạo đề xuất xử lý
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
