import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import PrivacyPage from "./PrivacyPage";

function renderPage() {
  return render(
    <I18nextProvider i18n={testI18n}>
      <MemoryRouter>
        <PrivacyPage />
      </MemoryRouter>
    </I18nextProvider>,
  );
}

describe("PrivacyPage", () => {
  it("renders title", () => {
    renderPage();
    expect(screen.getByText("Privacy Policy")).toBeInTheDocument();
  });

  it("renders key sections", () => {
    renderPage();
    expect(screen.getByText("Data We Collect")).toBeInTheDocument();
    expect(screen.getByText("Purpose of Processing")).toBeInTheDocument();
    expect(screen.getByText("Your Rights")).toBeInTheDocument();
    expect(screen.getByText("Cookies")).toBeInTheDocument();
  });

  it("renders GDPR rights list", () => {
    renderPage();
    expect(screen.getByText(/Right of access/)).toBeInTheDocument();
    expect(screen.getByText(/Right to data portability/)).toBeInTheDocument();
    expect(screen.getByText(/Right to erasure/)).toBeInTheDocument();
  });

  it("renders DPO placeholder", () => {
    renderPage();
    expect(screen.getByText("Data Protection Officer")).toBeInTheDocument();
  });
});
