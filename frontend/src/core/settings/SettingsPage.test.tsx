import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { I18nextProvider } from "react-i18next";
import { toast, Toaster } from "sonner";
import { testI18n } from "@/test/test-utils";
import SettingsPage from "./SettingsPage";

const mockExportMutate = vi.fn();
const mockDeleteMutate = vi.fn();
const mockCancelMutate = vi.fn();
const mockUpdateMutate = vi.fn();

vi.mock("./hooks", () => ({
  useExportData: () => ({ mutate: mockExportMutate, isPending: false }),
  useDeleteAccount: () => ({ mutate: mockDeleteMutate, isPending: false }),
  useCancelDeletion: () => ({ mutate: mockCancelMutate, isPending: false }),
  useUpdateProfile: () => ({ mutate: mockUpdateMutate, isPending: false }),
}));

const mockUser = {
  id: "user-1",
  email: "alice@test.com",
  role: "user" as const,
  is_active: true,
  created_at: "2026-01-01T00:00:00Z",
  consented_at: "2026-01-01T00:00:00Z",
  newsletter_opt_in: false,
  deletion_requested_at: null as string | null,
};

const mockFetchUser = vi.fn();
const mockLogout = vi.fn().mockResolvedValue(undefined);

vi.mock("@/store/auth", () => ({
  useAuthStore: (selector: (s: Record<string, unknown>) => unknown) =>
    selector({
      user: mockUser,
      fetchUser: mockFetchUser,
      logout: mockLogout,
    }),
}));

function renderPage() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <I18nextProvider i18n={testI18n}>
      <QueryClientProvider client={qc}>
        <Toaster />
        <MemoryRouter>
          <SettingsPage />
        </MemoryRouter>
      </QueryClientProvider>
    </I18nextProvider>,
  );
}

