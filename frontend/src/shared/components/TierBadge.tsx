import { useTranslation } from "react-i18next";
import { useAuthStore } from "@/store/auth";

const TIER_STYLE: Record<string, string> = {
  admin: "bg-flare/20 text-flare",
  premium: "bg-stellar/20 text-stellar",
  user: "bg-slate text-text-secondary",
};

export default function TierBadge() {
  const { t } = useTranslation("common");
  const role = useAuthStore((s) => s.user?.role);

  if (!role) return null;

  const TIER_LABEL: Record<string, string> = {
    admin: t("tier.admin"),
    premium: t("tier.premium"),
    user: t("tier.free"),
  };

  const className = TIER_STYLE[role] ?? TIER_STYLE["user"]!;
  const label = TIER_LABEL[role] ?? TIER_LABEL["user"]!;

  return (
    <span
      data-testid="tier-badge"
      className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${className}`}
    >
      {label}
    </span>
  );
}
