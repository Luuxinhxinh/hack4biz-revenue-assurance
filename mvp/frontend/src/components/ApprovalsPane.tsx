"use client";

import type { ApprovalProposal } from "@/lib/types";
import { causeVi, formatDateTimeVi, formatVnd, plainVi, proposalStatusVi } from "@/lib/vi";

const isClosed = (p: ApprovalProposal) => p.status === "APPROVED" || p.status === "REJECTED";

function signature(label: string, name?: string | null, at?: string | null) {
  if (!name) return null;
  return (
    <span>
      {label}: {name}
      {at ? `, ${formatDateTimeVi(at)}` : ""}
    </span>
  );
}

function ProposalList({
  title,
  empty,
  proposals,
  onOpen,
}: {
  title: string;
  empty: string;
  proposals: ApprovalProposal[];
  onOpen: (proposal: ApprovalProposal) => void;
}) {
  return (
    <section aria-label={title} className="rounded-xl border border-slate-200 bg-white p-5">
      <h2 className="text-base font-semibold text-slate-900">{title}</h2>
      {proposals.length === 0 ? (
        <p className="mt-3 text-sm text-slate-500">{empty}</p>
      ) : (
        <ul className="mt-2 divide-y divide-slate-100">
          {proposals.map((p) => (
            <li
              key={p.proposal_id}
              className="flex flex-wrap items-start justify-between gap-3 py-3.5 text-xs"
            >
              <div className="min-w-0 flex-1 basis-64 space-y-1">
                <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm text-slate-900">
                  <span className="font-mono font-semibold">{p.order_id}</span>
                  <span className="font-medium">{causeVi(p.root_cause_code)}</span>
                  <span className="font-semibold tabular-nums">
                    {formatVnd(Math.abs(p.action_amount_vnd))}
                  </span>
                </p>
                <p className="text-slate-700">{plainVi(p.summary)}</p>
                <p className="flex flex-wrap gap-x-4 gap-y-0.5 text-slate-500">
                  {signature("Người tạo", p.requested_by, p.created_at)}
                  {signature(p.requires_dual_approval ? "Người duyệt 1" : "Người duyệt", p.maker_name, p.maker_at)}
                  {signature("Người duyệt 2", p.checker_name, p.checker_at)}
                  {signature("Người từ chối", p.rejected_by, p.rejected_at)}
                </p>
                {p.reject_reason && <p className="text-red-800">Lý do từ chối: {p.reject_reason}</p>}
              </div>
              <div className="flex items-center gap-2">
                <span
                  className={`rounded-full px-2.5 py-0.5 font-semibold ${
                    p.status === "APPROVED"
                      ? "bg-[#e6f4ec] text-[#006837]"
                      : p.status === "REJECTED"
                        ? "bg-red-50 text-red-800"
                        : "bg-amber-50 text-amber-900"
                  }`}
                >
                  {proposalStatusVi(p.status)}
                </span>
                <button
                  type="button"
                  onClick={() => onOpen(p)}
                  className={
                    isClosed(p)
                      ? "rounded-lg border border-slate-300 px-3 py-1.5 font-medium text-slate-700 hover:bg-slate-50"
                      : "rounded-lg bg-[#008446] px-3 py-1.5 font-semibold text-white hover:bg-[#006837]"
                  }
                >
                  {isClosed(p) ? "Xem" : "Mở để duyệt"}
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

export interface ApprovalsPaneProps {
  proposals: ApprovalProposal[];
  onOpen: (proposal: ApprovalProposal) => void;
}

/** Where the second approver finds what the first one left behind. */
export default function ApprovalsPane({ proposals, onOpen }: ApprovalsPaneProps) {
  const waiting = proposals.filter((p) => !isClosed(p));
  const done = proposals.filter(isClosed);
  return (
    <div className="space-y-5">
      <ProposalList
        title={`Đang chờ duyệt (${waiting.length})`}
        empty="Không có đề xuất nào đang chờ. Mở một đơn trong mục Đơn cần xử lý để tạo đề xuất."
        proposals={waiting}
        onOpen={onOpen}
      />
      <ProposalList
        title={`Đã xử lý (${done.length})`}
        empty="Chưa có đề xuất nào được duyệt hoặc từ chối."
        proposals={done}
        onOpen={onOpen}
      />
      <p className="text-xs text-slate-500">
        Hệ thống chỉ ghi nhận quyết định. Không tự hoàn tiền, gửi khiếu nại hay ghi sổ.
      </p>
    </div>
  );
}
