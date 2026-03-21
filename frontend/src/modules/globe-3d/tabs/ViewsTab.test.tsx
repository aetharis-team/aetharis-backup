import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import ViewsTab from "./ViewsTab";
import type { CameraPosition } from "@/api/types";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";

const mockViews = [
  {
    id: "v1",
    name: "ISS View",
    description: "Overhead ISS",
    camera_position: { longitude: 0, latitude: 0, height: 1000000 },
    camera_orientation: null,
    tracked_object_ids: null,
    is_default: false,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: null,
  },
];

const mockUseViews = vi.fn();
const mockCreateMutate = vi.fn();

vi.mock("../hooks", () => ({
  useViews: () => mockUseViews(),
  useCreateView: () => ({ mutate: mockCreateMutate, isPending: false }),
  useUpdateView: () => ({ mutate: vi.fn(), isPending: false }),
  useDeleteView: () => ({ mutate: vi.fn(), isPending: false }),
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

const cameraPos: CameraPosition = { longitude: 10, latitude: 20, height: 500000 };

describe("ViewsTab", () => {
  it("renders list of saved views", () => {
    mockUseViews.mockReturnValue({ data: mockViews, isLoading: false });
    render(<ViewsTab cameraPosition={cameraPos} onLoadView={vi.fn()} />, {
      wrapper: createWrapper(),
    });
    expect(screen.getByText("ISS View")).toBeInTheDocument();
    expect(screen.getByText("Saved Views (1)")).toBeInTheDocument();
  });

  it("renders empty state when no views", () => {
    mockUseViews.mockReturnValue({ data: [], isLoading: false });
    render(<ViewsTab cameraPosition={cameraPos} onLoadView={vi.fn()} />, {
      wrapper: createWrapper(),
    });
    expect(screen.getByText(/No saved views yet/)).toBeInTheDocument();
  });

  it("shows message when no camera position", () => {
    mockUseViews.mockReturnValue({ data: [], isLoading: false });
    render(<ViewsTab cameraPosition={null} onLoadView={vi.fn()} />, {
      wrapper: createWrapper(),
    });
    expect(screen.getByText(/Navigate on the Globe tab first/)).toBeInTheDocument();
  });

  it("calls createView mutation on save", async () => {
    mockUseViews.mockReturnValue({ data: [], isLoading: false });
    const user = userEvent.setup();
    render(<ViewsTab cameraPosition={cameraPos} onLoadView={vi.fn()} />, {
      wrapper: createWrapper(),
    });
    await user.type(screen.getByLabelText("Name"), "My View");
    await user.click(screen.getByRole("button", { name: "Save View" }));
    expect(mockCreateMutate).toHaveBeenCalledWith(
      expect.objectContaining({
        name: "My View",
        camera_position: cameraPos,
      }),
      expect.anything(),
    );
  });
});
