import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import NLQueryInput from "./NLQueryInput";

const mockMutate = vi.fn();
const mockUseInterpretQuery = vi.fn();

vi.mock("../hooks", () => ({
  useInterpretQuery: () => mockUseInterpretQuery(),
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

describe("NLQueryInput", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockUseInterpretQuery.mockReturnValue({
      mutate: mockMutate,
      isPending: false,
    });
  });

  it("renders textarea and interpret button", () => {
    render(
      <NLQueryInput onParamsParsed={vi.fn()} isLLMAvailable={true} />,
      { wrapper: createWrapper() },
    );
    expect(screen.getByRole("textbox")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /interpret/i })).toBeInTheDocument();
  });

  it("shows green badge when LLM available", () => {
    const { container } = render(
      <NLQueryInput onParamsParsed={vi.fn()} isLLMAvailable={true} />,
      { wrapper: createWrapper() },
    );
    const badge = container.querySelector(".bg-aurora");
    expect(badge).toBeInTheDocument();
  });

  it("shows red badge when LLM unavailable", () => {
    const { container } = render(
      <NLQueryInput onParamsParsed={vi.fn()} isLLMAvailable={false} />,
      { wrapper: createWrapper() },
    );
    const badge = container.querySelector(".bg-flare");
    expect(badge).toBeInTheDocument();
  });

  it("disables interpret button when textarea is empty", () => {
    render(
      <NLQueryInput onParamsParsed={vi.fn()} isLLMAvailable={true} />,
      { wrapper: createWrapper() },
    );
    expect(screen.getByRole("button", { name: /interpret/i })).toBeDisabled();
  });

  it("enables interpret button when textarea has text", async () => {
    const user = userEvent.setup();
    render(
      <NLQueryInput onParamsParsed={vi.fn()} isLLMAvailable={true} />,
      { wrapper: createWrapper() },
    );
    await user.type(screen.getByRole("textbox"), "bright stars near M31");
    expect(screen.getByRole("button", { name: /interpret/i })).toBeEnabled();
  });

  it("shows loading state when interpreting", () => {
    mockUseInterpretQuery.mockReturnValue({
      mutate: mockMutate,
      isPending: true,
    });
    render(
      <NLQueryInput onParamsParsed={vi.fn()} isLLMAvailable={true} />,
      { wrapper: createWrapper() },
    );
    // Button should be disabled during loading
    expect(screen.getByRole("button", { name: /interpret/i })).toBeDisabled();
  });

  it("calls mutate on interpret click", async () => {
    const user = userEvent.setup();
    render(
      <NLQueryInput onParamsParsed={vi.fn()} isLLMAvailable={true} />,
      { wrapper: createWrapper() },
    );
    await user.type(screen.getByRole("textbox"), "stars near M31");
    await user.click(screen.getByRole("button", { name: /interpret/i }));
    expect(mockMutate).toHaveBeenCalledWith(
      { query: "stars near M31" },
      expect.objectContaining({ onSuccess: expect.any(Function), onError: expect.any(Function) }),
    );
  });

  it("shows pipeline steps during interpretation", async () => {
    const user = userEvent.setup();
    render(
      <NLQueryInput onParamsParsed={vi.fn()} isLLMAvailable={true} />,
      { wrapper: createWrapper() },
    );
    await user.type(screen.getByRole("textbox"), "stars near M31");
    await user.click(screen.getByRole("button", { name: /interpret/i }));

    // The "Analyzing query..." step should appear
    await waitFor(() => {
      expect(screen.getByText(/analyzing query/i)).toBeInTheDocument();
    });
  });

  it("calls onParamsParsed via Apply button after successful interpretation", async () => {
    const onParamsParsed = vi.fn();
    const mockResponse = {
      success: true,
      intent: "search_region",
      ra: 83.63,
      dec: -5.39,
      catalogs: ["gaia"],
    };

    // Simulate successful mutation
    mockMutate.mockImplementation((_req: unknown, opts: { onSuccess: (data: typeof mockResponse) => void }) => {
      opts.onSuccess(mockResponse);
    });

    const user = userEvent.setup();
    render(
      <NLQueryInput onParamsParsed={onParamsParsed} isLLMAvailable={true} />,
      { wrapper: createWrapper() },
    );
    await user.type(screen.getByRole("textbox"), "search Orion");
    await user.click(screen.getByRole("button", { name: /interpret/i }));

    // Wait for preview panel to appear
    await waitFor(() => {
      expect(screen.getByText(/search with these parameters/i)).toBeInTheDocument();
    });

    await user.click(screen.getByText(/search with these parameters/i));
    expect(onParamsParsed).toHaveBeenCalledWith(mockResponse);
  });

  it("shows error on mutation failure", async () => {
    mockMutate.mockImplementation((_req: unknown, opts: { onError: (err: Error) => void }) => {
      opts.onError(new Error("Server error"));
    });

    const user = userEvent.setup();
    render(
      <NLQueryInput onParamsParsed={vi.fn()} isLLMAvailable={true} />,
      { wrapper: createWrapper() },
    );
    await user.type(screen.getByRole("textbox"), "test query");
    await user.click(screen.getByRole("button", { name: /interpret/i }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("Server error");
    });
  });
});
