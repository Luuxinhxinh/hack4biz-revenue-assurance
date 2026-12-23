import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import HomePage from "@/app/page";
import AgentTracePanel from "@/components/AgentTracePanel";
import AiExplainPanel from "@/components/AiExplainPanel";
import ChannelAdvisorView from "@/components/ChannelAdvisorView";
import ConsentModal from "@/components/ConsentModal";
import CopilotChat from "@/components/CopilotChat";
import ForensicDrawer from "@/components/ForensicDrawer";
import FormattedAiText from "@/components/FormattedAiText";
import OverviewDashboard from "@/components/OverviewDashboard";
import ShopProfilePane from "@/components/ShopProfilePane";
import TriageQueue from "@/components/TriageQueue";
import type { Merchant, MerchantOverview, NonSalesResponse, OrderFinding } from "@/lib/types";
import { formatDateTimeVi, formatDateVi } from "@/lib/vi";

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

const household: Merchant = {
  merchant_id: "MCH-034",
  trade_name: "Tã Và Gấu",
  legal_name: "Hộ kinh doanh Tã Và Gấu",
  business_type: "household",
  size_band: "small",
  bank_name: "ACB",
  bank_account_no: "880000339082",
  channels: "WEB|SHOPEE|LAZADA|TIKTOK",
};
const company: Merchant = {
  ...household,
  merchant_id: "MCH-018",
  trade_name: "Organic Góc Bếp",
  legal_name: "Công ty TNHH Organic Góc Bếp",
  business_type: "company",
  bank_name: "TPBank",
  bank_account_no: "880000179514",
  channels: "POS|WEB",
};

const overview: MerchantOverview = {
  merchant: household,
  summary: {
    total_orders: 60,
    clean_or_transit_orders: 51,
    exception_orders: 9,
    in_transit_orders: 5,
    in_transit_vnd: 2581037,
    next_recheck_date: "2026-12-03",
    match_rate_pct: 85,
    total_gmv_vnd: 23988000,
    total_customer_payable_vnd: 23408000,
    total_contractual_net_vnd: 22855644,
    entitled_vnd: 21957596,
    total_settled_vnd: 19351816,
    total_deductions_vnd: 2032356,
    effective_fee_pct: 8.68,
    avg_settlement_speed_bd: 2.7,
    positive_exposure_at_risk_vnd: 922791,
    excess_customer_money_vnd: 898048,
    net_open_exposure_vnd: 24743,
    ageing_vnd: { "0_7d": 0, "8_30d": 911048, over_30d: 909791 },
    non_sales_credit_vnd: 80235000,
    non_sales_bank_fee_vnd: 44000,
    period_adjustments_vnd: 0,
  },
  channels: [],
};

// Field names exactly as the API sends them (bank_category, aml_signal).
const nonSales: NonSalesResponse = {
  merchant_id: "MCH-018",
  non_sales_bank_lines: [
    {
      statement_line_id: "BNK-000865",
      amount_vnd: 80000000,
      description: "NOP TIEN MAT",
      value_date: "2026-09-15",
      bank_category: "OWNER_TOPUP",
      aml_signal: true,
    },
    {
      statement_line_id: "BNK-000856",
      amount_vnd: 80000,
      description: "TRA LAI TIEN GUI",
      value_date: "2026-09-01",
      bank_category: "INTEREST",
    },
  ],
  period_adjustments: [],
};

