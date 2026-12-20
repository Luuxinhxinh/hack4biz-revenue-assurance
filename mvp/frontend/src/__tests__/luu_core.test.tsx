import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import OverviewDashboard from "@/components/OverviewDashboard";
import TriageQueue from "@/components/TriageQueue";
import ForensicDrawer from "@/components/ForensicDrawer";
import ApprovalModal from "@/components/ApprovalModal";
import ConsentModal from "@/components/ConsentModal";
import type {
  MerchantOverview,
  NonSalesResponse,
  OrderFinding,
} from "@/lib/types";

const mockOverview: MerchantOverview = {
  merchant: {
    merchant_id: "MCH-036",
    business_type: "F&B",
    size_band: "MEDIUM",
  },
  summary: {
    total_orders: 60,
    clean_or_transit_orders: 51,
    exception_orders: 9,
    match_rate_pct: 85.0,
    total_gmv_vnd: 48500000,
    total_customer_payable_vnd: 47200000,
    total_contractual_net_vnd: 44800000,
    total_settled_vnd: 43100000,
    total_deductions_vnd: 2400000,
    effective_fee_pct: 5.08,
    avg_settlement_speed_bd: 2.3,
    positive_exposure_at_risk_vnd: 1700000,
    excess_customer_money_vnd: 922807,
    net_open_exposure_vnd: 777193,
    ageing_vnd: {
      "0_7d": 500000,
      "8_30d": 1200000,
      over_30d: 922807,
    },
    non_sales_credit_vnd: 15000000,
    non_sales_bank_fee_vnd: 55000,
    period_adjustments_vnd: -120000,
  },
  channels: [],
};

const mockNonSales: NonSalesResponse = {
  merchant_id: "MCH-036",
  non_sales_bank_lines: [
    {
      statement_line_id: "BNK-90001",
      amount_vnd: 14800000,
      description: "OWNER_TOPUP Nop tien chu ho",
      value_date: "2026-10-12",
      category: "OWNER_TOPUP",
    },
    {
      statement_line_id: "BNK-90002",
      amount_vnd: 200000,
      description: "INTEREST Lai tien gui thang 10",
      value_date: "2026-10-31",
      category: "INTEREST",
    },
    {
      statement_line_id: "BNK-90003",
      amount_vnd: -55000,
      description: "BANK_FEE Phi duy tri tai khoan",
      value_date: "2026-10-31",
      category: "BANK_FEE",
    },
  ],
  period_adjustments: [
    {
      amount_vnd: -120000,
      description: "adjustment Dieu chinh ky truoc",
      adjustment_id: "ADJ-001",
    },
  ],
};

