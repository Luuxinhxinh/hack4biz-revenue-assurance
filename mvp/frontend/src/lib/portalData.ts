export type PortalMenuId = "account" | "payment" | "shop" | "loan";
export type ShopSubTabId = "overview" | "triage" | "approvals" | "channels" | "financing" | "audit";

export const PORTAL_MENUS: { id: PortalMenuId; label: string }[] = [
  { id: "shop", label: "Đối soát doanh thu" },
  { id: "payment", label: "Kênh thu tiền" },
  { id: "account", label: "Tài khoản nhận tiền" },
  { id: "loan", label: "Hồ sơ vay vốn" },
];

export const SHOP_CENTER_TABS: { id: ShopSubTabId; label: string }[] = [
  { id: "overview", label: "Tổng quan" },
  { id: "triage", label: "Đơn cần xử lý" },
  { id: "approvals", label: "Duyệt đề xuất" },
  { id: "channels", label: "Kênh thu tiền" },
  { id: "financing", label: "Hồ sơ vay vốn" },
  { id: "audit", label: "Nhật ký" },
];

export interface DemoCaseShortcut {
  orderId: string;
  merchantId: string;
  title: string;
}

export const DEMO_CASE_SHORTCUTS: DemoCaseShortcut[] = [
  { orderId: "ORD-00047", merchantId: "MCH-018", title: "J&T chưa nộp tiền COD" },
  { orderId: "ORD-00373", merchantId: "MCH-011", title: "Khách bị trừ tiền hai lần" },
  { orderId: "ORD-02186", merchantId: "MCH-018", title: "Tiền đang chờ về" },
  { orderId: "ORD-01801", merchantId: "MCH-034", title: "Đơn hủy chưa hoàn tiền" },
];
