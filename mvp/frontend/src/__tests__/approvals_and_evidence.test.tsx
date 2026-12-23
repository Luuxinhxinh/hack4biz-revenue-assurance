import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import ApprovalsPane from "@/components/ApprovalsPane";
import AuditLogPane from "@/components/AuditLogPane";
import ForensicDrawer from "@/components/ForensicDrawer";
import type { ApprovalProposal, AuditLogEntry, OrderFinding, SourceRecord } from "@/lib/types";
import { auditEventVi, missingRecordsVi, proposalNoteVi, recordVi } from "@/lib/vi";

afterEach(cleanup);

function finding(over: Partial<OrderFinding> = {}): OrderFinding {
  return {
    order_id: "ORD-00047",
    merchant_id: "MCH-018",
    channel_code: "WEB",
    provider_code: "JNT",
    fulfillment_status: "delivered",
    gmv_vnd: 436000,
    customer_payable_vnd: 436000,
    contractual_net_vnd: 418460,
    actual_settled_vnd: 0,
    expected_payout_date: "2026-09-14",
    grace_deadline_date: "2026-09-15",
    days_overdue: 55,
    root_cause_code: "COD_NOT_REMITTED",
    is_exception: true,
    priority_tier: "P1",
    default_owner: "carrier_ops",
    open_exposure_vnd: 418460,
    action_amount_vnd: 418460,
    breakdown: null,
    audit_ids: {
      order_id: "ORD-00047", contract_id: "CTR-0211", payment_ids: ["PAY-000045"], mislinked_payment_ids: [],
      shipment_ids: ["SHP-000003"], refund_ids: [], settlement_ids: [], statement_line_ids: [],
      journal_ids: ["JNL-00047"], ticket_ids: [],
    },
    ...over,
  } as OrderFinding;
}

function record(over: Partial<SourceRecord>): SourceRecord {
  return { kind: "PAYMENT", record_id: "X", amount_vnd: null, status: null, dates: {}, ...over };
}

const COD_RECORDS: SourceRecord[] = [
  record({ kind: "ORDER", record_id: "ORD-00047", amount_vnd: 436000, status: "delivered", dates: { order_time: "2026-09-02T11:05:28+07:00" } }),
  record({
    kind: "CONTRACT", record_id: "CTR-0211", provider_code: "JNT", fee_bps: 150, commission_bps: 0, withholding_bps: 0,
    fixed_fee_vnd: 11000, sla_business_days: 7, cutoff_hour: 17, dates: { effective_from: "2026-01-01", effective_to: null },
  }),
  record({ record_id: "PAY-000045", amount_vnd: 436000, status: "collected_by_carrier", provider_code: "JNT", dates: { initiated_at: "2026-09-02T11:05:28+07:00", completed_at: null } }),
  record({
    kind: "SHIPMENT", record_id: "SHP-000003", amount_vnd: 436000, status: "pending", provider_code: "JNT", fee_vnd: 17540,
    dates: { delivered_at: "2026-09-03T15:05:28+07:00", expected_remit_date: "2026-09-14", remitted_at: null },
  }),
];

describe("source records", () => {
  it("says what each record is, when and how much", () => {
    const texts = COD_RECORDS.map(recordVi);
    expect(texts[0]).toEqual({ title: "Đơn hàng", detail: "Đặt 11:05 02/09/2026 · Đã giao hàng" });
    expect(texts[1].title).toBe("Hợp đồng JNT");
    expect(texts[1].detail).toBe("Phí 1,5% + 11.000 ₫ mỗi đơn · tiền về sau 7 ngày làm việc · chốt lúc 17:00 · áp dụng từ 01/01/2026");
    expect(texts[2]).toEqual({ title: "Thanh toán JNT", detail: "11:05 02/09/2026 · Hãng vận chuyển đã thu tiền khách" });
    expect(texts[3]).toEqual({ title: "Vận đơn COD JNT", detail: "Giao 15:05 03/09/2026 · hẹn nộp 14/09/2026 · chưa nộp tiền về · phí 17.540 ₫" });
  });

  it("adds up payout lines by type and warns when a bank credit covers other orders too", () => {
    const payout = recordVi(record({
      kind: "PAYOUT", record_id: "STL-00203", amount_vnd: 1845614, provider_code: "VNPAY", dates: { settlement_date: "2026-09-15" },
      lines: [
        { line_type: "sale", amount_vnd: 931000 }, { line_type: "payment_fee", amount_vnd: -8193 },
        { line_type: "sale", amount_vnd: 931000 }, { line_type: "payment_fee", amount_vnd: -8193 },
      ],
    }));
    expect(payout.detail).toBe("15/09/2026 · tiền bán 1.862.000 ₫, phí thanh toán -16.386 ₫");
    const bank = record({ kind: "BANK_LINE", covers_many_orders: true, dates: { booking_date: "2026-11-11" } });
    expect(recordVi(bank).detail).toBe("11/11/2026 · gồm tiền của nhiều đơn");
    expect(recordVi({ ...bank, covers_many_orders: false }).detail).toBe("11/11/2026");
  });

  it("names the record that should exist but does not", () => {
    const cancelled = finding({ root_cause_code: "CANCEL_NOT_REFUNDED", fulfillment_status: "cancelled" });
    expect(missingRecordsVi(cancelled, [record({ kind: "PAYMENT" })])).toEqual(["Không có phiếu hoàn tiền cho khách."]);
    expect(missingRecordsVi(cancelled, [record({ kind: "REFUND" })])).toEqual([]);
    expect(missingRecordsVi(finding(), COD_RECORDS)).toEqual(["Không có dòng tiền về trên sao kê."]);
  });
});

