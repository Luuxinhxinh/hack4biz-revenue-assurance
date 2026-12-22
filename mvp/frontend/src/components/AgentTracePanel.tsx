"use client";

import { useState } from "react";
import { investigateOrder } from "@/lib/api";
import type { AiLanguage, OrderInvestigateResponse } from "@/lib/types";
import { causeVi, formatVnd, plainVi } from "@/lib/vi";

export interface AgentTracePanelProps {
  merchantId: string;
  orderId: string;
  language: AiLanguage;
  disabled?: boolean;
}

const FALLBACK_REASON_VI: Record<string, string> = {
  CONFIGURED_SCRIPTED: "hệ thống đang tắt chế độ AI (LLM_MODE)",
  NO_API_KEY: "chưa cấu hình API key",
  INVALID_KEY: "API key không hợp lệ",
  RATE_LIMITED: "hết hạn mức gọi AI, thử lại sau khoảng 1 phút",
  TIMEOUT: "AI phản hồi quá chậm",
  TIME_BUDGET: "quá thời gian cho phép của một lượt điều tra",
  SERVER_ERROR: "máy chủ AI đang quá tải",
  NETWORK_ERROR: "không kết nối được tới máy chủ AI",
  TRUNCATED: "câu trả lời của AI bị cắt giữa chừng",
  BAD_ANSWER: "AI trả lời sai định dạng",
  REQUEST_REJECTED: "máy chủ AI từ chối yêu cầu",
};

