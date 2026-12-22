"use client";

import { useState } from "react";
import type { AuditLogEntry } from "@/lib/types";
import { auditEventVi, causeVi, formatDateTimeVi, formatVnd, plainVi } from "@/lib/vi";

const COMPACT_ROWS = 8;

const text = (value: unknown): string => (typeof value === "string" ? value : "");
const list = (value: unknown): string[] =>
  Array.isArray(value) ? value.filter((v): v is string => typeof v === "string") : [];

/** The parts of a log entry a reader needs to trace a decision back to its records. */
function describe(log: AuditLogEntry) {
  const d = log.details;
  const agentRun = log.event_type === "AGENT_INVESTIGATION";
  const amount = agentRun ? d.exposure_vnd : d.action_amount_vnd;
  const notes: string[] = [];
  if (agentRun) {
    if (d.status !== "concluded") notes.push("Agent chưa kết luận được");
    else notes.push(d.verifier_passed ? "Khớp với bộ máy đối soát" : "Khác bộ máy đối soát, cần người xem lại");
    notes.push(d.mode === "live" ? `Mô hình ${text(d.model)}` : "Chạy theo kịch bản, không gọi mô hình AI");
  }
  if (d.maker_name && d.maker_name !== log.actor) notes.push(`Người duyệt 1: ${text(d.maker_name)}`);
  if (d.investigation_id) {
    const verdict = d.agent_review_outcome === "AGREED" ? "Agent cùng kết luận" : "Agent không xác nhận";
    notes.push(`${verdict} (${text(d.investigation_id)})`);
  }
  if (log.event_type === "CONSENT_GRANTED") notes.push(`Mã đồng ý ${text(d.consent_id)}`);
  if (d.attempted_merchant_id) notes.push(`Đã thử mở dữ liệu ${text(d.attempted_merchant_id)}`);
  return {
    cause: d.root_cause_code ? causeVi(text(d.root_cause_code)) : "",
    amount: typeof amount === "number" ? formatVnd(amount) : "",
    proposalId: text(d.proposal_id),
    note: plainVi(text(d.note)),
    notes,
    records: agentRun ? list(d.evidence) : list(d.source_records),
  };
}

export interface AuditLogPaneProps {
  /** Newest first. */
  logs: AuditLogEntry[];
  compact: boolean;
}

export default function AuditLogPane({ logs, compact }: AuditLogPaneProps) {
  const [showAll, setShowAll] = useState(false);
  const visible = compact && !showAll ? logs.slice(0, COMPACT_ROWS) : logs;

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5">
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-base font-semibold text-slate-900">Nhật ký đối soát và phê duyệt</h2>
        <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-600 tabular-nums">
          {logs.length} bản ghi
        </span>
      </div>
      {logs.length === 0 ? (
        <p className="py-8 text-center text-sm text-slate-500">
          Chưa có hoạt động phê duyệt nào cho cửa hàng.
        </p>
      ) : (
        <ul className="mt-2 divide-y divide-slate-100 text-xs">
          {visible.map((log) => {
            const d = describe(log);
            return (
              <li key={log.audit_id} data-testid="audit-row" className="space-y-1 py-3">
                <div className="flex flex-wrap items-baseline justify-between gap-x-3">
                  <span className="text-sm font-semibold text-slate-900">
                    {auditEventVi(log.event_type)}
                  </span>
                  <span className="text-slate-500 tabular-nums">{formatDateTimeVi(log.created_at)}</span>
                </div>
                {log.order_id && (
                  <p className="flex flex-wrap gap-x-3 text-slate-800">
                    <span className="font-mono font-semibold">{log.order_id}</span>
                    {d.cause && <span>{d.cause}</span>}
                    {d.amount && <span className="font-semibold tabular-nums">{d.amount}</span>}
                    {d.proposalId && <span className="font-mono text-slate-500">{d.proposalId}</span>}
                  </p>
                )}
                <p className="text-slate-600">
                  {[`Người thực hiện: ${log.actor}`, ...d.notes].join(" · ")}
                </p>
                {d.note && <p className="text-slate-600">Ghi chú: {d.note}</p>}
                {d.records.length > 0 && (
                  <p className="text-slate-500">
                    Chứng từ: <span className="font-mono text-[11px]">{d.records.join(", ")}</span>
                  </p>
                )}
              </li>
            );
          })}
        </ul>
      )}
      {compact && logs.length > COMPACT_ROWS && (
        <button
          type="button"
          onClick={() => setShowAll((v) => !v)}
          className="mt-2 text-xs font-medium text-[#008446] hover:underline"
        >
          {showAll ? `Thu gọn (${COMPACT_ROWS} bản ghi mới nhất)` : `Xem tất cả ${logs.length} bản ghi`}
        </button>
      )}
    </section>
  );
}
