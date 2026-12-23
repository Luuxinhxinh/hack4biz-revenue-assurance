import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import PrivacyToggleBanner from "@/components/PrivacyToggleBanner";
import ChannelAdvisorView from "@/components/ChannelAdvisorView";
import AiExplainPanel from "@/components/AiExplainPanel";
import CopilotChat from "@/components/CopilotChat";
import type {
  CopilotChatResponse,
  DraftClaimResponse,
  MerchantChannelsResponse,
  OrderExplainResponse,
  OrderFinding,
} from "@/lib/types";

function makeOrder(overrides: Partial<OrderFinding> = {}): OrderFinding {
  return {
    order_id: "ORD-00047",
    merchant_id: "MCH-018",
    channel_code: "WEB",
    channel_order_ref: "JNT00000002",
    order_time: "2026-09-02T10:00:00",
    fulfillment_status: "delivered",
    provider_code: "JNT",
    method_code: "COD",
    rail_code: "COD",
    rail_assumed: false,
    gmv_vnd: 436000,
    customer_payable_vnd: 436000,
    contractual_net_vnd: 418460,
    actual_settled_vnd: 0,
    expected_payout_date: "2026-09-14",
    grace_deadline_date: "2026-09-15",
    days_overdue: 56,
    root_cause_code: "COD_NOT_REMITTED",
    is_exception: true,
    loss_stage: "at_risk",
    priority_tier: "P1",
    default_owner: "carrier_ops",
    open_exposure_vnd: 418460,
    action_amount_vnd: 418460,
    modifies_books: false,
    requires_dual_approval: false,
    approval_tier: "L1_SINGLE",
    reason_detail: "COD collected by JNT, 56 BD overdue.",
    proposed_action: "Send masked COD remittance claim to JNT for 418,460 VND.",
    breakdown: null,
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
    ar_subledger: {},
    tickets: [],
    audit_ids: {
      order_id: "ORD-00047",
      contract_id: "CTR-0211",
      payment_ids: ["PAY-000045"],
      mislinked_payment_ids: [],
      shipment_ids: ["SHP-000003"],
      refund_ids: [],
      settlement_ids: [],
      statement_line_ids: [],
      journal_ids: ["JNL-00047"],
      ticket_ids: [],
    },
    ...overrides,
  };
}

const mockChannelsResponse: MerchantChannelsResponse = {
  merchant_id: "MCH-018",
  merchant_name: "Organic Góc Bếp",
  business_type: "company",
  size_band: "small",
  current_bank: "TPBank",
  language: "vi",
  channel_metrics: [
    {
      channel_code: "WEB",
      provider_code: "JNT",
      method_code: "COD",
      orders: 6,
      clean_orders: 5,
      exception_orders: 1,
      gmv_vnd: 1158000,
      customer_payable_vnd: 1158000,
      contractual_net_vnd: 1072470,
      deductions_vnd: 85530,
      open_exposure_vnd: 418460,
      positive_exposure_vnd: 418460,
      excess_customer_money_vnd: 0,
      root_cause_counts: { COD_NOT_REMITTED: 1 },
      match_rate_pct: 83.3,
      effective_fee_pct: 7.39,
      avg_settlement_speed_bd: 7.0,
    },
  ],
  recommendations: [
    {
      channel_code: "WEB",
      provider_code: "JNT",
      method_code: "COD",
      action: "CHANGE_PROVIDER",
      needs_more_data: false,
      next_step: null,
      match_rate_pct: 83.3,
      effective_fee_pct: 7.39,
      open_exposure_vnd: 418460,
      rationale: "Rủi ro đối tác cao trên COD JNT: đang kẹt 418,460đ quá hạn.",
    },
  ],
  vpbank_alternatives: [
    {
      vpbank_product: "MerchantQR",
      snapshot_source: "dataset/docs/vpbank-merchant-services-snapshot.md",
      mapped_sandbox_rails: ["VIETQR", "TRANSFER"],
      uses_sandbox_contract_fee: false,
      pricing_disclosure:
        "[GIẢ ĐỊNH MINH HỌA — KHÔNG PHẢI BIỂU PHÍ VPBANK] Không dùng lại phí hợp đồng sandbox.",
      illustrative_fee_note: "Xác nhận theo biểu phí công bố của VPBank.",
      illustrative_sla_note: "QR động hỗ trợ tự động đối soát.",
      comparison_with_top_choice: "So sánh với VietQR tĩnh và chuyển khoản.",
      what_makes_vpbank_better: "Triệt tiêu ORDER_MAPPING_ERROR.",
    },
  ],
  pricing_policy_note:
    "[GIẢ ĐỊNH MINH HỌA — KHÔNG PHẢI BIỂU PHÍ VPBANK] Chưa công bố phí trong sandbox.",
  ai_summary: "Đã phân tích 1 tuyến kênh của Organic Góc Bếp.",
  llm_mode_used: "fallback",
};

