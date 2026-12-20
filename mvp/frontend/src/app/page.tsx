"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  createDemoSession,
  getNonSales,
  getOrderDetail,
  getOverview,
  listApprovals,
  listAuditLogs,
  listDemoMerchants,
  listOrders,
  setSessionToken,
} from "@/lib/api";
import type {
  AiLanguage,
  ApprovalProposal,
  AuditLogEntry,
  DemoMerchantCatalogItem,
  Merchant,
  MerchantOverview,
  NonSalesResponse,
  OrderFinding,
} from "@/lib/types";
import {
  DEMO_CASE_SHORTCUTS,
  SHOP_CENTER_TABS,
  VP_HO_KINH_DOANH_MENUS,
  VP_SEGMENTS,
  type ShopSubTabId,
  type VpMenuId,
} from "@/lib/vpbankPortalData";
import OverviewDashboard from "@/components/OverviewDashboard";
import TriageQueue from "@/components/TriageQueue";
import ForensicDrawer from "@/components/ForensicDrawer";
import ApprovalModal from "@/components/ApprovalModal";
import ConsentModal from "@/components/ConsentModal";
import ChannelAdvisorView from "@/components/ChannelAdvisorView";
import FloatingAiBot from "@/components/FloatingAiBot";
import ShopProfilePane from "@/components/ShopProfilePane";
import RichTextNoteComposer, {
  type SavedShopNote,
} from "@/components/RichTextNoteComposer";

type PeriodId =
  | "all"
  | "2026-09"
  | "2026-10"
  | "2026-11"
  | "2026-12"
  | "Q3-2026"
  | "Q4-2026";

const PERIOD_OPTIONS: {
  id: PeriodId;
  label: string;
  startDate?: string;
  endDate?: string;
}[] = [
  { id: "all", label: "Toàn kỳ (09–12/2026)" },
  { id: "2026-09", label: "Tháng 09/2026", startDate: "2026-09-01", endDate: "2026-09-30" },
  { id: "2026-10", label: "Tháng 10/2026", startDate: "2026-10-01", endDate: "2026-10-31" },
  { id: "2026-11", label: "Tháng 11/2026", startDate: "2026-11-01", endDate: "2026-11-30" },
  { id: "2026-12", label: "Tháng 12/2026", startDate: "2026-12-01", endDate: "2026-12-31" },
  { id: "Q3-2026", label: "Quý 3/2026", startDate: "2026-09-01", endDate: "2026-09-30" },
  { id: "Q4-2026", label: "Quý 4/2026", startDate: "2026-10-01", endDate: "2026-12-31" },
];

function getInitials(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean);
  if (words.length === 0) return "HK";
  if (words.length === 1) return words[0].slice(0, 2).toUpperCase();
  return `${words[0][0]}${words[words.length - 1][0]}`.toUpperCase();
}

const PRIORITY_MERCHANT_IDS = ["MCH-034", "MCH-018", "MCH-011"];

