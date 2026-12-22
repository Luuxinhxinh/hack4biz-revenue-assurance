export interface Merchant {
  merchant_id: string;
  legal_name?: string;
  trade_name?: string;
  business_type: string;
  size_band: string;
  industry_name?: string;
  city?: string;
  district?: string;
  bank_name?: string;
  bank_account_no?: string;
  channels?: string;
  [key: string]: unknown;
}

export interface MerchantListResponse {
  count: number;
  merchants: Merchant[];
}

export interface AgeingBuckets {
  "0_7d": number;
  "8_30d": number;
  over_30d: number;
}

export interface OverviewSummary {
  total_orders: number;
  clean_or_transit_orders: number;
  exception_orders: number;
  in_transit_orders?: number;
  in_transit_vnd?: number;
  next_recheck_date?: string | null;
  match_rate_pct: number;
  total_gmv_vnd: number;
  total_customer_payable_vnd: number;
  total_contractual_net_vnd: number;
  /** Received + on its way + not fully received - customers' money still held. */
  entitled_vnd: number;
  total_settled_vnd: number;
  total_deductions_vnd: number;
  effective_fee_pct: number;
  avg_settlement_speed_bd: number;
  positive_exposure_at_risk_vnd: number;
  excess_customer_money_vnd: number;
  net_open_exposure_vnd: number;
  ageing_vnd: AgeingBuckets;
  non_sales_credit_vnd: number;
  non_sales_bank_fee_vnd: number;
  period_adjustments_vnd: number;
}

export interface ChannelBreakdown {
  channel_code: string;
  orders: number;
  clean_orders: number;
  exceptions: number;
  gmv_vnd: number;
  customer_payable_vnd: number;
  contractual_net_vnd: number;
  deductions_vnd: number;
  open_exposure_vnd: number;
  match_rate_pct: number;
  effective_fee_pct: number;
  received_vnd?: number;
  at_risk_vnd?: number;
  customer_money_vnd?: number;
  in_transit_vnd?: number;
  avg_settlement_speed_bd?: number;
  ageing_vnd?: AgeingBuckets;
}

export interface MerchantOverview {
  merchant: Merchant;
  summary: OverviewSummary;
  channels: ChannelBreakdown[];
}

export interface ContractualBreakdown {
  contract_id?: string | null;
  rail_code?: string | null;
  processing_fee_vnd: number;
  commission_vnd: number;
  withholding_vnd: number;
  shipping_merchant_vnd: number;
  contractual_net_vnd: number;
  [key: string]: unknown;
}

export interface SettlementSummary {
  has_lines: boolean;
  net_settled_vnd: number;
  payment_fee_vnd: number;
  commission_vnd: number;
  withholding_vnd: number;
  refund_vnd: number;
  first_settlement_date: string | null;
  settlement_ids: string[];
  statement_line_ids: string[];
  [key: string]: unknown;
}

export interface ArSubledger {
  open_ar_vnd?: number;
  revenue_511_vnd?: number;
  cash_booked_vnd?: number;
  fee_booked_vnd?: number;
  commission_booked_vnd?: number;
  withholding_booked_vnd?: number;
  [key: string]: unknown;
}

export interface AuditIds {
  order_id: string;
  contract_id: string | null;
  payment_ids: string[];
  mislinked_payment_ids: string[];
  shipment_ids: string[];
  refund_ids: string[];
  settlement_ids: string[];
  statement_line_ids: string[];
  journal_ids: string[];
  ticket_ids: string[];
}

export interface SupportTicket {
  ticket_id: string;
  [key: string]: unknown;
}

export type PriorityTier = "P0" | "P1" | "P2" | "P3" | "NONE";
export type ApprovalTier = "NONE" | "L1_SINGLE" | "L2_MAKER_CHECKER";

