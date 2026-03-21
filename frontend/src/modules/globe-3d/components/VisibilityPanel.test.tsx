import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import VisibilityPanel from "./VisibilityPanel";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement, type ReactNode } from "react";

const mockMutate = vi.fn();

vi.mock("../hooks", () => ({
  useCheckVisibility: () => ({
    mutate: mockMutate,
    isPending: false,
  }),
}));

function createWrapper() {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });
  return function Wrapper({ children }: { children: ReactNode }) {
    return createElement(
      QueryClientProvider,
      { client: queryClient },
      createElement(I18nextProvider, { i18n: testI18n }, children),
    );
  };
}

describe("VisibilityPanel", () => {
  beforeEach(() => vi.clearAllMocks());

  it("renders nothing when noradId is null", () => {
    const { container } = render(<VisibilityPanel noradId={null} />, {
      wrapper: createWrapper(),
    });
    expect(container.firstChild).toBeNull();
  });

  it("renders form when noradId is provided", () => {
    render(<VisibilityPanel noradId={25544} />, {
      wrapper: createWrapper(),
    });
    expect(screen.getByText("Visibility -- NORAD 25544")).toBeInTheDocument();
    expect(screen.getByLabelText("Latitude")).toBeInTheDocument();
    expect(screen.getByLabelText("Longitude")).toBeInTheDocument();
    expect(screen.getByLabelText("Altitude (m)")).toBeInTheDocument();
    expect(screen.getByLabelText("Data source")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Check Visibility" })).toBeInTheDocument();
  });

  it("shows validation error for invalid latitude", async () => {
    const user = userEvent.setup();
    render(<VisibilityPanel noradId={25544} />, {
      wrapper: createWrapper(),
    });
    await user.type(screen.getByLabelText("Latitude"), "100");
    await user.type(screen.getByLabelText("Longitude"), "2");
    await user.click(screen.getByRole("button", { name: "Check Visibility" }));
    expect(screen.getByText("Latitude must be between -90 and 90")).toBeInTheDocument();
    expect(mockMutate).not.toHaveBeenCalled();
  });

  it("shows validation error for invalid longitude", async () => {
    const user = userEvent.setup();
    render(<VisibilityPanel noradId={25544} />, {
      wrapper: createWrapper(),
    });
    await user.type(screen.getByLabelText("Latitude"), "48");
    await user.type(screen.getByLabelText("Longitude"), "200");
    await user.click(screen.getByRole("button", { name: "Check Visibility" }));
    expect(screen.getByText("Longitude must be between -180 and 180")).toBeInTheDocument();
    expect(mockMutate).not.toHaveBeenCalled();
  });

  it("calls mutate with correct params on valid input", async () => {
    const user = userEvent.setup();
    render(<VisibilityPanel noradId={25544} />, {
      wrapper: createWrapper(),
    });
    await user.type(screen.getByLabelText("Latitude"), "48.8566");
    await user.type(screen.getByLabelText("Longitude"), "2.3522");
    await user.click(screen.getByRole("button", { name: "Check Visibility" }));
    expect(mockMutate).toHaveBeenCalledWith(
      {
        noradId: 25544,
        observer_lat: 48.8566,
        observer_lon: 2.3522,
        observer_alt: 0,
        source: "celestrak",
      },
      expect.objectContaining({
        onSuccess: expect.any(Function),
        onError: expect.any(Function),
      }),
    );
  });

  it("displays results when onSuccess is called", async () => {
    const user = userEvent.setup();
    mockMutate.mockImplementation((_args: unknown, opts: { onSuccess: (data: unknown) => void }) => {
      opts.onSuccess({
        norad_id: 25544,
        altitude_deg: 45.2,
        azimuth_deg: 120.3,
        distance_km: 800.5,
        is_visible: true,
      });
    });
    render(<VisibilityPanel noradId={25544} />, {
      wrapper: createWrapper(),
    });
    await user.type(screen.getByLabelText("Latitude"), "48");
    await user.type(screen.getByLabelText("Longitude"), "2");
    await user.click(screen.getByRole("button", { name: "Check Visibility" }));
    expect(screen.getByText("Visible")).toBeInTheDocument();
    expect(screen.getByText("45.20\u00B0")).toBeInTheDocument();
    expect(screen.getByText("120.30\u00B0")).toBeInTheDocument();
    expect(screen.getByText("800.5 km")).toBeInTheDocument();
  });

  it("displays not-visible state", async () => {
    const user = userEvent.setup();
    mockMutate.mockImplementation((_args: unknown, opts: { onSuccess: (data: unknown) => void }) => {
      opts.onSuccess({
        norad_id: 25544,
        altitude_deg: -10.0,
        azimuth_deg: 200.0,
        distance_km: 5000.0,
        is_visible: false,
      });
    });
    render(<VisibilityPanel noradId={25544} />, {
      wrapper: createWrapper(),
    });
    await user.type(screen.getByLabelText("Latitude"), "48");
    await user.type(screen.getByLabelText("Longitude"), "2");
    await user.click(screen.getByRole("button", { name: "Check Visibility" }));
    expect(screen.getByText("Not visible")).toBeInTheDocument();
  });

  it("displays error on compute failure", async () => {
    const user = userEvent.setup();
    mockMutate.mockImplementation((_args: unknown, opts: { onError: () => void }) => {
      opts.onError();
    });
    render(<VisibilityPanel noradId={25544} />, {
      wrapper: createWrapper(),
    });
    await user.type(screen.getByLabelText("Latitude"), "48");
    await user.type(screen.getByLabelText("Longitude"), "2");
    await user.click(screen.getByRole("button", { name: "Check Visibility" }));
    expect(screen.getByText("Failed to compute visibility. Please try again.")).toBeInTheDocument();
  });
});
