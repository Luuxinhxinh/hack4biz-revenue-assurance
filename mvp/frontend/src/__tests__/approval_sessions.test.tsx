import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import ApprovalModal from "@/components/ApprovalModal";
import { getSessionToken, setSessionToken } from "@/lib/api";
import type { AgentReview, ApprovalProposal, OrderFinding } from "@/lib/types";

/** Same rules as the real API: the approver is whoever the bearer token belongs to. */
class FakeApprovalApi {
  sessions = new Map<string, { role: string; name: string }>();
  proposal: Record<string, unknown> | null = null;
  createdBody: Record<string, unknown> = {};
  approveNotes: string[] = [];

  constructor(private dual: boolean, private review: AgentReview | null = null) {
    this.sessions.set("owner-token", { role: "owner", name: "Chủ shop Tã Và Gấu" });
  }

  private reply(body: unknown, status = 200): Response {
    return new Response(JSON.stringify(body), { status });
  }

  handle = async (url: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const path = String(url).replace(/^https?:\/\/[^/]+/, "");
    const body = JSON.parse(String(init?.body ?? "{}")) as Record<string, string>;
    if (path === "/api/session") {
      const token = `token-${this.sessions.size}`;
      this.sessions.set(token, { role: body.role, name: body.display_name.trim() });
      return this.reply({ token, merchant_id: body.merchant_id, role: body.role, display_name: body.display_name });
    }
    const bearer = new Headers(init?.headers).get("Authorization")?.replace("Bearer ", "") ?? "";
    const who = this.sessions.get(bearer);
    if (!who) return this.reply({ detail: "UNAUTHORIZED" }, 401);

    if (path.endsWith("/investigations")) {
      return this.reply({ count: this.review ? 1 : 0, agent_review: this.review, investigations: [] });
    }
    if (path.endsWith("/approvals") && init?.method !== "POST") {
      return this.reply({ count: this.proposal ? 1 : 0, proposals: this.proposal ? [this.proposal] : [] });
    }
    if (path.endsWith("/approvals")) {
      if (this.proposal && this.proposal.status !== "REJECTED") {
        return this.reply(
          { detail: `PROPOSAL_EXISTS: order 'ORD-01801' already has proposal 'PRP-1' (${this.proposal.status}).` },
          409
        );
      }
      this.createdBody = body;
      this.proposal = {
        proposal_id: "PRP-1",
        order_id: "ORD-01801",
        summary: body.note,
        requested_by: who.name,
        status: this.dual ? "PENDING_L2_MAKER" : "PENDING_L1",
        maker_name: null,
        checker_name: null,
        execution_mode: "PROPOSAL_ONLY",
      };
      return this.reply(this.proposal);
    }
    if (path.endsWith("/approve") && this.proposal) {
      if (this.review?.outcome === "NEEDS_REVIEW" && (body.note ?? "").trim().length < 10) {
        return this.reply({ detail: "AGENT_REVIEW_REASON_REQUIRED: write the reason." }, 409);
      }
      this.approveNotes.push(body.note);
      if (this.proposal.status === "PENDING_L2_CHECKER") {
        if (String(this.proposal.maker_name).toLowerCase() === who.name.toLowerCase()) {
          return this.reply(
            { detail: "Segregation of duties violation: Checker must be a distinct user from Maker." },
            403
          );
        }
        this.proposal = { ...this.proposal, status: "APPROVED", checker_name: who.name };
      } else {
        this.proposal = {
          ...this.proposal,
          status: this.dual ? "PENDING_L2_CHECKER" : "APPROVED",
          maker_name: who.name,
        };
      }
      return this.reply(this.proposal as unknown as ApprovalProposal);
    }
    if (path.endsWith("/reject") && this.proposal) {
      this.proposal = { ...this.proposal, status: "REJECTED", rejected_by: who.name, reject_reason: body.note };
      return this.reply(this.proposal);
    }
    return this.reply({ detail: "Not found" }, 404);
  };
}

function order(dual: boolean): OrderFinding {
  return {
    order_id: "ORD-01801",
    merchant_id: "MCH-034",
    root_cause_code: dual ? "CANCEL_NOT_REFUNDED" : "COD_NOT_REMITTED",
    customer_payable_vnd: dual ? 1024000 : 436000,
    action_amount_vnd: dual ? 1024000 : 418460,
    open_exposure_vnd: dual ? -898048 : 418460,
    modifies_books: dual,
    requires_dual_approval: dual,
    proposed_action: "Refund the customer 898,048 VND and reverse the entries.",
  } as OrderFinding;
}

const onUpdated = vi.fn();

function open(dual: boolean, review: AgentReview | null = null): FakeApprovalApi {
  onUpdated.mockClear();
  const api = new FakeApprovalApi(dual, review);
  vi.spyOn(globalThis, "fetch").mockImplementation(api.handle);
  render(
    <ApprovalModal order={order(dual)} merchantId="MCH-034" isOpen onClose={vi.fn()} onUpdated={onUpdated} />
  );
  return api;
}