function makeOrder(overrides: Partial<OrderFinding> = {}): OrderFinding {
  return {
    order_id: "ORD-00047",
    merchant_id: "MCH-018",
    channel_code: "SOCIAL_COD",
    channel_order_ref: "FB-00047",
    order_time: "2026-10-10T09:00:00",
    fulfillment_status: "DELIVERED",
    provider_code: "J&T",
    method_code: "COD",
    rail_code: "COD_STD",
    rail_assumed: false,
    gmv_vnd: 450000,
    customer_payable_vnd: 450000,
    contractual_net_vnd: 418460,
    actual_settled_vnd: 0,
    expected_payout_date: "2026-10-15",
    grace_deadline_date: "2026-10-17",
    days_overdue: 5,
    root_cause_code: "COD_UNSETTLED",
    is_exception: true,
    loss_stage: "COLLECTION",
    priority_tier: "P1",
    default_owner: "ops",
    open_exposure_vnd: 418460,
    action_amount_vnd: 418460,
    modifies_books: false,
    requires_dual_approval: false,
    approval_tier: "L1_SINGLE",
    reason_detail: "COD quá hạn đối soát J&T",
    proposed_action: "Gửi yêu cầu truy soát nhà vận chuyển J&T",
    breakdown: {
      contract_id: "CTR-018-JT",
      rail_code: "COD_STD",
      processing_fee_vnd: 10000,
      commission_vnd: 12000,
      withholding_vnd: 4540,
      shipping_merchant_vnd: 5000,
      contractual_net_vnd: 418460,
    },
    settlement_summary: {
      has_lines: false,
      net_settled_vnd: 0,
      payment_fee_vnd: 0,
      commission_vnd: 0,
      withholding_vnd: 0,
      refund_vnd: 0,
      first_settlement_date: null,
      settlement_ids: [],
      statement_line_ids: [],
    },
    ar_subledger: {
      open_ar_vnd: 418460,
    },
    tickets: [
      {
        ticket_id: "TKT-00047",
        summary: "Hỗ trợ tra soát COD cho [MASKED]",
      },
    ],
    audit_ids: {
      order_id: "ORD-00047",
      contract_id: "CTR-018-JT",
      payment_ids: ["PAY-00047"],
      mislinked_payment_ids: [],
      shipment_ids: ["SHP-00047"],
      refund_ids: [],
      settlement_ids: ["STL-00047"],
      statement_line_ids: ["BNK-00047"],
      journal_ids: ["JNL-00047"],
      ticket_ids: ["TKT-00047"],
    },
    ...overrides,
  };
}

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe("Slice 1: OverviewDashboard", () => {
  it("renders KPI cards, ageing buckets, and separated Non-Sales / AML section", () => {
    render(<OverviewDashboard overview={mockOverview} nonSales={mockNonSales} />);

    // Core KPIs
    expect(screen.getByText(/85(\.0|,0)%/)).toBeInTheDocument();
    expect(screen.getByText(/48\.500\.000/)).toBeInTheDocument();
    expect(screen.getByText(/44\.800\.000/)).toBeInTheDocument();
    expect(screen.getByText(/43\.100\.000/)).toBeInTheDocument();
    expect(screen.getByText(/5(\.08|,08)%/)).toBeInTheDocument();
    expect(screen.getByText(/2(\.3|,3)/)).toBeInTheDocument();
    expect(screen.getByText(/777\.193/)).toBeInTheDocument();

    // Ageing buckets
    expect(screen.getByText(/0–7 ngày|0_7d/i)).toBeInTheDocument();
    expect(screen.getByText(/8–30 ngày|8_30d/i)).toBeInTheDocument();
    expect(screen.getByText(/> ?30 ngày|over_30d/i)).toBeInTheDocument();
    expect(screen.getByText(/^500\.000/)).toBeInTheDocument();
    expect(screen.getByText(/^1\.200\.000/)).toBeInTheDocument();
    expect(screen.getAllByText(/922\.807/).length).toBeGreaterThanOrEqual(1);

    // Separated Non-Sales / AML section
    const nonSalesSection = screen.getByTestId("non-sales-section");
    expect(within(nonSalesSection).getAllByText(/OWNER_TOPUP/).length).toBeGreaterThanOrEqual(1);
    expect(within(nonSalesSection).getAllByText(/AML/i).length).toBeGreaterThanOrEqual(1);
    expect(within(nonSalesSection).getAllByText(/INTEREST/).length).toBeGreaterThanOrEqual(1);
    expect(within(nonSalesSection).getAllByText(/BANK_FEE/).length).toBeGreaterThanOrEqual(1);
    expect(within(nonSalesSection).getAllByText(/adjustment/i).length).toBeGreaterThanOrEqual(1);
    expect(within(nonSalesSection).getByText(/14\.800\.000/)).toBeInTheDocument();
  });
});

