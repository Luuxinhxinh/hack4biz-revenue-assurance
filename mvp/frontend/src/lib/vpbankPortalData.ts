export type VpMenuId = "account" | "payment" | "shop" | "card" | "loan";
export type ShopSubTabId = "overview" | "triage" | "channels" | "financing" | "audit";

export interface VpMenuItem {
  id: VpMenuId;
  label: string;
  badge?: string;
}

export const VP_SEGMENTS: { id: string; label: string; active?: boolean }[] = [
  { id: "personal", label: "Cá nhân" },
  { id: "household", label: "Hộ kinh doanh", active: true },
  { id: "sme", label: "Doanh nghiệp vừa & nhỏ" },
];

export const VP_HO_KINH_DOANH_MENUS: VpMenuItem[] = [
  { id: "shop", label: "Shop Thịnh Vượng", badge: "Đối soát AI" },
  { id: "payment", label: "Thanh toán & QR" },
  { id: "account", label: "Tài khoản" },
  { id: "card", label: "Thẻ CommCredit" },
  { id: "loan", label: "Vay kinh doanh" },
];

export const SHOP_CENTER_TABS: { id: ShopSubTabId; label: string }[] = [
  { id: "overview", label: "Tổng quan" },
  { id: "triage", label: "Đơn cần xử lý" },
  { id: "channels", label: "Kênh thu & VPBank" },
  { id: "financing", label: "Cấp vốn" },
  { id: "audit", label: "Nhật ký" },
];

export interface DemoCaseShortcut {
  orderId: string;
  merchantId: string;
  title: string;
  tag: string;
}

export const DEMO_CASE_SHORTCUTS: DemoCaseShortcut[] = [
  {
    orderId: "ORD-00047",
    merchantId: "MCH-018",
    title: "Ca 1 · COD J&T quá hạn",
    tag: "L1",
  },
  {
    orderId: "ORD-00373",
    merchantId: "MCH-011",
    title: "Ca 2 · Trừ 2 lần P0",
    tag: "L2",
  },
  {
    orderId: "ORD-02186",
    merchantId: "MCH-018",
    title: "Ca 3 · Đang chờ về",
    tag: "Wait",
  },
  {
    orderId: "ORD-01801",
    merchantId: "MCH-034",
    title: "Ca 4 · Huỷ chưa hoàn P0",
    tag: "L2",
  },
];
