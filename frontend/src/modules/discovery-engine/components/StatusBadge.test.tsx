import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import StatusBadge from "./StatusBadge";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";

describe("StatusBadge", () => {
  it("renders the status text", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <StatusBadge status="new" />
      </I18nextProvider>
    );
    expect(screen.getByText("new")).toBeInTheDocument();
  });

  it("applies signal color for new status", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <StatusBadge status="new" />
      </I18nextProvider>
    );
    expect(screen.getByText("new")).toHaveClass("text-signal");
  });

  it("applies emission color for reviewed status", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <StatusBadge status="reviewed" />
      </I18nextProvider>
    );
    expect(screen.getByText("reviewed")).toHaveClass("text-emission");
  });

  it("applies frost color for archived status", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <StatusBadge status="archived" />
      </I18nextProvider>
    );
    expect(screen.getByText("archived")).toHaveClass("text-frost");
  });

  it("applies flare color for false_positive status", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <StatusBadge status="false_positive" />
      </I18nextProvider>
    );
    expect(screen.getByText("false_positive")).toHaveClass("text-flare");
  });
});
