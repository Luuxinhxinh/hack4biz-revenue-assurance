"use client";

import { useEffect, useState } from "react";
import {
  ApiError,
  approveAs,
  createApproval,
  getAgentReview,
  listApprovals,
  rejectAs,
} from "@/lib/api";
import type { AgentReview, ApprovalProposal, OrderFinding } from "@/lib/types";
import {
  causeVi,
  formatVnd,
  plainVi,
  proposalNoteVi,
  proposalStatusVi,
} from "@/lib/vi";

const MIN_REASON_CHARS = 10;
const REASON_REQUIRED =
  "Agent không xác nhận kết luận này. Hãy xem lại chứng từ và ghi lý do trước khi duyệt.";
const REJECT_REASON_REQUIRED = `Hãy ghi lý do từ chối (ít nhất ${MIN_REASON_CHARS} ký tự).`;

function errorVi(err: unknown, fallback: string): string {
  if (!(err instanceof ApiError)) return fallback;
  if (err.status === 403 && /Segregation/i.test(err.detail)) {
    return "Người duyệt 2 phải khác người duyệt 1.";
  }
  if (err.status === 401) return "Phiên đăng nhập đã hết hạn, hãy tải lại trang.";
  if (err.status === 409 && /AGENT_REVIEW_REASON_REQUIRED/.test(err.detail)) {
    return REASON_REQUIRED;
  }
  if (err.status === 409) return "Đề xuất này đã được xử lý hoặc chưa cần xử lý.";
  return fallback;
}

export interface ApprovalModalProps {
  order: OrderFinding | null;
  /** Set when the window opens a proposal that already exists. */
  existing?: ApprovalProposal | null;
  merchantId: string;
  isOpen: boolean;
  onClose: () => void;
  onUpdated: () => void;
}

