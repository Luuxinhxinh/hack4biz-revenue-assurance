"use client";

import type { AiLanguage, OrderFinding } from "@/lib/types";
import AgentTracePanel from "./AgentTracePanel";

const vndFormatter = new Intl.NumberFormat("vi-VN");

function formatVnd(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  return `${vndFormatter.format(Math.round(value))} ₫`;
}

const CAUSE_LABELS: Record<string, string> = {
  NONE: "Đã khớp hoàn toàn",
  IN_TRANSIT: "Đang chờ tiền về",
  FEE_NOT_ACCRUED: "Chưa hạch toán phí cổng",
  FEE_OVERCHARGE: "Phí cao hơn hợp đồng",
  STALE_FEE_SCHEDULE: "Nội bộ dùng biểu phí cũ",
  SETTLEMENT_LATE: "Tiền về chậm quá hạn",
  REFUND_NOT_SYNCED: "Đã hoàn tiền nhưng sổ chưa đảo",
  COD_NOT_REMITTED: "COD đã thu nhưng chưa nộp về",
  TRANSFER_UNMATCHED: "Chuyển khoản chưa khớp mã đơn",
  DUPLICATE_CAPTURE: "Khách bị trừ tiền hai lần",
  PARTIAL_PAYMENT: "Khách thanh toán thiếu",
  PLATFORM_SUBSIDY_MISSING: "Chưa ghi trợ giá sàn",
  COMMISSION_NOT_ACCRUED: "Chưa hạch toán hoa hồng sàn",
  PROVIDER_HOLD: "Đối tác đang tạm giữ tiền",
  SHIPPING_OMITTED: "Quyết toán thiếu tiền ship",
  CHARGEBACK: "Bị ghi nợ tranh chấp thẻ",
  CANCEL_NOT_REFUNDED: "Đơn hủy chưa hoàn tiền khách",
  ORDER_MAPPING_ERROR: "Gắn nhầm mã đơn hàng",
  FALSE_PAYMENT_SUCCESS: "Báo đã thu nhưng chưa có tiền về",
  CASH_DRAWER_SHORT: "Tiền mặt cuối ca bị thiếu",
  WITHHOLDING_NOT_ACCRUED: "Chưa ghi thuế khấu trừ",
  PAYOUT_NETTING: "Bị phạt dù giao đúng hạn",
};

const OWNER_LABELS: Record<string, string> = {
  carrier_ops: "Vận hành giao vận",
  payment_ops: "Đối soát thanh toán",
  merchant_finance: "Kế toán cửa hàng",
  bank_recon: "Đối soát ngân hàng",
  store_ops: "Quản lý cửa hàng",
  marketplace_ops: "Vận hành sàn TMĐT",
};

const FULFILLMENT_LABELS: Record<string, string> = {
  delivered: "Đã giao hàng",
  cancelled: "Đã hủy",
  returned: "Đã hoàn trả",
  in_transit: "Đang giao",
  pending: "Chờ xử lý",
};

function buildSellerSummary(order: OrderFinding): {
  headline: string;
  action: string;
} {
  const code = order.root_cause_code;
  const prov = order.provider_code || order.channel_code || "đối tác";
  const amt = formatVnd(Math.abs(order.open_exposure_vnd));

  if (code === "IN_TRANSIT") {
    return {
      headline: `Tiền đang trên đường về qua ${prov} (chưa mất tiền).`,
      action: order.grace_deadline_date
        ? `Chờ hết hạn ân hạn ${order.grace_deadline_date}, không cần khiếu nại.`
        : "Chờ đối soát theo lịch, chưa cần xử lý.",
    };
  }
  if (code === "NONE") {
    return {
      headline: "Đơn hàng và tiền về tài khoản đã khớp hoàn toàn.",
      action: "Không cần thao tác thêm.",
    };
  }
  if (code === "ORDER_MAPPING_ERROR") {
    return {
      headline: `Giao dịch thanh toán đang bị gắn nhầm sang đơn hàng khác.`,
      action: `Đối chiếu mã tham chiếu (${prov}) để gắn lại đúng đơn, mở lại công nợ ${amt} — không khiếu nại nhầm đối tác.`,
    };
  }
  if (code === "TRANSFER_UNMATCHED") {
    return {
      headline: `Tiền chuyển khoản đã vào tài khoản nhưng chưa có mã đơn để tự khớp.`,
      action: `Đối chiếu theo số tiền ${amt} & thời điểm để gắn vào đơn — không thu tiền khách lần hai.`,
    };
  }
  if (code === "FALSE_PAYMENT_SUCCESS") {
    return {
      headline: `Máy bán hàng báo đã thu ${amt} nhưng chưa có giao dịch thành công & tiền về.`,
      action: `Kiểm tra lại biên lai / log máy ${prov} để thu lại khách hoặc ghi nhận thiếu quỹ.`,
    };
  }
  if (code === "CASH_DRAWER_SHORT") {
    return {
      headline: `Quỹ tiền mặt cuối ca thiếu ${amt} so với sổ bán hàng.`,
      action: `Kiểm tra lại ca thu ngân để bồi hoàn hoặc ghi nhận thiếu quỹ.`,
    };
  }
  if (code === "PARTIAL_PAYMENT") {
    return {
      headline: `Khách mới thanh toán một phần, còn thiếu ${amt}.`,
      action: `Thu nốt phần còn thiếu hoặc xác nhận giảm giá công nợ.`,
    };
  }
  if (order.open_exposure_vnd < 0) {
    return {
      headline: `Đang giữ thừa của khách ${amt} qua ${prov} (cần ưu tiên xử lý).`,
      action: `Tạo đề xuất hoàn tiền / điều chỉnh sổ ${amt} để bảo vệ khách hàng.`,
    };
  }
  if (order.open_exposure_vnd > 0) {
    const overdue =
      order.days_overdue > 0 ? ` (quá hạn ${order.days_overdue} ngày)` : "";
    return {
      headline: `${CAUSE_LABELS[code] ?? code} qua ${prov}${overdue}.`,
      action: `Gửi tra soát / truy thu ${amt} tới ${prov} (đã che thông tin khách).`,
    };
  }
  return {
    headline: `${CAUSE_LABELS[code] ?? code} (tiền thực tế đã về đủ).`,
    action: "Tạo đề xuất điều chỉnh hạch toán sổ sách.",
  };
}

