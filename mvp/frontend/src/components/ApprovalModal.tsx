"use client";

import { useEffect, useState } from "react";
import { ApiError, approveProposal, createApproval } from "@/lib/api";
import type { ApprovalProposal, OrderFinding } from "@/lib/types";

const vndFormatter = new Intl.NumberFormat("vi-VN");

function formatVnd(value: number): string {
  return `${vndFormatter.format(Math.round(value))} ₫`;
}

export interface ApprovalModalProps {
  order: OrderFinding | null;
  merchantId: string;
  isOpen: boolean;
  onClose: () => void;
  onUpdated: () => void;
}

export default function ApprovalModal({
  order,
  merchantId,
  isOpen,
  onClose,
  onUpdated,
}: ApprovalModalProps) {
  const [proposal, setProposal] = useState<ApprovalProposal | null>(null);
  const [requestedBy, setRequestedBy] = useState("ops_analyst");
  const [approverName, setApproverName] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (isOpen) {
      setProposal(null);
      setApproverName("");
      setNote("");
      setError(null);
    }
  }, [isOpen, order?.order_id]);

  if (!isOpen || !order) return null;

  const isL2 =
    order.requires_dual_approval ||
    order.modifies_books ||
    Math.abs(order.action_amount_vnd) > 1_000_000;

  async function handleCreate() {
    if (!order) return;
    setBusy(true);
    setError(null);
    try {
      const created = await createApproval(merchantId, {
        order_id: order.order_id,
        requested_by: requestedBy.trim() || "ops_analyst",
        note: note.trim(),
      });
      setProposal(created);
      onUpdated();
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        setError(`HTTP ${err.status}: ${err.detail}`);
      } else {
        setError(err instanceof Error ? err.message : "Không thể tạo đề xuất");
      }
    } finally {
      setBusy(false);
    }
  }

  async function handleApprove() {
    if (!proposal) return;
    if (!approverName.trim()) {
      setError("Vui lòng nhập tên người phê duyệt.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const updated = await approveProposal(merchantId, proposal.proposal_id, {
        approver_name: approverName.trim(),
        note: note.trim(),
      });
      setProposal(updated);
      onUpdated();
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        setError(`HTTP ${err.status}: ${err.detail}`);
      } else {
        setError(err instanceof Error ? err.message : "Không thể phê duyệt");
      }
    } finally {
      setBusy(false);
    }
  }

  const approverLabel =
    proposal?.status === "PENDING_L2_MAKER"
      ? "Tên Maker (bước 1)"
      : proposal?.status === "PENDING_L2_CHECKER"
        ? "Tên Checker (bước 2 — phải khác Maker)"
        : "Người phê duyệt";

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
      role="dialog"
      aria-modal="true"
      aria-label="Phê duyệt đề xuất xử lý"
    >
      <div className="w-full max-w-lg rounded-xl bg-white p-6 shadow-xl">
        <div className="flex items-start justify-between">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Quy trình phê duyệt đề xuất (PROPOSAL_ONLY)
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              Đơn <span className="font-mono font-semibold">{order.order_id}</span>{" "}
              · Số tiền xử lý:{" "}
              <span className="font-semibold tabular-nums">
                {formatVnd(order.action_amount_vnd)}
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
              <strong>L2 Maker-Checker (bắt buộc 2 người khác nhau):</strong>{" "}
              Áp dụng cho khoản &gt; 1.000.000 ₫ hoặc có sửa sổ kế toán
              (modifies_books).
            </>
          ) : (
            <>
              <strong>L1 (1 người phê duyệt có định danh):</strong> Áp dụng cho
              khoản ≤ 1.000.000 ₫ và không sửa sổ kế toán.
            </>
          )}
        </div>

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
                htmlFor="requested-by-input"
                className="block text-xs font-medium text-slate-700"
              >
                Người lập đề xuất
              </label>
              <input
                id="requested-by-input"
                type="text"
                value={requestedBy}
                onChange={(e) => setRequestedBy(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-[#008446] focus:outline-none focus:ring-2 focus:ring-[#008446]/20"
              />
            </div>

            <div>
              <label
                htmlFor="proposal-note-input"
                className="block text-xs font-medium text-slate-700"
              >
                Ghi chú đề xuất
              </label>
              <textarea
                id="proposal-note-input"
                rows={2}
                value={note}
                onChange={(e) => setNote(e.target.value)}
                placeholder={order.proposed_action}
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
                <span className="rounded-full bg-[#e6f4ec] px-2.5 py-0.5 font-semibold text-[#006837]">
                  {proposal.status}
                </span>
              </div>
              {proposal.maker_name && (
                <p className="text-slate-600">
                  Maker: <strong>{proposal.maker_name}</strong>
                </p>
              )}
              {proposal.checker_name && (
                <p className="text-slate-600">
                  Checker: <strong>{proposal.checker_name}</strong>
                </p>
              )}
              <p className="text-slate-500">
                Chế độ: {proposal.execution_mode} (chỉ lưu đề xuất, không tự
                động chuyển tiền)
              </p>
            </div>

            {proposal.status !== "APPROVED" && (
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
                    placeholder="Ví dụ: Nguyễn Minh / Lan Kế toán"
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-[#008446] focus:outline-none focus:ring-2 focus:ring-[#008446]/20"
                  />
                </div>
                <div className="flex justify-end gap-2">
                  <button
                    type="button"
                    onClick={onClose}
                    className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
                  >
                    Đóng
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={handleApprove}
                    className="rounded-lg bg-[#008446] px-4 py-2 text-sm font-medium text-white hover:bg-[#006837] disabled:bg-slate-300"
                  >
                    Phê duyệt
                  </button>
                </div>
              </div>
            )}

            {proposal.status === "APPROVED" && (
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
