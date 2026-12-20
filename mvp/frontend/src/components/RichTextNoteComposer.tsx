"use client";

import { useEffect, useRef, useState } from "react";
import { draftOrderClaim } from "@/lib/api";
import type { AiLanguage, OrderFinding } from "@/lib/types";

export interface SavedShopNote {
  id: string;
  orderId: string | null;
  html: string;
  plainText: string;
  followUpTask: boolean;
  followUpWindow: string;
  createdAt: string;
}

export interface RichTextNoteComposerProps {
  isOpen: boolean;
  onClose: () => void;
  merchantId: string;
  orders: OrderFinding[];
  selectedOrder: OrderFinding | null;
  language: AiLanguage;
  onSaveNote: (note: SavedShopNote) => void;
}

export default function RichTextNoteComposer({
  isOpen,
  onClose,
  merchantId,
  orders,
  selectedOrder,
  language,
  onSaveNote,
}: RichTextNoteComposerProps) {
  const editorRef = useRef<HTMLDivElement | null>(null);
  const [expanded, setExpanded] = useState(false);
  const [hasContent, setHasContent] = useState(false);
  const [followUp, setFollowUp] = useState(true);
  const [followUpWindow, setFollowUpWindow] = useState("Sau 4 ngày");
  const [linkedOrderId, setLinkedOrderId] = useState<string>("");
  const [drafting, setDrafting] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const actionableOrders = orders.filter(
    (o) => o.is_exception && o.root_cause_code !== "IN_TRANSIT"
  );

  useEffect(() => {
    if (selectedOrder && selectedOrder.merchant_id === merchantId) {
      setLinkedOrderId(selectedOrder.order_id);
    } else if (actionableOrders.length > 0 && !linkedOrderId) {
      setLinkedOrderId(actionableOrders[0].order_id);
    }
  }, [merchantId, selectedOrder, actionableOrders, linkedOrderId]);

  if (!isOpen) return null;

  const execFormat = (cmd: string) => {
    editorRef.current?.focus();
    try {
      document.execCommand(cmd, false);
      setHasContent((editorRef.current?.innerText.trim().length ?? 0) > 0);
    } catch {
      // Ignore unsupported execCommand in synthetic DOM
    }
  };

  const handleInsertAiDraft = async () => {
    if (!merchantId || !linkedOrderId) return;
    setDrafting(true);
    setStatusMsg(null);
    try {
      const res = await draftOrderClaim(merchantId, linkedOrderId, language);
      if (editorRef.current) {
        editorRef.current.innerText = res.draft_text;
        setHasContent(true);
      }
      setStatusMsg("Đã chèn nháp khiếu nại (đã che PII)");
    } catch (err: unknown) {
      setStatusMsg(
        err instanceof Error ? err.message : "Không thể soạn nháp cho đơn này"
      );
    } finally {
      setDrafting(false);
    }
  };

  const handleSave = () => {
    const plain = editorRef.current?.innerText.trim() ?? "";
    const html = editorRef.current?.innerHTML ?? "";
    if (!plain) return;

    const now = new Date();
    const timeLabel = now.toLocaleTimeString("vi-VN", {
      hour: "2-digit",
      minute: "2-digit",
    });

    onSaveNote({
      id: `note-${Date.now()}`,
      orderId: linkedOrderId || null,
      html,
      plainText: plain,
      followUpTask: followUp,
      followUpWindow,
      createdAt: timeLabel,
    });

    if (editorRef.current) {
      editorRef.current.innerHTML = "";
    }
    setHasContent(false);
    setStatusMsg("Đã lưu ghi chú vào nhật ký cửa hàng");
  };

  return (
    <section
      aria-label="Soạn ghi chú đối soát"
      className={`fixed bottom-4 right-4 z-30 flex flex-col overflow-hidden rounded-t-[6px] border border-[#203643]/25 bg-[#fafbf9] shadow-[0_24px_58px_-22px_rgba(26,46,58,0.46)] transition-all sm:right-6 lg:right-20 ${
        expanded
          ? "h-[460px] w-[min(760px,calc(100vw-32px))]"
          : "h-[348px] w-[min(600px,calc(100vw-32px))]"
      }`}
    >
      {/* Kindred 52px Composer Header (Slate-Emerald VPBank Fusion) */}
      <header className="flex h-[50px] shrink-0 items-center gap-2.5 bg-[#365a4e] px-4 text-[#f5f8f8]">
        <span className="text-sm">&#8964;</span>
        <h2 className="text-[15px] font-bold tracking-tight">
          Ghi chú đối soát &amp; Soạn nháp
        </h2>
        <div className="ml-auto flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            aria-label={expanded ? "Thu nhỏ trình soạn" : "Phóng to trình soạn"}
            className="grid h-7 w-7 place-items-center rounded-[5px] text-white/90 hover:bg-white/15"
          >
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none">
              <path
                d="M9 4H4v5M15 20h5v-5M4 9l6-6M20 15l-6 6"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          </button>
          <button
            type="button"
            onClick={onClose}
            aria-label="Đóng ghi chú"
            className="grid h-7 w-7 place-items-center rounded-[5px] text-white/90 hover:bg-white/15"
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
              <path
                d="m5 5 14 14M19 5 5 19"
                stroke="currentColor"
                strokeWidth="2.2"
                strokeLinecap="round"
              />
            </svg>
          </button>
        </div>
      </header>

      {/* Rich Text Editable Area */}
      <div className="relative flex-1 overflow-y-auto px-5 py-4">
        {!hasContent && (
          <div className="pointer-events-none absolute left-5 top-4 right-5 text-[14px] text-[#99a2a6]">
            Nhập ghi chú xử lý cho đơn hàng hoặc bấm{" "}
            <strong className="font-semibold text-[#008446]">AI Soạn nháp</strong>{" "}
            để tạo mẫu khiếu nại đã ẩn PII...
          </div>
        )}
        <div
          ref={editorRef}
          contentEditable
          suppressContentEditableWarning
          role="textbox"
          aria-multiline="true"
          aria-label="Nội dung ghi chú"
          onInput={(e) =>
            setHasContent(e.currentTarget.innerText.trim().length > 0)
          }
          className="min-h-full text-[14px] leading-relaxed text-[#253038] outline-none [&_ol]:list-decimal [&_ol]:pl-5 [&_ul]:list-disc [&_ul]:pl-5"
        />
      </div>

      {statusMsg && (
        <div className="border-t border-[#e9edeb] bg-[#e6f4ec]/60 px-5 py-1 text-[11px] font-medium text-[#006837]">
          {statusMsg}
        </div>
      )}

      {/* Kindred Rich-Text Format Bar (48px) */}
      <div className="flex h-[48px] shrink-0 items-center gap-2 border-t border-[#e9edeb] px-4 text-[#526169]">
        <button
          type="button"
          title="In đậm"
          onClick={() => execFormat("bold")}
          className="grid h-7 min-w-[26px] place-items-center rounded text-[13px] font-bold hover:bg-[#edf3f1] hover:text-[#006837]"
        >
          B
        </button>
        <button
          type="button"
          title="In nghiêng"
          onClick={() => execFormat("italic")}
          className="grid h-7 min-w-[26px] place-items-center rounded text-[13px] italic font-semibold hover:bg-[#edf3f1] hover:text-[#006837]"
        >
          I
        </button>
        <button
          type="button"
          title="Gạch chân"
          onClick={() => execFormat("underline")}
          className="grid h-7 min-w-[26px] place-items-center rounded text-[13px] underline font-semibold hover:bg-[#edf3f1] hover:text-[#006837]"
        >
          U
        </button>
        <button
          type="button"
          title="Gạch ngang"
          onClick={() => execFormat("strikeThrough")}
          className="grid h-7 min-w-[26px] place-items-center rounded text-[13px] line-through font-semibold hover:bg-[#edf3f1] hover:text-[#006837]"
        >
          S
        </button>
        <button
          type="button"
          title="Danh sách gạch đầu dòng"
          onClick={() => execFormat("insertUnorderedList")}
          className="grid h-7 min-w-[28px] place-items-center rounded text-[13px] font-bold hover:bg-[#edf3f1] hover:text-[#006837]"
        >
          &bull;&equiv;
        </button>

        <span className="mx-1 h-4 w-px bg-[#dce2df]" />

        <button
          type="button"
          disabled={!linkedOrderId || drafting}
          onClick={() => void handleInsertAiDraft()}
          className="rounded border border-[#008446]/30 bg-[#e6f4ec] px-2.5 py-1 text-[11px] font-semibold text-[#006837] hover:bg-[#008446] hover:text-white disabled:opacity-50"
        >
          {drafting ? "Đang soạn..." : "AI Soạn nháp"}
        </button>

        <div className="ml-auto flex items-center gap-1.5 text-xs">
          <span className="hidden text-[#89949a] sm:inline">Gắn đơn:</span>
          <select
            aria-label="Đơn gắn với ghi chú"
            value={linkedOrderId}
            onChange={(e) => setLinkedOrderId(e.target.value)}
            className="max-w-[140px] truncate rounded bg-transparent text-xs font-semibold text-[#006837] focus:outline-none"
          >
            {actionableOrders.length === 0 ? (
              <option value="">Toàn cửa hàng</option>
            ) : (
              actionableOrders.slice(0, 20).map((o) => (
                <option key={o.order_id} value={o.order_id}>
                  {o.order_id}
                </option>
              ))
            )}
          </select>
        </div>
      </div>

      {/* Kindred 54px Task Footer */}
      <footer className="flex h-[54px] shrink-0 items-center gap-3 border-t border-[#e9edeb] bg-[#fafbf9] px-4">
        <button
          type="button"
          disabled={!hasContent}
          onClick={handleSave}
          className={`h-9 rounded-[4px] border px-3.5 text-xs font-semibold transition-colors ${
            hasContent
              ? "border-[#008446] bg-[#008446] text-white hover:bg-[#006837]"
              : "cursor-not-allowed border-[#e4e8e5] bg-[#f2f4f2] text-[#abb3af]"
          }`}
        >
          Lưu ghi chú
        </button>

        <label className="ml-2 flex cursor-pointer items-center gap-2.5 text-xs text-[#5d696f]">
          <input
            type="checkbox"
            checked={followUp}
            onChange={(e) => setFollowUp(e.target.checked)}
            className="h-4 w-4 rounded-[3px] border-[#cbd3cf] accent-[#008446]"
          />
          <span>
            Nhắc việc theo dõi{" "}
            <select
              value={followUpWindow}
              onChange={(e) => setFollowUpWindow(e.target.value)}
              onClick={(e) => e.stopPropagation()}
              className="font-semibold text-[#006837] focus:outline-none"
            >
              <option value="Sau 1 ngày">Sau 1 ngày &#8964;</option>
              <option value="Sau 4 ngày">Sau 4 ngày &#8964;</option>
              <option value="Cuối tuần">Cuối tuần &#8964;</option>
            </select>
          </span>
        </label>
      </footer>
    </section>
  );
}