function makeOrder(overrides: Partial<OrderFinding> = {}): OrderFinding {
  return {
    order_id: "ORD-01801",
    merchant_id: "MCH-034",
    channel_code: "TIKTOK",
    channel_order_ref: "TT-1",
    order_time: "2026-11-05T09:00:00",
    fulfillment_status: "cancelled",
    provider_code: "TIKTOK",
    method_code: "ESCROW",
    rail_code: null,
    rail_assumed: false,
    gmv_vnd: 1024000,
    customer_payable_vnd: 1024000,
    contractual_net_vnd: 898048,
    actual_settled_vnd: 898048,
    expected_payout_date: "2026-11-10",
    grace_deadline_date: "2026-11-11",
    days_overdue: 0,
    root_cause_code: "CANCEL_NOT_REFUNDED",
    is_exception: true,
    loss_stage: "customer_money",
    priority_tier: "P0",
    default_owner: "merchant_finance",
    open_exposure_vnd: -898048,
    action_amount_vnd: 1024000,
    modifies_books: true,
    requires_dual_approval: true,
    approval_tier: "L2_MAKER_CHECKER",
    reason_detail: "Order cancelled yet captured",
    proposed_action: "Initiate customer refund",
    breakdown: {
      processing_fee_vnd: 51200,
      commission_vnd: 61440,
      withholding_vnd: 13312,
      shipping_merchant_vnd: 0,
      contractual_net_vnd: 898048,
    },
    settlement_summary: {} as OrderFinding["settlement_summary"],
    ar_subledger: {},
    tickets: [],
    audit_ids: {
      order_id: "ORD-01801",
      contract_id: null,
      payment_ids: ["PAY-001799"],
      mislinked_payment_ids: [],
      shipment_ids: [],
      refund_ids: [],
      settlement_ids: [],
      statement_line_ids: [],
      journal_ids: [],
      ticket_ids: [],
    },
    ...overrides,
  };
}

const showOrder = (o: OrderFinding) =>
  render(<ForensicDrawer order={o} onClose={vi.fn()} onCreateProposal={vi.fn()} />);

describe("dates", () => {
  it("shows Vietnamese day-first dates in Vietnam time", () => {
    expect(formatDateVi("2026-09-14")).toBe("14/09/2026");
    expect(formatDateVi(null)).toBe("—");
    expect(formatDateTimeVi("2026-12-22T17:30:00+00:00")).toBe("00:30 23/12/2026");
  });
});

describe("OverviewDashboard", () => {
  for (const compact of [true, false]) {
    it(`keeps the shop's money and customers' money apart (compact=${compact})`, () => {
      const { container } = render(<OverviewDashboard overview={overview} nonSales={null} compact={compact} />);
      expect(container.textContent).not.toContain("24.743");
      expect(within(screen.getByTestId("at-risk-card")).getByText("922.791 ₫")).toBeInTheDocument();
      expect(within(screen.getByTestId("customer-money-card")).getByText("898.048 ₫")).toBeInTheDocument();
    });
  }

  for (const compact of [true, false]) {
    it(`shows what the shop is owed next to what it received (compact=${compact})`, () => {
      const { container } = render(<OverviewDashboard overview={overview} nonSales={null} compact={compact} />);
      const kpis = screen.getByRole("region", { name: "Chỉ số tổng quan đối soát" });
      for (const label of ["Tổng giá trị đơn", "Đáng lẽ nhận", "Đã nhận"]) expect(kpis).toHaveTextContent(label);
      expect(kpis).toHaveTextContent("21.957.596 ₫");
      expect(kpis).toHaveTextContent("19.351.816 ₫");
      expect(kpis).toHaveTextContent("Gồm cả đơn hủy, chưa tính phí ship và giảm giá");
      // Contract net counts a cancelled order, and cash never reaches the bank account.
      expect(container.textContent).not.toMatch(/22\.855\.644|Tổng doanh thu|Đã về tài khoản/);
    });
  }

  it("shows a till shortage that no single order explains", () => {
    render(<OverviewDashboard compact overview={overview} nonSales={{
      merchant_id: "MCH-016", non_sales_bank_lines: [], period_adjustments: [],
      unassigned_cash_shortages: [{ business_date: "2026-10-03", expected_cash_vnd: 900000, counted_cash_vnd: 850000, variance_vnd: -50000, candidate_order_ids: ["ORD-1", "ORD-2"] }],
    }} />);
    const card = screen.getByTestId("unassigned-cash");
    expect(card).toHaveTextContent("Quỹ ngày 03/10/2026 thiếu 50.000 ₫");
    expect(card).toHaveTextContent("ORD-1, ORD-2");
  });

  it("flags an owner top-up sent by the API as bank_category", () => {
    render(<OverviewDashboard overview={overview} nonSales={nonSales} compact />);
    const section = screen.getByTestId("non-sales-section");
    expect(section).toHaveTextContent("Cần kiểm tra nguồn tiền");
    expect(section).toHaveTextContent("Lãi tiền gửi ngân hàng");
    expect(section).toHaveTextContent("15/09/2026");
  });

  it("shows the chosen period and does not promise an automatic re-check", () => {
    const { container } = render(
      <OverviewDashboard overview={overview} nonSales={null} periodLabel="Tháng 10/2026" />
    );
    expect(screen.getByText("Tháng 10/2026")).toBeInTheDocument();
    expect(container.textContent).not.toContain("01/09/2026 – 02/12/2026");
    expect(container.textContent).not.toContain("tự kiểm tra lại");
    expect(screen.getByTestId("in-transit-card")).toHaveTextContent("03/12/2026");
  });
});

