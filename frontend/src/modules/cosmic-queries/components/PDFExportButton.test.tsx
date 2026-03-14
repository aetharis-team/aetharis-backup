import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import PDFExportButton from "./PDFExportButton";

function createWrapper() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return function Wrapper({ children }: { children: React.ReactNode }) {
    return (
      <I18nextProvider i18n={testI18n}>
        <QueryClientProvider client={qc}>{children}</QueryClientProvider>
      </I18nextProvider>
    );
  };
}

describe("PDFExportButton", () => {
  it("renders export button", () => {
    render(
      <PDFExportButton queryResults={[]} anomalyResult={null} />,
      { wrapper: createWrapper() },
    );
    expect(screen.getByRole("button", { name: /export pdf/i })).toBeInTheDocument();
  });

  it("is disabled when disabled prop is true", () => {
    render(
      <PDFExportButton queryResults={[]} anomalyResult={null} disabled={true} />,
      { wrapper: createWrapper() },
    );
    expect(screen.getByRole("button", { name: /export pdf/i })).toBeDisabled();
  });

  it("is disabled when no results", () => {
    render(
      <PDFExportButton queryResults={[]} anomalyResult={null} disabled />,
      { wrapper: createWrapper() },
    );
    expect(screen.getByRole("button")).toBeDisabled();
  });
});
