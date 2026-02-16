import { Link } from "react-router";
import { useTranslation } from "react-i18next";

export default function PrivacyPage() {
  const { t } = useTranslation("legal");

  return (
    <div className="mx-auto max-w-3xl px-6 py-12">
      <h1 className="mb-2 text-2xl font-bold text-text-primary">{t("privacy.title")}</h1>
      <p className="mb-8 text-sm text-text-tertiary">{t("privacy.lastUpdated")}</p>
      <p className="mb-6 text-sm text-text-secondary">{t("privacy.intro")}</p>

      <section className="mb-6">
        <h2 className="mb-2 text-lg font-semibold text-text-primary">{t("privacy.dataCollected.heading")}</h2>
        <p className="mb-2 text-sm text-text-secondary">{t("privacy.dataCollected.description")}</p>
        <ul className="list-disc pl-5 text-sm text-text-secondary space-y-1">
          <li>{t("privacy.dataCollected.items.account")}</li>
          <li>{t("privacy.dataCollected.items.usage")}</li>
          <li>{t("privacy.dataCollected.items.technical")}</li>
        </ul>
      </section>

      <section className="mb-6">
        <h2 className="mb-2 text-lg font-semibold text-text-primary">{t("privacy.purpose.heading")}</h2>
        <p className="mb-2 text-sm text-text-secondary">{t("privacy.purpose.description")}</p>
        <ul className="list-disc pl-5 text-sm text-text-secondary space-y-1">
          <li>{t("privacy.purpose.items.service")}</li>
          <li>{t("privacy.purpose.items.auth")}</li>
          <li>{t("privacy.purpose.items.quotas")}</li>
          <li>{t("privacy.purpose.items.improvement")}</li>
        </ul>
      </section>

      <section className="mb-6">
        <h2 className="mb-2 text-lg font-semibold text-text-primary">{t("privacy.retention.heading")}</h2>
        <p className="text-sm text-text-secondary">{t("privacy.retention.description")}</p>
      </section>

      <section className="mb-6">
        <h2 className="mb-2 text-lg font-semibold text-text-primary">{t("privacy.rights.heading")}</h2>
        <p className="mb-2 text-sm text-text-secondary">{t("privacy.rights.description")}</p>
        <ul className="list-disc pl-5 text-sm text-text-secondary space-y-1">
          <li>{t("privacy.rights.items.access")}</li>
          <li>{t("privacy.rights.items.portability")}</li>
          <li>{t("privacy.rights.items.rectification")}</li>
          <li>{t("privacy.rights.items.erasure")}</li>
          <li>{t("privacy.rights.items.restriction")}</li>
          <li>{t("privacy.rights.items.objection")}</li>
        </ul>
      </section>

      <section className="mb-6">
        <h2 className="mb-2 text-lg font-semibold text-text-primary">{t("privacy.cookies.heading")}</h2>
        <p className="text-sm text-text-secondary">{t("privacy.cookies.description")}</p>
      </section>

      <section className="mb-6">
        <h2 className="mb-2 text-lg font-semibold text-text-primary">{t("privacy.subprocessors.heading")}</h2>
        <p className="mb-2 text-sm text-text-secondary">{t("privacy.subprocessors.description")}</p>
        <p className="text-sm italic text-text-tertiary">{t("privacy.subprocessors.placeholder")}</p>
      </section>

      <section className="mb-6">
        <h2 className="mb-2 text-lg font-semibold text-text-primary">{t("privacy.dpo.heading")}</h2>
        <p className="mb-2 text-sm text-text-secondary">{t("privacy.dpo.description")}</p>
        <p className="text-sm italic text-text-tertiary">{t("privacy.dpo.placeholder")}</p>
      </section>

      <section className="mb-6">
        <h2 className="mb-2 text-lg font-semibold text-text-primary">{t("privacy.updates.heading")}</h2>
        <p className="text-sm text-text-secondary">{t("privacy.updates.description")}</p>
      </section>

      <Link to="/login" className="text-sm text-signal hover:underline">
        {t("backToLogin")}
      </Link>
    </div>
  );
}
