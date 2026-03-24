import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import AladinStatusOverlay from "./AladinStatusOverlay";

function renderOverlay(props: Partial<React.ComponentProps<typeof AladinStatusOverlay>> = {}) {
  const defaultProps: React.ComponentProps<typeof AladinStatusOverlay> = {
    status: "ready",
    error: null,
    sourcesCount: 10,
    maxSources: 500,
    ...props,
  };

  return render(
    <I18nextProvider i18n={testI18n}>
      <AladinStatusOverlay {...defaultProps} />
    </I18nextProvider>,
  );
}

describe("AladinStatusOverlay", () => {
  it("shows loading spinner when status is loading", () => {
    renderOverlay({ status: "loading" });
    expect(screen.getByRole("status")).toBeInTheDocument();
  });

  it("shows loading spinner when status is idle", () => {
    renderOverlay({ status: "idle" });
    expect(screen.getByRole("status")).toBeInTheDocument();
  });

  it("shows error message and link when status is error", () => {
    renderOverlay({ status: "error", error: "Connection failed" });
    expect(screen.getByText("Connection failed")).toBeInTheDocument();
    expect(screen.getByRole("link")).toHaveAttribute(
      "href",
      "https://aladin.cds.unistra.fr/AladinLite/",
    );
  });

  it("shows no-webgl2 message when status is no-webgl2", () => {
    renderOverlay({ status: "no-webgl2" });
    expect(screen.getByText(/webgl2/i)).toBeInTheDocument();
    expect(screen.getByRole("link")).toHaveAttribute(
      "href",
      "https://aladin.cds.unistra.fr/AladinLite/",
    );
  });

  it("shows truncation warning when ready and sources exceed max", () => {
    renderOverlay({ status: "ready", sourcesCount: 600, maxSources: 500 });
    expect(screen.getByText(/500/)).toBeInTheDocument();
  });

  it("renders nothing visible when ready and sources within limit", () => {
    const { container } = renderOverlay({ status: "ready", sourcesCount: 100, maxSources: 500 });
    // Only the empty fragment wrapper -- no visible overlay divs
    expect(container.querySelector(".absolute")).not.toBeInTheDocument();
  });
});