export default function HomePage() {
  const [merchants, setMerchants] = useState<DemoMerchantCatalogItem[]>([]);
  const [merchantId, setMerchantId] = useState<string>("");
  const [sessionReady, setSessionReady] = useState<boolean>(false);

  const [activeMenu, setActiveMenu] = useState<VpMenuId>("shop");
  const [centerTab, setCenterTab] = useState<ShopSubTabId>("overview");
  const [periodId, setPeriodId] = useState<PeriodId>("all");
  const [searchQuery, setSearchQuery] = useState<string>("");

  const [overview, setOverview] = useState<MerchantOverview | null>(null);
  const [nonSales, setNonSales] = useState<NonSalesResponse | null>(null);
  const [orders, setOrders] = useState<OrderFinding[]>([]);
  const [onlyExceptions, setOnlyExceptions] = useState<boolean>(true);
  const [approvals, setApprovals] = useState<ApprovalProposal[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>([]);

  const [selectedOrder, setSelectedOrder] = useState<OrderFinding | null>(null);
  const [approvalOrder, setApprovalOrder] = useState<OrderFinding | null>(null);

  const [aiLanguage, setAiLanguage] = useState<AiLanguage>("vi");
  const privacyMode = true;
  const [sidebarMode, setSidebarMode] = useState<"copilot" | "explain">(
    "copilot"
  );
  const [aiBotOpen, setAiBotOpen] = useState<boolean>(false);
  const [fullView, setFullView] = useState<boolean>(false);
  const [composerOpen, setComposerOpen] = useState<boolean>(false);
  const [savedNotes, setSavedNotes] = useState<SavedShopNote[]>([]);
  const [demoPanelOpen, setDemoPanelOpen] = useState<boolean>(false);
  const compactMode = !fullView;

  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const loginDemoMerchant = useCallback(
    async (catalog: DemoMerchantCatalogItem[], targetId: string) => {
      const target =
        catalog.find((m) => m.merchant_id === targetId) ?? catalog[0];
      if (!target) return;
      const name = target.trade_name || target.merchant_id;
      const session = await createDemoSession({
        merchant_id: target.merchant_id,
        role: "owner",
        display_name: `Chủ shop ${name}`,
      });
      setSessionToken(session.token);
      setSessionReady(true);
      setMerchantId(target.merchant_id);
    },
    []
  );

  useEffect(() => {
    let active = true;
    listDemoMerchants()
      .then(async (res) => {
        if (!active) return;
        const sorted = [...res.merchants].sort((a, b) => {
          const ia = PRIORITY_MERCHANT_IDS.indexOf(a.merchant_id);
          const ib = PRIORITY_MERCHANT_IDS.indexOf(b.merchant_id);
          if (ia !== -1 && ib !== -1) return ia - ib;
          if (ia !== -1) return -1;
          if (ib !== -1) return 1;
          return a.merchant_id.localeCompare(b.merchant_id);
        });
        setMerchants(sorted);
        if (sorted.length > 0) {
          const defaultHk =
            sorted.find((m) => m.merchant_id === "MCH-034") ?? sorted[0];
          await loginDemoMerchant(sorted, defaultHk.merchant_id);
        }
      })
      .catch((err: unknown) => {
        if (!active) return;
        setError(
          err instanceof Error
            ? err.message
            : "Không thể đăng nhập phiên demo cửa hàng"
        );
      });
    return () => {
      active = false;
    };
  }, [loginDemoMerchant]);

  const currentMerchant = useMemo(
    () =>
      (merchants.find((m) => m.merchant_id === merchantId) as
        | Merchant
        | undefined) ?? null,
    [merchants, merchantId]
  );

  const shopName =
    (currentMerchant?.trade_name as string | undefined) ||
    (currentMerchant?.legal_name as string | undefined) ||
    "Tã Và Gấu";

  const activePeriod = useMemo(
    () => PERIOD_OPTIONS.find((p) => p.id === periodId) ?? PERIOD_OPTIONS[0],
    [periodId]
  );

  const refreshMerchantData = useCallback(
    async (
      mid: string,
      excOnly: boolean,
      period?: { startDate?: string; endDate?: string }
    ) => {
      if (!mid) return;
      setLoading(true);
      setError(null);
      try {
        const [ov, ns, ord, apr, aud] = await Promise.all([
          getOverview(mid, period),
          getNonSales(mid, period),
          listOrders(mid, excOnly, period),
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
    },
    []
  );

  useEffect(() => {
    if (sessionReady && merchantId) {
      void refreshMerchantData(merchantId, onlyExceptions, {
        startDate: activePeriod.startDate,
        endDate: activePeriod.endDate,
      });
    }
  }, [sessionReady, merchantId, onlyExceptions, activePeriod, refreshMerchantData]);

  const filteredOrders = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return orders;
    return orders.filter(
      (o) =>
        o.order_id.toLowerCase().includes(q) ||
        o.root_cause_code.toLowerCase().includes(q) ||
        (o.provider_code ?? "").toLowerCase().includes(q) ||
        o.channel_code.toLowerCase().includes(q)
    );
  }, [orders, searchQuery]);

  const handleSelectOrder = useCallback(
    async (orderId: string, merchantIdHint?: string) => {
      const targetMerchant = merchantIdHint || merchantId;
      if (!targetMerchant) return;
      setError(null);
      setActiveMenu("shop");
      setCenterTab("triage");
      try {
        if (merchantIdHint && merchantIdHint !== merchantId) {
          await loginDemoMerchant(merchants, merchantIdHint);
          setApprovalOrder(null);
          setSavedNotes([]);
        }
        const detail = await getOrderDetail(targetMerchant, orderId);
        if (!detail.is_exception) {
          setOnlyExceptions(false);
        }
        setSelectedOrder(detail);
      } catch (err: unknown) {
        setError(
          err instanceof Error ? err.message : `Không thể mở đơn ${orderId}`
        );
      }
    },
    [merchantId, merchants, loginDemoMerchant]
  );

  const handleMerchantChange = async (nextId: string) => {
    setError(null);
    setSelectedOrder(null);
    setApprovalOrder(null);
    setSavedNotes([]);
    try {
      await loginDemoMerchant(merchants, nextId);
    } catch (err: unknown) {
      setError(
        err instanceof Error
          ? err.message
          : "Không thể chuyển phiên đăng nhập demo"
      );
    }
  };

  const handleVpMenuClick = (menuId: VpMenuId) => {
    setError(null);
    setActiveMenu(menuId);
    if (menuId === "payment") setCenterTab("channels");
    if (menuId === "loan") setCenterTab("financing");
    if (menuId === "shop" && (centerTab === "channels" || centerTab === "financing")) {
      setCenterTab("overview");
    }
  };

  const exceptionCount = overview?.summary.exception_orders ?? 0;

  return (
    <div className="flex min-h-screen flex-col bg-[#f3f5f4] text-[#253038] lg:h-screen lg:overflow-hidden">
      {/* 1. Masthead (48px — Kindred dark top chrome in VPBank Deep Prosperity Green) */}
      <header className="flex h-12 shrink-0 items-center justify-between bg-[#004a27] px-5 text-[#edf3f5]">
        <div className="flex items-center gap-5">
          {/* Brand Logo */}
          <div className="flex items-center gap-2 text-[17px] font-bold tracking-tight">
            <svg viewBox="0 0 32 32" className="h-6 w-6 shrink-0" aria-hidden="true">
              <path
                d="M16 3C13.5 9 12 13 16 17C20 13 18.5 9 16 3Z"
                fill="#e30613"
              />
              <path
                d="M6 10C10.5 11.5 13.5 14 15.5 18C11 17.5 8 15 6 10Z"
                fill="#e30613"
              />
              <path
                d="M26 10C21.5 11.5 18.5 14 16.5 18C21 17.5 24 15 26 10Z"
                fill="#e30613"
              />
              <path
                d="M5 20C10 20.5 14 22.5 16 27C11 26.5 7.5 24 5 20Z"
                fill="#00b74f"
              />
              <path
                d="M27 20C22 20.5 18 22.5 16 27C21 26.5 24.5 24 27 20Z"
                fill="#6fc1b6"
              />
            </svg>
            <span>VPBank CommCredit</span>
          </div>

          {/* VPBank Segment Pills (vpbank.com.vn/ho-kinh-doanh) */}
          <div className="hidden items-center gap-3 text-xs md:flex">
            {VP_SEGMENTS.map((seg) => (
              <span
                key={seg.id}
                className={
                  seg.active
                    ? "rounded-full bg-[#00b74f] px-2.5 py-0.5 font-semibold text-white"
                    : "text-emerald-100/70"
                }
              >
                {seg.label}
              </span>
            ))}
          </div>
        </div>

        {/* Right Masthead Actions (Gọn/Đầy đủ, VI/EN, Logged-in Shop Chip) */}
        <div className="flex items-center gap-3">
          <div
            role="group"
            aria-label="Mật độ hiển thị"
            className="hidden rounded bg-white/10 p-0.5 text-[11px] sm:inline-flex"
          >
            <button
              type="button"
              onClick={() => setFullView(false)}
              aria-pressed={!fullView}
              className={`rounded px-2 py-0.5 font-semibold ${
                !fullView
                  ? "bg-[#00b74f] text-white"
                  : "text-emerald-100/80 hover:text-white"
              }`}
            >
              Gọn
            </button>
            <button
              type="button"
              onClick={() => setFullView(true)}
              aria-pressed={fullView}
              className={`rounded px-2 py-0.5 font-semibold ${
                fullView
                  ? "bg-[#00b74f] text-white"
                  : "text-emerald-100/80 hover:text-white"
              }`}
            >
              Đầy đủ
            </button>
          </div>

          <div
            role="group"
            aria-label="Ngôn ngữ"
            className="inline-flex rounded bg-white/10 p-0.5 text-[11px]"
          >
            <button
              type="button"
              onClick={() => setAiLanguage("vi")}
              className={`rounded px-1.5 py-0.5 font-semibold ${
                aiLanguage === "vi"
                  ? "bg-white text-[#004a27]"
                  : "text-emerald-100/80 hover:text-white"
              }`}
            >
              VI
            </button>
            <button
              type="button"
              onClick={() => setAiLanguage("en")}
              className={`rounded px-1.5 py-0.5 font-semibold ${
                aiLanguage === "en"
                  ? "bg-white text-[#004a27]"
                  : "text-emerald-100/80 hover:text-white"
              }`}
            >
              EN
            </button>
          </div>

          <button
            type="button"
            onClick={() => setComposerOpen((v) => !v)}
            title="Mở ghi chú đối soát"
            className="grid h-7 w-7 place-items-center rounded-full bg-white/10 text-xs font-bold text-[#eaf1f3] hover:bg-white/20"
          >
            ✎
          </button>

          <div className="flex items-center gap-2 text-xs text-[#e2eaed]">
            <span className="grid h-6 w-6 place-items-center rounded-full bg-[#c9dcd9] text-[10px] font-bold text-[#004a27]">
              {getInitials(shopName)}
            </span>
            <span className="hidden font-medium sm:inline">{shopName}</span>
          </div>
        </div>
      </header>

      {/* 2. Primary Navigation Row (60px — VPBank Hộ Kinh Doanh Menu + Search) */}
      <nav
        aria-label="Menu Hộ kinh doanh VPBank"
        className="flex h-[58px] shrink-0 items-center gap-5 bg-[#006837] px-5 text-[#e6f3ec] shadow-[inset_0_-1px_rgba(255,255,255,0.08)] sm:px-7"
      >
        <div className="flex items-center gap-5 overflow-x-auto">
          {VP_HO_KINH_DOANH_MENUS.map((item) => {
            const active = activeMenu === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => handleVpMenuClick(item.id)}
                className={`inline-flex items-center gap-1.5 whitespace-nowrap text-sm font-semibold transition-opacity ${
                  active
                    ? "text-white underline decoration-[#00b74f] decoration-2 underline-offset-8"
                    : "text-emerald-100/80 hover:text-white"
                }`}
              >
                <span>{item.label}</span>
                {item.badge && (
                  <span className="hidden rounded-full bg-[#00b74f] px-2 py-0.5 text-[10px] font-bold text-white md:inline">
                    {item.badge}
                  </span>
                )}
              </button>
            );
          })}
        </div>

        {/* Kindred Search Input */}
        <div className="ml-auto hidden h-[36px] w-[260px] items-center gap-2 rounded-[4px] border border-[#004a27]/40 bg-[#f7faf9] px-3 text-xs text-[#253038] md:flex">
          <input
            type="search"
            value={searchQuery}
            onChange={(e) => {
              setSearchQuery(e.target.value);
              if (e.target.value.trim() && centerTab !== "triage") {
                setActiveMenu("shop");
                setCenterTab("triage");
              }
            }}
            placeholder="Tìm mã đơn ORD-, kênh..."
            className="min-w-0 flex-1 bg-transparent text-xs text-[#253038] placeholder:text-[#69777e] focus:outline-none"
          />
          <svg
            viewBox="0 0 24 24"
            fill="none"
            className="h-4 w-4 shrink-0 text-[#394950]"
          >
            <circle
              cx="11"
              cy="11"
              r="6.5"
              stroke="currentColor"
              strokeWidth="2"
            />
            <path
              d="m16 16 4 4"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
            />
          </svg>
        </div>
      </nav>

      {/* 3. Spacious 2-Pane Workspace Grid (Left Shop Profile | Wide Center Folder Workspace) + Floating AI Bot */}
      <div className="grid min-h-0 flex-1 grid-cols-1 lg:grid-cols-[300px_minmax(0,1fr)]">
        {/* Mobile/Tablet Compact Shop Strip (<lg) */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#dce2df] bg-[#fafbf9] px-5 py-3 lg:hidden">
          <div className="flex items-center gap-3">
            <div className="grid h-10 w-10 place-items-center rounded-full bg-gradient-to-br from-[#008446] to-[#00b74f] text-sm font-semibold text-white">
              {getInitials(shopName)}
            </div>
            <div>
              <p className="text-sm font-semibold text-[#253038]">{shopName}</p>
              <p className="text-xs text-[#59666c]">
                {currentMerchant?.bank_name ?? "VPBank"} · Cần xử lý{" "}
                <strong className="text-[#006837]">{exceptionCount}</strong> đơn
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setComposerOpen(true)}
            className="rounded border border-[#008446]/30 bg-[#e6f4ec] px-2.5 py-1 text-xs font-semibold text-[#006837]"
          >
            + Ghi chú
          </button>
        </div>

        {/* Left Pane: Logged-in Household Business Profile (Desktop) */}
        <div className="hidden lg:contents">
          <ShopProfilePane
            merchant={currentMerchant}
            shopName={shopName}
            exceptionCount={exceptionCount}
            settledVnd={overview?.summary.total_settled_vnd}
            onOpenNote={() => setComposerOpen(true)}
            onQuickTab={(t) => {
              setActiveMenu("shop");
              setCenterTab(t);
            }}
            onOpenAi={() => {
              setSidebarMode("copilot");
              setAiBotOpen(true);
            }}
            onOpenDemo={() => setDemoPanelOpen(true)}
          />
        </div>

        {/* Center Pane: Folder-Attached Tabs + Clean Module Cards */}
        <main className="min-w-0 bg-[#f5f7f6] lg:overflow-y-auto">
          {activeMenu === "account" ? (
            <div className="p-6 sm:p-7">
              <article className="rounded-[5px] border border-[#e1e6e3] bg-[#fafbf9] p-6 shadow-[0_8px_28px_-24px_rgba(25,44,36,0.40)]">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <span className="rounded-full bg-[#e6f4ec] px-2.5 py-0.5 text-[11px] font-semibold text-[#008446]">
                      Tài khoản VPBank CommCredit
                    </span>
                    <h2 className="mt-2 text-lg font-semibold text-[#253038]">
                      {currentMerchant?.legal_name ?? shopName}
                    </h2>
                    <p className="mt-0.5 text-xs text-[#6c787f]">
                      Ngân hàng nhận tiền: {currentMerchant?.bank_name ?? "VPBank"}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      setActiveMenu("shop");
                      setCenterTab("overview");
                    }}
                    className="rounded bg-[#008446] px-4 py-2 text-xs font-semibold text-white hover:bg-[#006837]"
                  >
                    Mở Đối soát doanh thu AI &rarr;
                  </button>
                </div>

                <div className="mt-6 grid grid-cols-1 gap-5 sm:grid-cols-2">
                  <div>
                    <span className="block text-[11px] font-bold uppercase tracking-wider text-[#6f797e]">
                      Tiền đã về tài khoản
                    </span>
                    <strong className="mt-1.5 block text-lg font-bold text-[#008446] tabular-nums">
                      {overview
                        ? `${new Intl.NumberFormat("vi-VN").format(
                            Math.round(overview.summary.total_settled_vnd)
                          )} ₫`
                        : "—"}
                    </strong>
                  </div>
                  <div>
                    <span className="block text-[11px] font-bold uppercase tracking-wider text-[#6f797e]">
                      Tiện ích đi kèm
                    </span>
                    <strong className="mt-1.5 block text-sm font-medium text-[#253038]">
                      Super Sinh Lời &amp; Loa Thịnh Vượng
                    </strong>
                  </div>
                </div>
              </article>
            </div>
          ) : activeMenu === "card" ? (
            <div className="p-6 sm:p-7">
              <article className="rounded-[5px] border border-[#e1e6e3] bg-[#fafbf9] p-6 shadow-[0_8px_28px_-24px_rgba(25,44,36,0.40)]">
                <span className="rounded-full bg-[#e6f4ec] px-2.5 py-0.5 text-[11px] font-semibold text-[#008446]">
                  Thẻ kinh doanh &amp; SoftPOS
                </span>
                <h2 className="mt-2 text-lg font-semibold text-[#253038]">
                  VPBank CommCredit &amp; Chạm nhận thẻ trên điện thoại
                </h2>
                <p className="mt-1.5 text-sm text-[#59666c]">
                  Hoàn tiền chi phí vận hành và biến điện thoại NFC thành máy
                  chấp nhận thẻ không tiếp xúc với sao kê đối soát minh bạch.
                </p>
                <button
                  type="button"
                  onClick={() => {
                    setActiveMenu("shop");
                    setCenterTab("channels");
                  }}
                  className="mt-4 rounded bg-[#008446] px-4 py-2 text-xs font-semibold text-white hover:bg-[#006837]"
                >
                  So sánh phí &amp; giải pháp VPBank &rarr;
                </button>
              </article>
            </div>
          ) : (
            <>
              {/* Kindred Attached Folder Tabs */}
              <div className="flex h-[58px] items-end gap-0 overflow-x-auto border-b border-[#dce2df] bg-[#f7f9f8] px-5 pt-3 sm:px-7">
                {SHOP_CENTER_TABS.map((tab) => {
                  const active = centerTab === tab.id;
                  return (
                    <button
                      key={tab.id}
                      type="button"
                      onClick={() => {
                        setError(null);
                        setCenterTab(tab.id);
                      }}
                      className={`flex h-[44px] min-w-[110px] items-center justify-center gap-1.5 whitespace-nowrap border border-b-0 border-[#dce2df] px-4 text-[13px] transition-colors ${
                        active
                          ? "bg-[#fafbf9] font-semibold text-[#2e3a40]"
                          : "bg-[#f1f4f2] text-[#6f7a7f] hover:text-[#253038]"
                      }`}
                    >
                      <span>{tab.label}</span>
                      {tab.id === "triage" && exceptionCount > 0 && (
                        <span className="rounded-full bg-red-100 px-1.5 py-0.2 text-[10px] font-bold text-red-700 tabular-nums">
                          {exceptionCount}
                        </span>
                      )}
                    </button>
                  );
                })}

                <div className="ml-auto flex items-center gap-2 pb-1.5 pl-3">
                  <label
                    htmlFor="period-select"
                    className="hidden text-[11px] font-medium text-[#6f7a7f] sm:inline"
                  >
                    Kỳ đối soát:
                  </label>
                  <select
                    id="period-select"
                    aria-label="Chọn kỳ đối soát theo tháng hoặc quý"
                    value={periodId}
                    onChange={(e) => setPeriodId(e.target.value as PeriodId)}
                    className="rounded border border-[#d6deda] bg-white px-2.5 py-1 text-xs font-medium text-[#253038] focus:border-[#008446] focus:outline-none"
                  >
                    {PERIOD_OPTIONS.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="p-5 pb-28 sm:p-7 sm:pb-32">
                {error && (
                  <div
                    role="alert"
                    className="mb-4 flex items-center justify-between gap-3 rounded-[5px] border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-800"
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
                  <p className="mb-3 text-xs text-[#6c787f]">
                    Đang đồng bộ dữ liệu đối soát...
                  </p>
                )}

                {centerTab === "overview" && overview && (
                  <OverviewDashboard
                    overview={overview}
                    nonSales={nonSales}
                    compact={compactMode}
                  />
                )}

                {centerTab === "triage" && (
                  <TriageQueue
                    orders={filteredOrders}
                    onlyExceptions={onlyExceptions}
                    onToggleOnlyExceptions={setOnlyExceptions}
                    onSelectOrder={handleSelectOrder}
                    compact={compactMode}
                    hideDemoBar={true}
                  />
                )}

                {centerTab === "channels" && merchantId && (
                  <ChannelAdvisorView
                    merchantId={merchantId}
                    language={aiLanguage}
                    compact={compactMode}
                  />
                )}

                {centerTab === "financing" && merchantId && (
                  <ConsentModal
                    isOpen={true}
                    inline={true}
                    merchantId={merchantId}
                    onClose={() => {}}
                    onConsentGranted={() => {
                      void refreshMerchantData(merchantId, onlyExceptions);
                    }}
                  />
                )}

                {centerTab === "audit" && (
                  <section className="rounded-[5px] border border-[#e1e6e3] bg-[#fafbf9] p-6 shadow-[0_8px_28px_-24px_rgba(25,44,36,0.40)]">
                    <div className="mb-4 flex items-center justify-between">
                      <h2 className="text-base font-semibold text-[#253038]">
                        Nhật ký đối soát &amp; Phê duyệt
                      </h2>
                      <span className="rounded-full bg-[#eef2f0] px-2.5 py-0.5 text-xs font-medium text-[#59666c] tabular-nums">
                        {auditLogs.length} bản ghi
                      </span>
                    </div>
                    {auditLogs.length === 0 ? (
                      <p className="py-8 text-center text-sm text-[#6c787f]">
                        Chưa có hoạt động phê duyệt nào cho cửa hàng.
                      </p>
                    ) : (
                      <div className="overflow-x-auto">
                        <table className="w-full text-left text-xs">
                          <thead className="border-b border-[#dce2df] font-medium text-[#6f797e]">
                            <tr>
                              <th className="py-2 pr-4">Sự kiện</th>
                              <th className="py-2 pr-4">Đơn hàng</th>
                              <th className="py-2 pr-4">Người thực hiện</th>
                              <th className="py-2">Thời gian</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-[#e9edeb]">
                            {(compactMode ? auditLogs.slice(0, 8) : auditLogs).map(
                              (log) => (
                                <tr key={log.audit_id}>
                                  <td className="py-2.5 pr-4 font-medium text-[#253038]">
                                    {log.event_type}
                                  </td>
                                  <td className="py-2.5 pr-4 font-mono text-[#59666c]">
                                    {log.order_id ?? "—"}
                                  </td>
                                  <td className="py-2.5 pr-4 text-[#4b5960]">
                                    {log.actor}
                                  </td>
                                  <td className="py-2.5 text-[#6c787f] tabular-nums">
                                    {log.created_at}
                                  </td>
                                </tr>
                              )
                            )}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </section>
                )}
              </div>
            </>
          )}
        </main>

      </div>

      {/* Floating Corner AI Chatbot Widget (like standard web support/AI bots) */}
      <FloatingAiBot
        isOpen={aiBotOpen}
        onOpenChange={setAiBotOpen}
        mode={sidebarMode}
        onModeChange={setSidebarMode}
        merchantId={merchantId}
        shopName={shopName}
        orders={orders}
        selectedOrder={selectedOrder}
        language={aiLanguage}
        privacyMode={privacyMode}
      />

      {/* Kindred Signature Floating Rich-Text Note & Claim Composer */}
      <RichTextNoteComposer
        isOpen={composerOpen}
        onClose={() => setComposerOpen(false)}
        merchantId={merchantId}
        orders={orders}
        selectedOrder={selectedOrder}
        language={aiLanguage}
        onSaveNote={(note) => {
          setSavedNotes((prev) => [note, ...prev]);
        }}
      />

      {/* Discreet Floating Controls (Note Launcher + Demo BGK Switcher) */}
      <div className="fixed bottom-4 left-4 z-20 flex items-center gap-2">
        {demoPanelOpen ? (
          <div className="w-80 rounded-[6px] border border-[#dce2df] bg-white p-4 shadow-xl">
            <div className="mb-3 flex items-center justify-between border-b border-[#e9edeb] pb-2">
              <span className="text-xs font-bold text-[#253038]">
                Đăng nhập shop khác (demo)
              </span>
              <button
                type="button"
                onClick={() => setDemoPanelOpen(false)}
                className="rounded px-1.5 py-0.5 text-xs text-[#6c787f] hover:bg-slate-100"
              >
                Đóng
              </button>
            </div>

            <div className="space-y-3 text-xs">
              <div>
                <label
                  htmlFor="demo-merchant-select"
                  className="mb-1 block font-medium text-[#59666c]"
                >
                  Chọn shop đăng nhập (demo):
                </label>
                <select
                  id="demo-merchant-select"
                  value={merchantId}
                  onChange={(e) => {
                    void handleMerchantChange(e.target.value);
                  }}
                  className="w-full rounded border border-[#cbd5d3] bg-white px-2.5 py-1.5 text-xs font-medium text-[#253038] focus:border-[#008446] focus:outline-none"
                >
                  {merchants.map((m) => (
                    <option key={m.merchant_id} value={m.merchant_id}>
                      {m.merchant_id} · {m.trade_name || "Cửa hàng"}{" "}
                      ({m.business_type === "household" ? "HKD" : "DN"})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <p className="mb-1.5 font-medium text-[#59666c]">
                  Nhảy nhanh 4 ca chấm thi (§7):
                </p>
                <div className="grid grid-cols-1 gap-1.5">
                  {DEMO_CASE_SHORTCUTS.map((c) => (
                    <button
                      key={c.orderId}
                      type="button"
                      onClick={() => {
                        void handleSelectOrder(c.orderId, c.merchantId);
                        setDemoPanelOpen(false);
                      }}
                      className="flex items-center justify-between rounded border border-[#dce2df] bg-[#fafbf9] px-2.5 py-1.5 text-left text-[11px] font-medium text-[#253038] hover:border-[#008446] hover:bg-[#e6f4ec] hover:text-[#006837]"
                    >
                      <span>{c.title}</span>
                      <span className="font-mono text-[10px] text-[#6c787f]">
                        {c.merchantId}
                      </span>
                    </button>
                  ))}
                </div>
              </div>

              <div className="flex items-center justify-between border-t border-[#e9edeb] pt-2">
                <span className="text-[#59666c]">Bảo mật (Luật 91/2025):</span>
                <span className="rounded bg-[#e6f4ec] px-2 py-0.5 text-[11px] font-semibold text-[#008446]">
                  Đã che dữ liệu người mua
                </span>
              </div>
            </div>
          </div>
        ) : (
          <>
            <button
              type="button"
              onClick={() => setDemoPanelOpen(true)}
              className="flex items-center gap-2 rounded-full border border-[#004a27] bg-[#004a27]/90 px-3 py-1.5 text-xs font-medium text-white shadow-md hover:bg-[#006837]"
            >
              <span className="h-2 w-2 rounded-full bg-[#00b74f]" />
              <span>Đăng nhập shop khác (demo)</span>
            </button>

            {!composerOpen && (
              <button
                type="button"
                onClick={() => setComposerOpen(true)}
                className="flex items-center gap-1.5 rounded-full border border-[#dce2df] bg-white px-3 py-1.5 text-xs font-semibold text-[#006837] shadow-md hover:bg-[#e6f4ec]"
              >
                <span>✎</span>
                <span>Ghi chú / Nháp AI</span>
              </button>
            )}
          </>
        )}
      </div>

      {/* Forensic Drawer & L1/L2 Human Approval Modal */}
      <ForensicDrawer
        order={selectedOrder}
        language={aiLanguage}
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
    </div>
  );
}