describe("SettingsPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockUser.deletion_requested_at = null;
    mockUser.newsletter_opt_in = false;
  });

  it("renders title and all three sections", () => {
    renderPage();
    expect(screen.getByText("Settings")).toBeInTheDocument();
    expect(screen.getByText("Profile")).toBeInTheDocument();
    expect(screen.getByText("Export my data")).toBeInTheDocument();
    expect(screen.getByText("Delete my account", { selector: "h3" })).toBeInTheDocument();
  });

  it("renders user email as read-only", () => {
    renderPage();
    expect(screen.getByText("alice@test.com")).toBeInTheDocument();
  });

  it("renders newsletter checkbox unchecked by default", () => {
    renderPage();
    const checkbox = screen.getByRole("checkbox");
    expect(checkbox).not.toBeChecked();
  });

  it("renders read-only note under email", () => {
    renderPage();
    expect(
      screen.getByText("Your profile information is managed by your administrator."),
    ).toBeInTheDocument();
  });

  it("renders Save button disabled by default", () => {
    renderPage();
    expect(screen.getByText("Save")).toBeDisabled();
  });

  it("enables Save button after toggling newsletter", async () => {
    const user = userEvent.setup();
    renderPage();
    const checkbox = screen.getByRole("checkbox");
    await user.click(checkbox);
    expect(screen.getByText("Save")).not.toBeDisabled();
  });

  it("does not call updateProfile on checkbox toggle alone", async () => {
    const user = userEvent.setup();
    renderPage();
    const checkbox = screen.getByRole("checkbox");
    await user.click(checkbox);
    expect(mockUpdateMutate).not.toHaveBeenCalled();
  });

  it("calls updateProfile with correct value when Save is clicked", async () => {
    const user = userEvent.setup();
    renderPage();
    const checkbox = screen.getByRole("checkbox");
    await user.click(checkbox);
    await user.click(screen.getByText("Save"));
    expect(mockUpdateMutate).toHaveBeenCalledWith(
      { newsletter_opt_in: true },
      expect.any(Object),
    );
  });

  it("calls export mutation on download button click", async () => {
    const user = userEvent.setup();
    renderPage();
    await user.click(screen.getByText("Download my data"));
    expect(mockExportMutate).toHaveBeenCalled();
  });

  it("opens delete modal on delete button click", async () => {
    const user = userEvent.setup();
    renderPage();
    await user.click(screen.getByText("Delete my account", { selector: "button" }));
    expect(screen.getByTestId("modal-backdrop")).toBeInTheDocument();
    expect(screen.getByText("Confirm account deletion")).toBeInTheDocument();
  });

  it("disables confirm button when DELETE not typed", async () => {
    const user = userEvent.setup();
    renderPage();
    await user.click(screen.getByText("Delete my account", { selector: "button" }));
    const confirmBtn = screen.getByText("Delete my account", { selector: "[data-testid='modal-content'] button" });
    expect(confirmBtn).toBeDisabled();
  });

  it("enables confirm button when DELETE is typed", async () => {
    const user = userEvent.setup();
    renderPage();
    await user.click(screen.getByText("Delete my account", { selector: "button" }));
    const input = screen.getByPlaceholderText("Type DELETE");
    await user.type(input, "DELETE");
    const confirmBtn = screen.getByText("Delete my account", { selector: "[data-testid='modal-content'] button" });
    expect(confirmBtn).not.toBeDisabled();
  });

  it("calls deleteAccount mutation on confirm", async () => {
    const user = userEvent.setup();
    renderPage();
    await user.click(screen.getByText("Delete my account", { selector: "button" }));
    const input = screen.getByPlaceholderText("Type DELETE");
    await user.type(input, "DELETE");
    const confirmBtn = screen.getByText("Delete my account", { selector: "[data-testid='modal-content'] button" });
    await user.click(confirmBtn);
    expect(mockDeleteMutate).toHaveBeenCalled();
  });

  it("closes modal on cancel", async () => {
    const { waitFor } = await import("@testing-library/react");
    const user = userEvent.setup();
    renderPage();
    await user.click(screen.getByText("Delete my account", { selector: "button" }));
    expect(screen.getByTestId("modal-backdrop")).toBeInTheDocument();
    await user.click(screen.getByText("Cancel"));
    await waitFor(() => {
      expect(screen.queryByTestId("modal-backdrop")).not.toBeInTheDocument();
    });
  });

  it("shows pending deletion state when deletion_requested_at is set", () => {
    mockUser.deletion_requested_at = "2026-02-15T00:00:00Z";
    renderPage();
    expect(screen.getByText("Your account is scheduled for deletion.")).toBeInTheDocument();
    expect(screen.getByText("Cancel deletion")).toBeInTheDocument();
  });

  it("calls cancelDeletion mutation", async () => {
    mockUser.deletion_requested_at = "2026-02-15T00:00:00Z";
    const user = userEvent.setup();
    renderPage();
    await user.click(screen.getByText("Cancel deletion"));
    expect(mockCancelMutate).toHaveBeenCalled();
  });

  it("shows toast on export failure", async () => {
    const toastSpy = vi.spyOn(toast, "error");
    mockExportMutate.mockImplementation((_: unknown, opts?: { onError?: (e: Error) => void }) => {
      opts?.onError?.(new Error("Server Error"));
    });
    const user = userEvent.setup();
    renderPage();
    await user.click(screen.getByText("Download my data"));
    expect(toastSpy).toHaveBeenCalledWith("Data export failed");
    toastSpy.mockRestore();
  });

  it("shows toast on profile update failure", async () => {
    const toastSpy = vi.spyOn(toast, "error");
    mockUpdateMutate.mockImplementation((_: unknown, opts?: { onError?: (e: Error) => void }) => {
      opts?.onError?.(new Error("Server Error"));
    });
    const user = userEvent.setup();
    renderPage();
    await user.click(screen.getByRole("checkbox"));
    await user.click(screen.getByText("Save"));
    expect(toastSpy).toHaveBeenCalledWith("Profile update failed");
    toastSpy.mockRestore();
  });

  it("shows toast on delete account failure", async () => {
    const toastSpy = vi.spyOn(toast, "error");
    mockDeleteMutate.mockImplementation((_: unknown, opts?: { onError?: (e: Error) => void }) => {
      opts?.onError?.(new Error("Server Error"));
    });
    const user = userEvent.setup();
    renderPage();
    await user.click(screen.getByText("Delete my account", { selector: "button" }));
    const input = screen.getByPlaceholderText("Type DELETE");
    await user.type(input, "DELETE");
    const confirmBtn = screen.getByText("Delete my account", { selector: "[data-testid='modal-content'] button" });
    await user.click(confirmBtn);
    expect(toastSpy).toHaveBeenCalledWith("Account deletion failed");
    toastSpy.mockRestore();
  });

  it("shows toast on cancel deletion failure", async () => {
    const toastSpy = vi.spyOn(toast, "error");
    mockUser.deletion_requested_at = "2026-02-15T00:00:00Z";
    mockCancelMutate.mockImplementation((_: unknown, opts?: { onError?: (e: Error) => void }) => {
      opts?.onError?.(new Error("Server Error"));
    });
    const user = userEvent.setup();
    renderPage();
    await user.click(screen.getByText("Cancel deletion"));
    expect(toastSpy).toHaveBeenCalledWith("Could not cancel deletion");
    toastSpy.mockRestore();
  });
});
