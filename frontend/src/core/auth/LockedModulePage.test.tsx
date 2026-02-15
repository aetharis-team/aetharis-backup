import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import LockedModulePage from "./LockedModulePage";

describe("LockedModulePage", () => {
  it("renders lock icon and heading", () => {
    render(<LockedModulePage />);
    expect(screen.getByText("Module Premium")).toBeInTheDocument();
  });

  it("shows default message when no moduleName", () => {
    render(<LockedModulePage />);
    expect(
      screen.getByText("Ce module requiert un abonnement Premium."),
    ).toBeInTheDocument();
  });

  it("shows module name in message when provided", () => {
    render(<LockedModulePage moduleName="Globe 3D" />);
    expect(
      screen.getByText("Le module Globe 3D requiert un abonnement Premium."),
    ).toBeInTheDocument();
  });

  it("has data-testid for integration", () => {
    render(<LockedModulePage />);
    expect(screen.getByTestId("locked-module-page")).toBeInTheDocument();
  });
});
