import { useNavigate } from "react-router";
import { useTranslation } from "react-i18next";
import { Lock } from "lucide-react";
import { Telescope } from "lucide-react";
import { useModuleStore } from "@/store/modules";
import { MODULE_ICONS } from "@/shared/constants/moduleIcons";
import Card from "@/shared/components/Card";
import Badge from "@/shared/components/Badge";

export default function HomePage() {
  const { t } = useTranslation("common");
  const navigate = useNavigate();

  const definitions = useModuleStore((s) => s.definitions);
  const isModuleLocked = useModuleStore((s) => s.isModuleLocked);

  return (
    <div className="mx-auto max-w-4xl">
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-text-primary">{t("home.title")}</h1>
        <p className="mt-1 text-sm text-text-secondary">{t("home.subtitle")}</p>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        {definitions.map((mod) => {
          const Icon = MODULE_ICONS[mod.name] ?? Telescope;
          const locked = isModuleLocked(mod.name);

          return (
            <button
              key={mod.name}
              onClick={() => {
                if (!locked) {
                  void navigate(mod.path);
                }
              }}
              disabled={locked}
              aria-label={mod.displayName}
              className={`w-full text-left ${locked ? "cursor-not-allowed opacity-60" : "cursor-pointer"}`}
            >
              <Card
                hoverable={!locked}
                className="flex h-full flex-col gap-3"
              >
                <div className="flex items-start justify-between">
                  <div className="flex items-center gap-3">
                    <Icon size={24} className="flex-shrink-0 text-stellar" />
                    <span className="font-semibold text-text-primary">{mod.displayName}</span>
                  </div>
                  <div className="flex items-center gap-1.5 flex-shrink-0">
                    {mod.tier === "premium" && (
                      <Badge variant="info" size="sm">
                        {t("tier.premium")}
                      </Badge>
                    )}
                    {locked && <Lock size={14} className="text-text-tertiary" aria-label="Premium" />}
                  </div>
                </div>
                <p className="text-sm text-text-secondary">{mod.description}</p>
              </Card>
            </button>
          );
        })}
      </div>
    </div>
  );
}
