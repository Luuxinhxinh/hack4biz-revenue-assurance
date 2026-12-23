import type { AiLanguage, ChannelAction, ChannelRecommendation } from "@/lib/types";

const ACTION_BADGE_MAP: Record<ChannelAction, string> = {
  KEEP: "bg-[#e6f4ec] text-[#006837] border-emerald-200",
  CHANGE_PROVIDER: "bg-amber-50 text-amber-800 border-amber-200",
  DROP: "bg-red-50 text-red-700 border-red-200",
  ADD: "bg-sky-50 text-sky-700 border-sky-200",
};

const ACTION_LABELS: Record<AiLanguage, Record<ChannelAction, string>> = {
  vi: { KEEP: "Giữ kênh", CHANGE_PROVIDER: "Đổi đối tác", DROP: "Ngừng kênh", ADD: "Bổ sung" },
  en: { KEEP: "Keep", CHANGE_PROVIDER: "Switch", DROP: "Drop", ADD: "Add" },
};

/** One of the four choices of the brief: keep, change provider, add or drop. */
export default function ActionBadge({ rec, language }: { rec: ChannelRecommendation; language: AiLanguage }) {
  const label = rec.needs_more_data
    ? language === "en"
      ? "Keep, needs more data"
      : "Giữ, theo dõi thêm"
    : ACTION_LABELS[language][rec.action];
  const tone = rec.needs_more_data
    ? "bg-slate-100 text-slate-700 border-slate-200"
    : ACTION_BADGE_MAP[rec.action];
  return (
    <span className={`inline-block whitespace-nowrap rounded border px-2 py-0.5 text-[11px] font-semibold ${tone}`}>
      {label}
    </span>
  );
}
