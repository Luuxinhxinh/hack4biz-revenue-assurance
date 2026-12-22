"use client";

import { useEffect, useMemo, useState } from "react";
import type { OrderFinding, PriorityTier } from "@/lib/types";
import { causeVi, formatVnd, proposalNoteVi, railVi } from "@/lib/vi";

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
  { orderId: "ORD-01801", merchantId: "MCH-034", label: "ORD-01801 (Huỷ chưa hoàn P0)" },
];

const PRIORITY_META: { tier: PriorityTier; short: string; desc: string }[] = [
  {
    tier: "P0",
    short: "Tiền khách hàng",
    desc: "Ưu tiên số 1: giữ thừa tiền khách (trừ 2 lần, đơn hủy chưa hoàn)",
  },
  {
    tier: "P1",
    short: "Tiền shop gặp rủi ro",
    desc: "COD chưa nộp, tiền về trễ hoặc bị giữ, phí thu cao, tranh chấp thẻ, khách trả thiếu, thiếu quỹ",
  },
  {
    tier: "P2",
    short: "Tiền chưa gắn đúng đơn",
    desc: "Tiền đã về nhưng gắn nhầm đơn hoặc chuyển khoản thiếu mã đơn",
  },
  {
    tier: "P3",
    short: "Chỉ sai sổ sách",
    desc: "Tiền thực tế đã về đủ, chỉ cần điều chỉnh hạch toán",
  },
];

const PRIORITY_TOOLTIPS: Record<PriorityTier, string> = {
  P0: "P0 · Tiền khách hàng (ưu tiên xử lý trước tiên)",
  P1: "P1 · Tiền shop đang gặp rủi ro",
  P2: "P2 · Tiền chưa gắn đúng đơn",
  P3: "P3 · Chỉ sai ở sổ sách kế toán (tiền đã về đủ)",
  NONE: "Đang chờ tiền về hoặc đã khớp hoàn toàn",
};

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
  compact?: boolean;
  hideDemoBar?: boolean;
}