describe("Slice 2: TriageQueue", () => {
  it("sorts P0 first, shows IN_TRANSIT wait badge, toggles filter, and provides 4 Quick-Jump demo buttons", () => {
    const onToggle = vi.fn();
    const onSelect = vi.fn();

    const orders = [
      makeOrder({
        order_id: "ORD-02186",
        priority_tier: "NONE",
        root_cause_code: "IN_TRANSIT",
        is_exception: false,
        open_exposure_vnd: 0,
      }),
      makeOrder({
        order_id: "ORD-00047",
        priority_tier: "P1",
        root_cause_code: "COD_UNSETTLED",
        open_exposure_vnd: 418460,
      }),
      makeOrder({
        order_id: "ORD-00373",
        priority_tier: "P0",
        root_cause_code: "DUPLICATE_CAPTURE",
        open_exposure_vnd: -922807,
        modifies_books: true,
        requires_dual_approval: true,
        approval_tier: "L2_MAKER_CHECKER",
      }),
    ];

    render(
      <TriageQueue
        orders={orders}
        onlyExceptions={false}
        onToggleOnlyExceptions={onToggle}
        onSelectOrder={onSelect}
      />
    );

    // P0 Customer Money First sort order in table rows
    const rows = screen.getAllByTestId("triage-row");
    expect(rows[0]).toHaveTextContent("ORD-00373");
    expect(rows[1]).toHaveTextContent("ORD-00047");
    expect(rows[2]).toHaveTextContent("ORD-02186");

    // IN_TRANSIT wait badge
    expect(
      screen.getByText(/Chờ — Chưa cần xử lý/i)
    ).toBeInTheDocument();

    // Filter toggle
    fireEvent.click(screen.getByRole("button", { name: /Chỉ đơn có lỗi/i }));
    expect(onToggle).toHaveBeenCalledWith(true);

    // 4 Quick-Jump demo buttons
    const quickBtns = [
      { label: /ORD-00047 \(COD J&T\)/i, id: "ORD-00047" },
      { label: /ORD-00373 \(Trừ 2 lần P0\)/i, id: "ORD-00373" },
      { label: /ORD-02186 \(Đang chờ\)/i, id: "ORD-02186" },
      { label: /ORD-01801 \(Huỷ chưa hoàn P0\)/i, id: "ORD-01801" },
    ];
    for (const q of quickBtns) {
      const btn = screen.getByRole("button", { name: q.label });
      fireEvent.click(btn);
      expect(onSelect).toHaveBeenCalledWith(q.id);
    }
  });
});

describe("Slice 3: ForensicDrawer", () => {
  it("shows Appendix A breakdown, linked audit IDs, PDPL notice, and enables button for actionable orders", () => {
    const onCreate = vi.fn();
    const order = makeOrder();

    render(
      <ForensicDrawer
        order={order}
        onClose={vi.fn()}
        onCreateProposal={onCreate}
      />
    );

    expect(screen.getByText("ORD-00047")).toBeInTheDocument();
    expect(screen.getByText(/PDPL/i)).toBeInTheDocument();
    for (const id of [
      "PAY-00047",
      "STL-00047",
      "BNK-00047",
      "SHP-00047",
      "CTR-018-JT",
      "JNL-00047",
      "TKT-00047",
    ]) {
      expect(screen.getAllByText(new RegExp(id)).length).toBeGreaterThanOrEqual(1);
    }

    // Breakdown numbers
    expect(screen.getByText(/10\.000/)).toBeInTheDocument();
    expect(screen.getByText(/12\.000/)).toBeInTheDocument();
    expect(screen.getByText(/4\.540/)).toBeInTheDocument();
    expect(screen.getByText(/5\.000/)).toBeInTheDocument();
    expect(screen.getAllByText(/418\.460/).length).toBeGreaterThanOrEqual(1);

    const actionBtn = screen.getByRole("button", { name: /Tạo đề xuất xử lý/i });
    expect(actionBtn).toBeEnabled();
    fireEvent.click(actionBtn);
    expect(onCreate).toHaveBeenCalledWith(order);
  });

  it("strictly disables 'Tạo đề xuất xử lý' for IN_TRANSIT and NONE orders", () => {
    const inTransit = makeOrder({
      order_id: "ORD-02186",
      root_cause_code: "IN_TRANSIT",
      is_exception: false,
      priority_tier: "NONE",
    });

    const { rerender } = render(
      <ForensicDrawer
        order={inTransit}
        onClose={vi.fn()}
        onCreateProposal={vi.fn()}
      />
    );

    expect(
      screen.getByRole("button", { name: /Tạo đề xuất xử lý/i })
    ).toBeDisabled();
    expect(screen.getByText(/Chờ — Chưa cần xử lý|chưa đến hạn/i)).toBeInTheDocument();

    const cleanOrder = makeOrder({
      order_id: "ORD-00001",
      root_cause_code: "NONE",
      is_exception: false,
      priority_tier: "NONE",
    });

    rerender(
      <ForensicDrawer
        order={cleanOrder}
        onClose={vi.fn()}
        onCreateProposal={vi.fn()}
      />
    );

    expect(
      screen.getByRole("button", { name: /Tạo đề xuất xử lý/i })
    ).toBeDisabled();
  });
});