describe("ForensicDrawer", () => {
  const show = (o: OrderFinding, proposal: ApprovalProposal | null = null) => {
    const onCreate = vi.fn();
    render(<ForensicDrawer order={o} proposal={proposal} onClose={vi.fn()} onCreateProposal={onCreate} />);
    return onCreate;
  };

  it("explains the payout date and lists every record with its amount", () => {
    show(finding({ source_records: COD_RECORDS, payout_text: "Đặt đơn lúc 11:05 ngày 02/09/2026, là ngày nghỉ lễ." }));
    expect(screen.getByRole("dialog")).toHaveTextContent("Cách tính ngày tiền về: Đặt đơn lúc 11:05 ngày 02/09/2026, là ngày nghỉ lễ.");
    const row = screen.getByText("SHP-000003").closest("li")!;
    expect(row).toHaveTextContent("chưa nộp tiền về");
    expect(row).toHaveTextContent("436.000 ₫");
    expect(screen.getByText("Không có dòng tiền về trên sao kê.")).toBeInTheDocument();
  });

  it("opens the live proposal of an order instead of offering a new one", () => {
    const proposal = { proposal_id: "PRP-1", status: "PENDING_L2_CHECKER" } as ApprovalProposal;
    const onCreate = show(finding(), proposal);
    expect(screen.queryByRole("button", { name: "Tạo đề xuất xử lý" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Mở đề xuất (Chờ người duyệt 2)" }));
    expect(onCreate).toHaveBeenCalled();
  });

  it("offers no action at all while the money is still in time", () => {
    show(finding({ order_id: "ORD-02186", root_cause_code: "IN_TRANSIT", is_exception: false, open_exposure_vnd: 0, days_overdue: 0 }));
    // Owed 1, received 0, difference 0 only makes sense when the money on its way is shown too.
    expect(screen.getByTestId("difference-card")).toHaveTextContent("đang về");
    expect(screen.queryByRole("button", { name: /đề xuất/ })).toBeNull();
  });
});

describe("proposal wording", () => {
  it("asks for the refund the customer gets and says how much the shop still holds", () => {
    expect(proposalNoteVi(finding({
      order_id: "ORD-01801", root_cause_code: "CANCEL_NOT_REFUNDED", action_amount_vnd: 1024000, open_exposure_vnd: -898048,
    }))).toBe("Đề xuất hoàn khách 1.024.000 ₫ của đơn đã hủy ORD-01801 (shop đang giữ 898.048 ₫ sau phí) và ghi đảo doanh thu.");
    expect(proposalNoteVi(finding({
      order_id: "ORD-00373", root_cause_code: "DUPLICATE_CAPTURE", action_amount_vnd: 931000, open_exposure_vnd: -922807,
    }))).toContain("một lần thu trùng 931.000 ₫ của đơn ORD-00373 (shop đang giữ thừa 922.807 ₫ sau phí)");
  });
});

const PENDING = {
  proposal_id: "PRP-A", order_id: "ORD-01801", root_cause_code: "CANCEL_NOT_REFUNDED", action_amount_vnd: 1024000,
  requires_dual_approval: true, summary: "Hoàn khách 1.024.000đ.", status: "PENDING_L2_CHECKER",
  requested_by: "Chủ shop Tã Và Gấu", maker_name: "Lan Kế toán", maker_at: "2026-12-22T10:00:00+00:00",
  checker_name: null, checker_at: null, created_at: "2026-12-22T09:00:00+00:00", evidence_pack: finding(),
} as unknown as ApprovalProposal;
const REJECTED = {
  ...PENDING, proposal_id: "PRP-B", order_id: "ORD-00047", status: "REJECTED", maker_name: null,
  rejected_by: "Minh Quản lý", reject_reason: "Hãng đã nộp tiền sáng nay.", rejected_at: "2026-12-22T11:00:00+00:00",
} as unknown as ApprovalProposal;

describe("ApprovalsPane", () => {
  it("separates waiting proposals from finished ones and opens the one that is clicked", () => {
    const onOpen = vi.fn();
    render(<ApprovalsPane proposals={[REJECTED, PENDING]} onOpen={onOpen} />);
    const waiting = screen.getByRole("region", { name: "Đang chờ duyệt (1)" });
    expect(waiting).toHaveTextContent("ORD-01801");
    expect(waiting).toHaveTextContent("Đơn hủy chưa hoàn tiền khách");
    expect(waiting).toHaveTextContent("1.024.000 ₫");
    expect(waiting).toHaveTextContent("Người tạo: Chủ shop Tã Và Gấu");
    expect(waiting).toHaveTextContent("Người duyệt 1: Lan Kế toán, 17:00 22/12/2026");
    expect(waiting).toHaveTextContent("Chờ người duyệt 2");
    fireEvent.click(within(waiting).getByRole("button", { name: "Mở để duyệt" }));
    expect(onOpen).toHaveBeenCalledWith(PENDING);

    const done = screen.getByRole("region", { name: "Đã xử lý (1)" });
    expect(done).toHaveTextContent("Đã từ chối");
    expect(done).toHaveTextContent("Người từ chối: Minh Quản lý, 18:00 22/12/2026");
    expect(done).toHaveTextContent("Hãng đã nộp tiền sáng nay.");
    expect(within(done).getByRole("button", { name: "Xem" })).toBeInTheDocument();
  });

  it("says what to do when nothing is waiting", () => {
    render(<ApprovalsPane proposals={[]} onOpen={vi.fn()} />);
    expect(screen.getByText(/Không có đề xuất nào đang chờ/)).toBeInTheDocument();
  });
});

describe("AuditLogPane", () => {
  const log = (over: Partial<AuditLogEntry>): AuditLogEntry => ({
    audit_id: "AUD-1", merchant_id: "MCH-034", order_id: "ORD-01801", event_type: "PROPOSAL_CREATED", actor: "Lan",
    details: {}, created_at: "2026-12-22T10:00:00+00:00", ...over,
  });

  it("links the decision to its cause, amount, approvers, investigation and source records", () => {
    render(<AuditLogPane compact={false} logs={[log({
      event_type: "PROPOSAL_L2_CHECKER_APPROVED", actor: "Minh Quản lý",
      details: {
        proposal_id: "PRP-A", root_cause_code: "CANCEL_NOT_REFUNDED", action_amount_vnd: 1024000,
        maker_name: "Lan Kế toán", checker_name: "Minh Quản lý", note: "Đã đối chiếu sao kê",
        investigation_id: "AUD-ABC123", agent_review_outcome: "AGREED",
        source_records: ["ORD-01801", "PAY-001799", "STL-01460"],
      },
    })]} />);
    const row = screen.getByTestId("audit-row");
    for (const text of [
      "Người duyệt 2 đã duyệt", "17:00 22/12/2026", "ORD-01801", "Đơn hủy chưa hoàn tiền khách", "1.024.000 ₫", "PRP-A",
      "Người thực hiện: Minh Quản lý", "Người duyệt 1: Lan Kế toán", "Đã đối chiếu sao kê",
      "Agent cùng kết luận (AUD-ABC123)", "PAY-001799, STL-01460",
    ]) expect(row).toHaveTextContent(text);
    expect(row.textContent).not.toMatch(/CANCEL_NOT_REFUNDED|AGREED|PROPOSAL_/);
  });

  it("describes an agent run by its result and evidence", () => {
    render(<AuditLogPane compact={false} logs={[log({
      event_type: "AGENT_INVESTIGATION",
      details: { mode: "live", model: "gemini-3.5-flash-lite", status: "concluded", root_cause_code: "CANCEL_NOT_REFUNDED",
        exposure_vnd: -898048, verifier_passed: true, evidence: ["PAY-001799"] },
    })]} />);
    const row = screen.getByTestId("audit-row");
    expect(row).toHaveTextContent("-898.048 ₫");
    expect(row).toHaveTextContent("Khớp với bộ máy đối soát");
    expect(row).toHaveTextContent("PAY-001799");
  });

  it("shortens the list in compact mode but lets the reader see everything", () => {
    render(<AuditLogPane compact logs={Array.from({ length: 12 }, (_, i) => log({ audit_id: `AUD-${i}` }))} />);
    expect(screen.getAllByTestId("audit-row")).toHaveLength(8);
    fireEvent.click(screen.getByRole("button", { name: "Xem tất cả 12 bản ghi" }));
    expect(screen.getAllByTestId("audit-row")).toHaveLength(12);
  });

  it("names every event in Vietnamese", () => {
    expect(auditEventVi("PROPOSAL_REJECTED")).toBe("Từ chối đề xuất");
  });
});
