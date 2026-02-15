import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import CookieBanner from "./CookieBanner";

function renderBanner() {
  return render(
    <I18nextProvider i18n={testI18n}>
      <CookieBanner />
    </I18nextProvider>,
  );
}

describe("CookieBanner", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.clearAllMocks();
  });

  it("is visible when no consent in localStorage", () => {
    renderBanner();
    expect(screen.getByTestId("cookie-banner")).toBeInTheDocument();
    expect(screen.getByText(/essential cookies only/i)).toBeInTheDocument();
  });

  it("hides after clicking OK", async () => {
    const user = userEvent.setup();
    renderBanner();
    await user.click(screen.getByRole("button", { name: /ok/i }));
    expect(screen.queryByTestId("cookie-banner")).not.toBeInTheDocument();
  });

  it("sets localStorage on accept", async () => {
    const user = userEvent.setup();
    renderBanner();
    await user.click(screen.getByRole("button", { name: /ok/i }));
    expect(localStorage.getItem("aetharis-cookie-consent")).toBe("true");
  });

  it("does not render when already accepted", () => {
    localStorage.setItem("aetharis-cookie-consent", "true");
    renderBanner();
    expect(screen.queryByTestId("cookie-banner")).not.toBeInTheDocument();
  });
});
