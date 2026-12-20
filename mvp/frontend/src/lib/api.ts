import type {
  AiLanguage,
  ApprovalListResponse,
  ApprovalProposal,
  ApproveProposalPayload,
  AuditListResponse,
  ConsentRecord,
  CopilotChatPayload,
  CopilotChatResponse,
  CreateApprovalPayload,
  DemoMerchantCatalogItem,
  DraftClaimResponse,
  FinancingReadinessResponse,
  GrantConsentPayload,
  MerchantChannelsResponse,
  MerchantListResponse,
  MerchantOverview,
  NonSalesResponse,
  OrderExplainResponse,
  OrderFinding,
  OrderInvestigateResponse,
  OrderListResponse,
  RuleParam,
  SessionInfo,
} from "./types";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

let activeSessionToken: string | null = null;

export function setSessionToken(token: string | null): void {
  activeSessionToken = token;
}

export function getSessionToken(): string | null {
  return activeSessionToken;
}

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const authHeader: Record<string, string> = activeSessionToken
    ? { Authorization: `Bearer ${activeSessionToken}` }
    : {};
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...authHeader,
      ...init?.headers,
    },
    cache: "no-store",
  });

  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const body = (await res.json()) as { detail?: string };
      if (body?.detail) detail = body.detail;
    } catch {
      // ignore non-JSON error body
    }
    throw new ApiError(res.status, detail);
  }

  return (await res.json()) as T;
}

export function listDemoMerchants(): Promise<{
  count: number;
  merchants: DemoMerchantCatalogItem[];
}> {
  return request<{ count: number; merchants: DemoMerchantCatalogItem[] }>(
    "/api/demo/merchants"
  );
}

export function createDemoSession(payload: {
  merchant_id: string | null;
  role: "owner" | "approver" | "rm";
  display_name: string;
}): Promise<SessionInfo> {
  return request<SessionInfo>("/api/session", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listRules(): Promise<{ count: number; rules: RuleParam[] }> {
  return request<{ count: number; rules: RuleParam[] }>("/api/rules");
}

export function investigateOrder(
  merchantId: string,
  orderId: string,
  language: AiLanguage = "vi"
): Promise<OrderInvestigateResponse> {
  return request<OrderInvestigateResponse>(
    `/api/merchants/${encodeURIComponent(merchantId)}/orders/${encodeURIComponent(orderId)}/investigate`,
    {
      method: "POST",
      body: JSON.stringify({ language }),
    }
  );
}

export function listMerchants(): Promise<MerchantListResponse> {
  return request<MerchantListResponse>("/api/merchants");
}

export interface DatePeriodFilter {
  startDate?: string;
  endDate?: string;
}

function buildQuery(params: Record<string, string | boolean | undefined>): string {
  const qs = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== "") {
      qs.set(k, String(v));
    }
  }
  const s = qs.toString();
  return s ? `?${s}` : "";
}

export function getOverview(
  merchantId: string,
  period?: DatePeriodFilter
): Promise<MerchantOverview> {
  const qs = buildQuery({
    start_date: period?.startDate,
    end_date: period?.endDate,
  });
  return request<MerchantOverview>(
    `/api/merchants/${encodeURIComponent(merchantId)}/overview${qs}`
  );
}

export function listOrders(
  merchantId: string,
  onlyExceptions = false,
  period?: DatePeriodFilter
): Promise<OrderListResponse> {
  const qs = buildQuery({
    only_exceptions: onlyExceptions ? true : undefined,
    start_date: period?.startDate,
    end_date: period?.endDate,
  });
  return request<OrderListResponse>(
    `/api/merchants/${encodeURIComponent(merchantId)}/orders${qs}`
  );
}

export function getOrderDetail(
  merchantId: string,
  orderId: string
): Promise<OrderFinding> {
  return request<OrderFinding>(
    `/api/merchants/${encodeURIComponent(merchantId)}/orders/${encodeURIComponent(orderId)}`
  );
}

export function getNonSales(
  merchantId: string,
  period?: DatePeriodFilter
): Promise<NonSalesResponse> {
  const qs = buildQuery({
    start_date: period?.startDate,
    end_date: period?.endDate,
  });
  return request<NonSalesResponse>(
    `/api/merchants/${encodeURIComponent(merchantId)}/non-sales${qs}`
  );
}

export function listApprovals(
  merchantId: string
): Promise<ApprovalListResponse> {
  return request<ApprovalListResponse>(
    `/api/merchants/${encodeURIComponent(merchantId)}/approvals`
  );
}

export function createApproval(
  merchantId: string,
  payload: CreateApprovalPayload
): Promise<ApprovalProposal> {
  return request<ApprovalProposal>(
    `/api/merchants/${encodeURIComponent(merchantId)}/approvals`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export function approveProposal(
  merchantId: string,
  proposalId: string,
  payload: ApproveProposalPayload
): Promise<ApprovalProposal> {
  return request<ApprovalProposal>(
    `/api/merchants/${encodeURIComponent(merchantId)}/approvals/${encodeURIComponent(proposalId)}/approve`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export function grantConsent(
  merchantId: string,
  payload: GrantConsentPayload
): Promise<ConsentRecord> {
  return request<ConsentRecord>(
    `/api/merchants/${encodeURIComponent(merchantId)}/consent`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export function getFinancingReadiness(
  merchantId: string
): Promise<FinancingReadinessResponse> {
  return request<FinancingReadinessResponse>(
    `/api/merchants/${encodeURIComponent(merchantId)}/financing-readiness`
  );
}

export function listAuditLogs(merchantId: string): Promise<AuditListResponse> {
  return request<AuditListResponse>(
    `/api/merchants/${encodeURIComponent(merchantId)}/audit`
  );
}

// ---------------------------------------------------------------------------
// Dev B (Dương) — Channel Advisor (§6.3 VPBank) & AI Agent Endpoints
// ---------------------------------------------------------------------------

export function getMerchantChannels(
  merchantId: string,
  language: AiLanguage = "vi",
  useAiSummary = false
): Promise<MerchantChannelsResponse> {
  const qs = new URLSearchParams({
    language,
    use_ai_summary: String(useAiSummary),
  });
  return request<MerchantChannelsResponse>(
    `/api/merchants/${encodeURIComponent(merchantId)}/channels?${qs.toString()}`
  );
}

export function explainOrder(
  merchantId: string,
  orderId: string,
  language: AiLanguage = "vi"
): Promise<OrderExplainResponse> {
  return request<OrderExplainResponse>(
    `/api/merchants/${encodeURIComponent(merchantId)}/orders/${encodeURIComponent(orderId)}/explain`,
    {
      method: "POST",
      body: JSON.stringify({ language }),
    }
  );
}

export function draftOrderClaim(
  merchantId: string,
  orderId: string,
  language: AiLanguage = "vi"
): Promise<DraftClaimResponse> {
  return request<DraftClaimResponse>(
    `/api/merchants/${encodeURIComponent(merchantId)}/orders/${encodeURIComponent(orderId)}/draft-claim`,
    {
      method: "POST",
      body: JSON.stringify({ language }),
    }
  );
}

export function chatWithCopilot(
  merchantId: string,
  payload: CopilotChatPayload
): Promise<CopilotChatResponse> {
  return request<CopilotChatResponse>(
    `/api/merchants/${encodeURIComponent(merchantId)}/chat`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}