/** One source record behind an order. Never holds buyer details. */
export interface SourceRecord {
  kind:
    | "ORDER"
    | "CONTRACT"
    | "PAYMENT"
    | "MISLINKED_PAYMENT"
    | "SHIPMENT"
    | "REFUND"
    | "PAYOUT"
    | "BANK_LINE"
    | "CASH_COUNT"
    | "JOURNAL"
    | "TICKET";
  record_id: string;
  amount_vnd: number | null;
  status: string | null;
  dates: Record<string, string | null>;
  provider_code?: string;
  fee_vnd?: number;
  fee_bps?: number;
  commission_bps?: number;
  withholding_bps?: number;
  fixed_fee_vnd?: number;
  sla_business_days?: number;
  cutoff_hour?: number;
  covers_many_orders?: boolean;
  expected_vnd?: number;
  counted_vnd?: number;
  lines?: {
    line_type?: string;
    amount_vnd?: number;
    account_code?: string;
    debit_vnd?: number;
    credit_vnd?: number;
  }[];
}

export interface OrderFinding {
  order_id: string;
  merchant_id: string;
  channel_code: string;
  channel_order_ref: string;
  order_time: string;
  fulfillment_status: string;
  provider_code: string | null;
  method_code: string | null;
  rail_code: string | null;
  rail_assumed: boolean;
  gmv_vnd: number;
  customer_payable_vnd: number;
  contractual_net_vnd: number | null;
  actual_settled_vnd: number;
  expected_payout_date: string | null;
  grace_deadline_date: string | null;
  days_overdue: number;
  root_cause_code: string;
  is_exception: boolean;
  loss_stage: string;
  priority_tier: PriorityTier;
  default_owner: string;
  open_exposure_vnd: number;
  action_amount_vnd: number;
  modifies_books: boolean;
  requires_dual_approval: boolean;
  approval_tier: ApprovalTier;
  reason_detail: string;
  proposed_action: string;
  breakdown: ContractualBreakdown | null;
  settlement_summary: SettlementSummary;
  ar_subledger: ArSubledger;
  tickets: SupportTicket[];
  audit_ids: AuditIds;
  /** Only in the detail of one order. */
  payout_text?: string;
  source_records?: SourceRecord[];
}

export interface OrderListResponse {
  merchant_id: string;
  count: number;
  orders: OrderFinding[];
}

export interface NonSalesBankLine {
  statement_line_id?: string;
  bank_category?: string;
  aml_signal?: boolean;
  amount_vnd: number;
  description?: string;
  value_date?: string;
  [key: string]: unknown;
}

export interface PeriodAdjustment {
  amount_vnd: number;
  provider_code?: string;
  settlement_id?: string;
  settlement_date?: string;
  description?: string;
  [key: string]: unknown;
}

/** A till shortage on a day with several cash orders, so no single order can be blamed. */
export interface UnassignedCashShortage {
  business_date: string;
  expected_cash_vnd: number;
  counted_cash_vnd: number;
  variance_vnd: number;
  candidate_order_ids: string[];
}

export interface NonSalesResponse {
  merchant_id: string;
  non_sales_bank_lines: NonSalesBankLine[];
  period_adjustments: PeriodAdjustment[];
  unassigned_cash_shortages?: UnassignedCashShortage[];
}

/** Newest AI investigation of an order, already judged by the backend verifier. */
export interface AgentReview {
  investigation_id: string;
  investigated_at: string;
  outcome: "AGREED" | "NEEDS_REVIEW";
  model: string | null;
  root_cause_code: string | null;
  exposure_vnd: number | null;
  failed_rules: string[];
  action_text: string;
  evidence: string[];
}

export interface ApprovalProposal {
  proposal_id: string;
  merchant_id: string;
  order_id: string;
  root_cause_code: string;
  action_type: string;
  action_amount_vnd: number;
  modifies_books: boolean;
  requires_dual_approval: boolean;
  accountable_owner: string;
  summary: string;
  evidence_pack: OrderFinding;
  agent_review?: AgentReview | null;
  status: string;
  maker_name: string | null;
  maker_note: string | null;
  maker_at: string | null;
  checker_name: string | null;
  checker_note: string | null;
  checker_at: string | null;
  requested_by?: string | null;
  rejected_by?: string | null;
  reject_reason?: string | null;
  rejected_at?: string | null;
  created_at: string;
  execution_mode: "PROPOSAL_ONLY";
}

