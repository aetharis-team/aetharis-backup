import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import TermsPage from "./TermsPage";

function renderPage() {
  return render(
    <I18nextProvider i18n={testI18n}>
      <MemoryRouter>
        <TermsPage />
      </MemoryRouter>
    </I18nextProvider>,
  );
}

describe("TermsPage", () => {
  it("renders title", () => {
    renderPage();
    expect(screen.getByText("Terms of Service")).toBeInTheDocument();
  });

  it("renders key sections", () => {
    renderPage();
    expect(screen.getByText("Intellectual Property")).toBeInTheDocument();
    expect(screen.getByText("User Responsibilities")).toBeInTheDocument();
    expect(screen.getByText("Limitation of Liability")).toBeInTheDocument();
    expect(screen.getByText("Governing Law")).toBeInTheDocument();
  });

  it("renders termination section", () => {
    renderPage();
    expect(screen.getByText("Termination")).toBeInTheDocument();
  });

  it("renders responsibility items", () => {
    renderPage();
    expect(screen.getByText(/Provide accurate registration/)).toBeInTheDocument();
    expect(screen.getByText(/Respect usage quotas/)).toBeInTheDocument();
  });
});
