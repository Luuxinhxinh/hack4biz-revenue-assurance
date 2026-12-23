import type { OrderFinding, SourceRecord } from "./types";

const vndFormatter = new Intl.NumberFormat("vi-VN");

export function formatVnd(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  return `${vndFormatter.format(Math.round(value) || 0)} ₫`; // "|| 0" turns -0 into 0
}

/** 2.08 -> "2,08" */
export function num(value: number): string {
  return new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 2 }).format(value);
}

/** "WEB", "BANK_TRANSFER" -> "WEB · Chuyển khoản"; a marketplace that pays out itself is named once. */
export function railVi(channel: string, provider: string): string {
  if (channel === provider) return channel;
  return `${channel} · ${provider === "BANK_TRANSFER" ? "Chuyển khoản" : provider}`;
}

const PROPOSAL_STATUS_VI: Record<string, string> = {
  PENDING_L1: "Chờ người duyệt",
  PENDING_L2_MAKER: "Chờ người duyệt 1",
  PENDING_L2_CHECKER: "Chờ người duyệt 2",
  APPROVED: "Đã duyệt",
  REJECTED: "Đã từ chối",
};

export function proposalStatusVi(status: string): string {
  return PROPOSAL_STATUS_VI[status] ?? "Đang xử lý";
}

/** Vietnamese draft of what the shop is asked to approve. Amounts come from the engine. */
export function proposalNoteVi(order: OrderFinding): string {
  const amt = formatVnd(Math.abs(order.action_amount_vnd || order.open_exposure_vnd));
  const held = formatVnd(Math.abs(order.open_exposure_vnd));
  const partner = order.provider_code || order.channel_code || "đối tác";
  const id = order.order_id;
  switch (order.root_cause_code) {
    case "CANCEL_NOT_REFUNDED":
      return `Đề xuất hoàn khách ${amt} của đơn đã hủy ${id} (shop đang giữ ${held} sau phí) và ghi đảo doanh thu.`;
    case "DUPLICATE_CAPTURE":
      return `Đề xuất hoàn khách một lần thu trùng ${amt} của đơn ${id} (shop đang giữ thừa ${held} sau phí) và ghi nhận khoản phải trả khách.`;
    case "COD_NOT_REMITTED":
      return `Đề nghị ${partner} chuyển ${amt} tiền COD còn thiếu của đơn ${id}.`;
    case "SETTLEMENT_LATE":
      return `Đề nghị ${partner} tra soát khoản ${amt} về trễ hạn của đơn ${id}.`;
    case "PROVIDER_HOLD":
      return `Gửi chứng từ để ${partner} chuyển lại ${amt} đang tạm giữ của đơn ${id}.`;
    case "FEE_OVERCHARGE":
      return `Đề nghị ${partner} trả lại ${amt} phí thu cao hơn hợp đồng ở đơn ${id}.`;
    case "SHIPPING_OMITTED":
      return `Đề nghị ${partner} trả bù ${amt} tiền ship còn thiếu của đơn ${id}.`;
    case "PAYOUT_NETTING":
      return `Khiếu nại ${partner} khoản phạt ${amt} dù đơn ${id} giao đúng hạn.`;
    case "CHARGEBACK":
      return `Chuẩn bị chứng từ giao hàng, hóa đơn để phản hồi tranh chấp thẻ ${amt} của đơn ${id}.`;
    case "PARTIAL_PAYMENT":
      return `Thu nốt ${amt} khách còn thiếu ở đơn ${id}, hoặc duyệt giảm giá.`;
    case "TRANSFER_UNMATCHED":
      return `Gắn khoản chuyển khoản ${amt} đã nhận vào đơn ${id}, không thu lại của khách.`;
    case "ORDER_MAPPING_ERROR":
      return `Gắn lại giao dịch ${amt} về đúng đơn và cập nhật công nợ đơn ${id}.`;
    case "FALSE_PAYMENT_SUCCESS":
      return `Kiểm tra lại biên lai: đơn ${id} báo đã thu ${amt} nhưng chưa có tiền về.`;
    case "CASH_DRAWER_SHORT":
      return `Kiểm tra lại ca thu ngân: thiếu ${amt} tiền mặt ở đơn ${id}.`;
    default:
      return `Điều chỉnh sổ ${amt} cho đơn ${id}. Tiền thực tế đã về đủ.`;
  }
}