async function approveAs(name: string) {
  fireEvent.change(await screen.findByLabelText(/Người duyệt/), { target: { value: name } });
  fireEvent.click(screen.getByRole("button", { name: /^Đăng nhập và duyệt/ }));
}

beforeEach(() => setSessionToken("owner-token"));
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  setSessionToken(null);
});

describe("ApprovalModal: every approver signs in with their own session", () => {
  it("lets two different people approve one proposal and shows both names", async () => {
    open(true);
    fireEvent.click(screen.getByRole("button", { name: /Tạo đề xuất/ }));

    await approveAs("Lan Kế toán");
    expect(await screen.findByText(/Người duyệt 1: Lan Kế toán/)).toBeInTheDocument();
    expect(screen.getByLabelText(/Người duyệt 2/)).toHaveValue("");

    await approveAs("Minh Quản lý");
    expect(await screen.findByText(/Người duyệt 2: Minh Quản lý/)).toBeInTheDocument();
    expect(screen.getByText("Đã duyệt")).toBeInTheDocument();
    expect(getSessionToken()).toBe("owner-token");
    expect(onUpdated).toHaveBeenCalledTimes(3);
  });

  it("explains in Vietnamese when the same person tries both steps", async () => {
    open(true);
    fireEvent.click(screen.getByRole("button", { name: /Tạo đề xuất/ }));
    await approveAs("Lan Kế toán");
    await screen.findByText(/Người duyệt 1: Lan Kế toán/);

    await approveAs("lan kế toán");
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Người duyệt 2 phải khác người duyệt 1."
    );
    expect(screen.getByRole("alert")).not.toHaveTextContent(/HTTP|Segregation/);
  });

  it("records the typed name for a one-person approval", async () => {
    open(false);
    fireEvent.click(screen.getByRole("button", { name: /Tạo đề xuất/ }));
    await approveAs("Minh Quản lý");
    expect(await screen.findByText(/Người duyệt: Minh Quản lý/)).toBeInTheDocument();
    expect(screen.getByText("Đã duyệt")).toBeInTheDocument();
  });

  it("uses plain Vietnamese and never the internal codes", async () => {
    const api = open(true);
    const dialog = screen.getByRole("dialog");
    expect(dialog).toHaveTextContent("Cần 2 người duyệt khác nhau");
    expect(dialog).toHaveTextContent("Chỉ đề xuất, không tự thực hiện");
    expect(screen.getByLabelText(/Ghi chú/)).toHaveValue(
      "Đề xuất hoàn khách 1.024.000 ₫ của đơn đã hủy ORD-01801 (shop đang giữ 898.048 ₫ sau phí) và ghi đảo doanh thu."
    );

    fireEvent.click(screen.getByRole("button", { name: /Tạo đề xuất/ }));
    expect(await screen.findByText("Chờ người duyệt 1")).toBeInTheDocument();
    expect(dialog.textContent).not.toMatch(/PROPOSAL_ONLY|Maker|Checker|modifies_books|PENDING_|L2|ops_analyst/);
    expect(api.createdBody.note).toContain("898.048");
  });
});

const AGREED: AgentReview = {
  investigation_id: "AUD-ABC123",
  investigated_at: "2026-12-22T10:00:00+00:00",
  outcome: "AGREED",
  model: "gemini",
  root_cause_code: "CANCEL_NOT_REFUNDED",
  exposure_vnd: -898048,
  failed_rules: [],
  action_text: "Hoàn khách 1.024.000đ theo PAY-001799 rồi đảo doanh thu.",
  evidence: ["PAY-001799", "STL-01460"],
};
const AGREED_NOTE = "Hoàn khách 1.024.000 ₫ theo PAY-001799 rồi đảo doanh thu.";
const DISAGREED: AgentReview = {
  ...AGREED,
  outcome: "NEEDS_REVIEW",
  root_cause_code: "REFUND_NOT_SYNCED",
  exposure_vnd: 0,
  failed_rules: ["ENGINE_MISMATCH"],
  action_text: "",
  evidence: [],
};

