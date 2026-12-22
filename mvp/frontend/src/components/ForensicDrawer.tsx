"use client";

import type { AiLanguage, ApprovalProposal, OrderFinding } from "@/lib/types";
import {
  causeVi,
  formatDateVi,
  formatVnd,
  FULFILLMENT_LABELS,
  missingRecordsVi,
  OWNER_LABELS,
  proposalNoteVi,
  proposalStatusVi,
  railVi,
  recordVi,
} from "@/lib/vi";
import AgentTracePanel from "./AgentTracePanel";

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
        ? `Chờ đến hết ngày ${formatDateVi(order.grace_deadline_date)}, chưa cần khiếu nại.`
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
      action: proposalNoteVi(order),
    };
  }
  if (order.open_exposure_vnd > 0) {
    const overdue =
      order.days_overdue > 0 ? ` (quá hạn ${order.days_overdue} ngày làm việc)` : "";
    return {
      headline: `${causeVi(code)} qua ${prov}${overdue}.`,
      action: `Gửi tra soát / truy thu ${amt} tới ${prov} (đã che thông tin khách).`,
    };
  }
  return {
    headline: `${causeVi(code)} (tiền thực tế đã về đủ).`,
    action: "Tạo đề xuất điều chỉnh hạch toán sổ sách.",
  };
}

export interface ForensicDrawerProps {
  order: OrderFinding | null;
  /** The order's live proposal, if someone already created one. */
  proposal?: ApprovalProposal | null;
  language?: AiLanguage;
  onClose: () => void;
  onCreateProposal: (order: OrderFinding) => void;
}

export default function ForensicDrawer({
  order,
  proposal = null,
  language = "vi",
  onClose,
  onCreateProposal,
}: ForensicDrawerProps) {
  if (!order) return null;

  const isNonActionable =
    order.root_cause_code === "IN_TRANSIT" ||
    order.root_cause_code === "NONE";

  // The shop may keep nothing from a cancelled order, whatever the contract net was.
  const isUnrefundedCancel = order.root_cause_code === "CANCEL_NOT_REFUNDED";
  const breakdown = order.breakdown;
  const summary = buildSellerSummary(order);
  const causeText = causeVi(order.root_cause_code);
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
        { label: "Khấu trừ theo hợp đồng (dữ liệu mẫu)", value: breakdown.withholding_vnd },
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
              {order.priority_tier !== "NONE" && (
                <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-700">
                  {order.priority_tier}
                </span>
              )}
              <span className="rounded bg-[#e6f4ec] px-2 py-0.5 text-xs font-medium text-[#006837]">
                {causeText}
              </span>
              <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-500">
                PDPL · đã ẩn thông tin khách
              </span>
            </div>
            <p className="mt-1 text-xs text-slate-500">
              {order.provider_code
                ? railVi(order.channel_code, order.provider_code)
                : order.channel_code}{" "}
              ·{" "}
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
              <p
                data-testid="entitled-amount"
                className="mt-1 text-sm font-bold text-[#006837] tabular-nums"
              >
                {order.contractual_net_vnd === null
                  ? "Chưa khớp TT"
                  : formatVnd(isUnrefundedCancel ? 0 : order.contractual_net_vnd)}
              </p>
            </div>
            <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3">
              <p className="text-[11px] font-medium text-slate-500">
                Đã nhận
              </p>
              <p className="mt-1 text-sm font-bold text-slate-900 tabular-nums">
                {formatVnd(order.actual_settled_vnd)}
              </p>
            </div>
            <div
              data-testid="difference-card"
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
              {order.root_cause_code === "IN_TRANSIT" && order.contractual_net_vnd !== null && (
                <p className="mt-0.5 text-[11px] text-slate-600">
                  {formatVnd(order.contractual_net_vnd - order.actual_settled_vnd)} đang về
                </p>
              )}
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
                  Ngày tiền về theo hợp đồng: {formatDateVi(order.expected_payout_date)}
                </span>
              )}
              {order.days_overdue > 0 && (
                <span className="rounded bg-red-50 px-2 py-0.5 font-medium text-red-700">
                  Quá hạn {order.days_overdue} ngày làm việc
                </span>
              )}
              {!isNonActionable && (
                <span className="rounded bg-slate-100 px-2 py-0.5">
                  {ownerText} · {tierText}
                </span>
              )}
            </div>
            {order.payout_text && (
              <p className="border-t border-slate-100 pt-2 text-slate-600">
                <strong className="text-slate-800">Cách tính ngày tiền về:</strong>{" "}
                {order.payout_text}
              </p>
            )}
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
                  <span className="text-slate-600">
                    Khách phải trả (cộng phí ship, trừ giảm giá)
                  </span>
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
                <span className="text-slate-900">
                  {isUnrefundedCancel
                    ? "Thực nhận nếu đơn không hủy"
                    : "Thực nhận theo hợp đồng"}
                </span>
                <span className="tabular-nums text-[#006837]">
                  {formatVnd(order.contractual_net_vnd)}
                </span>
              </div>
            </div>
          </div>

          {/* Source records: what each one says, not just its ID */}
          {(order.source_records || allAuditIds.length > 0) && (
            <div>
              <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                Chứng từ đối chiếu
              </h3>
              {order.source_records ? (
                <ul className="divide-y divide-slate-100 rounded-lg border border-slate-200 text-xs">
                  {order.source_records.map((record) => {
                    const { title, detail } = recordVi(record);
                    return (
                      <li key={`${record.kind}-${record.record_id}`} className="px-4 py-2.5">
                        <div className="flex flex-wrap items-baseline justify-between gap-x-3">
                          <span className="font-medium text-slate-900">
                            {title}{" "}
                            <span className="font-mono text-[11px] font-normal text-slate-500">
                              {record.record_id}
                            </span>
                          </span>
                          {record.amount_vnd !== null && (
                            <span className="font-medium tabular-nums text-slate-900">
                              {formatVnd(record.amount_vnd)}
                            </span>
                          )}
                        </div>
                        <p className="mt-0.5 text-slate-600">{detail}</p>
                      </li>
                    );
                  })}
                  {missingRecordsVi(order, order.source_records).map((text) => (
                    <li key={text} className="bg-amber-50 px-4 py-2.5 font-medium text-amber-900">
                      {text}
                    </li>
                  ))}
                </ul>
              ) : (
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
              )}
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
            {!isNonActionable && (
              <button
                type="button"
                onClick={() => onCreateProposal(order)}
                className="rounded-lg bg-[#008446] px-4 py-2 text-sm font-medium text-white hover:bg-[#006837]"
              >
                {proposal
                  ? `Mở đề xuất (${proposalStatusVi(proposal.status)})`
                  : "Tạo đề xuất xử lý"}
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
