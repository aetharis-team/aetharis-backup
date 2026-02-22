import "@testing-library/jest-dom/vitest";
import i18next from "i18next";
import { initReactI18next } from "react-i18next";

// Initialize global i18next instance for class components that use i18next.t() directly
// (e.g. ErrorBoundary which cannot use hooks)
if (!i18next.isInitialized) {
  i18next.use(initReactI18next).init({
    lng: "en",
    fallbackLng: "en",
    ns: ["common"],
    defaultNS: "common",
    resources: {
      en: {
        common: {
          errorBoundary: { title: "Something went wrong", reload: "Reload", retry: "Try again" },
          formulas: { loading: "Loading formulas...", error: "Error loading formulas", empty: "No formulas for this module.", resetToGlobal: "Reset to global", result: "Result" },
          actions: { save: "Save", cancel: "Cancel", delete: "Delete", confirm: "Confirm", download: "Download", close: "Close", ok: "OK", load: "Load", reset: "Reset", reload: "Reload" },
          errors: { generic: "An error occurred", network: "Network error", unauthorized: "Session expired, please sign in again" },
          nav: { admin: "Admin", settings: "Settings", logout: "Logout" },
          tier: { free: "Free", premium: "Premium", admin: "Admin" },
          cookie: { message: "This site uses essential cookies only (authentication). No tracking cookies are used.", accept: "OK, understood" },
          language: { en: "English", fr: "French" },
          pagination: { previous: "Previous", next: "Next", pageOf: "Page {{page}} of {{totalPages}}" },
        },
      },
    },
    interpolation: { escapeValue: false },
  });
}