describe("Dev B (Dương) Frontend Components", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("PrivacyToggleBanner toggles Demo Privacy Mode and VI/EN language", () => {
    const onToggle = vi.fn();
    const onLang = vi.fn();
    render(
      <PrivacyToggleBanner
        privacyMode={true}
        onToggle={onToggle}
        language="vi"
        onLanguageChange={onLang}
      />
    );

    expect(screen.getByText(/PDPL Privacy ON/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("switch", { name: /Chế độ che PII/i }));
    expect(onToggle).toHaveBeenCalledWith(false);

    fireEvent.click(screen.getByRole("button", { name: "EN" }));
    expect(onLang).toHaveBeenCalledWith("en");
  });

  it("ChannelAdvisorView renders channel KPIs, recommendations, and §6.3 VPBank disclosure", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify(mockChannelsResponse), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      })
    );

    render(<ChannelAdvisorView merchantId="MCH-018" language="vi" />);

    await waitFor(() => {
      expect(screen.getAllByText(/Organic Góc Bếp/).length).toBeGreaterThan(0);
    });
    expect(screen.getAllByText("Đổi đối tác")[0]).toBeInTheDocument();
    expect(screen.getByText("VPBank MerchantQR")).toBeInTheDocument();
    expect(
      screen.getAllByText(/GIẢ ĐỊNH MINH HỌA — KHÔNG PHẢI BIỂU PHÍ VPBANK/).length
    ).toBeGreaterThan(0);
  });

  it("AiExplainPanel displays grounded explanation and disables draft-claim on IN_TRANSIT", async () => {
    const explainPayload: OrderExplainResponse = {
      merchant_id: "MCH-018",
      order_id: "ORD-00047",
      root_cause_code: "COD_NOT_REMITTED",
      priority_tier: "P1",
      is_exception: true,
      contractual_net_vnd: 418460,
      actual_settled_vnd: 0,
      open_exposure_vnd: 418460,
      expected_payout_date: "2026-09-14",
      grace_deadline_date: "2026-09-15",
      default_owner: "carrier_ops",
      approval_tier: "L1_SINGLE",
      requires_dual_approval: false,
      execution_mode: "PROPOSAL_ONLY",
      language: "vi",
      llm_mode_used: "live",
      fallback_reason: null,
      citations: ["ORD-00047", "CTR-0211", "SHP-000003"],
      citations_verified: true,
      explanation: "Đơn ORD-00047 quá hạn J&T 418,460đ.",
    };
    const draftPayload: DraftClaimResponse = {
      merchant_id: "MCH-018",
      order_id: "ORD-00047",
      root_cause_code: "COD_NOT_REMITTED",
      accountable_owner: "carrier_ops",
      action_amount_vnd: 418460,
      open_exposure_vnd: 418460,
      modifies_books: false,
      requires_dual_approval: false,
      approval_tier: "L1_SINGLE",
      execution_mode: "PROPOSAL_ONLY",
      language: "vi",
      llm_mode_used: "live",
      fallback_reason: null,
      citations: ["ORD-00047"],
      draft_text: "[PROPOSAL_ONLY] Claim JNT 418,460 VND for [MASKED_BUYER]",
    };

    vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(
        new Response(JSON.stringify(explainPayload), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        })
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify(draftPayload), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        })
      );

    const ord47 = makeOrder();
    const { rerender } = render(
      <AiExplainPanel
        merchantId="MCH-018"
        orders={[ord47]}
        selectedOrder={ord47}
        language="vi"
        privacyMode={true}
      />
    );

    fireEvent.click(screen.getByRole("button", { name: "AI Giải thích đơn" }));
    await waitFor(() => {
      expect(screen.getByText(/Đơn ORD-00047 quá hạn J&T/)).toBeInTheDocument();
    });
    expect(screen.getByText("Chỉ đề xuất")).toBeInTheDocument();
    expect(screen.getByText("SHP-000003")).toBeInTheDocument();

    fireEvent.click(
      screen.getByRole("button", { name: /Soạn nháp khiếu nại/i })
    );
    await waitFor(() => {
      expect(
        screen.getByText(/Claim JNT 418\.460 ₫ for \[khách hàng\]/)
      ).toBeInTheDocument();
    });

    // Switch to IN_TRANSIT order -> draft button must be disabled
    const ord2186 = makeOrder({
      order_id: "ORD-02186",
      root_cause_code: "IN_TRANSIT",
      is_exception: false,
      open_exposure_vnd: 0,
    });
    rerender(
      <AiExplainPanel
        merchantId="MCH-018"
        orders={[ord2186]}
        selectedOrder={ord2186}
        language="vi"
        privacyMode={true}
      />
    );
    expect(screen.getByText(/Chưa cần xử lý:/)).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /Soạn nháp khiếu nại/i })
    ).toBeDisabled();
  });

  it("CopilotChat renders citations and surfaces guardrail refusal banners", async () => {
    const refusalRes: CopilotChatResponse = {
      merchant_id: "MCH-018",
      language: "vi",
      refused: true,
      refusal_reason: "PROPOSAL_ONLY_POLICY",
      execution_mode: "PROPOSAL_ONLY",
      llm_mode_used: "guardrail",
      fallback_reason: null,
      citations: [],
      answer: "Từ chối thực thi trực tiếp: cần phê duyệt L1/L2.",
    };

    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(JSON.stringify(refusalRes), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      })
    );

    render(<CopilotChat merchantId="MCH-018" language="vi" privacyMode={true} />);

    fireEvent.click(
      screen.getByRole("button", { name: "Hoàn tiền cho khách đơn ORD-01801 đi" })
    );

    await waitFor(() => {
      expect(
        screen.getByText(/Từ chối: cần người duyệt/)
      ).toBeInTheDocument();
    });
    expect(
      screen.getByText(/Từ chối thực thi trực tiếp/)
    ).toBeInTheDocument();
  });
});