export interface ApprovalListResponse {
  merchant_id: string;
  count: number;
  proposals: ApprovalProposal[];
}

export interface CreateApprovalPayload {
  order_id: string;
  requested_by?: string;
  note?: string;
}

export interface GrantConsentPayload {
  scope?: string;
  purpose?: string;
  granted_by: string;
}

export interface ConsentRecord {
  consent_id: string;
  merchant_id?: string;
  scope: string;
  purpose?: string;
  granted_by: string;
  granted_at: string;
  status: string;
}

export interface VerifiedRevenueMetrics {
  total_orders: number;
  match_rate_pct: number;
  gross_gmv_vnd: number;
  verified_orders: number;
  excluded_from_verified_vnd: {
    cancelled_or_returned: number;
    money_not_received: number;
    needs_confirmation: number;
  };
  verified_gmv_vnd: number;
  verified_contractual_net_vnd: number;
  verified_settled_vnd: number;
  effective_fee_pct: number;
  avg_settlement_speed_bd: number;
  open_exposure_vnd: number;
  at_risk_vnd?: number;
  customer_money_held_vnd?: number;
  non_sales_credits_excluded_vnd: number;
}

export interface FinancingReadinessResponse {
  merchant_id: string;
  business_type: string;
  size_band: string;
  consent: ConsentRecord;
  verified_revenue_metrics: VerifiedRevenueMetrics;
  pii_included: boolean;
}

export interface AuditLogEntry {
  audit_id: string;
  merchant_id: string;
  order_id: string | null;
  event_type: string;
  actor: string;
  details: Record<string, unknown>;
  created_at: string;
}

export interface AuditListResponse {
  merchant_id: string;
  count: number;
  audit_logs: AuditLogEntry[];
}

// ---------------------------------------------------------------------------
// Dev B (Dương) — Channel Advisor (§6.3 VPBank) & AI Agent Contracts
// ---------------------------------------------------------------------------

export type AiLanguage = "vi" | "en";
export type ChannelAction = "KEEP" | "CHANGE_PROVIDER" | "ADD" | "DROP";

export interface ChannelHeadline {
  primary_action: string;
  text: string;
}

export interface RankedChannelOption {
  /** Restarts in every group; null when the option cannot be judged yet. */
  rank: number | null;
  group: "COUNTER" | "ONLINE" | "MARKETPLACE";
  not_ranked_reason: string | null;
  speed_sample_orders: number;
  channel_code: string;
  provider_code: string;
  method_code: string;
  orders: number;
  eligible: boolean;
  effective_fee_pct: number;
  avg_settlement_speed_bd: number;
  error_rate_pct: number;
  at_risk_vnd: number;
  total_score: number;
}

export interface ChannelMetric {
  channel_code: string;
  provider_code: string;
  method_code: string;
  orders: number;
  clean_orders: number;
  exception_orders: number;
  gmv_vnd: number;
  customer_payable_vnd: number;
  contractual_net_vnd: number;
  deductions_vnd: number;
  open_exposure_vnd: number;
  positive_exposure_vnd: number;
  excess_customer_money_vnd: number;
  root_cause_counts: Record<string, number>;
  match_rate_pct: number;
  effective_fee_pct: number;
  avg_settlement_speed_bd: number;
  speed_sample_orders?: number;
}

export interface ChannelRecommendation {
  channel_code: string;
  provider_code: string;
  method_code: string;
  action: ChannelAction;
  needs_more_data: boolean;
  next_step: string | null;
  match_rate_pct: number;
  effective_fee_pct: number;
  open_exposure_vnd: number;
  rationale: string;
}

