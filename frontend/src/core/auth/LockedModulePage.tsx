import { Lock } from "lucide-react";
import { useTranslation } from "react-i18next";

interface LockedModulePageProps {
  moduleName?: string;
}

export default function LockedModulePage({ moduleName }: LockedModulePageProps) {
  const { t } = useTranslation("auth");
  return (
    <div
      className="flex h-full flex-col items-center justify-center gap-4 text-text-secondary"
      data-testid="locked-module-page"
    >
      <Lock size={48} className="text-text-tertiary" />
      <h2 className="text-xl font-semibold text-text-primary">
        {t("locked.title")}
      </h2>
      <p className="max-w-sm text-center">
        {moduleName
          ? t("locked.description", { moduleName })
          : t("locked.descriptionGeneric")}
      </p>
    </div>
  );
}