/** "2026-09-14" or an ISO timestamp -> "14/09/2026". */
export function formatDateVi(iso: string | null | undefined): string {
  const m = iso?.match(/^(\d{4})-(\d{2})-(\d{2})/);
  return m ? `${m[3]}/${m[2]}/${m[1]}` : "—";
}

/** UTC timestamp -> "17:00 22/12/2026" in Vietnam time (UTC+7, no daylight saving). */
export function formatDateTimeVi(iso: string): string {
  const time = new Date(iso);
  if (Number.isNaN(time.getTime())) return iso;
  const local = new Date(time.getTime() + 7 * 3600 * 1000).toISOString();
  return `${local.slice(11, 16)} ${formatDateVi(local)}`;
}

/** "2026-09-02T11:05:28+07:00" -> "11:05 02/09/2026". Source records are already in Vietnam time. */
function recordTimeVi(iso: string | null | undefined): string {
  return iso && iso.length > 10 ? `${iso.slice(11, 16)} ${formatDateVi(iso)}` : formatDateVi(iso);
}

export const FULFILLMENT_LABELS: Record<string, string> = {
  delivered: "Đã giao hàng",
  cancelled: "Đã hủy",
  returned: "Đã hoàn trả",
  in_transit: "Đang giao",
  pending: "Chờ xử lý",
};

const PAYMENT_STATUS_VI: Record<string, string> = {
  success: "Thành công",
  held: "Đối tác đang tạm giữ",
  collected_by_carrier: "Hãng vận chuyển đã thu tiền khách",
  partial: "Khách mới trả một phần",
  failed: "Thất bại",
  pending: "Chưa xác nhận",
};

const PAYOUT_LINE_VI: Record<string, string> = {
  sale: "tiền bán",
  payment_fee: "phí thanh toán",
  commission: "hoa hồng",
  withholding: "khấu trừ theo hợp đồng",
  shipping_fee: "phí ship",
  platform_subsidy: "sàn trợ giá",
  refund: "hoàn khách",
  penalty: "tiền phạt",
};

/** What a source record is and what it says, in one short line. Its ID and amount are shown separately. */
export function recordVi(r: SourceRecord): { title: string; detail: string } {
  const by = r.provider_code
    ? ` ${r.provider_code === "BANK_TRANSFER" ? "chuyển khoản" : r.provider_code}`
    : "";
  const join = (...parts: (string | false | null | undefined)[]) =>
    parts.filter(Boolean).join(" · ");
  const d = r.dates;
  switch (r.kind) {
    case "ORDER":
      return {
        title: "Đơn hàng",
        detail: join(
          `Đặt ${recordTimeVi(d.order_time)}`,
          FULFILLMENT_LABELS[r.status ?? ""],
          d.cancelled_at && `hủy ${recordTimeVi(d.cancelled_at)}`
        ),
      };
    case "CONTRACT": {
      const rate = (bps?: number) => `${num((bps ?? 0) / 100)}%`;
      return {
        title: `Hợp đồng${by}`,
        detail: join(
          `Phí ${rate(r.fee_bps)}${r.fixed_fee_vnd ? ` + ${formatVnd(r.fixed_fee_vnd)} mỗi đơn` : ""}`,
          Boolean(r.commission_bps) && `hoa hồng ${rate(r.commission_bps)}`,
          Boolean(r.withholding_bps) && `khấu trừ ${rate(r.withholding_bps)}`,
          r.sla_business_days ? `tiền về sau ${r.sla_business_days} ngày làm việc` : "tiền về trong ngày",
          `chốt lúc ${r.cutoff_hour}:00`,
          `áp dụng từ ${formatDateVi(d.effective_from)}${d.effective_to ? ` đến ${formatDateVi(d.effective_to)}` : ""}`
        ),
      };
    }
    case "PAYMENT":
    case "MISLINKED_PAYMENT":
      return {
        title: r.kind === "PAYMENT" ? `Thanh toán${by}` : `Thanh toán${by} (đang gắn nhầm đơn)`,
        detail: join(recordTimeVi(d.completed_at ?? d.initiated_at), PAYMENT_STATUS_VI[r.status ?? ""]),
      };
    case "SHIPMENT":
      return {
        title: `Vận đơn COD${by}`,
        detail: join(
          d.delivered_at ? `Giao ${recordTimeVi(d.delivered_at)}` : "Chưa giao xong",
          d.expected_remit_date && `hẹn nộp ${formatDateVi(d.expected_remit_date)}`,
          d.remitted_at ? `đã nộp tiền ${formatDateVi(d.remitted_at)}` : "chưa nộp tiền về",
          Boolean(r.fee_vnd) && `phí ${formatVnd(r.fee_vnd)}`
        ),
      };
    case "REFUND":
      return {
        title: "Phiếu hoàn tiền",
        detail: join(
          recordTimeVi(d.completed_at ?? d.requested_at),
          r.status === "completed" ? "Đã hoàn cho khách" : "Chưa hoàn xong"
        ),
      };
    case "PAYOUT": {
      const totals = new Map<string, number>();
      for (const line of r.lines ?? []) {
        const label = PAYOUT_LINE_VI[line.line_type ?? ""] ?? "khoản khác";
        totals.set(label, (totals.get(label) ?? 0) + (line.amount_vnd ?? 0));
      }
      return {
        title: `Quyết toán${by}`,
        detail: join(
          formatDateVi(d.settlement_date),
          [...totals].map(([label, amount]) => `${label} ${formatVnd(amount)}`).join(", ")
        ),
      };
    }
    case "BANK_LINE":
      return {
        title: "Dòng sao kê ngân hàng",
        detail: join(formatDateVi(d.booking_date), r.covers_many_orders && "gồm tiền của nhiều đơn"),
      };
    case "CASH_COUNT":
      return {
        title: "Kiểm quỹ cuối ngày",
        detail: join(
          formatDateVi(d.business_date),
          `sổ ghi ${formatVnd(r.expected_vnd)}`,
          `đếm được ${formatVnd(r.counted_vnd)}`
        ),
      };
    case "JOURNAL":
      return {
        title: "Bút toán sổ kế toán",
        detail: join(
          recordTimeVi(d.posted_at),
          (r.lines ?? [])
            .map((l) => (l.debit_vnd ? `Nợ ${l.account_code} ${formatVnd(l.debit_vnd)}` : `Có ${l.account_code} ${formatVnd(l.credit_vnd)}`))
            .join(", ")
        ),
      };
    case "TICKET":
      return {
        title: "Phiếu khiếu nại",
        detail: join(`mở ${recordTimeVi(d.opened_at)}`, r.status === "closed" ? "đã đóng" : "đang mở"),
      };
  }
}

