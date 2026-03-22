import type { ReactElement, ReactNode } from "react";
import { Suspense } from "react";
import { render, type RenderOptions } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { I18nextProvider } from "react-i18next";
import { Toaster } from "sonner";
import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import modulesEn from "../../public/locales/en/modules.json";
import adminEn from "../../public/locales/en/admin.json";
import settingsEn from "../../public/locales/en/settings.json";
import legalEn from "../../public/locales/en/legal.json";

// Test i18n instance with inline resources (no HTTP backend)
const testI18n = i18n.createInstance();
testI18n.use(initReactI18next).init({
  lng: "en",
  fallbackLng: "en",
  ns: ["common", "auth", "modules", "admin", "settings", "legal"],
  defaultNS: "common",
  resources: {
    en: {
      common: {
        nav: { home: "Home", admin: "Admin", apiDocs: "API Docs", settings: "Settings", logout: "Logout" },
        home: { title: "Welcome to Aetharis", subtitle: "Explore space data with AI-powered modules" },
        tier: { free: "Free", premium: "Premium", admin: "Admin" },
        actions: { save: "Save", cancel: "Cancel", delete: "Delete", confirm: "Confirm", download: "Download", close: "Close", ok: "OK", load: "Load", reset: "Reset", reload: "Reload" },
        errors: { generic: "An error occurred", network: "Network error", unauthorized: "Session expired, please sign in again" },
        cookie: { message: "This site uses essential cookies only (authentication). No tracking cookies are used.", accept: "OK, understood" },
        language: { en: "English", fr: "French" },
        errorBoundary: { title: "Something went wrong", reload: "Reload", retry: "Try again" },
        formulas: { loading: "Loading formulas...", error: "Error loading formulas", empty: "No formulas for this module.", resetToGlobal: "Reset to global", result: "Result" },
        pagination: { previous: "Previous", next: "Next", pageOf: "Page {{page}} of {{totalPages}}" },
        status: { title: "System Status", toggle: "Toggle system status", overall: { ok: "All systems operational", degraded: "Partial degradation", error: "System error" }, services: { database: "Database", redis: "Cache", llm: "LLM" } },
        notFound: { title: "Sector not found", message: "The coordinates you entered don't match any known sector. Check your navigation path and try again.", backHome: "Return to base" },
      },
      auth: {
        login: { title: "Welcome back", subtitle: "Sign in to your Aetharis account", email: "Email", password: "Password", submit: "Sign in", submitting: "Signing in...", noAccount: "Don't have an account?", createAccount: "Create an account", emailPlaceholder: "you@example.com", passwordPlaceholder: "Enter your password" },
        register: { title: "Create account", subtitle: "Join Aetharis to explore the cosmos", email: "Email", password: "Password", confirmPassword: "Confirm password", consent: "I have read and accept the", privacyPolicy: "Privacy Policy", newsletter: "Subscribe to newsletter (optional)", submit: "Create account", submitting: "Creating account...", hasAccount: "Already have an account?", signIn: "Sign in", emailPlaceholder: "you@example.com", passwordPlaceholder: "Min. 8 characters", confirmPasswordPlaceholder: "Repeat password" },
        locked: { title: "Premium Module", description: "The {{moduleName}} module requires a Premium subscription.", descriptionGeneric: "This module requires a Premium subscription." },
        validation: { emailInvalid: "Invalid email address", passwordMin: "Password must be at least 8 characters", passwordRequired: "Password is required", passwordMismatch: "Passwords do not match", consentRequired: "You must accept the privacy policy" },
        errors: { invalidCredentials: "Invalid credentials", inactiveUser: "Account is inactive", loginFailed: "Login failed", registrationFailed: "Registration failed" },
      },
      modules: modulesEn,
      admin: adminEn,
      settings: settingsEn,
      legal: legalEn,
    },
  },
  interpolation: { escapeValue: false },
});

interface WrapperProps {
  children: ReactNode;
}

function createTestQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });
}

function AllProviders({ children }: WrapperProps) {
  const queryClient = createTestQueryClient();
  return (
    <I18nextProvider i18n={testI18n}>
      <QueryClientProvider client={queryClient}>
        <Toaster />
        <Suspense fallback={null}>
          <MemoryRouter>{children}</MemoryRouter>
        </Suspense>
      </QueryClientProvider>
    </I18nextProvider>
  );
}

function customRender(ui: ReactElement, options?: Omit<RenderOptions, "wrapper">) {
  return render(ui, { wrapper: AllProviders, ...options });
}

export { customRender as render, testI18n };
export { screen } from "@testing-library/react";
export { default as userEvent } from "@testing-library/user-event";
