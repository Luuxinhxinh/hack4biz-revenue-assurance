"use client";

import { useEffect, useMemo, useState } from "react";
import { ApiError, draftOrderClaim, explainOrder } from "@/lib/api";
import type {
  AiLanguage,
  DraftClaimResponse,
  OrderExplainResponse,
  OrderFinding,
} from "@/lib/types";

export interface AiExplainPanelProps {
  merchantId: string;
  orders: OrderFinding[];
  selectedOrder: OrderFinding | null;
  language: AiLanguage;
  privacyMode: boolean;
}

export default function AiExplainPanel({
  merchantId,
  orders,
  selectedOrder,
  language,
  privacyMode,
}: AiExplainPanelProps) {
  const [targetOrderId, setTargetOrderId] = useState<string>("");
  const [explainRes, setExplainRes] = useState<OrderExplainResponse | null>(
    null
  );
  const [draftRes, setDraftRes] = useState<DraftClaimResponse | null>(null);
  const [loadingExplain, setLoadingExplain] = useState<boolean>(false);
  const [loadingDraft, setLoadingDraft] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState<boolean>(false);

  // Sync active order ID with selectedOrder or first merchant order
  useEffect(() => {
    if (selectedOrder && selectedOrder.merchant_id === merchantId) {
      setTargetOrderId(selectedOrder.order_id);
    } else if (orders.length > 0 && !orders.some((o) => o.order_id === targetOrderId)) {
      setTargetOrderId(orders[0].order_id);
    } else if (orders.length === 0) {
      setTargetOrderId("");
    }
    setExplainRes(null);
    setDraftRes(null);
    setError(null);
  }, [merchantId, selectedOrder, orders, targetOrderId]);

  const activeOrder = useMemo(() => {
    if (selectedOrder && selectedOrder.order_id === targetOrderId) {
      return selectedOrder;
    }
    return orders.find((o) => o.order_id === targetOrderId) ?? null;
  }, [selectedOrder, orders, targetOrderId]);

  const isNonActionable =
    activeOrder !== null &&
    (activeOrder.root_cause_code === "IN_TRANSIT" ||
      activeOrder.root_cause_code === "NONE" ||
      !activeOrder.is_exception);

  const handleExplain = async () => {
    if (!merchantId || !targetOrderId) return;
    setLoadingExplain(true);
    setError(null);
    try {
      const res = await explainOrder(merchantId, targetOrderId, language);
      setExplainRes(res);
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Không thể gọi AI giải thích đơn"
      );
    } finally {
      setLoadingExplain(false);
    }
  };

  const handleDraftClaim = async () => {
    if (!merchantId || !targetOrderId) return;
    setLoadingDraft(true);
    setError(null);
    setCopied(false);
    try {
      const res = await draftOrderClaim(merchantId, targetOrderId, language);
      setDraftRes(res);
    } catch (err: unknown) {
      if (err instanceof ApiError && err.status === 409) {
        setError(err.detail);
      } else {
        setError(
          err instanceof Error
            ? err.message
            : "Không thể soạn nháp khiếu nại / xử lý"
        );
      }
    } finally {
      setLoadingDraft(false);
    }
  };

  const handleCopyDraft = async () => {
    if (!draftRes?.draft_text) return;
    try {
      await navigator.clipboard.writeText(draftRes.draft_text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // ignore clipboard errors in headless environments
    }
  };

  return (
    <div className="space-y-3">
      <div>
        <label
          htmlFor="ai-order-select"
          className="block text-[11px] font-semibold uppercase tracking-wide text-slate-500"
        >
          {language === "en" ? "Select order" : "Chọn đơn để AI phân tích"}
        </label>
        <select
          id="ai-order-select"
          value={targetOrderId}
          onChange={(e) => {
            setTargetOrderId(e.target.value);
            setExplainRes(null);
            setDraftRes(null);
            setError(null);
          }}
          className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-900 focus:border-[#008446] focus:outline-none"
        >
          {orders.length === 0 ? (
            <option value="">Chưa có đơn hàng</option>
          ) : (
            orders.slice(0, 40).map((o) => (
              <option key={o.order_id} value={o.order_id}>
                {o.order_id} · {o.root_cause_code} ({o.priority_tier})
              </option>
            ))
          )}
        </select>
      </div>

      {isNonActionable && activeOrder && (
        <div className="rounded-md border border-slate-200 bg-slate-50 px-2.5 py-2 text-[11px] text-slate-700">
          <strong>No Action, Wait:</strong> {activeOrder.order_id} đang chờ thanh toán — chưa cần tạo khiếu nại.
        </div>
      )}

      <div className="flex flex-col gap-2">
        <button
          type="button"
          disabled={!targetOrderId || loadingExplain}
          onClick={() => void handleExplain()}
          className="w-full rounded-lg bg-[#008446] px-3 py-2 text-xs font-semibold text-white hover:bg-[#006837] disabled:cursor-not-allowed disabled:bg-slate-300"
        >
          {loadingExplain
            ? language === "en"
              ? "Explaining..."
              : "Đang giải thích..."
            : language === "en"
              ? "AI Explain Order"
              : "AI Giải thích đơn"}
        </button>

        <button
          type="button"
          disabled={!targetOrderId || loadingDraft || isNonActionable}
          onClick={() => void handleDraftClaim()}
          className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-50 disabled:cursor-not-allowed disabled:bg-slate-100 disabled:text-slate-400"
        >
          {loadingDraft
            ? language === "en"
              ? "Drafting..."
              : "Đang soạn nháp..."
            : language === "en"
              ? "Draft Claim"
              : "Soạn nháp khiếu nại"}
        </button>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-red-200 bg-red-50 p-2.5 text-xs text-red-800"
        >
          {error}
        </div>
      )}

      {explainRes && (
        <div className="space-y-2 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-1.5">
            <span className="font-mono font-bold text-slate-900">
              {explainRes.order_id} · {explainRes.root_cause_code}
            </span>
            <span className="rounded bg-[#e6f4ec] px-1.5 py-0.5 text-[10px] font-semibold text-[#006837]">
              {explainRes.execution_mode}
            </span>
          </div>

          <div className="space-y-1.5 leading-relaxed text-slate-800">
            {explainRes.explanation
              .split("\n")
              .map((line) => line.trim())
              .filter(Boolean)
              .map((line, idx) => {
                const colonIdx = line.indexOf(":");
                const hasLabel =
                  (line.startsWith("•") || line.startsWith("-")) &&
                  colonIdx > 1 &&
                  colonIdx < 45;
                if (!hasLabel) {
                  return <p key={idx}>{line}</p>;
                }
                const prefix = line.slice(0, colonIdx + 1);
                const rest = line.slice(colonIdx + 1).trim();
                return (
                  <p key={idx}>
                    <strong className="font-semibold text-slate-900">
                      {prefix}
                    </strong>{" "}
                    {rest}
                  </p>
                );
              })}
          </div>

          {explainRes.citations.length > 0 && (
            <div className="border-t border-slate-200 pt-2">
              <span className="text-[10px] font-semibold uppercase text-slate-500">
                Chứng từ ({explainRes.citations_verified ? "Verified" : "Grounded"}):
              </span>
              <div className="mt-1 flex flex-wrap gap-1">
                {explainRes.citations.map((c) => (
                  <span
                    key={c}
                    className="rounded bg-white px-1.5 py-0.5 font-mono text-[10px] text-slate-700 ring-1 ring-slate-200"
                  >
                    {c}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {draftRes && (
        <div className="space-y-2 rounded-lg border border-amber-200 bg-amber-50/70 p-3 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-1.5">
            <span className="font-semibold text-amber-950">
              Nháp đề xuất ({draftRes.approval_tier})
            </span>
            <button
              type="button"
              onClick={() => void handleCopyDraft()}
              className="rounded border border-amber-300 bg-white px-2 py-0.5 text-[10px] font-semibold text-amber-900 hover:bg-amber-100"
            >
              {copied ? "Đã chép" : "Copy nháp"}
            </button>
          </div>
          <pre className="whitespace-pre-wrap rounded bg-white p-2.5 font-sans text-[11px] leading-relaxed text-slate-800 ring-1 ring-amber-200">
            {draftRes.draft_text}
          </pre>
        </div>
      )}
    </div>
  );
}
