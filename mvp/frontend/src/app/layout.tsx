import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "RevAssure AI — Đối soát doanh thu cho shop",
  description:
    "Tìm tiền bán hàng chưa về, tiền của khách cần hoàn, và soạn đề xuất chờ người duyệt.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="vi">
      <body className="min-h-screen bg-slate-50 text-slate-900 antialiased">
        {children}
      </body>
    </html>
  );
}
