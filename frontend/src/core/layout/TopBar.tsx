import { useAuthStore } from "@/store/auth";
import TierBadge from "@/shared/components/TierBadge";
import LanguageSelector from "@/shared/components/LanguageSelector";
import StatusIndicator from "./StatusIndicator";

export default function TopBar() {
  const userEmail = useAuthStore((s) => s.user?.email);

  return (
    <header className="flex h-14 items-center justify-between border-b border-graphite bg-obsidian px-6">
      <h1 className="font-display text-lg font-semibold text-text-primary">
        Aetharis
      </h1>
      <div className="flex items-center gap-4">
        <StatusIndicator />
        <LanguageSelector />
        <TierBadge />
        <span className="text-sm text-text-secondary">
          {userEmail}
        </span>
      </div>
    </header>
  );
}