export default function ApprovalModal({
  order,
  existing = null,
  merchantId,
  isOpen,
  onClose,
  onUpdated,
}: ApprovalModalProps) {
  const [proposal, setProposal] = useState<ApprovalProposal | null>(null);
  const [approverName, setApproverName] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [review, setReview] = useState<AgentReview | null | undefined>(undefined);
  const [reason, setReason] = useState("");
  const [rejecting, setRejecting] = useState(false);
  const [rejectReason, setRejectReason] = useState("");
  const [notice, setNotice] = useState<string | null>(null);
  const existingId = existing?.proposal_id;

  useEffect(() => {
    if (!isOpen || !order) return;
    const template = proposalNoteVi(order);
    let cancelled = false;
    setProposal(existing);
    setRejecting(false);
    setRejectReason("");
    setNotice(null);
    setApproverName("");
    setNote(template);
    setError(null);
    setReview(undefined);
    setReason("");
    getAgentReview(merchantId, order.order_id)
      .then((found) => {
        if (cancelled) return;
        setReview(found);
        if (found?.action_text) {
          const drafted = plainVi(found.action_text);
          // Keep whatever the user already typed while this was loading.
          setNote((current) => (current === template ? drafted : current));
        }
      })
      .catch(() => {
        // The backend checks again at approval time, so a failed lookup cannot skip the review.
        if (!cancelled) setReview(undefined);
      });
    return () => {
      cancelled = true;
    };
    // Only a different proposal restarts the window: the list reloads after every decision.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isOpen, order, merchantId, existingId]);

  if (!isOpen || !order) return null;

  const isL2 =
    order.requires_dual_approval ||
    order.modifies_books ||
    Math.abs(order.action_amount_vnd) > 1_000_000;

  const needsReason = review?.outcome === "NEEDS_REVIEW";

  async function handleCreate() {
    if (!order) return;
    setBusy(true);
    setError(null);
    try {
      const created = await createApproval(merchantId, {
        order_id: order.order_id,
        note: note.trim(),
      });
      setProposal(created);
      onUpdated();
    } catch (err: unknown) {
      if (err instanceof ApiError && /PROPOSAL_EXISTS/.test(err.detail)) {
        const { proposals } = await listApprovals(merchantId).catch(() => ({ proposals: [] }));
        const live = proposals.find((p) => p.order_id === order.order_id && p.status !== "REJECTED");
        if (live) {
          setProposal(live);
          setNotice("Đơn này đã có đề xuất, đang mở lại đề xuất đó.");
          return;
        }
      }
      setError(errorVi(err, "Chưa tạo được đề xuất, hãy thử lại."));
    } finally {
      setBusy(false);
    }
  }

  async function handleApprove() {
    if (!proposal) return;
    if (!approverName.trim()) {
      setError("Vui lòng nhập tên người duyệt.");
      return;
    }
    if (needsReason && reason.trim().length < MIN_REASON_CHARS) {
      setError(REASON_REQUIRED);
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const updated = await approveAs(
        merchantId,
        proposal.proposal_id,
        approverName.trim(),
        reason.trim()
      );
      setProposal(updated);
      setApproverName("");
      setReason("");
      onUpdated();
    } catch (err: unknown) {
      setError(errorVi(err, "Chưa duyệt được, hãy thử lại."));
      // The agent may have run after this window was opened.
      if (err instanceof ApiError && err.status === 409) {
        getAgentReview(merchantId, order!.order_id).then(setReview).catch(() => {});
      }
    } finally {
      setBusy(false);
    }
  }

  async function handleReject() {
    if (!proposal) return;
    if (!approverName.trim()) {
      setError("Vui lòng nhập tên người duyệt.");
      return;
    }
    if (rejectReason.trim().length < MIN_REASON_CHARS) {
      setError(REJECT_REASON_REQUIRED);
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const updated = await rejectAs(
        merchantId,
        proposal.proposal_id,
        approverName.trim(),
        rejectReason.trim()
      );
      setProposal(updated);
      setRejecting(false);
      onUpdated();
    } catch (err: unknown) {
      setError(errorVi(err, "Chưa từ chối được, hãy thử lại."));
    } finally {
      setBusy(false);
    }
  }

  const closed = proposal?.status === "APPROVED" || proposal?.status === "REJECTED";
  const approverLabel =
    proposal?.status === "PENDING_L2_MAKER"
      ? "Người duyệt 1"
      : proposal?.status === "PENDING_L2_CHECKER"
        ? "Người duyệt 2 (phải khác người duyệt 1)"
        : "Người duyệt";
  const approverPrefix = isL2 ? "Người duyệt 1" : "Người duyệt";

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
      role="dialog"
      aria-modal="true"
      aria-label="Phê duyệt đề xuất xử lý"
    >
      <div className="max-h-full w-full max-w-lg overflow-y-auto rounded-xl bg-white p-6 shadow-xl">
        <div className="flex items-start justify-between">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Duyệt đề xuất xử lý
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              Đơn <span className="font-mono font-semibold">{order.order_id}</span>{" "}
              · Số tiền xử lý:{" "}
              <span className="font-semibold tabular-nums">
                {formatVnd(Math.abs(order.action_amount_vnd))}
              </span>
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md border border-slate-200 px-2 py-1 text-xs text-slate-600 hover:bg-slate-50"
          >
            Đóng
          </button>
        </div>

        {/* Tier Badge */}
        <div
          className={`mt-4 rounded-lg border px-3.5 py-2.5 text-xs ${
            isL2
              ? "border-amber-200 bg-amber-50 text-amber-900"
              : "border-emerald-200 bg-emerald-50 text-emerald-900"
          }`}
        >
          {isL2 ? (
            <>
              <strong>Cần 2 người duyệt khác nhau:</strong> khoản trên
              1.000.000 ₫ hoặc có thay đổi sổ kế toán.
            </>
          ) : (
            <>
              <strong>Cần 1 người duyệt:</strong> khoản không quá 1.000.000 ₫ và
              không thay đổi sổ kế toán.
            </>
          )}
          <p className="mt-1">Chỉ đề xuất, không tự thực hiện.</p>
        </div>

        {review === null && (
          <p className="mt-3 text-xs text-slate-500">
            Chưa có agent điều tra đơn này. Đề xuất dựa trên bộ máy đối soát.
          </p>
        )}
        {review?.outcome === "AGREED" && (
          <div className="mt-3 rounded-lg border border-emerald-200 bg-white px-3.5 py-2.5 text-xs text-slate-700">
            <strong className="text-[#006837]">Agent đã điều tra và cùng kết luận.</strong>{" "}
            Mã điều tra: <span className="font-mono">{review.investigation_id}</span>
            {review.evidence.length > 0 && (
              <p className="mt-1">
                Chứng từ: <span className="font-mono">{review.evidence.join(", ")}</span>
              </p>
            )}
            <p className="mt-1 text-slate-500">
              Số tiền và số người duyệt do bộ máy đối soát quyết định.
            </p>
          </div>
        )}
        {needsReason && (
          <div className="mt-3 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-900">
            <strong>Agent không xác nhận kết luận này.</strong> Mã điều tra:{" "}
            <span className="font-mono">{review.investigation_id}</span>
            <p className="mt-1">
              Bộ máy đối soát: {causeVi(order.root_cause_code)}. Agent:{" "}
              {review.root_cause_code ? causeVi(review.root_cause_code) : "chưa kết luận được"}.
              Mỗi người duyệt phải xem lại chứng từ và ghi lý do.
            </p>
          </div>
        )}

        {notice && (
          <p className="mt-3 rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs text-slate-700">
            {notice}
          </p>
        )}

        {error && (
          <div
            role="alert"
            className="mt-4 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-800"
          >
            {error}
          </div>
        )}

        {!proposal ? (
          <div className="mt-4 space-y-3">
            <div>
              <label
                htmlFor="proposal-note-input"
                className="block text-xs font-medium text-slate-700"
              >
                Ghi chú đề xuất (sửa được)
              </label>
              <textarea
                id="proposal-note-input"
                rows={5}
                value={note}
                onChange={(e) => setNote(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-[#008446] focus:outline-none focus:ring-2 focus:ring-[#008446]/20"
              />
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={onClose}
                className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Hủy
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={handleCreate}
                className="rounded-lg bg-[#008446] px-4 py-2 text-sm font-medium text-white hover:bg-[#006837] disabled:bg-slate-300"
              >
                Tạo đề xuất
              </button>
            </div>
          </div>
        ) : (
          <div className="mt-4 space-y-4">
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3.5 text-xs space-y-1">
              <div className="flex items-center justify-between">
                <span className="font-mono font-semibold text-slate-800">
                  {proposal.proposal_id}
                </span>
                <span
                  className={`rounded-full px-2.5 py-0.5 font-semibold ${
                    proposal.status === "REJECTED"
                      ? "bg-red-50 text-red-800"
                      : "bg-[#e6f4ec] text-[#006837]"
                  }`}
                >
                  {proposalStatusVi(proposal.status)}
                </span>
              </div>
              {proposal.summary && (
                <p className="text-slate-800">{plainVi(proposal.summary)}</p>
              )}
              {proposal.requested_by && (
                <p className="text-slate-600">Người tạo: {proposal.requested_by}</p>
              )}
              {proposal.maker_name && (
                <p className="text-slate-600">
                  {approverPrefix}: {proposal.maker_name}
                  {proposal.maker_note && ` (${plainVi(proposal.maker_note)})`}
                </p>
              )}
              {proposal.checker_name && (
                <p className="text-slate-600">
                  Người duyệt 2: {proposal.checker_name}
                  {proposal.checker_note && ` (${plainVi(proposal.checker_note)})`}
                </p>
              )}
              {proposal.rejected_by && (
                <p className="text-slate-600">
                  Người từ chối: {proposal.rejected_by}. Lý do: {proposal.reject_reason}
                </p>
              )}
            </div>

            {!closed && (
              <div className="space-y-3">
                <div>
                  <label
                    htmlFor="approver-name-input"
                    className="block text-xs font-medium text-slate-700"
                  >
                    {approverLabel}
                  </label>
                  <input
                    id="approver-name-input"
                    type="text"
                    value={approverName}
                    onChange={(e) => setApproverName(e.target.value)}
                    placeholder="Ví dụ: Lan Kế toán"
                    autoComplete="off"
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-[#008446] focus:outline-none focus:ring-2 focus:ring-[#008446]/20"
                  />
                </div>
                {needsReason && !rejecting && (
                  <div>
                    <label
                      htmlFor="review-reason-input"
                      className="block text-xs font-medium text-slate-700"
                    >
                      Lý do vẫn duyệt (bắt buộc)
                    </label>
                    <textarea
                      id="review-reason-input"
                      rows={2}
                      value={reason}
                      onChange={(e) => setReason(e.target.value)}
                      placeholder="Ví dụ: đã xem sao kê, chưa có giao dịch hoàn"
                      className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-[#008446] focus:outline-none focus:ring-2 focus:ring-[#008446]/20"
                    />
                  </div>
                )}
                {rejecting && (
                  <div>
                    <label
                      htmlFor="reject-reason-input"
                      className="block text-xs font-medium text-slate-700"
                    >
                      Lý do từ chối (bắt buộc)
                    </label>
                    <textarea
                      id="reject-reason-input"
                      rows={2}
                      value={rejectReason}
                      onChange={(e) => setRejectReason(e.target.value)}
                      placeholder="Ví dụ: hãng đã nộp tiền sáng nay"
                      className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-[#008446] focus:outline-none focus:ring-2 focus:ring-[#008446]/20"
                    />
                  </div>
                )}
                {rejecting ? (
                  <div className="flex justify-end gap-2">
                    <button
                      type="button"
                      onClick={() => {
                        setRejecting(false);
                        setError(null);
                      }}
                      className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
                    >
                      Quay lại
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={handleReject}
                      className="rounded-lg bg-red-700 px-4 py-2 text-sm font-medium text-white hover:bg-red-800 disabled:bg-slate-300"
                    >
                      Xác nhận từ chối
                    </button>
                  </div>
                ) : (
                  <div className="flex justify-end gap-2">
                    <button
                      type="button"
                      onClick={() => {
                        setRejecting(true);
                        setError(null);
                      }}
                      className="rounded-lg border border-red-300 px-4 py-2 text-sm font-medium text-red-800 hover:bg-red-50"
                    >
                      Từ chối
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={handleApprove}
                      className="rounded-lg bg-[#008446] px-4 py-2 text-sm font-medium text-white hover:bg-[#006837] disabled:bg-slate-300"
                    >
                      Đăng nhập và duyệt
                    </button>
                  </div>
                )}
              </div>
            )}

            {closed && (
              <div className="flex justify-end">
                <button
                  type="button"
                  onClick={onClose}
                  className="rounded-lg bg-[#008446] px-4 py-2 text-sm font-medium text-white hover:bg-[#006837]"
                >
                  Hoàn tất
                </button>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