/** Records that should exist for this order but do not: often the finding itself. */
export function missingRecordsVi(order: OrderFinding, records: SourceRecord[]): string[] {
  const has = (kind: SourceRecord["kind"]) => records.some((r) => r.kind === kind);
  const missing: string[] = [];
  if (["CANCEL_NOT_REFUNDED", "DUPLICATE_CAPTURE"].includes(order.root_cause_code) && !has("REFUND")) {
    missing.push("Không có phiếu hoàn tiền cho khách.");
  }
  const waitsForMoney = ["COD_NOT_REMITTED", "SETTLEMENT_LATE", "PROVIDER_HOLD", "IN_TRANSIT", "FALSE_PAYMENT_SUCCESS"];
  if (waitsForMoney.includes(order.root_cause_code) && !has("BANK_LINE")) {
    missing.push("Không có dòng tiền về trên sao kê.");
  }
  return missing;
}

const CAUSE_LABELS_VI: Record<string, string> = {
  NONE: "Đã khớp hoàn toàn",
  IN_TRANSIT: "Đang chờ tiền về",
  FEE_NOT_ACCRUED: "Chưa hạch toán phí cổng",
  FEE_OVERCHARGE: "Phí cao hơn hợp đồng",
  STALE_FEE_SCHEDULE: "Nội bộ dùng biểu phí cũ",
  SETTLEMENT_LATE: "Tiền về chậm quá hạn",
  REFUND_NOT_SYNCED: "Đã hoàn tiền nhưng sổ chưa đảo",
  COD_NOT_REMITTED: "COD đã thu nhưng chưa nộp về",
  TRANSFER_UNMATCHED: "Chuyển khoản chưa khớp mã đơn",
  DUPLICATE_CAPTURE: "Khách bị trừ tiền hai lần",
  PARTIAL_PAYMENT: "Khách thanh toán thiếu",
  PLATFORM_SUBSIDY_MISSING: "Chưa ghi trợ giá sàn",
  COMMISSION_NOT_ACCRUED: "Chưa hạch toán hoa hồng sàn",
  PROVIDER_HOLD: "Đối tác đang tạm giữ tiền",
  SHIPPING_OMITTED: "Quyết toán thiếu tiền ship",
  CHARGEBACK: "Bị ghi nợ tranh chấp thẻ",
  CANCEL_NOT_REFUNDED: "Đơn hủy chưa hoàn tiền khách",
  ORDER_MAPPING_ERROR: "Gắn nhầm mã đơn hàng",
  FALSE_PAYMENT_SUCCESS: "Báo đã thu nhưng chưa có tiền về",
  CASH_DRAWER_SHORT: "Tiền mặt cuối ca bị thiếu",
  WITHHOLDING_NOT_ACCRUED: "Chưa ghi khoản khấu trừ theo hợp đồng",
  PAYOUT_NETTING: "Bị phạt dù giao đúng hạn",
};

