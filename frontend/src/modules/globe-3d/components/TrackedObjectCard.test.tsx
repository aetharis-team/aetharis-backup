import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import TrackedObjectCard from "./TrackedObjectCard";
import type { TrackedObjectResponse } from "@/api/types";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";

const mockObject: TrackedObjectResponse = {
  id: "t1",
  norad_id: 25544,
  custom_label: "ISS",
  custom_color: "#FF0000",
  notes: "International Space Station",
  is_favorite: true,
  created_at: "2026-01-01T00:00:00Z",
};

describe("TrackedObjectCard", () => {
  it("renders object info", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <TrackedObjectCard
          object={mockObject}
          onEdit={vi.fn()}
          onDelete={vi.fn()}
          onToggleFavorite={vi.fn()}
        />
      </I18nextProvider>,
    );
    expect(screen.getByText("ISS")).toBeInTheDocument();
    expect(screen.getByText("NORAD ID: 25544")).toBeInTheDocument();
    expect(screen.getByText("International Space Station")).toBeInTheDocument();
    expect(screen.getByTestId("color-swatch")).toBeInTheDocument();
    expect(screen.getByText("Fav")).toBeInTheDocument();
  });

  it("calls onEdit when Edit clicked", async () => {
    const onEdit = vi.fn();
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <TrackedObjectCard
          object={mockObject}
          onEdit={onEdit}
          onDelete={vi.fn()}
          onToggleFavorite={vi.fn()}
        />
      </I18nextProvider>,
    );
    await user.click(screen.getByText("Edit"));
    expect(onEdit).toHaveBeenCalledWith(mockObject);
  });

  it("calls onDelete when Delete clicked", async () => {
    const onDelete = vi.fn();
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <TrackedObjectCard
          object={mockObject}
          onEdit={vi.fn()}
          onDelete={onDelete}
          onToggleFavorite={vi.fn()}
        />
      </I18nextProvider>,
    );
    await user.click(screen.getByText("Delete"));
    expect(onDelete).toHaveBeenCalledWith("t1");
  });
});