export interface VpbankAlternative {
  vpbank_product: string;
  snapshot_source: string;
  mapped_sandbox_rails: string[];
  uses_sandbox_contract_fee: boolean;
  pricing_disclosure: string;
  illustrative_fee_note: string;
  illustrative_sla_note: string;
  comparison_with_top_choice: string;
  what_makes_vpbank_better: string;
  top_non_vpbank_choice?: string;
  top_choice_fee_pct?: number;
  top_choice_sla_bd?: number;
  vpbank_fee_pct?: number | null;
  vpbank_sla_bd?: number | null;
  breakeven_text?: string;
}

export interface MerchantChannelsResponse {
  merchant_id: string;
  merchant_name: string;
  business_type: string | null;
  size_band: string | null;
  current_bank: string | null;
  language: AiLanguage;
  headline?: ChannelHeadline;
  ranked_options?: RankedChannelOption[];
  channel_metrics: ChannelMetric[];
  recommendations: ChannelRecommendation[];
  vpbank_alternatives: VpbankAlternative[];
  pricing_policy_note: string;
  ai_summary: string;
  llm_mode_used: string;
}

export interface SessionInfo {
  token: string;
  merchant_id: string | null;
  role: "owner" | "approver" | "rm";
  display_name: string;
  expires_at: number;
}

export interface DemoMerchantCatalogItem {
  merchant_id: string;
  trade_name: string;
  business_type: string;
  size_band: string;
}

export interface AgentTraceStep {
  step: number;
  tool: string;
  args: Record<string, unknown>;
  result_digest: string;
  ms: number;
}

export interface AgentHypothesis {
  code: string;
  verdict: "confirmed" | "rejected";
  reason: string;
  evidence: string[];
}

export interface VerifierCheck {
  rule: string;
  code: string;
  passed: boolean;
  detail?: string;
}

export interface OrderInvestigateResponse {
  status: string;
  merchant_id: string;
  order_id: string;
  root_cause_code: string | null;
  exposure_vnd: number | null;
  hypotheses: AgentHypothesis[];
  evidence: string[];
  explanation_vi: string;
  proposed_actions: { type: string; target?: string; text: string }[];
  owner_role: string | null;
  mode: "live" | "scripted";
  model: string;
  /** Why the scripted path ran instead of Gemini; null on a live run. */
  fallback_reason?: string | null;
  approval_tier?: ApprovalTier;
  requires_dual_approval?: boolean;
  verifier: {
    passed: boolean;
    checks: VerifierCheck[];
    failed_rules: string[];
    retries: number;
  };
  trace: AgentTraceStep[];
}

export interface RuleParam {
  key: string;
  value: string | number;
  unit: string;
  reason: string;
  source: string;
}

export interface OrderExplainResponse {
  merchant_id: string;
  order_id: string;
  root_cause_code: string;
  priority_tier: PriorityTier;
  is_exception: boolean;
  contractual_net_vnd: number | null;
  actual_settled_vnd: number;
  open_exposure_vnd: number;
  expected_payout_date: string | null;
  grace_deadline_date: string | null;
  default_owner: string;
  approval_tier: ApprovalTier;
  requires_dual_approval: boolean;
  execution_mode: "PROPOSAL_ONLY";
  language: AiLanguage;
  llm_mode_used: string;
  fallback_reason: string | null;
  citations: string[];
  citations_verified: boolean;
  explanation: string;
}

export interface DraftClaimResponse {
  merchant_id: string;
  order_id: string;
  root_cause_code: string;
  accountable_owner: string;
  action_amount_vnd: number;
  open_exposure_vnd: number;
  modifies_books: boolean;
  requires_dual_approval: boolean;
  approval_tier: ApprovalTier;
  execution_mode: "PROPOSAL_ONLY";
  language: AiLanguage;
  llm_mode_used: string;
  fallback_reason: string | null;
  citations: string[];
  draft_text: string;
}

export interface CopilotChatPayload {
  message: string;
  language?: AiLanguage;
}

export interface CopilotChatResponse {
  merchant_id: string;
  language: AiLanguage;
  refused: boolean;
  refusal_reason: string | null;
  execution_mode: "PROPOSAL_ONLY";
  llm_mode_used: string;
  fallback_reason: string | null;
  citations: string[];
  answer: string;
}