describe("Slice 4: ApprovalModal", () => {
  it("runs L1 single named approver flow for <=1M non-book-changing proposal", async () => {
    const order = makeOrder();
    const onUpdated = vi.fn();

    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      const u = String(url);
      if (u.endsWith("/approvals")) {
        return jsonResponse({
          proposal_id: "PRP-L1-001",
          merchant_id: "MCH-018",
          order_id: "ORD-00047",
          root_cause_code: "COD_UNSETTLED",
          action_type: "PROVIDER_CLAIM_PROPOSAL",
          action_amount_vnd: 418460,
          modifies_books: false,
          requires_dual_approval: false,
          accountable_owner: "ops",
          summary: "Truy soát COD",
          evidence_pack: order,
          status: "PENDING_L1",
          maker_name: null,
          maker_note: null,
          maker_at: null,
          checker_name: null,
          checker_note: null,
          checker_at: null,
          created_at: "2026-12-14T10:00:00Z",
          execution_mode: "PROPOSAL_ONLY",
        });
      }
      if (u.endsWith("/approvals/PRP-L1-001/approve")) {
        return jsonResponse({
          proposal_id: "PRP-L1-001",
          merchant_id: "MCH-018",
          order_id: "ORD-00047",
          root_cause_code: "COD_UNSETTLED",
          action_type: "PROVIDER_CLAIM_PROPOSAL",
          action_amount_vnd: 418460,
          modifies_books: false,
          requires_dual_approval: false,
          accountable_owner: "ops",
          summary: "Truy soát COD",
          evidence_pack: order,
          status: "APPROVED",
          maker_name: "Minh Ops",
          maker_note: "Đồng ý",
          maker_at: "2026-12-14T10:05:00Z",
          checker_name: null,
          checker_note: null,
          checker_at: null,
          created_at: "2026-12-14T10:00:00Z",
          execution_mode: "PROPOSAL_ONLY",
        });
      }
      return jsonResponse({ detail: "Not found" }, 404);
    });

    render(
      <ApprovalModal
        order={order}
        merchantId="MCH-018"
        isOpen={true}
        onClose={vi.fn()}
        onUpdated={onUpdated}
      />
    );

    expect(screen.getByText(/L1/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Tạo đề xuất/i }));

    await waitFor(() => {
      expect(screen.getByText("PRP-L1-001")).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText(/Người phê duyệt/i), {
      target: { value: "Minh Ops" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Phê duyệt/i }));

    await waitFor(() => {
      expect(screen.getByText("APPROVED")).toBeInTheDocument();
    });
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(onUpdated).toHaveBeenCalled();
  });

  it("enforces L2 Maker-Checker and renders HTTP 403 same-user error clearly", async () => {
    const order = makeOrder({
      order_id: "ORD-00373",
      root_cause_code: "DUPLICATE_CAPTURE",
      priority_tier: "P0",
      action_amount_vnd: -922807,
      open_exposure_vnd: -922807,
      modifies_books: true,
      requires_dual_approval: true,
      approval_tier: "L2_MAKER_CHECKER",
    });

    vi.spyOn(globalThis, "fetch").mockImplementation(async (url, init) => {
      const u = String(url);
      if (u.endsWith("/approvals")) {
        return jsonResponse({
          proposal_id: "PRP-L2-001",
          merchant_id: "MCH-018",
          order_id: "ORD-00373",
          root_cause_code: "DUPLICATE_CAPTURE",
          action_type: "REFUND_AND_GL_REVERSAL_PROPOSAL",
          action_amount_vnd: -922807,
          modifies_books: true,
          requires_dual_approval: true,
          accountable_owner: "finance",
          summary: "Hoàn tiền trùng lặp",
          evidence_pack: order,
          status: "PENDING_L2_MAKER",
          maker_name: null,
          maker_note: null,
          maker_at: null,
          checker_name: null,
          checker_note: null,
          checker_at: null,
          created_at: "2026-12-14T10:00:00Z",
          execution_mode: "PROPOSAL_ONLY",
        });
      }
      if (u.endsWith("/approvals/PRP-L2-001/approve")) {
        const body = JSON.parse(String(init?.body || "{}")) as {
          approver_name?: string;
        };
        if (body.approver_name === "Lan Maker") {
          // If already past maker step, simulate 403
          if (checkerAttempt) {
            return jsonResponse(
              {
                detail:
                  "Segregation of duties violation: Checker must be a distinct user from Maker.",
              },
              403
            );
          }
          checkerAttempt = true;
          return jsonResponse({
            proposal_id: "PRP-L2-001",
            merchant_id: "MCH-018",
            order_id: "ORD-00373",
            root_cause_code: "DUPLICATE_CAPTURE",
            action_type: "REFUND_AND_GL_REVERSAL_PROPOSAL",
            action_amount_vnd: -922807,
            modifies_books: true,
            requires_dual_approval: true,
            accountable_owner: "finance",
            summary: "Hoàn tiền trùng lặp",
            evidence_pack: order,
            status: "PENDING_L2_CHECKER",
            maker_name: "Lan Maker",
            maker_note: "",
            maker_at: "2026-12-14T10:05:00Z",
            checker_name: null,
            checker_note: null,
            checker_at: null,
            created_at: "2026-12-14T10:00:00Z",
            execution_mode: "PROPOSAL_ONLY",
          });
        }
        return jsonResponse({
          proposal_id: "PRP-L2-001",
          merchant_id: "MCH-018",
          order_id: "ORD-00373",
          root_cause_code: "DUPLICATE_CAPTURE",
          action_type: "REFUND_AND_GL_REVERSAL_PROPOSAL",
          action_amount_vnd: -922807,
          modifies_books: true,
          requires_dual_approval: true,
          accountable_owner: "finance",
          summary: "Hoàn tiền trùng lặp",
          evidence_pack: order,
          status: "APPROVED",
          maker_name: "Lan Maker",
          maker_note: "",
          maker_at: "2026-12-14T10:05:00Z",
          checker_name: body.approver_name,
          checker_note: "",
          checker_at: "2026-12-14T10:06:00Z",
          created_at: "2026-12-14T10:00:00Z",
          execution_mode: "PROPOSAL_ONLY",
        });
      }
      return jsonResponse({ detail: "Not found" }, 404);
    });

    let checkerAttempt = false;

    render(
      <ApprovalModal
        order={order}
        merchantId="MCH-018"
        isOpen={true}
        onClose={vi.fn()}
        onUpdated={vi.fn()}
      />
    );

    expect(screen.getByText(/L2|Maker-Checker/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Tạo đề xuất/i }));

    await waitFor(() => {
      expect(screen.getByText("PENDING_L2_MAKER")).toBeInTheDocument();
    });

    // Maker approves
    const input = screen.getByLabelText(/Maker|Checker|Người/i);
    fireEvent.change(input, { target: { value: "Lan Maker" } });
    fireEvent.click(screen.getByRole("button", { name: /Phê duyệt/i }));

    await waitFor(() => {
      expect(screen.getByText("PENDING_L2_CHECKER")).toBeInTheDocument();
    });

    // Same-user Checker rejected with 403
    fireEvent.change(input, { target: { value: "Lan Maker" } });
    fireEvent.click(screen.getByRole("button", { name: /Phê duyệt/i }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(
        /Segregation of duties|403/i
      );
    });

    // Distinct Checker succeeds
    fireEvent.change(input, { target: { value: "Hung Checker" } });
    fireEvent.click(screen.getByRole("button", { name: /Phê duyệt/i }));

    await waitFor(() => {
      expect(screen.getByText("APPROVED")).toBeInTheDocument();
    });
  });
});

