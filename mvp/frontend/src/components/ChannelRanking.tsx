"use client";

import type { AiLanguage, ChannelRecommendation, RankedChannelOption } from "@/lib/types";
import { num, railVi } from "@/lib/vi";
import ActionBadge from "./ActionBadge";

const GROUPS: { id: RankedChannelOption["group"]; vi: string; en: string }[] = [
  { id: "COUNTER", vi: "Tại quầy", en: "At the counter" },
  { id: "ONLINE", vi: "Bán online", en: "Online" },
  { id: "MARKETPLACE", vi: "Sàn thương mại điện tử", en: "Marketplaces" },
];

const keyOf = (o: RankedChannelOption | ChannelRecommendation) => `${o.channel_code}|${o.provider_code}|${o.method_code}`;

export interface ChannelRankingProps {
  options: RankedChannelOption[];
  recommendations: ChannelRecommendation[];
  language: AiLanguage;
}

/** The shop's own options, ranked inside each group of options it could swap for each other. */
export default function ChannelRanking({
  options,
  recommendations,
  language,
}: ChannelRankingProps) {
  if (options.length === 0) return null;
  const en = language === "en";
  // A top rank among few options does not mean "keep": show the advice next to it.
  const advice = new Map(
    recommendations.filter((r) => r.action !== "KEEP").map((r) => [keyOf(r), r])
  );
  const title = en ? "Ranking of the shop's channels" : "Xếp hạng kênh thu của shop";
  return (
    <section aria-label={title} className="rounded-xl border border-slate-200 bg-white p-5">
      <h2 className="text-base font-semibold text-slate-900">{title}</h2>
      <p className="mt-0.5 text-xs text-slate-500">
        {en
          ? "Out of 100: fee 35, payout speed 25, few channel faults 30, no money stuck 10. Uses this shop's own orders only."
          : "Thang 100 điểm: phí 35, tốc độ tiền về 25, ít lỗi từ kênh 30, không kẹt tiền 10. Chỉ dùng số liệu của shop này."}
      </p>

      <div className="mt-4 space-y-4">
        {GROUPS.map((group) => {
          const inGroup = options.filter((o) => o.group === group.id);
          if (inGroup.length === 0) return null;
          const ranked = inGroup.filter((o) => o.rank !== null);
          const waiting = inGroup.filter((o) => o.rank === null);
          const name = en ? group.en : group.vi;
          return (
            <div key={group.id}>
              <h3 className="text-xs font-semibold text-slate-700">{name}</h3>
              {ranked.length > 0 && (
                <ol
                  aria-label={name}
                  className="mt-1.5 divide-y divide-slate-100 rounded-lg border border-slate-200 text-xs"
                >
                  {ranked.map((o) => {
                    const rec = advice.get(keyOf(o));
                    return (
                    <li key={keyOf(o)} className="flex items-center gap-3 px-3.5 py-2.5">
                      <span className="grid h-6 w-6 shrink-0 place-items-center rounded-full bg-[#e6f4ec] font-bold text-[#006837]">
                        {o.rank}
                      </span>
                      <div className="min-w-0 flex-1">
                        <p className="flex flex-wrap items-center gap-2 font-semibold text-slate-900">
                          {railVi(o.channel_code, o.provider_code)}
                          {rec && <ActionBadge rec={rec} language={language} />}
                        </p>
                        <p className="text-slate-600">
                          {[
                            `${o.orders} ${en ? "orders" : "đơn"}`,
                            `${en ? "Fee" : "Phí"} ${num(o.effective_fee_pct)}%`,
                            `${num(o.avg_settlement_speed_bd)} ${en ? "business days" : "ngày làm việc"}`,
                            `${en ? "Channel faults" : "Lỗi từ kênh"} ${num(o.error_rate_pct)}%`,
                          ].join(" · ")}
                        </p>
                      </div>
                      <span className="shrink-0 text-sm font-bold tabular-nums text-[#006837]">
                        {num(o.total_score)} {en ? "points" : "điểm"}
                      </span>
                    </li>
                    );
                  })}
                </ol>
              )}
              {waiting.length > 0 && (
                <div className="mt-2 text-xs text-slate-500">
                  <p className="font-medium">{en ? "Not ranked yet" : "Chưa xếp hạng"}</p>
                  <ul className="mt-0.5 flex flex-wrap gap-x-5 gap-y-0.5">
                    {waiting.map((o) => (
                      <li key={keyOf(o)}>
                        {railVi(o.channel_code, o.provider_code)}: {o.not_ranked_reason}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
}
