import { useAuthStore } from "@/store/auth";

const TIER_CONFIG: Record<string, { label: string; className: string }> = {
  admin: { label: "Admin", className: "bg-flare/20 text-flare" },
  premium: { label: "Premium", className: "bg-stellar/20 text-stellar" },
  user: { label: "Free", className: "bg-slate text-text-secondary" },
};

export default function TierBadge() {
  const role = useAuthStore((s) => s.user?.role);

  if (!role) return null;

  const config = TIER_CONFIG[role] ?? TIER_CONFIG["user"]!;

  return (
    <span
      data-testid="tier-badge"
      className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${config!.className}`}
    >
      {config!.label}
    </span>
  );
}