describe("Slice 5: ConsentModal", () => {
  it("shows locked state on 403 Consent Required, then unlocks verified revenue summary after grantConsent", async () => {
    const onGranted = vi.fn();
    let granted = false;

    vi.spyOn(globalThis, "fetch").mockImplementation(async (url, init) => {
      const u = String(url);
      if (u.endsWith("/financing-readiness")) {
        if (!granted) {
          return jsonResponse(
            {
              detail:
                "Consent Required: merchant must grant explicit PDPL consent before accessing financing-readiness data.",
            },
            403
          );
        }
        return jsonResponse({
          merchant_id: "MCH-036",
          business_type: "F&B",
          size_band: "MEDIUM",
          consent: {
            consent_id: "CNS-ABC123",
            scope: "financing_readiness",
            granted_by: "Nguyen Chu Ho",
            granted_at: "2026-12-14T10:00:00Z",
            status: "GRANTED",
          },
          verified_revenue_metrics: {
            total_orders: 60,
            match_rate_pct: 85.0,
            verified_gmv_vnd: 48500000,
            verified_contractual_net_vnd: 44800000,
            verified_settled_vnd: 43100000,
            effective_fee_pct: 5.08,
            avg_settlement_speed_bd: 2.3,
            open_exposure_vnd: 777193,
            non_sales_credits_excluded_vnd: 15000000,
          },
          pii_included: false,
        });
      }
      if (u.endsWith("/consent") && init?.method === "POST") {
        granted = true;
        return jsonResponse({
          consent_id: "CNS-ABC123",
          merchant_id: "MCH-036",
          scope: "financing_readiness",
          granted_by: "Nguyen Chu Ho",
          granted_at: "2026-12-14T10:00:00Z",
          status: "GRANTED",
        });
      }
      return jsonResponse({ detail: "Not found" }, 404);
    });

    render(
      <ConsentModal
        isOpen={true}
        inline={true}
        merchantId="MCH-036"
        onClose={vi.fn()}
        onConsentGranted={onGranted}
      />
    );

    await waitFor(() => {
      expect(screen.getAllByText(/Consent Required/i).length).toBeGreaterThanOrEqual(1);
    });
    expect(screen.getAllByText(/không kèm PII|zero-PII|0 PII/i).length).toBeGreaterThanOrEqual(1);

    const submitBtn = screen.getByRole("button", { name: /Cấp quyền đồng ý/i });
    expect(submitBtn).toBeDisabled();

    fireEvent.click(screen.getByRole("checkbox"));
    fireEvent.change(screen.getByLabelText(/Người xác nhận/i), {
      target: { value: "Nguyen Chu Ho" },
    });
    expect(submitBtn).toBeEnabled();

    fireEvent.click(submitBtn);

    await waitFor(() => {
      expect(screen.getByText("CNS-ABC123")).toBeInTheDocument();
    });
    expect(screen.getByText(/48\.500\.000/)).toBeInTheDocument();
    expect(screen.getByText(/44\.800\.000/)).toBeInTheDocument();
    expect(onGranted).toHaveBeenCalled();
  });
});