export default function TriageQueue({
  orders,
  onlyExceptions,
  onToggleOnlyExceptions,
  onSelectOrder,
  compact = false,
  hideDemoBar = false,
}: TriageQueueProps) {
  const [showAllRows, setShowAllRows] = useState(!compact);
  const [batchOpen, setBatchOpen] = useState(false);
  const [selectedClusterKey, setSelectedClusterKey] = useState<string | null>(
    null
  );
  const [copiedClusterKey, setCopiedClusterKey] = useState<string | null>(null);

  useEffect(() => {
    setShowAllRows(!compact);
  }, [compact]);

  const batchClusters = useMemo(() => {
    const groups = new Map<
      string,
      {
        key: string;
        provider: string;
        rootCause: string;
        orders: OrderFinding[];
        totalAmountVnd: number;
        requiresL2: boolean;
      }
    >();

    for (const o of orders) {
      if (
        !o.is_exception ||
        o.root_cause_code === "IN_TRANSIT" ||
        o.root_cause_code === "NONE"
      ) {
        continue;
      }
      const provider = o.provider_code || o.channel_code || "KHAC";
      const key = `${provider}|${o.root_cause_code}`;
      const existing = groups.get(key);
      const amt = Math.abs(o.action_amount_vnd || o.open_exposure_vnd || 0);
      if (!existing) {
        groups.set(key, {
          key,
          provider,
          rootCause: o.root_cause_code,
          orders: [o],
          totalAmountVnd: amt,
          requiresL2: Boolean(o.requires_dual_approval || o.modifies_books),
        });
      } else {
        existing.orders.push(o);
        existing.totalAmountVnd += amt;
        if (o.requires_dual_approval || o.modifies_books) {
          existing.requiresL2 = true;
        }
      }
    }

    return Array.from(groups.values())
      .map((g) => ({
        ...g,
        requiresL2: g.requiresL2 || g.totalAmountVnd > 1_000_000,
      }))
      .sort(
        (a, b) =>
          b.orders.length - a.orders.length ||
          b.totalAmountVnd - a.totalAmountVnd
      );
  }, [orders]);

  const buildBatchDraftText = (cluster: (typeof batchClusters)[number]) => {
    const orderLines = cluster.orders
      .map((o) => {
        const refs = [
          o.audit_ids.contract_id,
          ...o.audit_ids.payment_ids.slice(0, 1),
          ...o.audit_ids.shipment_ids.slice(0, 1),
        ]
          .filter(Boolean)
          .join(", ");
        return `  - ${o.order_id} (${formatVnd(Math.abs(o.action_amount_vnd || o.open_exposure_vnd))}) · Chứng từ: ${refs || "—"}`;
      })
      .join("\n");

    return (
      `[BẢN NHÁP — cần ${cluster.requiresL2 ? "2 người duyệt khác nhau" : "1 người duyệt"}]\n` +
      `Đề xuất xử lý gộp ${cluster.orders.length} đơn: ${cluster.provider}, ${causeVi(cluster.rootCause).toLowerCase()}\n` +
      `Tổng số tiền: ${formatVnd(cluster.totalAmountVnd)}\n` +
      `Danh sách đơn (không gồm đơn đang chờ tiền về):\n${orderLines}\n` +
      `Thông tin người mua đã được ẩn. Hệ thống chỉ soạn nháp, không tự gửi hay ghi sổ.`
    );
  };

  const sortedOrders = [...orders].sort((a, b) => {
    const tierDiff =
      (TIER_ORDER[a.priority_tier] ?? 9) - (TIER_ORDER[b.priority_tier] ?? 9);
    if (tierDiff !== 0) return tierDiff;
    const expDiff =
      Math.abs(b.open_exposure_vnd) - Math.abs(a.open_exposure_vnd);
    if (expDiff !== 0) return expDiff;
    return a.order_id.localeCompare(b.order_id);
  });

  const visibleOrders = showAllRows ? sortedOrders : sortedOrders.slice(0, 6);

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5">
      {/* Header + Filter */}
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-slate-900">
            {onlyExceptions ? "Đơn hàng cần kiểm tra" : "Tất cả đơn hàng"} (
            {sortedOrders.length})
          </h2>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {batchClusters.length > 0 && (
            <button
              type="button"
              onClick={() => {
                setBatchOpen(true);
                setSelectedClusterKey(batchClusters[0]?.key ?? null);
              }}
              className="rounded-lg border border-[#008446]/40 bg-[#e6f4ec] px-3 py-1.5 text-xs font-semibold text-[#006837] transition-colors hover:bg-[#008446] hover:text-white"
            >
              Xử lý gộp ({batchClusters.length} nhóm)
            </button>
          )}

          <div
            className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5"
            role="group"
            aria-label="Lọc đơn hàng"
          >
            <button
              type="button"
              onClick={() => onToggleOnlyExceptions(true)}
              className={`rounded-md px-3 py-1 text-xs font-medium transition-colors ${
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
              className={`rounded-md px-3 py-1 text-xs font-medium transition-colors ${
                !onlyExceptions
                  ? "bg-[#008446] text-white"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              Tất cả đơn
            </button>
          </div>
        </div>
      </div>

      {/* Priority Scale Legend (User-friendly explanation of P0–P3) */}
      <div className="mb-3 flex flex-wrap items-center gap-x-3 gap-y-1.5 rounded-lg border border-slate-100 bg-slate-50/70 px-3 py-2 text-[11px] text-slate-600">
        <span className="font-semibold text-slate-700">Thang mức độ:</span>
        {PRIORITY_META.map((item) => (
          <span
            key={item.tier}
            title={item.desc}
            className="inline-flex items-center gap-1.5"
          >
            <span
              className={`rounded border px-1.5 py-0.2 text-[10px] font-bold ${priorityBadgeClass(item.tier)}`}
            >
              {item.tier}
            </span>
            <span>{item.short}</span>
          </span>
        ))}
      </div>

      {/* Subtle 1-line sample shortcuts (hidden when embedded in single-merchant portal) */}
      {!hideDemoBar && (
        <div className="mb-4 flex flex-wrap items-center gap-1.5 border-b border-slate-100 pb-3 text-[11px]">
          <span className="mr-1 text-slate-400">Mẫu nhanh:</span>
          {QUICK_JUMP_DEMOS.map((item) => (
            <button
              key={item.orderId}
              type="button"
              onClick={() =>
                onSelectOrder.length >= 2
                  ? onSelectOrder(item.orderId, item.merchantId)
                  : onSelectOrder(item.orderId)
              }
              className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 font-medium text-slate-600 transition-colors hover:border-[#008446] hover:bg-[#e6f4ec] hover:text-[#006837]"
            >
              {item.label}
            </button>
          ))}
        </div>
      )}

      {sortedOrders.length === 0 ? (
        <p className="py-10 text-center text-sm text-slate-500">
          Không có đơn hàng nào cần xử lý.
        </p>
      ) : (
        <div className="overflow-x-auto">
          {/* On a phone every row becomes a small card, so nothing is cut off */}
          <table className="block w-full text-left text-sm sm:table">
            <thead className="hidden border-b border-slate-200 text-xs font-medium text-slate-500 sm:table-header-group">
              <tr>
                <th className="py-2 pr-3">Mức độ</th>
                <th className="py-2 pr-3">Mã đơn</th>
                <th className="py-2 pr-3">Kênh thu</th>
                <th className="py-2 pr-3">Vấn đề phát hiện</th>
                <th className="py-2 pr-3 text-right">Chênh lệch</th>
                <th className="py-2 text-right">Chi tiết</th>
              </tr>
            </thead>
            <tbody className="block divide-y divide-slate-100 sm:table-row-group">
              {visibleOrders.map((o) => {
                const isTransit = o.root_cause_code === "IN_TRANSIT";
                return (
                  <tr
                    key={o.order_id}
                    data-testid="triage-row"
                    className="grid grid-cols-[auto_1fr_auto] items-center gap-x-3 gap-y-1.5 py-3 hover:bg-slate-50 sm:table-row"
                  >
                    <td className="order-1 sm:py-2.5 sm:pr-3">
                      <span
                        title={PRIORITY_TOOLTIPS[o.priority_tier] ?? o.priority_tier}
                        className={`inline-flex cursor-help rounded border px-2 py-0.5 text-xs font-semibold ${priorityBadgeClass(o.priority_tier)}`}
                      >
                        {o.priority_tier === "NONE" ? "—" : o.priority_tier}
                      </span>
                    </td>
                    <td className="order-2 font-mono text-xs font-semibold text-slate-900 sm:py-2.5 sm:pr-3">
                      {o.order_id}
                    </td>
                    <td className="order-6 col-span-3 hidden text-xs text-slate-600 sm:table-cell sm:py-2.5 sm:pr-3">
                      {o.provider_code ? railVi(o.channel_code, o.provider_code) : o.channel_code}
                    </td>
                    <td className="order-4 col-span-2 text-xs sm:py-2.5 sm:pr-3">
                      {isTransit ? (
                        <span className="inline-flex items-center rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 font-medium text-emerald-800">
                          Chờ — Chưa cần xử lý
                        </span>
                      ) : o.root_cause_code === "NONE" ? (
                        <span className="inline-flex items-center rounded-full border border-slate-200 bg-slate-100 px-2.5 py-0.5 font-medium text-slate-700">
                          Đã khớp
                        </span>
                      ) : (
                        <div>
                          <span className="font-medium text-slate-800">
                            {causeVi(o.root_cause_code)}
                          </span>
                          {!compact && (
                            <p className="mt-0.5 text-slate-500">
                              {proposalNoteVi(o)}
                            </p>
                          )}
                        </div>
                      )}
                    </td>
                    <td
                      className={`order-3 text-right font-semibold tabular-nums text-xs sm:py-2.5 sm:pr-3 ${
                        o.open_exposure_vnd < 0
                          ? "text-red-700"
                          : o.open_exposure_vnd > 0
                            ? "text-amber-700"
                            : "text-slate-500"
                      }`}
                    >
                      {formatVnd(o.open_exposure_vnd)}
                    </td>
                    <td className="order-5 text-right sm:py-2.5">
                      <button
                        type="button"
                        onClick={() => onSelectOrder(o.order_id)}
                        className="rounded-md border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:border-[#008446] hover:text-[#008446]"
                      >
                        Xem
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>

          {sortedOrders.length > 6 && (
            <div className="mt-3 flex justify-center border-t border-slate-100 pt-3">
              <button
                type="button"
                onClick={() => setShowAllRows((v) => !v)}
                className="text-xs font-medium text-[#008446] hover:underline"
              >
                {showAllRows
                  ? "Thu gọn (6 đơn ưu tiên)"
                  : `Xem tất cả ${sortedOrders.length} đơn`}
              </button>
            </div>
          )}
        </div>
      )}

      {/* Batch Claim Modal */}
      {batchOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
          role="dialog"
          aria-modal="true"
          aria-label="Xử lý gộp theo nhóm lỗi"
        >
          <div className="flex max-h-[85vh] w-full max-w-2xl flex-col overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5">
              <div>
                <h3 className="text-sm font-semibold text-slate-900">
                  Xử lý gộp theo nhóm lỗi
                </h3>
                <p className="text-[11px] text-slate-500">
                  Gom các đơn cùng đối tác và cùng nguyên nhân, không gồm đơn
                  đang chờ tiền về. Thông tin người mua đã được ẩn.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setBatchOpen(false)}
                className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
              >
                Đóng
              </button>
            </div>

            <div className="flex-1 space-y-3 overflow-y-auto p-5">
              {batchClusters.map((cluster) => {
                const isExpanded = selectedClusterKey === cluster.key;
                const draftText = isExpanded ? buildBatchDraftText(cluster) : "";
                return (
                  <div
                    key={cluster.key}
                    className="rounded-lg border border-slate-200 bg-slate-50/70 p-3.5"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-mono text-xs font-bold text-slate-900">
                            {cluster.provider}
                          </span>
                          <span className="text-xs font-semibold text-slate-800">
                            {causeVi(cluster.rootCause)}
                          </span>
                          <span className="rounded-full bg-[#e6f4ec] px-2 py-0.5 text-[10px] font-semibold text-[#006837]">
                            {cluster.orders.length} đơn
                          </span>
                          <span
                            className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                              cluster.requiresL2
                                ? "bg-amber-100 text-amber-900"
                                : "bg-slate-200 text-slate-700"
                            }`}
                          >
                            {cluster.requiresL2 ? "2 người duyệt" : "1 người duyệt"}
                          </span>
                        </div>
                        <p className="mt-1 text-xs text-slate-600 tabular-nums">
                          Tổng tiền gộp:{" "}
                          <strong className="text-slate-900">
                            {formatVnd(cluster.totalAmountVnd)}
                          </strong>{" "}
                          · Mã đơn:{" "}
                          {cluster.orders
                            .slice(0, 4)
                            .map((o) => o.order_id)
                            .join(", ")}
                          {cluster.orders.length > 4
                            ? ` (+${cluster.orders.length - 4})`
                            : ""}
                        </p>
                      </div>

                      <button
                        type="button"
                        onClick={() =>
                          setSelectedClusterKey(isExpanded ? null : cluster.key)
                        }
                        className="rounded-lg bg-[#008446] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#006837]"
                      >
                        {isExpanded ? "Thu gọn nháp" : "Soạn nháp gộp"}
                      </button>
                    </div>

                    {isExpanded && (
                      <div className="mt-3 space-y-2 border-t border-slate-200 pt-3">
                        <div className="flex items-center justify-between">
                          <span className="text-[11px] font-semibold text-slate-600">
                            Bản nháp, chưa gửi đi
                          </span>
                          <button
                            type="button"
                            onClick={async () => {
                              try {
                                await navigator.clipboard.writeText(draftText);
                                setCopiedClusterKey(cluster.key);
                                setTimeout(() => setCopiedClusterKey(null), 2000);
                              } catch {
                                // ignore clipboard failure
                              }
                            }}
                            className="rounded border border-slate-300 bg-white px-2.5 py-1 text-[11px] font-semibold text-slate-700 hover:bg-slate-100"
                          >
                            {copiedClusterKey === cluster.key
                              ? "Đã copy!"
                              : "Copy nháp gộp"}
                          </button>
                        </div>
                        <pre className="whitespace-pre-wrap rounded-lg border border-slate-200 bg-white p-3 font-sans text-xs leading-relaxed text-slate-800">
                          {draftText}
                        </pre>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