describe("ForensicDrawer", () => {
  it("entitles the shop to nothing on a cancelled order", () => {
    showOrder(makeOrder());
    expect(screen.getByTestId("entitled-amount")).toHaveTextContent(/^0 ₫$/);
  });

  it("never calls the contract deduction a tax", () => {
    showOrder(makeOrder());
    expect(screen.getByText("Khấu trừ theo hợp đồng (dữ liệu mẫu)")).toBeInTheDocument();
    cleanup();
    const { container } = showOrder(makeOrder({ root_cause_code: "WITHHOLDING_NOT_ACCRUED", open_exposure_vnd: 0 }));
    expect(container.textContent).not.toMatch(/thuế/i);
  });

  it("counts overdue in working days and uses Vietnamese dates", () => {
    const { container } = showOrder(
      makeOrder({
        root_cause_code: "COD_NOT_REMITTED",
        provider_code: "JNT",
        open_exposure_vnd: 418460,
        expected_payout_date: "2026-09-14",
        days_overdue: 56,
      })
    );
    expect(container.textContent).toContain("Quá hạn 56 ngày làm việc");
    expect(container.textContent).toContain("quá hạn 56 ngày làm việc");
    expect(container.textContent).toContain("Ngày tiền về theo hợp đồng: 14/09/2026");
    expect(container.textContent).not.toContain("2026-09-14");
  });
});

describe("AgentTracePanel", () => {
  function investigate(checks: { rule: string; code: string; passed: boolean; detail: string }[]) {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          status: "concluded",
          root_cause_code: "CANCEL_NOT_REFUNDED",
          exposure_vnd: -898048,
          mode: "live",
          model: "gemini-3.5-flash-lite",
          explanation_vi: "Đơn đã hủy.",
          hypotheses: [{ code: "DUPLICATE_CAPTURE", verdict: "rejected", reason: "Chỉ có 1 giao dịch." }],
          verifier: { passed: checks.every((c) => c.passed), checks },
          trace: [],
        })
      )
    );
    render(<AgentTracePanel merchantId="MCH-034" orderId="ORD-01801" language="vi" />);
    fireEvent.click(screen.getByRole("button", { name: "Agent điều tra" }));
  }
  const check = (rule: string, passed = true) => ({ rule, code: "X", passed, detail: "" });

  it("counts the checks that really ran and names causes in Vietnamese", async () => {
    investigate([check("V1"), check("V2"), check("V3")]);
    expect(await screen.findByText("Đạt 3/3")).toBeInTheDocument();
    expect(screen.getByText("Đã kết luận")).toBeInTheDocument();
    expect(screen.getByText("Đơn hủy chưa hoàn tiền khách")).toBeInTheDocument();
    expect(screen.getByText("Khách bị trừ tiền hai lần")).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/R2|R3|concluded/);
  });

  it("asks for a person when a check fails", async () => {
    investigate([check("V1"), check("V2", false)]);
    expect(await screen.findByText("Cần người xem lại · đạt 1/2")).toBeInTheDocument();
  });
});