export interface ForensicDrawerProps {
  order: OrderFinding | null;
  language?: AiLanguage;
  onClose: () => void;
  onCreateProposal: (order: OrderFinding) => void;
}

export default function ForensicDrawer({
  order,
  language = "vi",
  onClose,
  onCreateProposal,
}: ForensicDrawerProps) {
  if (!order) return null;

  const isNonActionable =
    order.root_cause_code === "IN_TRANSIT" ||
    order.root_cause_code === "NONE";

  const breakdown = order.breakdown;
  const summary = buildSellerSummary(order);
  const causeText = CAUSE_LABELS[order.root_cause_code] ?? order.root_cause_code;
  const ownerText = OWNER_LABELS[order.default_owner] ?? order.default_owner;
  const tierText = order.requires_dual_approval
    ? "Cần 2 người duyệt"
    : "Duyệt 1 người";

  const allAuditIds = [
    order.audit_ids.contract_id,
    ...order.audit_ids.payment_ids,
    ...order.audit_ids.mislinked_payment_ids,
    ...order.audit_ids.settlement_ids,
    ...order.audit_ids.statement_line_ids,
    ...order.audit_ids.shipment_ids,
    ...order.audit_ids.journal_ids,
    ...order.audit_ids.ticket_ids,
  ].filter((id): id is string => Boolean(id));

  const deductionRows = breakdown
    ? [
        { label: "Phí xử lý thanh toán", value: breakdown.processing_fee_vnd },
        { label: "Hoa hồng nền tảng", value: breakdown.commission_vnd },
        { label: "Thuế khấu trừ tại nguồn", value: breakdown.withholding_vnd },
        {
          label: "Phí vận chuyển shop chịu",
          value: breakdown.shipping_merchant_vnd,
        },
      ].filter((r) => r.value !== 0)
    : [];

  return (
    <div
      className="fixed inset-0 z-40 flex justify-end bg-slate-900/40"
      role="dialog"
      aria-modal="true"
      aria-label={`Chi tiết đối soát ${order.order_id}`}
    >
      <div className="flex h-full w-full max-w-lg flex-col bg-white shadow-xl">
        {/* Header */}
        <div className="flex items-start justify-between border-b border-slate-200 px-6 py-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="font-mono text-base font-bold text-slate-900">
                {order.order_id}
              </h2>
              <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-700">
                {order.priority_tier}
              </span>
              <span className="rounded bg-[#e6f4ec] px-2 py-0.5 text-xs font-medium text-[#006837]">
                {causeText}
              </span>
              <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-500">
                PDPL
              </span>
            </div>
            <p className="mt-1 text-xs text-slate-500">
              {order.channel_code}
              {order.provider_code ? ` · ${order.provider_code}` : ""} ·{" "}
              {FULFILLMENT_LABELS[order.fulfillment_status] ??
                order.fulfillment_status}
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
          {/* 3-Card Hero Numbers Strip (Instant Scan!) */}
          <div className="grid grid-cols-3 gap-2.5">
            <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3">
              <p className="text-[11px] font-medium text-slate-500">
                Đáng lẽ nhận
              </p>
              <p className="mt-1 text-sm font-bold text-[#006837] tabular-nums">
                {order.contractual_net_vnd !== null
                  ? formatVnd(order.contractual_net_vnd)
                  : "Chưa khớp TT"}
              </p>
            </div>
            <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3">
              <p className="text-[11px] font-medium text-slate-500">
                Đã về TK
              </p>
              <p className="mt-1 text-sm font-bold text-slate-900 tabular-nums">
                {formatVnd(order.actual_settled_vnd)}
              </p>
            </div>
            <div
              className={`rounded-lg border p-3 ${
                order.open_exposure_vnd < 0
                  ? "border-red-200 bg-red-50/70"
                  : order.open_exposure_vnd > 0
                    ? "border-amber-200 bg-amber-50/70"
                    : "border-emerald-200 bg-emerald-50/60"
              }`}
            >
              <p className="text-[11px] font-medium text-slate-600">
                Chênh lệch
              </p>
              <p
                className={`mt-1 text-sm font-bold tabular-nums ${
                  order.open_exposure_vnd < 0
                    ? "text-red-700"
                    : order.open_exposure_vnd > 0
                      ? "text-amber-700"
                      : "text-[#006837]"
                }`}
              >
                {formatVnd(order.open_exposure_vnd)}
              </p>
            </div>
          </div>

          {/* Plain-Vietnamese Summary & Next Action */}
          <div className="space-y-2 rounded-lg border border-slate-200 bg-white p-4 text-xs">
            <p className="text-sm font-semibold text-slate-900">
              {summary.headline}
            </p>
            <p className="text-slate-600">
              <strong className="text-slate-800">Hướng xử lý:</strong>{" "}
              {summary.action}
            </p>
            <div className="flex flex-wrap gap-2 pt-1 text-[11px] text-slate-500">
              {order.expected_payout_date && (
                <span className="rounded bg-slate-100 px-2 py-0.5">
                  Dự kiến về: {order.expected_payout_date}
                </span>
              )}
              {order.days_overdue > 0 && (
                <span className="rounded bg-red-50 px-2 py-0.5 font-medium text-red-700">
                  Quá hạn {order.days_overdue} ngày
                </span>
              )}
              {!isNonActionable && (
                <span className="rounded bg-slate-100 px-2 py-0.5">
                  {ownerText} · {tierText}
                </span>
              )}
            </div>
          </div>

          {/* R4: Independent Agent Investigation Panel */}
          <AgentTracePanel
            merchantId={order.merchant_id}
            orderId={order.order_id}
            language={language}
            disabled={order.root_cause_code === "NONE"}
          />

          {/* Clean Financial Breakdown (Hide 0đ noise rows!) */}
          <div>
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
              Chi tiết tiền &amp; khấu trừ
            </h3>
            <div className="divide-y divide-slate-100 rounded-lg border border-slate-200 text-xs">
              <div className="flex justify-between px-4 py-2.5">
                <span className="text-slate-600">Giá trị đơn hàng (GMV)</span>
                <span className="font-medium tabular-nums text-slate-900">
                  {formatVnd(order.gmv_vnd)}
                </span>
              </div>
              {order.customer_payable_vnd !== order.gmv_vnd && (
                <div className="flex justify-between px-4 py-2.5">
                  <span className="text-slate-600">Khách phải trả</span>
                  <span className="font-medium tabular-nums text-slate-900">
                    {formatVnd(order.customer_payable_vnd)}
                  </span>
                </div>
              )}
              {deductionRows.map((row) => (
                <div key={row.label} className="flex justify-between px-4 py-2.5">
                  <span className="text-slate-600">{row.label}</span>
                  <span className="tabular-nums text-red-700">
                    -{formatVnd(row.value)}
                  </span>
                </div>
              ))}
              <div className="flex justify-between bg-slate-50 px-4 py-2.5 font-semibold">
                <span className="text-slate-900">Thực nhận theo hợp đồng</span>
                <span className="tabular-nums text-[#006837]">
                  {formatVnd(order.contractual_net_vnd)}
                </span>
              </div>
            </div>
          </div>

          {/* Compact Linked Document IDs */}
          {allAuditIds.length > 0 && (
            <div>
              <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                Chứng từ đối chiếu
              </h3>
              <div className="flex flex-wrap gap-1.5 rounded-lg border border-slate-200 p-3">
                {allAuditIds.map((id) => (
                  <span
                    key={id}
                    className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-medium text-slate-700"
                  >
                    {id}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Footer Action */}
        <div className="border-t border-slate-200 bg-slate-50 px-6 py-4">
          {isNonActionable && (
            <p className="mb-2.5 rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-900">
              {order.root_cause_code === "IN_TRANSIT"
                ? "Chờ — Chưa cần xử lý: tiền đang trong hạn về tài khoản."
                : "Đơn đã khớp hoàn toàn, không cần tạo đề xuất."}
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
