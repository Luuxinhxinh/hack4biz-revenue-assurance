"use client";

import { useCallback, useEffect, useState } from "react";
import {
  getNonSales,
  getOrderDetail,
  getOverview,
  listApprovals,
  listAuditLogs,
  listMerchants,
  listOrders,
} from "@/lib/api";
import type {
  AiLanguage,
  ApprovalProposal,
  AuditLogEntry,
  Merchant,
  MerchantOverview,
  NonSalesResponse,
  OrderFinding,
} from "@/lib/types";
import OverviewDashboard from "@/components/OverviewDashboard";
import TriageQueue from "@/components/TriageQueue";
import ForensicDrawer from "@/components/ForensicDrawer";
import ApprovalModal from "@/components/ApprovalModal";
import ConsentModal from "@/components/ConsentModal";
import PrivacyToggleBanner from "@/components/PrivacyToggleBanner";
import ChannelAdvisorView from "@/components/ChannelAdvisorView";
import AiExplainPanel from "@/components/AiExplainPanel";
import CopilotChat from "@/components/CopilotChat";

type TabId = "overview" | "triage" | "financing" | "audit" | "advisor";
type SidebarMode = "copilot" | "explain";

const TABS: { id: TabId; label: string }[] = [
  { id: "overview", label: "Tổng quan" },
  { id: "triage", label: "Hàng đợi xử lý" },
  { id: "financing", label: "Đồng ý vốn & PDPL" },
  { id: "audit", label: "Nhật ký kiểm toán" },
  { id: "advisor", label: "Tư vấn kênh & VPBank" },
];

