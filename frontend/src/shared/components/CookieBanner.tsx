import { useState } from "react";
import { useTranslation } from "react-i18next";

const STORAGE_KEY = "aetharis-cookie-consent";

export default function CookieBanner() {
  const { t } = useTranslation("common");
  const [accepted, setAccepted] = useState(
    () => localStorage.getItem(STORAGE_KEY) === "true",
  );

  if (accepted) return null;

  return (
    <div
      data-testid="cookie-banner"
      className="fixed bottom-0 left-0 right-0 z-50 border-t border-graphite bg-obsidian px-6 py-4"
    >
      <div className="mx-auto flex max-w-4xl items-center justify-between gap-4">
        <p className="text-sm text-text-secondary">
          {t("cookie.message")}
        </p>
        <button
          onClick={() => {
            localStorage.setItem(STORAGE_KEY, "true");
            setAccepted(true);
          }}
          className="shrink-0 rounded-md bg-stellar px-4 py-1.5 text-sm font-medium text-obsidian hover:bg-stellar/80"
        >
          {t("cookie.accept")}
        </button>
      </div>
    </div>
  );
}