export default function AgentTracePanel({
  merchantId,
  orderId,
  language,
  disabled = false,
}: AgentTracePanelProps) {
  const [result, setResult] = useState<OrderInvestigateResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleInvestigate = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await investigateOrder(merchantId, orderId, language);
      setResult(res);
    } catch (err: unknown) {
      setError(
        err instanceof Error
          ? err.message
          : "Không thể chạy Agent điều tra đơn hàng"
      );
    } finally {
      setLoading(false);
    }
  };

  const totalChecks = result?.verifier.checks.length ?? 0;
  const passedChecks =
    result?.verifier.checks.filter((c) => c.passed).length ?? 0;

  return (
    <div className="space-y-3 rounded-lg border border-emerald-200 bg-emerald-50/30 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-xs font-semibold uppercase tracking-wide text-[#006837]">
            Agent điều tra độc lập
          </h3>
          <p className="text-[11px] text-slate-600">
            Agent tự tra dữ liệu (chỉ đọc) để kiểm tra từng giả thuyết, không
            biết trước kết luận của bộ máy đối soát.
          </p>
        </div>
        <button
          type="button"
          disabled={disabled || loading}
          onClick={() => void handleInvestigate()}
          className="rounded-lg bg-[#008446] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#006837] disabled:cursor-not-allowed disabled:bg-slate-300"
        >
          {loading ? "Đang điều tra..." : "Agent điều tra"}
        </button>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-800"
        >
          {error}
        </div>
      )}

      {result && (
        <div className="space-y-3 text-xs">
          {/* Header status & mode */}
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-slate-200 bg-white px-3 py-2">
            <div className="flex flex-wrap items-center gap-2">
              <span
                className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                  result.status === "concluded"
                    ? "bg-[#e6f4ec] text-[#006837]"
                    : "bg-amber-100 text-amber-900"
                }`}
              >
                {result.status === "concluded" ? "Đã kết luận" : "Cần người xem lại"}
              </span>
              <span
                title={result.root_cause_code ?? undefined}
                className="font-semibold text-slate-900"
              >
                {causeVi(result.root_cause_code)}
              </span>
              <span className="text-slate-600 tabular-nums">
                {formatVnd(result.exposure_vnd)}
              </span>
            </div>
            <span className="rounded bg-slate-100 px-2 py-0.5 text-[10px] font-medium text-slate-600">
              {result.mode === "live"
                ? `live · ${result.model}`
                : "Chế độ dự phòng, không gọi AI"}
            </span>
          </div>

          {result.mode === "scripted" && (
            <p
              role="status"
              className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 leading-relaxed text-amber-900"
            >
              Lượt này không dùng AI:{" "}
              {FALLBACK_REASON_VI[result.fallback_reason ?? ""] ??
                "không rõ lý do"}
              . Các bước chạy theo kịch bản cố định và kết luận lấy từ bộ máy
              đối soát.
            </p>
          )}

          <p className="rounded-md border border-slate-200 bg-white px-3 py-2 leading-relaxed text-slate-800">
            {plainVi(result.explanation_vi)}
          </p>

          {/* Hypotheses */}
          {result.hypotheses && result.hypotheses.length > 0 && (
            <div className="rounded-md border border-slate-200 bg-white p-3">
              <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                Bảng giả thuyết ({result.hypotheses.length})
              </p>
              <div className="space-y-1.5">
                {result.hypotheses.map((h, i) => (
                  <div
                    key={`${h.code}-${i}`}
                    className="flex items-start justify-between gap-2 border-t border-slate-100 pt-1.5 first:border-t-0 first:pt-0"
                  >
                    <div>
                      <span
                        className={`mr-1.5 rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                          h.verdict === "confirmed"
                            ? "bg-[#e6f4ec] text-[#006837]"
                            : "bg-slate-100 text-slate-500 line-through"
                        }`}
                      >
                        {h.verdict === "confirmed" ? "Xác nhận" : "Đã loại"}
                      </span>
                      <span
                        title={h.code}
                        className="font-semibold text-slate-800"
                      >
                        {causeVi(h.code)}
                      </span>
                      <p className="mt-0.5 text-[11px] text-slate-600">
                        {plainVi(h.reason)}
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Verifier V1-V7 */}
          <div className="rounded-md border border-slate-200 bg-white p-3">
            <div className="mb-1.5 flex items-center justify-between">
              <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                Kiểm tra lại kết luận (V1–V7)
              </p>
              <span
                className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                  result.verifier.passed
                    ? "bg-[#e6f4ec] text-[#006837]"
                    : "bg-red-100 text-red-800"
                }`}
              >
                {result.verifier.passed
                  ? `Đạt ${passedChecks}/${totalChecks}`
                  : `Cần người xem lại · đạt ${passedChecks}/${totalChecks}`}
              </span>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {result.verifier.checks.map((chk) => (
                <span
                  key={chk.rule}
                  title={chk.detail || chk.code}
                  className={`rounded border px-2 py-0.5 font-mono text-[10px] font-semibold ${
                    chk.passed
                      ? "border-emerald-200 bg-emerald-50 text-[#006837]"
                      : "border-red-200 bg-red-50 text-red-800"
                  }`}
                >
                  {chk.passed ? "✓" : "✗"} {chk.rule}
                </span>
              ))}
            </div>
          </div>

          {/* Tool Trace Timeline */}
          <div className="rounded-md border border-slate-200 bg-white p-3">
            <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
              Các bước agent đã tra ({result.trace.length} bước)
            </p>
            <ol className="space-y-1">
              {result.trace.map((step) => (
                <li
                  key={step.step}
                  className="flex items-start justify-between gap-2 text-[11px]"
                >
                  <div className="min-w-0">
                    <span className="mr-1.5 font-mono font-bold text-[#008446]">
                      #{step.step}
                    </span>
                    <code className="rounded bg-slate-100 px-1 py-0.5 font-mono text-[10px] text-slate-800">
                      {step.tool}
                    </code>
                    <span className="ml-1.5 text-slate-600">
                      {step.result_digest}
                    </span>
                  </div>
                  <span className="shrink-0 font-mono text-[10px] text-slate-400 tabular-nums">
                    {step.ms}ms
                  </span>
                </li>
              ))}
            </ol>
          </div>
        </div>
      )}
    </div>
  );
}
