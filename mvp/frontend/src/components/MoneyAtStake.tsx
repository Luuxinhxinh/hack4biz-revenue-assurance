import { formatVnd } from "@/lib/vi";

/** The shop's missing money and customers' money are two debts in opposite directions: never one net figure. */
export default function MoneyAtStake({
  shopVnd = 0,
  customerVnd = 0,
}: {
  shopVnd?: number;
  customerVnd?: number;
}) {
  if (!shopVnd && !customerVnd) return <span className="text-slate-500">—</span>;
  return (
    <span className="inline-flex flex-col font-medium">
      {shopVnd > 0 && <span className="text-amber-800">Chưa nhận đủ <span className="whitespace-nowrap">{formatVnd(shopVnd)}</span></span>}
      {customerVnd > 0 && <span className="text-red-700">Cần hoàn khách <span className="whitespace-nowrap">{formatVnd(customerVnd)}</span></span>}
    </span>
  );
}
