"use client";

import { useState } from "react";
import type { Merchant } from "@/lib/types";

export interface ShopProfilePaneProps {
  merchant: Merchant | null;
  shopName: string;
  exceptionCount: number;
  settledVnd?: number;
  onOpenNote: () => void;
  onQuickTab: (tab: "triage" | "channels" | "financing") => void;
  onOpenAi: () => void;
  onOpenDemo: () => void;
}

function getInitials(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean);
  if (words.length === 0) return "HK";
  if (words.length === 1) return words[0].slice(0, 2).toUpperCase();
  return `${words[0][0]}${words[words.length - 1][0]}`.toUpperCase();
}

function maskAccount(raw?: string): string {
  if (!raw || raw.length < 4) return "****9973";
  return `****${raw.slice(-4)}`;
}

export default function ShopProfilePane({
  merchant,
  shopName,
  exceptionCount,
  settledVnd,
  onOpenNote,
  onQuickTab,
  onOpenAi,
  onOpenDemo,
}: ShopProfilePaneProps) {
  const [aboutOpen, setAboutOpen] = useState(true);
  const [actionsMenuOpen, setActionsMenuOpen] = useState(false);

  const quickActions = [
    {
      id: "note",
      label: "Ghi chú",
      onClick: onOpenNote,
      icon: (
        <svg viewBox="0 0 24 24" fill="none" className="h-4 w-4">
          <path
            d="M5 19h14V9l-5-5H5v15Z"
            stroke="currentColor"
            strokeWidth="1.8"
          />
          <path d="M14 4v5h5M8 14h8" stroke="currentColor" strokeWidth="1.8" />
        </svg>
      ),
    },
    {
      id: "ai",
      label: "Hỏi AI",
      onClick: onOpenAi,
      icon: (
        <svg viewBox="0 0 24 24" fill="none" className="h-4 w-4">
          <path
            d="M4 6a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H9l-5 3V6Z"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinejoin="round"
          />
        </svg>
      ),
    },
    {
      id: "triage",
      label: "Đơn lệch",
      onClick: () => onQuickTab("triage"),
      icon: (
        <svg viewBox="0 0 24 24" fill="none" className="h-4 w-4">
          <rect
            x="5"
            y="4"
            width="14"
            height="16"
            rx="2"
            stroke="currentColor"
            strokeWidth="1.8"
          />
          <path
            d="M8 9h8M8 13h6"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinecap="round"
          />
        </svg>
      ),
    },
    {
      id: "channels",
      label: "Kênh thu",
      onClick: () => onQuickTab("channels"),
      icon: (
        <svg viewBox="0 0 24 24" fill="none" className="h-4 w-4">
          <rect
            x="3"
            y="5"
            width="18"
            height="14"
            rx="2"
            stroke="currentColor"
            strokeWidth="1.8"
          />
          <path d="M3 10h18" stroke="currentColor" strokeWidth="1.8" />
        </svg>
      ),
    },
    {
      id: "loan",
      label: "Vay vốn",
      onClick: () => onQuickTab("financing"),
      icon: (
        <svg viewBox="0 0 24 24" fill="none" className="h-4 w-4">
          <path
            d="M12 3v18M17 7.5c0-1.9-2.2-3-5-3s-5 1.1-5 3 2 2.8 5 3.3 5 1.4 5 3.4-2.2 3.3-5 3.3-5-1.3-5-3.3"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinecap="round"
          />
        </svg>
      ),
    },
  ];

  return (
    <aside
      aria-label="Hồ sơ cửa hàng"
      className="min-w-0 border-r border-[#dce2df] bg-[#fafbf9] lg:overflow-y-auto"
    >
      {/* Top Pane Header (Kindred 58px pane-top) */}
      <div className="relative flex h-[54px] items-center justify-between border-b border-[#e9edeb] px-5">
        <span className="text-[13px] font-bold text-[#006837]">
          &lsaquo; Shop Thịnh Vượng
        </span>
        <button
          type="button"
          onClick={() => setActionsMenuOpen((v) => !v)}
          className="text-[13px] font-semibold text-[#006837] hover:underline"
        >
          Tác vụ &#8964;
        </button>

        {actionsMenuOpen && (
          <div className="absolute right-4 top-12 z-20 w-48 rounded-md border border-[#dce2df] bg-white py-1 shadow-lg">
            <button
              type="button"
              onClick={() => {
                setActionsMenuOpen(false);
                onOpenNote();
              }}
              className="block w-full px-3.5 py-2 text-left text-xs text-slate-700 hover:bg-[#e6f4ec] hover:text-[#006837]"
            >
              Mở trình soạn ghi chú
            </button>
            <button
              type="button"
              onClick={() => {
                setActionsMenuOpen(false);
                onOpenDemo();
              }}
              className="block w-full px-3.5 py-2 text-left text-xs text-slate-700 hover:bg-[#e6f4ec] hover:text-[#006837]"
            >
              Đổi quán / 4 ca mẫu BGK
            </button>
          </div>
        )}
      </div>

      {/* Person / Shop Header (Kindred 76px Avatar + Typography Hierarchy) */}
      <section className="px-5 pb-5 pt-6">
        <div className="grid grid-cols-[68px_1fr] items-start gap-4">
          <div className="grid h-[68px] w-[68px] place-items-center rounded-full bg-gradient-to-br from-[#008446] to-[#00b74f] text-2xl font-medium tracking-tight text-white">
            {getInitials(shopName)}
          </div>
          <div className="min-w-0">
            <h1 className="truncate text-[22px] font-semibold leading-tight tracking-[-0.02em] text-[#253038]">
              {shopName}
            </h1>
            <p className="mt-1 text-[13px] text-[#59666c]">
              {merchant?.business_type === "company"
                ? "Doanh nghiệp SME"
                : "Hộ kinh doanh cá thể"}
            </p>
            <p className="mt-0.5 text-[13px] font-medium text-[#45565e]">
              {merchant?.bank_name ?? "VPBank"} · {maskAccount(merchant?.bank_account_no)}
            </p>
          </div>
        </div>

        {/* 5 Circular Quick Actions (Kindred 36px Circles with Hover Lift) */}
        <div className="mt-6 flex justify-between gap-1">
          {quickActions.map((act) => (
            <button
              key={act.id}
              type="button"
              onClick={act.onClick}
              className="group flex w-13 flex-col items-center text-center text-[11px] text-[#657279] focus:outline-none"
            >
              <span className="mb-1.5 grid h-9 w-9 place-items-center rounded-full border border-[#dce4e7] bg-[#e7edf0] text-[#006837] transition-all duration-200 group-hover:-translate-y-0.5 group-hover:border-[#008446]/40 group-hover:bg-[#e6f4ec]">
                {act.icon}
              </span>
              <span className="group-hover:text-[#006837]">{act.label}</span>
            </button>
          ))}
        </div>
      </section>

      {/* Collapsible About Section (Kindred Accordion + 12px Label / 14px Value) */}
      <section className="border-t border-[#dce2df] px-5">
        <button
          type="button"
          onClick={() => setAboutOpen((v) => !v)}
          className="flex h-[54px] w-full items-center gap-2.5 text-left text-[14px] font-bold text-[#253038]"
        >
          <span
            className={`text-xs text-[#008446] transition-transform ${
              aboutOpen ? "" : "-rotate-90"
            }`}
          >
            &#8964;
          </span>
          <span>Thông tin hộ kinh doanh</span>
        </button>

        {aboutOpen && (
          <div className="space-y-5 pb-6">
            <div>
              <label className="mb-1 block text-[12px] text-[#89949a]">
                Ngành nghề &amp; khu vực
              </label>
              <p className="text-[13px] leading-snug text-[#4b5960]">
                {merchant?.industry_name ?? "Bán lẻ đa kênh"}
                {merchant?.city ? ` · ${merchant.city}` : ""}
              </p>
            </div>

            <div>
              <label className="mb-1 block text-[12px] text-[#89949a]">
                Kênh bán hàng kết nối
              </label>
              <p className="text-[13px] leading-snug text-[#4b5960]">
                {merchant?.channels
                  ? String(merchant.channels).split("|").join(" · ")
                  : "POS · QR · Giao vận"}
              </p>
            </div>

            <div>
              <label className="mb-1 block text-[12px] text-[#89949a]">
                Tiền bán đã đối soát
              </label>
              <p className="text-[13px] font-semibold text-[#253038] tabular-nums">
                {settledVnd !== undefined
                  ? `${new Intl.NumberFormat("vi-VN").format(Math.round(settledVnd))} ₫`
                  : "—"}
              </p>
            </div>

            <div>
              <label className="mb-1 block text-[12px] text-[#89949a]">
                Trạng thái sổ đối soát
              </label>
              <p
                className={`text-[13px] font-semibold ${
                  exceptionCount > 0 ? "text-amber-700" : "text-[#006837]"
                }`}
              >
                {exceptionCount > 0
                  ? `Cần xử lý ${exceptionCount} đơn lệch`
                  : "Khớp toàn bộ giao dịch"}
              </p>
            </div>
          </div>
        )}
      </section>
    </aside>
  );
}