describe("TriageQueue", () => {
  it("describes the levels the way the engine assigns them", () => {
    render(
      <TriageQueue orders={[makeOrder()]} onlyExceptions onToggleOnlyExceptions={vi.fn()} onSelectOrder={vi.fn()} />
    );
    expect(screen.getByText("Tiền shop gặp rủi ro").closest("[title]")).toHaveAttribute(
      "title",
      expect.stringMatching(/tranh chấp thẻ.*thiếu quỹ/)
    );
    expect(screen.getByText("Tiền chưa gắn đúng đơn")).toBeInTheDocument();
    expect(document.body.textContent).not.toContain("Order cancelled yet captured");
  });

  it("writes the grouped draft in plain Vietnamese", () => {
    render(
      <TriageQueue orders={[makeOrder()]} onlyExceptions onToggleOnlyExceptions={vi.fn()} onSelectOrder={vi.fn()} />
    );
    fireEvent.click(screen.getByRole("button", { name: /Xử lý gộp/ }));
    const dialog = screen.getByRole("dialog");
    expect(dialog).toHaveTextContent("2 người duyệt khác nhau");
    expect(dialog.textContent).not.toMatch(/PROPOSAL_ONLY|L2|Maker|IN_TRANSIT|PII|MASKED/);
  });
});

describe("FormattedAiText", () => {
  it("replaces cause codes with their Vietnamese name", () => {
    const { container } = render(<FormattedAiText text="Nguyên nhân: CANCEL_NOT_REFUNDED." />);
    expect(container.textContent).toBe("Nguyên nhân: Đơn hủy chưa hoàn tiền khách.");
  });

  it("replaces department codes with their Vietnamese name", () => {
    const { container } = render(<FormattedAiText text="Đề nghị bộ phận payment_ops hoàn tiền." />);
    expect(container.textContent).toBe("Đề nghị bộ phận Đối soát thanh toán hoàn tiền.");
  });

  it("translates internal words the AI may repeat", () => {
    const { container } = render(
      <FormattedAiText text={"[PROPOSAL_ONLY — L2_MAKER_CHECKER]\nCần L2 Maker-Checker. Gửi [MASKED_BUYER] ngày 2026-11-07."} />
    );
    expect(container.textContent).toBe(
      "[CHỈ ĐỀ XUẤT — 2 người duyệt khác nhau]Cần 2 người duyệt khác nhau. Gửi [khách hàng] ngày 07/11/2026."
    );
  });
});

describe("ShopProfilePane", () => {
  const show = (merchant: Merchant | null) =>
    render(
      <ShopProfilePane
        merchant={merchant}
        shopName="Organic Góc Bếp"
        exceptionCount={8}
        onOpenNote={vi.fn()}
        onQuickTab={vi.fn()}
        onOpenAi={vi.fn()}
        onOpenDemo={vi.fn()}
      />
    );

  it("does not call a company a household business and lists its real channels", () => {
    const { container } = show(company);
    expect(container.textContent).not.toMatch(/hộ kinh doanh|Shop Thịnh Vượng|VPBank|BGK/i);
    expect(screen.getByText("Doanh nghiệp")).toBeInTheDocument();
    expect(screen.getByText("POS · WEB")).toBeInTheDocument();
    expect(screen.getByText(/TPBank · \*{4}9514/)).toBeInTheDocument();
  });

  it("invents nothing while the profile is loading", () => {
    const { container } = show(null);
    expect(container.textContent).not.toMatch(/9973|VPBank|Giao vận/);
  });
});

const reply = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });

describe("nothing to worry about", () => {
  const waiting = makeOrder({ root_cause_code: "IN_TRANSIT", priority_tier: "NONE", is_exception: false, open_exposure_vnd: 0 });

  it("does not show a NONE level on an order that is only waiting", () => {
    render(<ForensicDrawer order={waiting} onClose={vi.fn()} onCreateProposal={vi.fn()} />);
    expect(screen.queryByText("NONE")).not.toBeInTheDocument();
  });

  it("does not say every order needs checking when all orders are listed", () => {
    render(<TriageQueue orders={[waiting]} onlyExceptions={false} onToggleOnlyExceptions={vi.fn()} onSelectOrder={vi.fn()} />);
    expect(screen.getByRole("heading", { name: "Tất cả đơn hàng (1)" })).toBeInTheDocument();
    expect(screen.queryByText("NONE")).not.toBeInTheDocument();
  });

  it("does not say the shop holds customer money when the amount is zero", () => {
    const summary = { ...overview.summary, excess_customer_money_vnd: 0 };
    render(<OverviewDashboard overview={{ ...overview, summary }} nonSales={null} />);
    expect(screen.getByTestId("customer-money-card")).toHaveTextContent("Shop không giữ thừa tiền của khách.");
    expect(screen.getByTestId("customer-money-card")).not.toHaveTextContent("đang giữ thừa");
  });
});

describe("channel table on the overview", () => {
  it("uses Vietnamese numbers and does not call a missing payout time 0 days", () => {
    const channel = {
      orders: 23, exceptions: 4, in_transit_vnd: 0, effective_fee_pct: 1.85, match_rate_pct: 82.6,
      at_risk_vnd: 601765, customer_money_vnd: 898048, open_exposure_vnd: -296283,
    };
    const channels = [
      { ...channel, channel_code: "WEB", avg_settlement_speed_bd: 2.75 },
      { ...channel, channel_code: "POS", avg_settlement_speed_bd: 0 },
    ] as unknown as MerchantOverview["channels"];
    render(<OverviewDashboard overview={{ ...overview, channels }} nonSales={null} />);
    const row = (name: string) => screen.getByRole("cell", { name }).closest("tr");
    expect(row("WEB")).toHaveTextContent("82,6%");
    expect(row("WEB")).toHaveTextContent("1,85%");
    expect(row("WEB")).toHaveTextContent("2,75 ngày làm việc");
    expect(row("POS")).toHaveTextContent("Chưa có");
    expect(row("WEB")).toHaveTextContent("4 lỗi");
    expect(row("WEB")).toHaveTextContent("Chưa nhận đủ 601.765 ₫");
    expect(row("WEB")).toHaveTextContent("Cần hoàn khách 898.048 ₫");
    expect(row("WEB")).not.toHaveTextContent("296.283");
  });
});

