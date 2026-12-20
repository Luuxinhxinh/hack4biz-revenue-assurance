"use client";

import { useState } from "react";
import type {
  AiLanguage,
  ApprovalProposal,
  OrderFinding,
} from "@/lib/types";
import AiExplainPanel from "./AiExplainPanel";
import CopilotChat from "./CopilotChat";
import type { SavedShopNote } from "./RichTextNoteComposer";

export interface WorkspaceSideRailProps {
  approvals: ApprovalProposal[];
  notes: SavedShopNote[];
  onOpenNoteComposer: () => void;
  onNavigateTab: (tab: "ai" | "channels" | "financing" | "audit") => void;
  onSelectAiMode: (mode: "copilot" | "explain") => void;
}

export default function WorkspaceSideRail({
  approvals,
  notes,
  onOpenNoteComposer,
  onNavigateTab,
  onSelectAiMode,
}: WorkspaceSideRailProps) {
  const [aiOpen, setAiOpen] = useState(true);
  const [notesOpen, setNotesOpen] = useState(true);
  const [approvalsOpen, setApprovalsOpen] = useState(false);

  return (
    <aside
      aria-label="Trợ lý & Hồ sơ liên kết"
      className="min-w-0 border-l border-[#dce2df] bg-[#fafbf9] lg:overflow-y-auto"
    >
      {/* Card 1: Trợ lý AI Shop Thịnh Vượng (Kindred side-card accordion) */}
      <section className="border-b border-[#dce2df] px-5">
        <div className="flex h-[54px] items-center justify-between">
          <button
            type="button"
            onClick={() => setAiOpen((v) => !v)}
            className="flex items-center gap-2 text-[14px] font-bold text-[#354149]"
          >
            <span
              className={`text-xs text-[#008446] transition-transform ${
                aiOpen ? "" : "-rotate-90"
              }`}
            >
              &#8964;
            </span>
            <span>Ngọc xinh iu</span>
          </button>
          <span className="rounded-full bg-[#e6f4ec] px-2 py-0.5 text-[10px] font-semibold text-[#006837]">
            Ẩn PII
          </span>
        </div>

        {aiOpen && (
          <div className="space-y-2 pb-5">
            <p className="text-[12px] leading-relaxed text-[#748087]">
              Hỏi đáp doanh thu, đơn lệch tiền hoặc nhờ AI giải thích đơn hàng trên
              khung lớn.
            </p>
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => {
                  onSelectAiMode("copilot");
                  onNavigateTab("ai");
                }}
                className="rounded border border-[#008446] bg-[#008446] px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-[#006837]"
              >
                Mở Chat AI
              </button>
              <button
                type="button"
                onClick={() => {
                  onSelectAiMode("explain");
                  onNavigateTab("ai");
                }}
                className="rounded border border-[#dce2df] bg-white px-2.5 py-1.5 text-xs font-semibold text-[#006837] hover:bg-[#e6f4ec]"
              >
                Phân tích đơn
              </button>
            </div>
          </div>
        )}
      </section>

      {/* Card 2: Ghi chú & Nháp khiếu nại (linked to Floating Rich Text Composer) */}
      <section className="border-b border-[#dce2df] px-5">
        <div className="flex h-[54px] items-center justify-between">
          <button
            type="button"
            onClick={() => setNotesOpen((v) => !v)}
            className="flex items-center gap-2 text-[14px] font-bold text-[#354149]"
          >
            <span
              className={`text-xs text-[#008446] transition-transform ${
                notesOpen ? "" : "-rotate-90"
              }`}
            >
              &#8964;
            </span>
            <span>Ghi chú ({notes.length})</span>
          </button>
          <button
            type="button"
            onClick={onOpenNoteComposer}
            className="text-xs font-semibold text-[#008446] hover:underline"
          >
            + Soạn mới
          </button>
        </div>

        {notesOpen && (
          <div className="pb-5">
            {notes.length === 0 ? (
              <p className="text-[12px] leading-relaxed text-[#748087]">
                Soạn ghi chú xử lý hoặc chèn nhanh nháp khiếu nại bằng trình
                soạn thảo.
              </p>
            ) : (
              <div className="space-y-2">
                {notes.slice(0, 3).map((n) => (
                  <div
                    key={n.id}
                    className="rounded border border-[#dce2df] bg-white p-2.5 text-xs"
                  >
                    <div className="mb-1 flex items-center justify-between text-[11px] text-[#6c787f]">
                      <span className="font-mono font-semibold text-[#006837]">
                        {n.orderId ?? "Cửa hàng"}
                      </span>
                      <span>{n.createdAt}</span>
                    </div>
                    <p className="line-clamp-2 text-[#253038]">{n.plainText}</p>
                    {n.followUpTask && (
                      <p className="mt-1 text-[10px] font-medium text-[#008446]">
                        Nhắc việc: {n.followUpWindow}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </section>

      {/* Card 3: Phiếu đề xuất L1/L2 (Deals equivalent) */}
      <section className="border-b border-[#dce2df] px-5">
        <div className="flex h-[54px] items-center justify-between">
          <button
            type="button"
            onClick={() => setApprovalsOpen((v) => !v)}
            className="flex items-center gap-2 text-[14px] font-bold text-[#354149]"
          >
            <span
              className={`text-xs text-[#008446] transition-transform ${
                approvalsOpen ? "" : "-rotate-90"
              }`}
            >
              &#8964;
            </span>
            <span>Phiếu duyệt L1/L2 ({approvals.length})</span>
          </button>
          <button
            type="button"
            onClick={() => onNavigateTab("audit")}
            className="text-xs font-semibold text-[#008446] hover:underline"
          >
            Xem
          </button>
        </div>
        {approvalsOpen && (
          <p className="pb-5 text-[12px] leading-relaxed text-[#748087]">
            {approvals.length === 0
              ? "Chưa có đề xuất nào chờ duyệt. Mọi thay đổi sổ sách yêu cầu 2 người (Maker-Checker)."
              : `Đang có ${approvals.length} đề xuất trong nhật ký kiểm toán.`}
          </p>
        )}
      </section>

      {/* Card 4: Thanh toán & VPBank */}
      <section className="border-b border-[#dce2df] px-5">
        <div className="flex h-[54px] items-center justify-between">
          <span className="flex items-center gap-2 text-[14px] font-bold text-[#354149]">
            <span className="text-xs text-[#008446]">&#8964;</span>
            <span>Kênh thu &amp; VPBank</span>
          </span>
          <button
            type="button"
            onClick={() => onNavigateTab("channels")}
            className="text-xs font-semibold text-[#008446] hover:underline"
          >
            So sánh
          </button>
        </div>
        <p className="pb-5 text-[12px] leading-relaxed text-[#748087]">
          Đối chiếu hiệu quả kênh thu tiền &amp; giải pháp MerchantQR / SoftPOS.
        </p>
      </section>

      {/* Card 5: Vay kinh doanh (Consent Gate) */}
      <section className="px-5">
        <div className="flex h-[54px] items-center justify-between">
          <span className="flex items-center gap-2 text-[14px] font-bold text-[#354149]">
            <span className="text-xs text-[#008446]">&#8964;</span>
            <span>Vay kinh doanh</span>
          </span>
          <button
            type="button"
            onClick={() => onNavigateTab("financing")}
            className="text-xs font-semibold text-[#008446] hover:underline"
          >
            Cổng đồng ý
          </button>
        </div>
        <p className="pb-5 text-[12px] leading-relaxed text-[#748087]">
          Chỉ chia sẻ doanh thu đã xác minh (không PII) khi chủ hộ đồng ý.
        </p>
      </section>
    </aside>
  );
}
