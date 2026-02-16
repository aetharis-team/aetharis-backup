import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router";
import { Eye, EyeOff } from "lucide-react";
import { useTranslation } from "react-i18next";
import { useAuthStore } from "@/store/auth";
import { registerSchema, type RegisterFormData } from "./auth-schemas";

export default function Register() {
  const { t } = useTranslation("auth");
  const register = useAuthStore((s) => s.register);
  const isLoading = useAuthStore((s) => s.isLoading);
  const error = useAuthStore((s) => s.error);
  const clearError = useAuthStore((s) => s.clearError);
  const navigate = useNavigate();

  useEffect(() => {
    clearError();
  }, [clearError]);

  const [formData, setFormData] = useState<RegisterFormData>({
    email: "",
    password: "",
    confirmPassword: "",
    consent: false,
    newsletterOptIn: false,
  });
  const [errors, setErrors] = useState<Partial<Record<string, string>>>({});
  const [showPassword, setShowPassword] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setErrors({});

    const result = registerSchema.safeParse(formData);
    if (!result.success) {
      const fieldErrors: Record<string, string> = {};
      for (const issue of result.error.issues) {
        const key = issue.path[0] as string;
        fieldErrors[key] = t(issue.message);
      }
      setErrors(fieldErrors);
      return;
    }

    await register(
      result.data.email,
      result.data.password,
      result.data.consent,
      result.data.newsletterOptIn,
    );

    const storeError = useAuthStore.getState().error;
    if (!storeError) {
      navigate("/login");
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-void px-4">
      <div className="w-full max-w-md rounded-lg border border-graphite bg-obsidian p-8">
        <h1 className="mb-2 font-display text-2xl font-bold text-text-primary">
          {t("register.title")}
        </h1>
        <p className="mb-6 text-sm text-text-secondary">
          {t("register.subtitle")}
        </p>

        <form onSubmit={handleSubmit} noValidate className="space-y-4">
          <div>
            <label htmlFor="email" className="mb-1 block text-sm text-text-secondary">
              {t("register.email")}
            </label>
            <input
              id="email"
              type="email"
              autoComplete="email"
              value={formData.email}
              onChange={(e) => setFormData((f) => ({ ...f, email: e.target.value }))}
              className="w-full rounded-md border border-graphite bg-slate px-3 py-2 text-text-primary placeholder:text-text-tertiary focus:border-stellar focus:outline-none"
              placeholder={t("register.emailPlaceholder")}
            />
            {errors.email && (
              <p className="mt-1 text-sm text-flare">{errors.email}</p>
            )}
          </div>

          <div>
            <label htmlFor="password" className="mb-1 block text-sm text-text-secondary">
              {t("register.password")}
            </label>
            <div className="relative">
              <input
                id="password"
                type={showPassword ? "text" : "password"}
                autoComplete="new-password"
                value={formData.password}
                onChange={(e) => setFormData((f) => ({ ...f, password: e.target.value }))}
                className="w-full rounded-md border border-graphite bg-slate px-3 py-2 pr-10 text-text-primary placeholder:text-text-tertiary focus:border-stellar focus:outline-none"
                placeholder={t("register.passwordPlaceholder")}
              />
              <button
                type="button"
                onClick={() => setShowPassword((v) => !v)}
                aria-label={showPassword ? t("register.hidePassword") : t("register.showPassword")}
                className="absolute right-2 top-1/2 -translate-y-1/2 text-text-tertiary hover:text-text-secondary"
                tabIndex={-1}
              >
                {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
              </button>
            </div>
            {errors.password && (
              <p className="mt-1 text-sm text-flare">{errors.password}</p>
            )}
          </div>

          <div>
            <label htmlFor="confirmPassword" className="mb-1 block text-sm text-text-secondary">
              {t("register.confirmPassword")}
            </label>
            <input
              id="confirmPassword"
              type={showPassword ? "text" : "password"}
              autoComplete="new-password"
              value={formData.confirmPassword}
              onChange={(e) => setFormData((f) => ({ ...f, confirmPassword: e.target.value }))}
              className="w-full rounded-md border border-graphite bg-slate px-3 py-2 text-text-primary placeholder:text-text-tertiary focus:border-stellar focus:outline-none"
              placeholder={t("register.confirmPasswordPlaceholder")}
            />
            {errors.confirmPassword && (
              <p className="mt-1 text-sm text-flare">{errors.confirmPassword}</p>
            )}
          </div>

          <div className="space-y-3">
            <label className="flex items-start gap-2">
              <input
                type="checkbox"
                checked={formData.consent}
                onChange={(e) => setFormData((f) => ({ ...f, consent: e.target.checked }))}
                className="mt-1 rounded border-graphite bg-slate"
                data-testid="consent-checkbox"
              />
              <span className="text-sm text-text-secondary">
                {t("register.consent")}{" "}
                <Link to="/privacy" className="text-signal hover:underline">
                  {t("register.privacyPolicy")}
                </Link>
              </span>
            </label>
            {errors.consent && (
              <p className="text-sm text-flare">{errors.consent}</p>
            )}

            <label className="flex items-start gap-2">
              <input
                type="checkbox"
                checked={formData.newsletterOptIn}
                onChange={(e) => setFormData((f) => ({ ...f, newsletterOptIn: e.target.checked }))}
                className="mt-1 rounded border-graphite bg-slate"
                data-testid="newsletter-checkbox"
              />
              <span className="text-sm text-text-secondary">
                {t("register.newsletter")}
              </span>
            </label>
          </div>

          {error && (
            <p className="text-sm text-flare">{error}</p>
          )}

          <button
            type="submit"
            disabled={isLoading}
            className="w-full rounded-md bg-stellar px-4 py-2 font-medium text-void transition-colors hover:bg-stellar/90 disabled:opacity-50"
          >
            {isLoading ? t("register.submitting") : t("register.submit")}
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-text-secondary">
          {t("register.hasAccount")}{" "}
          <Link to="/login" className="text-signal hover:underline">
            {t("register.signIn")}
          </Link>
        </p>
      </div>
    </div>
  );
}