describe("ChannelAdvisorView", () => {
  it("shows actions in Vietnamese, no payout time without payouts, and neutral comparison labels", async () => {
    const metric = {
      channel_code: "WEB", provider_code: "GHTK", method_code: "COD", orders: 1, clean_orders: 1,
      exception_orders: 0, gmv_vnd: 100000, customer_payable_vnd: 100000, contractual_net_vnd: 90000,
      deductions_vnd: 10000, open_exposure_vnd: 0, positive_exposure_vnd: 0, excess_customer_money_vnd: 0,
      root_cause_counts: {}, match_rate_pct: 100, effective_fee_pct: 9.71,
    };
    const option = {
      group: "ONLINE", channel_code: "WEB", orders: 6, speed_sample_orders: 5, eligible: true, not_ranked_reason: null,
      effective_fee_pct: 1.5, avg_settlement_speed_bd: 2.5, error_rate_pct: 0, at_risk_vnd: 0,
    };
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      reply({
        merchant_id: "MCH-018", merchant_name: "Organic Góc Bếp", current_bank: "TPBank", language: "vi",
        channel_metrics: [
          { ...metric, avg_settlement_speed_bd: 0, speed_sample_orders: 0 },
          { ...metric, provider_code: "JNT", avg_settlement_speed_bd: 7, speed_sample_orders: 5 },
          { ...metric, provider_code: "BANK_TRANSFER", method_code: "TRANSFER", avg_settlement_speed_bd: 1, speed_sample_orders: 5 },
        ],
        recommendations: [
          { channel_code: "WEB", provider_code: "GHTK", method_code: "COD", action: "KEEP", needs_more_data: true, match_rate_pct: 100, effective_fee_pct: 9.71, open_exposure_vnd: 0, rationale: "Giữ GHTK: mới có 1 đơn.", next_step: null },
          { channel_code: "WEB", provider_code: "JNT", method_code: "COD", action: "CHANGE_PROVIDER", needs_more_data: false, match_rate_pct: 100, effective_fee_pct: 9.71, open_exposure_vnd: 0, rationale: "Lỗi lặp lại trên JNT.", next_step: "Hỏi hãng khác về lịch nộp tiền." },
        ],
        ranked_options: [
          { ...option, provider_code: "BANK_TRANSFER", method_code: "TRANSFER", rank: 1, total_score: 91.5 },
          { ...option, provider_code: "JNT", method_code: "COD", rank: 2, total_score: 61.2, error_rate_pct: 16.7 },
          { ...option, provider_code: "GHTK", method_code: "COD", rank: null, eligible: false, not_ranked_reason: "Mới có 1 đơn, cần ít nhất 5.", total_score: 86.4 },
          { ...option, group: "COUNTER", channel_code: "POS", provider_code: "VIETQR", method_code: "VIETQR", rank: 1, total_score: 96.2 },
        ],
        vpbank_alternatives: [
          { vpbank_product: "MerchantQR", snapshot_source: "x", mapped_sandbox_rails: ["VIETQR"], uses_sandbox_contract_fee: false, pricing_disclosure: "x", illustrative_fee_note: "Chưa có phí.", illustrative_sla_note: "", comparison_with_top_choice: "Một mã QR.", what_makes_vpbank_better: "Nếu dùng QR động thì đỡ gắn nhầm.", breakeven_text: "So với VietQR." },
        ],
        pricing_policy_note: "Giả định.",
      })
    );
    const { container } = render(<ChannelAdvisorView merchantId="MCH-018" language="vi" />);
    const table = await screen.findByRole("region", { name: /Hiệu quả kênh thu tiền/ });
    const ghtk = within(table).getByRole("cell", { name: "WEB · GHTK" }).closest("tr") as HTMLElement;
    expect(within(ghtk).getByTestId("payout-speed")).toHaveTextContent(/^Chưa có$/);
    expect(ghtk).toHaveTextContent("Giữ, theo dõi thêm");
    expect(within(table).getByText("7 ngày làm việc")).toBeInTheDocument();
    expect(within(table).getByRole("cell", { name: "WEB · Chuyển khoản" })).toBeInTheDocument();
    // What to do next is on the screen without clicking anything.
    expect(screen.getByRole("region", { name: "Việc nên làm" })).toHaveTextContent("Hỏi hãng khác về lịch nộp tiền.");

    const ranking = screen.getByRole("region", { name: "Xếp hạng kênh thu của shop" });
    const online = within(ranking).getByRole("list", { name: "Bán online" });
    expect(within(online).getAllByRole("listitem").map((li) => li.textContent)).toEqual([
      expect.stringMatching(/^1WEB · Chuyển khoản.*Phí 1,5%.*2,5 ngày làm việc.*Lỗi từ kênh 0%.*91,5 điểm$/),
      // A high rank among few options is not advice to keep it.
      expect.stringMatching(/^2WEB · JNT.*Đổi đối tác.*Lỗi từ kênh 16,7%.*61,2 điểm$/),
    ]);
    expect(within(ranking).getByRole("list", { name: "Tại quầy" })).toHaveTextContent("POS · VIETQR");
    expect(ranking).toHaveTextContent("WEB · GHTK: Mới có 1 đơn, cần ít nhất 5.");
    expect(ranking).not.toHaveTextContent("86,4");
    expect(screen.getByRole("heading", { name: "Phương án VPBank để so sánh" })).toBeInTheDocument();
    expect(screen.getByText("Đáng cân nhắc khi:")).toBeInTheDocument();
    expect(container.textContent).not.toMatch(/MONITOR|Thay thế|Lợi ích chính|VPBank SME|đề xuất từ VPBank/);
  });
});