export default function HomePage() {
  const [merchants, setMerchants] = useState<Merchant[]>([]);
  const [merchantId, setMerchantId] = useState<string>("");
  const [activeTab, setActiveTab] = useState<TabId>("overview");

  const [overview, setOverview] = useState<MerchantOverview | null>(null);
  const [nonSales, setNonSales] = useState<NonSalesResponse | null>(null);
  const [orders, setOrders] = useState<OrderFinding[]>([]);
  const [onlyExceptions, setOnlyExceptions] = useState<boolean>(true);
  const [approvals, setApprovals] = useState<ApprovalProposal[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>([]);

  const [selectedOrder, setSelectedOrder] = useState<OrderFinding | null>(null);
  const [approvalOrder, setApprovalOrder] = useState<OrderFinding | null>(null);
  const [consentOpen, setConsentOpen] = useState<boolean>(false);

  const [privacyMode, setPrivacyMode] = useState<boolean>(true);
  const [aiLanguage, setAiLanguage] = useState<AiLanguage>("vi");
  const [sidebarMode, setSidebarMode] = useState<SidebarMode>("copilot");

  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    listMerchants()
      .then((res) => {
        setMerchants(res.merchants);
        if (res.merchants.length > 0) {
          setMerchantId(res.merchants[0].merchant_id);
        }
      })
      .catch((err: unknown) => {
        setError(
          err instanceof Error
            ? err.message
            : "Không thể tải danh sách hộ kinh doanh"
        );
      });
  }, []);

  const refreshMerchantData = useCallback(async (mid: string, excOnly: boolean) => {
    if (!mid) return;
    setLoading(true);
    setError(null);
    try {
      const [ov, ns, ord, apr, aud] = await Promise.all([
        getOverview(mid),
        getNonSales(mid),
        listOrders(mid, excOnly),
        listApprovals(mid),
        listAuditLogs(mid),
      ]);
      setOverview(ov);
      setNonSales(ns);
      setOrders(ord.orders);
      setApprovals(apr.proposals);
      setAuditLogs(aud.audit_logs);
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Không thể tải dữ liệu đối soát"
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (merchantId) {
      void refreshMerchantData(merchantId, onlyExceptions);
    }
  }, [merchantId, onlyExceptions, refreshMerchantData]);

  const handleSelectOrder = useCallback(
    async (orderId: string, merchantIdHint?: string) => {
      const targetMerchant = merchantIdHint || merchantId;
      if (!targetMerchant) return;
      setError(null);
      if (merchantIdHint && merchantIdHint !== merchantId) {
        setMerchantId(merchantIdHint);
        setApprovalOrder(null);
      }
      try {
        const detail = await getOrderDetail(targetMerchant, orderId);
        setSelectedOrder(detail);
      } catch (err: unknown) {
        setError(
          err instanceof Error ? err.message : `Không thể mở đơn ${orderId}`
        );
      }
    },
    [merchantId]
  );

  const handleMerchantChange = (nextId: string) => {
    setError(null);
    setMerchantId(nextId);
    setSelectedOrder(null);
    setApprovalOrder(null);
  };

  const handleTabChange = (tabId: TabId) => {
    setError(null);
    setActiveTab(tabId);
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      {/* Top Header */}
      <header className="sticky top-0 z-20 border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-6 py-3.5">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#008446] text-sm font-bold text-white">
              VP
            </div>
            <div>
              <h1 className="text-base font-semibold leading-tight text-slate-900">
                Revenue Assurance &amp; Đối soát dòng tiền
              </h1>
              <p className="text-xs text-slate-500">
                Hack4Biz × VPBank SME · Dữ liệu đã ẩn danh PII (PDPL)
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <label
              htmlFor="merchant-select"
              className="text-xs font-medium text-slate-600"
            >
              Hộ kinh doanh
            </label>
            <select
              id="merchant-select"
              value={merchantId}
              onChange={(e) => handleMerchantChange(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-900 focus:border-[#008446] focus:outline-none focus:ring-2 focus:ring-[#008446]/20"
            >
              {merchants.length === 0 ? (
                <option value="">Đang tải...</option>
              ) : (
                merchants.map((m) => (
                  <option key={m.merchant_id} value={m.merchant_id}>
                    {m.merchant_id} ·{" "}
                    {m.business_type === "household"
                      ? "Hộ kinh doanh"
                      : "Doanh nghiệp"}{" "}
                    ({m.size_band})
                  </option>
                ))
              )}
            </select>
          </div>
        </div>

        {/* Navigation Tabs */}
        <nav
          aria-label="Primary"
          className="mx-auto flex max-w-7xl gap-1 overflow-x-auto px-6"
        >
          {TABS.map((tab) => {
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => handleTabChange(tab.id)}
                className={`whitespace-nowrap border-b-2 px-3.5 py-2.5 text-sm font-medium transition-colors ${
                  active
                    ? "border-[#008446] text-[#008446]"
                    : "border-transparent text-slate-600 hover:border-slate-300 hover:text-slate-900"
                }`}
              >
                {tab.label}
              </button>
            );
          })}
        </nav>
      </header>

      <PrivacyToggleBanner
        privacyMode={privacyMode}
        onToggle={setPrivacyMode}
        language={aiLanguage}
        onLanguageChange={setAiLanguage}
      />

      {/* Main Content + Dev B AI Copilot & Explain Sidebar */}
      <div className="mx-auto grid max-w-7xl grid-cols-1 gap-6 px-6 py-6 lg:grid-cols-12">
        <main className="min-w-0 lg:col-span-9">
          {error && (
            <div
              role="alert"
              className="mb-4 flex items-center justify-between gap-3 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800"
            >
              <span>{error}</span>
              <button
                type="button"
                onClick={() => setError(null)}
                aria-label="Đóng thông báo lỗi"
                className="rounded px-2 py-0.5 text-xs font-semibold text-red-700 hover:bg-red-100"
              >
                ×
              </button>
            </div>
          )}

          {loading && (
            <p className="mb-4 text-sm text-slate-500">
              Đang đồng bộ dữ liệu đối soát...
            </p>
          )}

          {activeTab === "overview" && overview && (
            <OverviewDashboard overview={overview} nonSales={nonSales} />
          )}

          {activeTab === "triage" && (
            <TriageQueue
              orders={orders}
              onlyExceptions={onlyExceptions}
              onToggleOnlyExceptions={setOnlyExceptions}
              onSelectOrder={handleSelectOrder}
            />
          )}

          {activeTab === "financing" && merchantId && (
            <div className="space-y-4">
              <div className="flex items-center justify-between rounded-xl border border-slate-200 bg-white p-5">
                <div>
                  <h2 className="text-base font-semibold text-slate-900">
                    Chia sẻ dữ liệu vốn &amp; Kiểm soát đồng ý (PDPL)
                  </h2>
                  <p className="mt-1 text-sm text-slate-600">
                    Chỉ chia sẻ chỉ số doanh thu đã xác minh, không kèm PII
                    khách hàng.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setConsentOpen(true)}
                  className="rounded-lg bg-[#008446] px-4 py-2 text-sm font-medium text-white hover:bg-[#006837]"
                >
                  Mở cổng đồng ý
                </button>
              </div>
              <ConsentModal
                isOpen={true}
                inline={true}
                merchantId={merchantId}
                onClose={() => setConsentOpen(false)}
                onConsentGranted={() => {
                  void refreshMerchantData(merchantId, onlyExceptions);
                }}
              />
            </div>
          )}

          {activeTab === "audit" && (
            <section className="rounded-xl border border-slate-200 bg-white p-5">
              <div className="mb-4 flex items-center justify-between">
                <h2 className="text-base font-semibold text-slate-900">
                  Nhật ký kiểm toán (chỉ ghi thêm — immutable)
                </h2>
                <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-600 tabular-nums">
                  {auditLogs.length} bản ghi
                </span>
              </div>
              {auditLogs.length === 0 ? (
                <p className="py-8 text-center text-sm text-slate-500">
                  Chưa có sự kiện kiểm toán cho hộ kinh doanh này.
                </p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                      <tr>
                        <th className="py-2 pr-4">Mã</th>
                        <th className="py-2 pr-4">Sự kiện</th>
                        <th className="py-2 pr-4">Đơn hàng</th>
                        <th className="py-2 pr-4">Người thực hiện</th>
                        <th className="py-2">Thời gian</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {auditLogs.map((log) => (
                        <tr key={log.audit_id}>
                          <td className="py-2.5 pr-4 font-mono text-xs text-slate-600">
                            {log.audit_id}
                          </td>
                          <td className="py-2.5 pr-4 font-medium text-slate-900">
                            {log.event_type}
                          </td>
                          <td className="py-2.5 pr-4 font-mono text-xs text-slate-600">
                            {log.order_id ?? "—"}
                          </td>
                          <td className="py-2.5 pr-4 text-slate-700">
                            {log.actor}
                          </td>
                          <td className="py-2.5 text-xs text-slate-500 tabular-nums">
                            {log.created_at}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {approvals.length > 0 && (
                <div className="mt-6 border-t border-slate-200 pt-5">
                  <h3 className="mb-3 text-sm font-semibold text-slate-900">
                    Đề xuất phê duyệt ({approvals.length})
                  </h3>
                  <div className="space-y-2">
                    {approvals.map((p) => (
                      <div
                        key={p.proposal_id}
                        className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm"
                      >
                        <div>
                          <span className="font-mono text-xs font-medium text-slate-700">
                            {p.proposal_id}
                          </span>{" "}
                          · <span className="font-medium">{p.order_id}</span> ·{" "}
                          <span className="text-slate-600">
                            {p.root_cause_code}
                          </span>
                        </div>
                        <span className="rounded-full bg-[#e6f4ec] px-2.5 py-0.5 text-xs font-medium text-[#006837]">
                          {p.status}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </section>
          )}

          {activeTab === "advisor" && merchantId && (
            <ChannelAdvisorView merchantId={merchantId} language={aiLanguage} />
          )}
        </main>

        {/* Dev B AI Copilot & Order Explainer Sidebar */}
        <aside className="lg:col-span-3">
          <div className="sticky top-28 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="mb-3 flex items-center justify-between border-b border-slate-100 pb-2.5">
              <h2 className="text-sm font-semibold text-slate-900">
                RevAssure AI Agent
              </h2>
              <span className="rounded-full bg-[#e6f4ec] px-2 py-0.5 text-[10px] font-semibold text-[#006837]">
                Gemini + Guardrails
              </span>
            </div>

            <div
              role="tablist"
              aria-label="Chế độ Trợ lý AI"
              className="mb-3 grid grid-cols-2 gap-1 rounded-lg bg-slate-100 p-1"
            >
              <button
                type="button"
                role="tab"
                aria-selected={sidebarMode === "copilot"}
                onClick={() => setSidebarMode("copilot")}
                className={`rounded-md px-2 py-1.5 text-xs font-semibold transition-colors ${
                  sidebarMode === "copilot"
                    ? "bg-white text-[#008446] shadow-sm"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                Copilot Chat
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={sidebarMode === "explain"}
                onClick={() => setSidebarMode("explain")}
                className={`rounded-md px-2 py-1.5 text-xs font-semibold transition-colors ${
                  sidebarMode === "explain"
                    ? "bg-white text-[#008446] shadow-sm"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                Giải thích &amp; Nháp
              </button>
            </div>

            {sidebarMode === "copilot" ? (
              <CopilotChat
                merchantId={merchantId}
                language={aiLanguage}
                privacyMode={privacyMode}
              />
            ) : (
              <AiExplainPanel
                merchantId={merchantId}
                orders={orders}
                selectedOrder={selectedOrder}
                language={aiLanguage}
                privacyMode={privacyMode}
              />
            )}
          </div>
        </aside>
      </div>

      {/* Drawers & Modals (Lưu — Dev A) */}
      <ForensicDrawer
        order={selectedOrder}
        onClose={() => setSelectedOrder(null)}
        onCreateProposal={(order) => {
          setApprovalOrder(order);
        }}
      />

      <ApprovalModal
        order={approvalOrder}
        merchantId={merchantId}
        isOpen={approvalOrder !== null}
        onClose={() => setApprovalOrder(null)}
        onUpdated={() => {
          if (merchantId) {
            void refreshMerchantData(merchantId, onlyExceptions);
          }
        }}
      />

      <ConsentModal
        isOpen={consentOpen}
        merchantId={merchantId}
        onClose={() => setConsentOpen(false)}
        onConsentGranted={() => {
          if (merchantId) {
            void refreshMerchantData(merchantId, onlyExceptions);
          }
        }}
      />
    </div>
  );
}
