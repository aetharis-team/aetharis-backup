import { Link } from "react-router";
import { useTranslation } from "react-i18next";

export default function TermsPage() {
  const { t } = useTranslation("legal");

  return (
    <div className="mx-auto max-w-3xl px-6 py-12">
      <h1 className="mb-2 text-2xl font-bold text-text-primary">{t("terms.title")}</h1>
      <p className="mb-8 text-sm text-text-tertiary">{t("terms.lastUpdated")}</p>
      <p className="mb-6 text-sm text-text-secondary">{t("terms.intro")}</p>

      <section className="mb-6">
        <h2 className="mb-2 text-lg font-semibold text-text-primary">{t("terms.ip.heading")}</h2>
        <p className="text-sm text-text-secondary">{t("terms.ip.description")}</p>
      </section>

      <section className="mb-6">
        <h2 className="mb-2 text-lg font-semibold text-text-primary">{t("terms.responsibilities.heading")}</h2>
        <ul className="list-disc pl-5 text-sm text-text-secondary space-y-1">
          <li>{t("terms.responsibilities.items.accurate")}</li>
          <li>{t("terms.responsibilities.items.secure")}</li>
          <li>{t("terms.responsibilities.items.lawful")}</li>
          <li>{t("terms.responsibilities.items.respect")}</li>
        </ul>
      </section>

      <section className="mb-6">
        <h2 className="mb-2 text-lg font-semibold text-text-primary">{t("terms.liability.heading")}</h2>
        <p className="text-sm text-text-secondary">{t("terms.liability.description")}</p>
      </section>

      <section className="mb-6">
        <h2 className="mb-2 text-lg font-semibold text-text-primary">{t("terms.law.heading")}</h2>
        <p className="text-sm text-text-secondary">{t("terms.law.description")}</p>
      </section>

      <section className="mb-6">
        <h2 className="mb-2 text-lg font-semibold text-text-primary">{t("terms.termination.heading")}</h2>
        <p className="text-sm text-text-secondary">{t("terms.termination.description")}</p>
      </section>

      <Link to="/login" className="text-sm text-signal hover:underline">
        {t("backToLogin")}
      </Link>
    </div>
  );
}