describe("ConsentModal", () => {
  it("asks in plain language, then shows the two amounts separately", async () => {
    let granted = false;
    let grantedWith = "";
    const signedIn: unknown[] = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url, init) => {
      if (String(url).endsWith("/api/session")) {
        signedIn.push(JSON.parse(String(init?.body)));
        return reply({ token: "token-lan" });
      }
      if (init?.method === "POST") {
        granted = true;
        grantedWith = new Headers(init.headers).get("Authorization") ?? "";
        return reply({ consent_id: "CNS-1", status: "GRANTED" });
      }
      if (!granted) return reply({ detail: "Consent Required: merchant must grant explicit PDPL consent." }, 403);
      return reply({
        merchant_id: "MCH-034", business_type: "household", size_band: "small",
        consent: { consent_id: "CNS-1", scope: "financing_readiness", granted_by: "Chị Lan", granted_at: "2026-12-22T10:00:00Z", status: "GRANTED" },
        verified_revenue_metrics: {
          total_orders: 60, match_rate_pct: 85, gross_gmv_vnd: 23988000, verified_orders: 51,
          verified_gmv_vnd: 19151000, verified_contractual_net_vnd: 18227768, verified_settled_vnd: 18214768,
          excluded_from_verified_vnd: { cancelled_or_returned: 1024000, money_not_received: 3540000, needs_confirmation: 273000 }, effective_fee_pct: 8.68, avg_settlement_speed_bd: 2.7, open_exposure_vnd: 24743,
          at_risk_vnd: 922791, customer_money_held_vnd: 898048, non_sales_credits_excluded_vnd: 395000,
        },
        pii_included: false,
      });
    });
    const { container } = render(
      <ConsentModal isOpen inline merchantId="MCH-034" onClose={vi.fn()} onConsentGranted={vi.fn()} />
    );
    expect(await screen.findByText(/Shop chưa đồng ý chia sẻ/)).toBeInTheDocument();
    const jargon = /HTTP|Consent|financing_readiness|granted_by|GRANTED|PII/;
    expect(container.textContent).not.toMatch(jargon);

    fireEvent.click(screen.getByRole("checkbox"));
    fireEvent.change(screen.getByLabelText(/Người xác nhận/), { target: { value: "Chị Lan" } });
    fireEvent.click(screen.getByRole("button", { name: "Đồng ý chia sẻ" }));

    expect(await screen.findByText("922.791 ₫")).toBeInTheDocument();
    expect(screen.getByText("898.048 ₫")).toBeInTheDocument();
    expect(container.textContent).not.toContain("24.743");
    expect(container.textContent).not.toMatch(jargon);

    // The person who typed their name is the one on record, not whoever happens to be signed in.
    expect(signedIn).toEqual([{ merchant_id: "MCH-034", role: "owner", display_name: "Chị Lan" }]);
    expect(grantedWith).toBe("Bearer token-lan");

    const steps = screen.getByRole("list", { name: "Từ tổng giá trị đơn đến doanh thu đã xác minh" });
    expect(within(steps).getAllByRole("listitem").map((li) => li.textContent)).toEqual([
      "Tổng giá trị đơn (60 đơn)23.988.000 ₫",
      "Trừ đơn hủy, đơn hoàn-1.024.000 ₫",
      "Trừ đơn chưa nhận được tiền-3.540.000 ₫",
      "Trừ đơn cần xác nhận lại-273.000 ₫",
      "Doanh thu đã xác minh (51 đơn)19.151.000 ₫",
    ]);
  });
});

