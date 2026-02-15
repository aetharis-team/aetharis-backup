import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import LockedModulePage from "./LockedModulePage";

function renderLocked(props: { moduleName?: string } = {}) {
  return render(
    <I18nextProvider i18n={testI18n}>
      <LockedModulePage {...props} />
    </I18nextProvider>,
  );
}

describe("LockedModulePage", () => {
  it("renders lock icon and heading", () => {
    renderLocked();
    expect(screen.getByText("Premium Module")).toBeInTheDocument();
  });

  it("shows default message when no moduleName", () => {
    renderLocked();
    expect(
      screen.getByText("This module requires a Premium subscription."),
    ).toBeInTheDocument();
  });

  it("shows module name in message when provided", () => {
    renderLocked({ moduleName: "Globe 3D" });
    expect(
      screen.getByText("The Globe 3D module requires a Premium subscription."),
    ).toBeInTheDocument();
  });

  it("has data-testid for integration", () => {
    renderLocked();
    expect(screen.getByTestId("locked-module-page")).toBeInTheDocument();
  });
});
