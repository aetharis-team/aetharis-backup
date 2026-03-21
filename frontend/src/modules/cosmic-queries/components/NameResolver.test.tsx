import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import NameResolver from "./NameResolver";

vi.mock("../hooks", () => ({
  useResolveObject: vi.fn().mockReturnValue({
    data: undefined,
    isLoading: false,
    isError: false,
  }),
}));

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

describe("NameResolver", () => {
  it("renders input and resolve button", () => {
    render(<NameResolver onResolved={vi.fn()} />, { wrapper: createWrapper() });
    expect(screen.getByLabelText(/object name/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /resolve/i })).toBeInTheDocument();
  });

  it("disables resolve button when input is empty", () => {
    render(<NameResolver onResolved={vi.fn()} />, { wrapper: createWrapper() });
    expect(screen.getByRole("button", { name: /resolve/i })).toBeDisabled();
  });

  it("enables resolve button when name is typed", async () => {
    const user = userEvent.setup();
    render(<NameResolver onResolved={vi.fn()} />, { wrapper: createWrapper() });
    await user.type(screen.getByLabelText(/object name/i), "M31");
    expect(screen.getByRole("button", { name: /resolve/i })).not.toBeDisabled();
  });
});