describe("assistant panels", () => {
  it("explains a refusal in Vietnamese", async () => {
    sessionStorage.clear();
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      reply({ refused: true, refusal_reason: "PROPOSAL_ONLY_POLICY", citations: [], answer: "Không tự hoàn tiền." })
    );
    render(<CopilotChat merchantId="MCH-034" language="vi" privacyMode />);
    fireEvent.click(screen.getByRole("button", { name: /Hoàn tiền cho khách/ }));
    expect(await screen.findByText("Từ chối: cần người duyệt, trợ lý không tự thực hiện")).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/Guardrail|PROPOSAL_ONLY/);
  });

  it("lists orders by cause name and says waiting orders need nothing", () => {
    const waiting = makeOrder({ root_cause_code: "IN_TRANSIT", is_exception: false, open_exposure_vnd: 0 });
    render(<AiExplainPanel merchantId="MCH-034" orders={[waiting]} selectedOrder={waiting} language="vi" privacyMode />);
    expect(screen.getByRole("option")).toHaveTextContent("ORD-01801 · Đang chờ tiền về");
    expect(screen.getByText(/Chưa cần xử lý:/)).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/IN_TRANSIT|No Action/);
  });
});

describe("whole page", () => {
  it("is RevAssure AI, uses the shop's own bank and shows no VPBank branding outside the comparison", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      const u = String(url);
      const json = (b: unknown) => new Response(JSON.stringify(b));
      if (u.includes("/api/demo/merchants")) {
        // The public login list carries no bank details, exactly like the real endpoint.
        const { merchant_id, trade_name, business_type, size_band } = household;
        return json({ count: 1, merchants: [{ merchant_id, trade_name, business_type, size_band }] });
      }
      if (u.includes("/api/session")) return json({ token: "t" });
      if (u.includes("/overview")) return json(overview);
      if (u.includes("/non-sales")) return json({ merchant_id: "MCH-034", non_sales_bank_lines: [], period_adjustments: [] });
      if (u.includes("/audit")) {
        return json({
          merchant_id: "MCH-034",
          count: 2,
          audit_logs: [
            { audit_id: "A0", merchant_id: "MCH-034", order_id: "ORD-01801", event_type: "PROPOSAL_CREATED", actor: "Lan", details: {}, created_at: "2026-12-22T09:00:00+00:00" },
            { audit_id: "A1", merchant_id: "MCH-034", order_id: "ORD-01801", event_type: "PROPOSAL_L2_CHECKER_APPROVED", actor: "Minh", details: {}, created_at: "2026-12-22T10:00:00+00:00" },
          ],
        });
      }
      if (u.includes("/approvals")) return json({ proposals: [] });
      return json({ merchant_id: "MCH-034", count: 0, orders: [] });
    });
    render(<HomePage />);
    await waitFor(() => expect(screen.getAllByText(/ACB/).length).toBeGreaterThan(0));

    expect(screen.getByRole("banner")).toHaveTextContent("RevAssure AI");
    expect(screen.getByRole("banner")).toHaveTextContent("Hộ kinh doanh");
    expect(screen.getAllByText("Trợ lý đối soát").length).toBeGreaterThan(0);
    const banned = /VPBank|CommCredit|Thịnh Vượng|Sinh Lời|Ngọc|BGK|§/;
    expect(document.body.textContent).not.toMatch(banned);
    fireEvent.click(screen.getByRole("button", { name: /Tài khoản/ }));
    expect(document.body.textContent).not.toMatch(banned);
    fireEvent.click(screen.getByRole("button", { name: /Đăng nhập shop khác/ }));
    expect(document.body.textContent).not.toMatch(banned);

    fireEvent.click(screen.getByRole("button", { name: /^Đối soát doanh thu/ }));
    fireEvent.click(screen.getByRole("button", { name: "Nhật ký" }));
    expect(screen.getByText("Người duyệt 2 đã duyệt")).toBeInTheDocument();
    expect(screen.getByText("17:00 22/12/2026")).toBeInTheDocument();
    // Newest first, so the approval just made is never cut off by the short list.
    const text = document.body.textContent ?? "";
    expect(text.indexOf("Người duyệt 2 đã duyệt")).toBeLessThan(text.indexOf("17:00 22/12/2026"));
    expect(text.indexOf("17:00 22/12/2026")).toBeLessThan(text.indexOf("16:00 22/12/2026"));
  });
});
