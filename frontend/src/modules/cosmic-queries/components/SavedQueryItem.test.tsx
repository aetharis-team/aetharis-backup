import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import SavedQueryItem from "./SavedQueryItem";
import type { SavedQueryEntry } from "@/api/types";

const mockQuery: SavedQueryEntry = {
  id: "q-1",
  name: "Orion Nebula",
  description: "Search around M42",
  query_params: { ra: 83.82, dec: -5.39 },
  created_at: "2026-02-14T10:00:00Z",
};

describe("SavedQueryItem", () => {
  it("renders name, description, and date", () => {
    render(
      <I18nextProvider i18n={testI18n}>
        <SavedQueryItem query={mockQuery} onLoad={vi.fn()} onDelete={vi.fn()} />
      </I18nextProvider>
    );
    expect(screen.getByText("Orion Nebula")).toBeInTheDocument();
    expect(screen.getByText("Search around M42")).toBeInTheDocument();
  });

  it("calls onLoad with query_params on Load click", async () => {
    const onLoad = vi.fn();
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <SavedQueryItem query={mockQuery} onLoad={onLoad} onDelete={vi.fn()} />
      </I18nextProvider>
    );
    await user.click(screen.getByRole("button", { name: /load/i }));
    expect(onLoad).toHaveBeenCalledWith(mockQuery.query_params);
  });

  it("calls onDelete with id on Delete click", async () => {
    const onDelete = vi.fn();
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <SavedQueryItem query={mockQuery} onLoad={vi.fn()} onDelete={onDelete} />
      </I18nextProvider>
    );
    await user.click(screen.getByRole("button", { name: /delete/i }));
    expect(onDelete).toHaveBeenCalledWith("q-1");
  });
});
