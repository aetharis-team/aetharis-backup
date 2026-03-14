import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router";
import { Eye, EyeOff } from "lucide-react";
import { useTranslation } from "react-i18next";
import { useAuthStore } from "@/store/auth";
import { loginSchema, type LoginFormData } from "./auth-schemas";

const API_ERROR_KEYS: Record<string, string> = {
  "Invalid credentials": "errors.invalidCredentials",
  "Inactive user": "errors.inactiveUser",
  "Login failed": "errors.loginFailed",
};

export default function Login() {
  const { t } = useTranslation("auth");
  const login = useAuthStore((s) => s.login);
  const isLoading = useAuthStore((s) => s.isLoading);
  const isInitializing = useAuthStore((s) => s.isInitializing);
  const error = useAuthStore((s) => s.error);
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  const checkSession = useAuthStore((s) => s.checkSession);
  const clearError = useAuthStore((s) => s.clearError);
  const navigate = useNavigate();

  const [formData, setFormData] = useState<LoginFormData>({ email: "", password: "" });
  const [errors, setErrors] = useState<Partial<Record<keyof LoginFormData, string>>>({});
  const [showPassword, setShowPassword] = useState(false);

  useEffect(() => {
    if (isInitializing) {
      checkSession();
    }
  }, [isInitializing, checkSession]);

  useEffect(() => {
    clearError();
  }, [clearError]);

  useEffect(() => {
    if (isAuthenticated) {
      navigate("/", { replace: true });
    }
  }, [isAuthenticated, navigate]);

  if (isInitializing) {
    return null;
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setErrors({});

    const result = loginSchema.safeParse(formData);
    if (!result.success) {
      const fieldErrors: typeof errors = {};
      for (const issue of result.error.issues) {
        const key = issue.path[0] as keyof LoginFormData;
        fieldErrors[key] = t(issue.message);
      }
      setErrors(fieldErrors);
      return;
    }

    await login(result.data.email, result.data.password);
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-void px-4">
      <div className="w-full max-w-md rounded-lg border border-graphite bg-obsidian p-8">
        <h1 className="mb-2 font-display text-2xl font-bold text-text-primary">
          {t("login.title")}
        </h1>
        <p className="mb-6 text-sm text-text-secondary">
          {t("login.subtitle")}
        </p>

        <form onSubmit={handleSubmit} noValidate className="space-y-4">
          <div>
            <label htmlFor="email" className="mb-1 block text-sm text-text-secondary">
              {t("login.email")}
            </label>
            <input
              id="email"
              type="email"
              autoComplete="email"
              value={formData.email}
              onChange={(e) => setFormData((f) => ({ ...f, email: e.target.value }))}
              className="w-full rounded-md border border-graphite bg-slate px-3 py-2 text-text-primary placeholder:text-text-tertiary focus:border-stellar focus:outline-none"
              placeholder={t("login.emailPlaceholder")}
            />
            {errors.email && (
              <p className="mt-1 text-sm text-flare">{errors.email}</p>
            )}
          </div>

          <div>
            <label htmlFor="password" className="mb-1 block text-sm text-text-secondary">
              {t("login.password")}
            </label>
            <div className="relative">
              <input
                id="password"
                type={showPassword ? "text" : "password"}
                autoComplete="current-password"
                value={formData.password}
                onChange={(e) => setFormData((f) => ({ ...f, password: e.target.value }))}
                className="w-full rounded-md border border-graphite bg-slate px-3 py-2 pr-10 text-text-primary placeholder:text-text-tertiary focus:border-stellar focus:outline-none"
                placeholder={t("login.passwordPlaceholder")}
              />
              <button
                type="button"
                onClick={() => setShowPassword((v) => !v)}
                aria-label={showPassword ? t("login.hidePassword") : t("login.showPassword")}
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

          {error && (
            <p className="text-sm text-flare">
              {API_ERROR_KEYS[error] ? t(API_ERROR_KEYS[error]) : error}
            </p>
          )}

          <button
            type="submit"
            disabled={isLoading}
            className="w-full rounded-md bg-stellar px-4 py-2 font-medium text-void transition-colors hover:bg-stellar/90 disabled:opacity-50"
          >
            {isLoading ? t("login.submitting") : t("login.submit")}
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-text-secondary">
          {t("login.noAccount")}{" "}
          <Link to="/register" className="text-signal hover:underline">
            {t("login.createAccount")}
          </Link>
        </p>
      </div>
    </div>
  );
}
