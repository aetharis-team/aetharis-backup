import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { I18nextProvider } from "react-i18next";
import { toast } from "sonner";
import { testI18n } from "@/test/test-utils";
import SearchTab from "./SearchTab";

const mockUseCatalogs = vi.fn();
const mockUseQueryCatalog = vi.fn();
const mockUseCrossmatch = vi.fn();
const mockUseLLMStatus = vi.fn();
const mockUseInterpretQuery = vi.fn();

vi.mock("../hooks", () => ({
  useCatalogs: () => mockUseCatalogs(),
  useQueryCatalog: () => mockUseQueryCatalog(),
  useCrossmatch: () => mockUseCrossmatch(),
  useLLMStatus: () => mockUseLLMStatus(),
  useInterpretQuery: () => mockUseInterpretQuery(),
  useResolveObject: vi.fn().mockReturnValue({ data: undefined, isLoading: false, isError: false }),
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

const defaultQueryState = {
  data: undefined,
  isLoading: false,
  isFetching: false,
  isError: false,
  error: null,
};

describe("SearchTab", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockUseCatalogs.mockReturnValue({
      data: {
        catalogs: {
          gaia: { name: "Gaia DR3", description: "ESA Gaia", bands: ["G"], wavelength: "optical", coverage: "all-sky" },
        },
      },
      isLoading: false,
    });
    mockUseQueryCatalog.mockReturnValue(defaultQueryState);
    mockUseCrossmatch.mockReturnValue(defaultQueryState);
    mockUseLLMStatus.mockReturnValue({ data: { available: false }, isLoading: false });
    mockUseInterpretQuery.mockReturnValue({ mutate: vi.fn(), isPending: false });
  });

  it("renders coordinate inputs and search button", () => {
    render(<SearchTab onSearchResults={vi.fn()} onCrossmatchResults={vi.fn()} />, { wrapper: createWrapper() });
    expect(screen.getByLabelText(/RA/)).toBeInTheDocument();
    expect(screen.getByLabelText(/Dec/)).toBeInTheDocument();
    expect(screen.getByLabelText(/Radius/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^search$/i })).toBeInTheDocument();
  });

  it("renders name resolver input", () => {
    render(<SearchTab onSearchResults={vi.fn()} onCrossmatchResults={vi.fn()} />, { wrapper: createWrapper() });
    expect(screen.getByLabelText(/object name/i)).toBeInTheDocument();
  });

  it("disables search button until coordinates are modified", () => {
    render(<SearchTab onSearchResults={vi.fn()} onCrossmatchResults={vi.fn()} />, { wrapper: createWrapper() });
    expect(screen.getByRole("button", { name: /^search$/i })).toBeDisabled();
  });

  it("shows catalog selector in search mode", () => {
    render(<SearchTab onSearchResults={vi.fn()} onCrossmatchResults={vi.fn()} />, { wrapper: createWrapper() });
    expect(screen.getByText("Catalogs")).toBeInTheDocument();
    expect(screen.getByText("Gaia DR3")).toBeInTheDocument();
  });

  it("switches to crossmatch mode and shows options", async () => {
    const user = userEvent.setup();
    render(<SearchTab onSearchResults={vi.fn()} onCrossmatchResults={vi.fn()} />, { wrapper: createWrapper() });
    await user.click(screen.getByRole("button", { name: /cross-match/i }));
    expect(screen.getByLabelText(/max separation/i)).toBeInTheDocument();
    expect(screen.getByText("2MASS")).toBeInTheDocument();
  });

  it("renders natural language section", () => {
    render(<SearchTab onSearchResults={vi.fn()} onCrossmatchResults={vi.fn()} />, { wrapper: createWrapper() });
    expect(screen.getByText(/natural language/i)).toBeInTheDocument();
  });

  it("shows error when query fails", () => {
    mockUseQueryCatalog.mockReturnValue({
      ...defaultQueryState,
      isError: true,
      error: new Error("Network error"),
    });
    render(<SearchTab onSearchResults={vi.fn()} onCrossmatchResults={vi.fn()} />, { wrapper: createWrapper() });
    expect(screen.getByRole("alert")).toHaveTextContent(/network error/i);
  });

  it("shows toast when search query fails (#248)", async () => {
    const toastSpy = vi.spyOn(toast, "error");
    const user = userEvent.setup();
    const Wrapper = createWrapper();
    const onSearch = vi.fn();

    // Start with valid state, no error
    const { rerender } = render(
      <Wrapper>
        <SearchTab
          onSearchResults={onSearch}
          onCrossmatchResults={vi.fn()}
          loadedParams={{ ra: 10, dec: 20, radius: 0.5 }}
          onParamsConsumed={vi.fn()}
        />
      </Wrapper>,
    );

    // Click search to set searchEnabled=true
    await user.click(screen.getByRole("button", { name: /^search$/i }));

    // Now simulate the query returning an error
    mockUseQueryCatalog.mockReturnValue({
      ...defaultQueryState,
      isError: true,
      error: new Error("Internal Server Error"),
    });

    rerender(
      <Wrapper>
        <SearchTab
          onSearchResults={onSearch}
          onCrossmatchResults={vi.fn()}
        />
      </Wrapper>,
    );

    expect(toastSpy).toHaveBeenCalledWith("Search query failed");
    toastSpy.mockRestore();
  });
});