export function causeVi(code: string | null | undefined): string {
  return code ? (CAUSE_LABELS_VI[code] ?? code) : "—";
}

const EVENT_LABELS_VI: Record<string, string> = {
  AGENT_INVESTIGATION: "Agent điều tra đơn",
  PROPOSAL_CREATED: "Tạo đề xuất",
  PROPOSAL_APPROVED_L1: "Đã duyệt (1 người)",
  PROPOSAL_L2_MAKER_APPROVED: "Người duyệt 1 đã duyệt",
  PROPOSAL_L2_CHECKER_APPROVED: "Người duyệt 2 đã duyệt",
  PROPOSAL_REJECTED: "Từ chối đề xuất",
  CONSENT_GRANTED: "Shop đồng ý chia sẻ dữ liệu",
  CROSS_MERCHANT_DENIED: "Chặn truy cập dữ liệu shop khác",
};

export function auditEventVi(eventType: string): string {
  return EVENT_LABELS_VI[eventType] ?? eventType;
}

export function businessTypeVi(type: string | null | undefined): string {
  if (type === "household") return "Hộ kinh doanh";
  if (type === "company") return "Doanh nghiệp";
  return "Cửa hàng";
}

export const OWNER_LABELS: Record<string, string> = {
  carrier_ops: "Vận hành giao vận",
  payment_ops: "Đối soát thanh toán",
  merchant_finance: "Kế toán cửa hàng",
  bank_recon: "Đối soát ngân hàng",
  store_ops: "Quản lý cửa hàng",
  marketplace_ops: "Vận hành sàn TMĐT",
};

/** Replace internal words that rules, fallback text or the AI may repeat to the shop. */
export function plainVi(text: string): string {
  return text
    .replace(/L2_MAKER_CHECKER|(?:Duyệt 2 cấp |Duyệt 2 người \()?L2 (?:Dual )?Maker[- ]Checker\)?/g, "2 người duyệt khác nhau")
    .replace(/L1_SINGLE/g, "1 người duyệt")
    .replace(/PROPOSAL_ONLY/g, "CHỈ ĐỀ XUẤT")
    .replace(/\b[A-Z]+(?:_[A-Z]+)+\b/g, (code) => CAUSE_LABELS_VI[code] ?? code)
    .replace(/\b[a-z]+_[a-z]+\b/g, (code) => OWNER_LABELS[code] ?? code)
    .replace(/\[MASKED_BUYER\]/g, "[khách hàng]")
    .replace(/\[MASKED_PHONE\]/g, "[SĐT đã ẩn]")
    .replace(/\[MASKED_ADDRESS\]/g, "[địa chỉ đã ẩn]")
    .replace(/\[MASKED_EMAIL\]/g, "[email đã ẩn]")
    .replace(/\[MASKED_PII\]/g, "[đã ẩn]")
    .replace(/\d{1,3}(?:,\d{3})+(?=\s*(?:VNĐ|VND|đ|₫)(?!\p{L}))/gu, (n) => n.replaceAll(",", "."))
    .replace(/(?<![\d.,-])\d{4,}(?=\s*(?:VNĐ|VND|đ|₫)(?!\p{L}))/gu, (n) => n.replace(/\B(?=(\d{3})+$)/g, "."))
    .replace(/(\d{1,3}(?:\.\d{3})+)\s*(?:VNĐ|VND|đ|₫)(?!\p{L})/gu, "$1 ₫")
    .replace(/\b(\d{4})-(\d{2})-(\d{2})\b/g, "$3/$2/$1");
}
