import type {
  ApprovalListResponse,
  ApprovalProposal,
  ApproveProposalPayload,
  AuditListResponse,
  ConsentRecord,
  CreateApprovalPayload,
  FinancingReadinessResponse,
  GrantConsentPayload,
  MerchantListResponse,
  MerchantOverview,
  NonSalesResponse,
  OrderFinding,
  OrderListResponse,
} from "./types";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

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
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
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

export function listMerchants(): Promise<MerchantListResponse> {
  return request<MerchantListResponse>("/api/merchants");
}

export function getOverview(merchantId: string): Promise<MerchantOverview> {
  return request<MerchantOverview>(
    `/api/merchants/${encodeURIComponent(merchantId)}/overview`
  );
}

export function listOrders(
  merchantId: string,
  onlyExceptions = false
): Promise<OrderListResponse> {
  const qs = onlyExceptions ? "?only_exceptions=true" : "";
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

export function getNonSales(merchantId: string): Promise<NonSalesResponse> {
  return request<NonSalesResponse>(
    `/api/merchants/${encodeURIComponent(merchantId)}/non-sales`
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