describe("ApprovalModal: the agent's investigation reaches the approver", () => {
  it("fills in the agent's own action with its evidence and investigation ID", async () => {
    const api = open(true, AGREED);
    expect(await screen.findByText(/AUD-ABC123/)).toBeInTheDocument();
    expect(screen.getByLabelText(/Ghi chú/)).toHaveValue(AGREED_NOTE);
    expect(screen.getByRole("dialog")).toHaveTextContent("PAY-001799, STL-01460");
    fireEvent.click(screen.getByRole("button", { name: /Tạo đề xuất/ }));
    await screen.findByText("Chờ người duyệt 1");
    expect(api.createdBody.note).toBe(AGREED_NOTE);
    expect(screen.queryByLabelText(/Lý do/)).toBeNull();
  });

  it("says so when no agent has looked at the order", async () => {
    open(true);
    expect(await screen.findByText(/Chưa có agent điều tra/)).toBeInTheDocument();
  });

  it("will not approve a disagreement until each approver writes a reason", async () => {
    const api = open(true, DISAGREED);
    expect(await screen.findByText(/Agent không xác nhận kết luận này/)).toBeInTheDocument();
    expect(screen.getByRole("dialog")).toHaveTextContent("Đã hoàn tiền nhưng sổ chưa đảo");
    fireEvent.click(screen.getByRole("button", { name: /Tạo đề xuất/ }));

    await approveAs("Lan Kế toán");
    expect(await screen.findByRole("alert")).toHaveTextContent("ghi lý do");
    expect(api.approveNotes).toEqual([]);

    const reason = "Đã xem sao kê, chưa có giao dịch hoàn.";
    fireEvent.change(screen.getByLabelText(/Lý do/), { target: { value: reason } });
    await approveAs("Lan Kế toán");
    expect(await screen.findByText(/Người duyệt 1: Lan Kế toán/)).toBeInTheDocument();
    expect(api.approveNotes).toEqual([reason]);
    expect(screen.getByLabelText(/Lý do/)).toHaveValue("");
  });
});

describe("ApprovalModal: a proposal can be rejected and picked up later", () => {
  it("shows what the customer gets back as the amount being approved", () => {
    open(true);
    expect(screen.getByRole("dialog")).toHaveTextContent("Số tiền xử lý: 1.024.000 ₫");
  });

  it("rejects only with a name and a reason, and shows who rejected and why", async () => {
    const api = open(true);
    fireEvent.click(screen.getByRole("button", { name: /Tạo đề xuất/ }));
    fireEvent.change(await screen.findByLabelText(/Người duyệt/), { target: { value: "Lan Kế toán" } });
    fireEvent.click(screen.getByRole("button", { name: "Từ chối" }));
    fireEvent.click(screen.getByRole("button", { name: "Xác nhận từ chối" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Hãy ghi lý do từ chối");
    expect(api.proposal?.status).toBe("PENDING_L2_MAKER");

    fireEvent.change(screen.getByLabelText(/Lý do từ chối/), { target: { value: "Khách đã nhận tiền mặt tại quầy." } });
    fireEvent.click(screen.getByRole("button", { name: "Xác nhận từ chối" }));
    expect(await screen.findByText("Đã từ chối")).toBeInTheDocument();
    expect(screen.getByRole("dialog")).toHaveTextContent("Người từ chối: Lan Kế toán");
    expect(screen.getByRole("dialog")).toHaveTextContent("Khách đã nhận tiền mặt tại quầy.");
    expect(screen.queryByRole("button", { name: /Đăng nhập và duyệt/ })).toBeNull();
    expect(getSessionToken()).toBe("owner-token");
  });

  it("opens the proposal the order already has instead of creating a second one", async () => {
    const api = open(true);
    api.proposal = { proposal_id: "PRP-1", order_id: "ORD-01801", status: "PENDING_L2_CHECKER", maker_name: "Lan Kế toán", checker_name: null };
    fireEvent.click(screen.getByRole("button", { name: /Tạo đề xuất/ }));
    expect(await screen.findByText("Chờ người duyệt 2")).toBeInTheDocument();
    expect(screen.getByRole("dialog")).toHaveTextContent("Đơn này đã có đề xuất");
    expect(screen.getByRole("dialog")).toHaveTextContent("Người duyệt 1: Lan Kế toán");
  });

  it("lets the second approver carry on from a proposal opened from the list", async () => {
    const api = new FakeApprovalApi(true);
    api.proposal = {
      proposal_id: "PRP-1", order_id: "ORD-01801", status: "PENDING_L2_CHECKER", summary: "Hoàn khách 1.024.000đ.",
      requested_by: "Chủ shop Tã Và Gấu", maker_name: "Lan Kế toán", maker_note: "Đã xem sao kê.", checker_name: null,
    };
    vi.spyOn(globalThis, "fetch").mockImplementation(api.handle);
    render(
      <ApprovalModal
        order={order(true)}
        existing={api.proposal as unknown as ApprovalProposal}
        merchantId="MCH-034"
        isOpen
        onClose={vi.fn()}
        onUpdated={onUpdated}
      />
    );
    const dialog = screen.getByRole("dialog");
    expect(screen.queryByRole("button", { name: /Tạo đề xuất/ })).toBeNull();
    expect(dialog).toHaveTextContent("Người tạo: Chủ shop Tã Và Gấu");
    expect(dialog).toHaveTextContent("Hoàn khách 1.024.000 ₫.");
    await approveAs("Minh Quản lý");
    expect(await screen.findByText(/Người duyệt 2: Minh Quản lý/)).toBeInTheDocument();
    expect(screen.getByText("Đã duyệt")).toBeInTheDocument();
  });
});
