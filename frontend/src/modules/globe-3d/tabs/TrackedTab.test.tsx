import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { toast } from "sonner";
import TrackedTab from "./TrackedTab";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";

const mockTracked = [
  {
    id: "t1",
    norad_id: 25544,
    custom_label: "ISS",
    custom_color: "#FF0000",
    notes: null,
    is_favorite: true,
    created_at: "2026-01-01T00:00:00Z",
  },
];

const mockUseTracked = vi.fn();
const mockUntrackObject = vi.fn();

vi.mock("../hooks", () => ({
  useTracked: () => mockUseTracked(),
  useTrackObject: () => ({ mutate: vi.fn(), isPending: false }),
  useUpdateTracked: () => ({ mutate: vi.fn(), isPending: false }),
  useUntrackObject: () => ({ mutate: mockUntrackObject, isPending: false }),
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

describe("TrackedTab", () => {
  it("renders list of tracked objects", () => {
    mockUseTracked.mockReturnValue({ data: mockTracked, isLoading: false });
    render(<TrackedTab />, { wrapper: createWrapper() });
    expect(screen.getByText("ISS")).toBeInTheDocument();
    expect(screen.getByText("Tracked Objects (1)")).toBeInTheDocument();
  });

  it("renders empty state when no tracked objects", () => {
    mockUseTracked.mockReturnValue({ data: [], isLoading: false });
    render(<TrackedTab />, { wrapper: createWrapper() });
    expect(screen.getByText(/No tracked objects yet/)).toBeInTheDocument();
  });

  it("shows form when Track New Object clicked", async () => {
    mockUseTracked.mockReturnValue({ data: [], isLoading: false });
    const user = userEvent.setup();
    render(<TrackedTab />, { wrapper: createWrapper() });
    await user.click(screen.getByRole("button", { name: "Track New Object" }));
    expect(screen.getByLabelText("NORAD ID")).toBeInTheDocument();
  });

  it("calls delete when Delete clicked on a card", async () => {
    mockUseTracked.mockReturnValue({ data: mockTracked, isLoading: false });
    const user = userEvent.setup();
    render(<TrackedTab />, { wrapper: createWrapper() });
    await user.click(screen.getByRole("button", { name: "Delete" }));
    expect(mockUntrackObject).toHaveBeenCalledWith("t1");
  });

  it("shows error alert and toast when useTracked query fails", () => {
    const toastSpy = vi.spyOn(toast, "error");
    mockUseTracked.mockReturnValue({ data: undefined, isLoading: false, isError: true });
    render(<TrackedTab />, { wrapper: createWrapper() });
    expect(screen.getByRole("alert")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("Failed to load tracked objects");
    expect(toastSpy).toHaveBeenCalledWith("Failed to load tracked objects");
    toastSpy.mockRestore();
  });
});
