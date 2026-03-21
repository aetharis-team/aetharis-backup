import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import SavedViewCard from "./SavedViewCard";
import type { SavedViewResponse } from "@/api/types";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";

const mockView: SavedViewResponse = {
  id: "v1",
  name: "ISS Overhead",
  description: "View centered on ISS orbit",
  camera_position: { longitude: 0, latitude: 0, height: 1000000 },
  camera_orientation: null,
  tracked_object_ids: [25544],
  is_default: true,
  created_at: "2026-01-15T10:00:00Z",
  updated_at: null,
};

describe("SavedViewCard", () => {
  it("renders name, date, and default badge", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <SavedViewCard view={mockView} onLoad={vi.fn()} onDelete={vi.fn()} />
      </I18nextProvider>,
    );
    expect(screen.getByText("ISS Overhead")).toBeInTheDocument();
    expect(screen.getByText("Default")).toBeInTheDocument();
    expect(screen.getByText(/Created:/)).toBeInTheDocument();
  });

  it("calls onLoad when Load clicked", async () => {
    const onLoad = vi.fn();
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <SavedViewCard view={mockView} onLoad={onLoad} onDelete={vi.fn()} />
      </I18nextProvider>,
    );
    await user.click(screen.getByText("Load"));
    expect(onLoad).toHaveBeenCalledWith(mockView);
  });

  it("calls onDelete when Delete clicked", async () => {
    const onDelete = vi.fn();
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <SavedViewCard view={mockView} onLoad={vi.fn()} onDelete={onDelete} />
      </I18nextProvider>,
    );
    await user.click(screen.getByText("Delete"));
    expect(onDelete).toHaveBeenCalledWith("v1");
  });
});
