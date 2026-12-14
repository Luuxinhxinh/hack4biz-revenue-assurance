"use client";

import { useCallback, useEffect, useState } from "react";
import { ApiError, getFinancingReadiness, grantConsent } from "@/lib/api";
import type { FinancingReadinessResponse } from "@/lib/types";

const vndFormatter = new Intl.NumberFormat("vi-VN");
const pctFormatter = new Intl.NumberFormat("vi-VN", {
  minimumFractionDigits: 1,
  maximumFractionDigits: 2,
});

function formatVnd(value: number): string {
  return `${vndFormatter.format(Math.round(value))} ₫`;
}

export interface ConsentModalProps {
  isOpen: boolean;
  inline?: boolean;
  merchantId: string;
  onClose: () => void;
  onConsentGranted: () => void;
}

export default function ConsentModal({
  isOpen,
  inline = false,
  merchantId,
  onClose,
  onConsentGranted,
}: ConsentModalProps) {
  const [readiness, setReadiness] = useState<FinancingReadinessResponse | null>(
    null
  );
  const [lockedMessage, setLockedMessage] = useState<string | null>(null);
  const [checked, setChecked] = useState(false);
  const [grantedBy, setGrantedBy] = useState("");
  const [loading, setLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadStatus = useCallback(async () => {
    if (!merchantId) return;
    setLoading(true);
    setError(null);
    setLockedMessage(null);
    try {
      const data = await getFinancingReadiness(merchantId);
      setReadiness(data);
    } catch (err: unknown) {
      setReadiness(null);
      if (err instanceof ApiError && err.status === 403) {
        setLockedMessage(err.detail);
      } else {
        setError(
          err instanceof Error
            ? err.message
            : "Không thể kiểm tra trạng thái đồng ý"
        );
      }
    } finally {
      setLoading(false);
    }
  }, [merchantId]);

  useEffect(() => {
    if (isOpen && merchantId) {
      void loadStatus();
    }
  }, [isOpen, merchantId, loadStatus]);

  if (!isOpen) return null;

  async function handleGrant() {
    if (!checked || !grantedBy.trim()) return;
    setSubmitting(true);
    setError(null);
    try {
      await grantConsent(merchantId, {
        scope: "financing_readiness",
        purpose:
          "Chia sẻ chỉ số doanh thu đã xác minh (không kèm PII) cho đánh giá cấp vốn",
        granted_by: grantedBy.trim(),
      });
      await loadStatus();
      onConsentGranted();
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Không thể ghi nhận đồng ý"
      );
    } finally {
      setSubmitting(false);
    }
  }

  const content = (
    <div className="rounded-xl border border-slate-200 bg-white p-6">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-slate-900">
            Cổng đồng ý của hộ kinh doanh (PDPL — Luật 91/2025/QH15)
          </h2>
          <p className="mt-1 text-xs text-slate-600">
            Phạm vi: <code className="font-mono">financing_readiness</code> ·
            Cam kết <strong>không kèm PII (zero-PII)</strong> của người mua.
          </p>
        </div>
        {!inline && (
          <button
            type="button"
            onClick={onClose}
            className="rounded-md border border-slate-200 px-2.5 py-1 text-xs text-slate-600 hover:bg-slate-50"
          >
            Đóng
          </button>
        )}
      </div>

      {loading && (
        <p className="mt-4 text-xs text-slate-500">
          Đang kiểm tra trạng thái đồng ý...
        </p>
      )}

      {error && (
        <div
          role="alert"
          className="mt-4 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-800"
        >
          {error}
        </div>
      )}

      {!loading && readiness ? (
        <div className="mt-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs text-emerald-900">
            <div>
              <p className="font-semibold">
                Đã cấp quyền đồng ý · {readiness.consent.status}
              </p>
              <p className="mt-0.5">
                Mã:{" "}
                <span className="font-mono font-semibold">
                  {readiness.consent.consent_id}
                </span>{" "}
                · Xác nhận bởi: <strong>{readiness.consent.granted_by}</strong>
              </p>
            </div>
            <span className="rounded-full bg-white px-2.5 py-0.5 font-medium text-emerald-800 border border-emerald-200">
              {readiness.pii_included ? "Có PII" : "0 PII · An toàn"}
            </span>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
            <div className="rounded-lg border border-slate-200 p-3.5">
              <p className="text-xs text-slate-500">GMV đã xác minh</p>
              <p className="mt-1 text-base font-bold tabular-nums text-slate-900">
                {formatVnd(readiness.verified_revenue_metrics.verified_gmv_vnd)}
              </p>
            </div>
            <div className="rounded-lg border border-slate-200 p-3.5">
              <p className="text-xs text-slate-500">Thực nhận hợp đồng</p>
              <p className="mt-1 text-base font-bold tabular-nums text-[#006837]">
                {formatVnd(
                  readiness.verified_revenue_metrics
                    .verified_contractual_net_vnd
                )}
              </p>
            </div>
            <div className="rounded-lg border border-slate-200 p-3.5">
              <p className="text-xs text-slate-500">Đã về tài khoản</p>
              <p className="mt-1 text-base font-bold tabular-nums text-slate-900">
                {formatVnd(
                  readiness.verified_revenue_metrics.verified_settled_vnd
                )}
              </p>
            </div>
            <div className="rounded-lg border border-slate-200 p-3.5">
              <p className="text-xs text-slate-500">Tỷ lệ khớp</p>
              <p className="mt-1 text-base font-bold tabular-nums text-[#008446]">
                {pctFormatter.format(
                  readiness.verified_revenue_metrics.match_rate_pct
                )}
                %
              </p>
            </div>
            <div className="rounded-lg border border-slate-200 p-3.5">
              <p className="text-xs text-slate-500">Chênh lệch đang mở</p>
              <p className="mt-1 text-base font-bold tabular-nums text-amber-700">
                {formatVnd(
                  readiness.verified_revenue_metrics.open_exposure_vnd
                )}
              </p>
            </div>
            <div className="rounded-lg border border-slate-200 p-3.5">
              <p className="text-xs text-slate-500">
                Ghi có phi doanh thu đã loại trừ
              </p>
              <p className="mt-1 text-base font-bold tabular-nums text-slate-800">
                {formatVnd(
                  readiness.verified_revenue_metrics
                    .non_sales_credits_excluded_vnd
                )}
              </p>
            </div>
          </div>
        </div>
      ) : (
        !loading && (
          <div className="mt-5 space-y-4">
            <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
              <p className="font-semibold">
                Đang khóa dữ liệu tài trợ vốn (HTTP 403 — Consent Required)
              </p>
              <p className="mt-1">
                {lockedMessage ??
                  "Consent Required: hộ kinh doanh cần xác nhận đồng ý trước khi mở chỉ số doanh thu."}
              </p>
            </div>

            <label className="flex items-start gap-2.5 text-xs text-slate-700">
              <input
                type="checkbox"
                checked={checked}
                onChange={(e) => setChecked(e.target.checked)}
                className="mt-0.5 h-4 w-4 rounded border-slate-300 text-[#008446] focus:ring-[#008446]"
              />
              <span>
                Tôi đồng ý chia sẻ các chỉ số doanh thu tổng hợp đã xác minh
                (phạm vi <code className="font-mono">financing_readiness</code>,
                không kèm PII khách hàng) để phục vụ đánh giá cấp vốn.
              </span>
            </label>

            <div>
              <label
                htmlFor="consent-granted-by"
                className="block text-xs font-medium text-slate-700"
              >
                Người xác nhận (granted_by)
              </label>
              <input
                id="consent-granted-by"
                type="text"
                value={grantedBy}
                onChange={(e) => setGrantedBy(e.target.value)}
                placeholder="Nhập tên chủ hộ kinh doanh"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-[#008446] focus:outline-none focus:ring-2 focus:ring-[#008446]/20"
              />
            </div>

            <div className="flex justify-end gap-2">
              {!inline && (
                <button
                  type="button"
                  onClick={onClose}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
                >
                  Hủy
                </button>
              )}
              <button
                type="button"
                disabled={!checked || !grantedBy.trim() || submitting}
                onClick={handleGrant}
                className="rounded-lg bg-[#008446] px-4 py-2 text-sm font-medium text-white hover:bg-[#006837] disabled:cursor-not-allowed disabled:bg-slate-300 disabled:text-slate-600"
              >
                Cấp quyền đồng ý
              </button>
            </div>
          </div>
        )
      )}
    </div>
  );

  if (inline) return content;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
      role="dialog"
      aria-modal="true"
      aria-label="Cổng đồng ý PDPL"
    >
      <div className="w-full max-w-2xl shadow-xl">{content}</div>
    </div>
  );
}
