import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import NotFoundPage from "./NotFoundPage";

const mockNavigate = vi.fn();

vi.mock("react-router", async () => {
  const actual = await vi.importActual<typeof import("react-router")>("react-router");
  return { ...actual, useNavigate: () => mockNavigate };
});

function renderPage() {
  return render(
    <I18nextProvider i18n={testI18n}>
      <MemoryRouter>
        <NotFoundPage />
      </MemoryRouter>
    </I18nextProvider>,
  );
}

describe("NotFoundPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders page title", () => {
    renderPage();
    expect(screen.getByText("Sector not found")).toBeInTheDocument();
  });

  it("renders error message", () => {
    renderPage();
    expect(
      screen.getByText(/don't match any known sector/),
    ).toBeInTheDocument();
  });

  it("renders back home button", () => {
    renderPage();
    expect(screen.getByRole("button", { name: "Return to base" })).toBeInTheDocument();
  });

  it("navigates to home on button click", async () => {
    const user = userEvent.setup();
    renderPage();
    await user.click(screen.getByRole("button", { name: "Return to base" }));
    expect(mockNavigate).toHaveBeenCalledWith("/");
  });

  it("renders 404 code as decorative", () => {
    renderPage();
    const code = screen.getByText("404");
    expect(code).toHaveAttribute("aria-hidden", "true");
  });
});
