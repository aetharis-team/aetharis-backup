import { Lock } from "lucide-react";

interface LockedModulePageProps {
  moduleName?: string;
}

export default function LockedModulePage({ moduleName }: LockedModulePageProps) {
  return (
    <div
      className="flex h-full flex-col items-center justify-center gap-4 text-text-secondary"
      data-testid="locked-module-page"
    >
      <Lock size={48} className="text-text-tertiary" />
      <h2 className="text-xl font-semibold text-text-primary">
        Module Premium
      </h2>
      <p className="max-w-sm text-center">
        {moduleName
          ? `Le module ${moduleName} requiert un abonnement Premium.`
          : "Ce module requiert un abonnement Premium."}
      </p>
    </div>
  );
}
