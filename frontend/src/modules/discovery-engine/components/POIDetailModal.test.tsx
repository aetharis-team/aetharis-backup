import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import POIDetailModal from "./POIDetailModal";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";

const mockUsePOI = vi.fn();
const mockMutate = vi.fn();

vi.mock("../hooks", () => ({
  usePOI: (...args: unknown[]) => mockUsePOI(...args),
  useUpdatePOIStatus: () => ({ mutate: mockMutate, isPending: false }),
}));

const samplePOI = {
  id: "p1",
  source_id: "src1",
  rule_id: "r1",
  rule_name: "High Proper Motion",
  status: "new",
  score: 85.5,
  ra: 83.633100,
  dec: 22.014500,
  source_data: { mag_g: 12.5 },
  anomalies: [{ type: "high_pm", score: 85.5 }],
  interpretation: null,
  notes: null,
  region: "Orion",
  created_at: "2026-01-01T00:00:00Z",
  external_matches: [
    { external_id: "e1", source: "SIMBAD", name: "HD 12345", separation_arcsec: 1.23, confidence: 0.95 },
  ],
};

describe("POIDetailModal", () => {
  it("renders nothing when poiId is null", () => {
    mockUsePOI.mockReturnValue({ data: null, isLoading: false });
    const { container } = render(
      <I18nextProvider i18n={testI18n}>
        <POIDetailModal poiId={null} onClose={vi.fn()} onInterpret={vi.fn()} />
      </I18nextProvider>,
    );
    expect(container.querySelector("[role='dialog']")).toBeNull();
  });

  it("shows loading spinner while fetching", () => {
    mockUsePOI.mockReturnValue({ data: null, isLoading: true });
    render(
      <I18nextProvider i18n={testI18n}>
        <POIDetailModal poiId="p1" onClose={vi.fn()} onInterpret={vi.fn()} />
      </I18nextProvider>,
    );
    expect(screen.getByRole("status")).toBeInTheDocument();
  });

  it("renders POI details when data is loaded", () => {
    mockUsePOI.mockReturnValue({ data: samplePOI, isLoading: false });
    render(
      <I18nextProvider i18n={testI18n}>
        <POIDetailModal poiId="p1" onClose={vi.fn()} onInterpret={vi.fn()} />
      </I18nextProvider>,
    );
    expect(screen.getAllByText(/85\.5/).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/High Proper Motion/)).toBeInTheDocument();
    expect(screen.getByText(/83\.633100/)).toBeInTheDocument();
    expect(screen.getByText(/Orion/)).toBeInTheDocument();
  });

  it("renders anomalies list", () => {
    mockUsePOI.mockReturnValue({ data: samplePOI, isLoading: false });
    render(
      <I18nextProvider i18n={testI18n}>
        <POIDetailModal poiId="p1" onClose={vi.fn()} onInterpret={vi.fn()} />
      </I18nextProvider>,
    );
    expect(screen.getByText("high_pm")).toBeInTheDocument();
  });

  it("renders external matches", () => {
    mockUsePOI.mockReturnValue({ data: samplePOI, isLoading: false });
    render(
      <I18nextProvider i18n={testI18n}>
        <POIDetailModal poiId="p1" onClose={vi.fn()} onInterpret={vi.fn()} />
      </I18nextProvider>,
    );
    expect(screen.getByText("HD 12345")).toBeInTheDocument();
    expect(screen.getByText("SIMBAD")).toBeInTheDocument();
  });

  it("shows interpret button when no interpretation exists", () => {
    mockUsePOI.mockReturnValue({ data: samplePOI, isLoading: false });
    render(
      <I18nextProvider i18n={testI18n}>
        <POIDetailModal poiId="p1" onClose={vi.fn()} onInterpret={vi.fn()} />
      </I18nextProvider>,
    );
    expect(screen.getByRole("button", { name: /interpret/i })).toBeInTheDocument();
  });

  it("calls onInterpret with poiId when interpret button clicked", async () => {
    mockUsePOI.mockReturnValue({ data: samplePOI, isLoading: false });
    const onInterpret = vi.fn();
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <POIDetailModal poiId="p1" onClose={vi.fn()} onInterpret={onInterpret} />
      </I18nextProvider>,
    );
    await user.click(screen.getByRole("button", { name: /interpret/i }));
    expect(onInterpret).toHaveBeenCalledWith("p1");
  });

  it("shows interpretation text and re-interpret button when interpretation present", () => {
    const poiWithInterpretation = { ...samplePOI, interpretation: "Unusual proper motion detected." };
    mockUsePOI.mockReturnValue({ data: poiWithInterpretation, isLoading: false });
    render(
      <I18nextProvider i18n={testI18n}>
        <POIDetailModal poiId="p1" onClose={vi.fn()} onInterpret={vi.fn()} />
      </I18nextProvider>,
    );
    expect(screen.getByText(/Unusual proper motion/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /re-interpret/i })).toBeInTheDocument();
  });

  it("toggles raw JSON view", async () => {
    mockUsePOI.mockReturnValue({ data: samplePOI, isLoading: false });
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <POIDetailModal poiId="p1" onClose={vi.fn()} onInterpret={vi.fn()} />
      </I18nextProvider>,
    );
    expect(screen.queryByText(/"mag_g"/)).toBeNull();
    await user.click(screen.getByText(/show source data/i));
    expect(screen.getByText(/"mag_g"/)).toBeInTheDocument();
  });

  it("shows error message when fetch fails", () => {
    mockUsePOI.mockReturnValue({ data: null, isLoading: false, isError: true });
    render(
      <I18nextProvider i18n={testI18n}>
        <POIDetailModal poiId="p1" onClose={vi.fn()} onInterpret={vi.fn()} />
      </I18nextProvider>,
    );
    expect(screen.getByRole("alert")).toBeInTheDocument();
  });

  it("passes poiId to usePOI hook", () => {
    mockUsePOI.mockReturnValue({ data: null, isLoading: false });
    render(
      <I18nextProvider i18n={testI18n}>
        <POIDetailModal poiId="test-id-123" onClose={vi.fn()} onInterpret={vi.fn()} />
      </I18nextProvider>,
    );
    expect(mockUsePOI).toHaveBeenCalledWith("test-id-123");
  });

  it("renders delete button when onDelete is provided", () => {
    mockUsePOI.mockReturnValue({ data: samplePOI, isLoading: false });
    render(
      <I18nextProvider i18n={testI18n}>
        <POIDetailModal poiId="p1" onClose={vi.fn()} onInterpret={vi.fn()} onDelete={vi.fn()} />
      </I18nextProvider>,
    );
    expect(screen.getByRole("button", { name: /delete/i })).toBeInTheDocument();
  });

  it("does not render delete button when onDelete is not provided", () => {
    mockUsePOI.mockReturnValue({ data: samplePOI, isLoading: false });
    render(
      <I18nextProvider i18n={testI18n}>
        <POIDetailModal poiId="p1" onClose={vi.fn()} onInterpret={vi.fn()} />
      </I18nextProvider>,
    );
    expect(screen.queryByRole("button", { name: /delete/i })).toBeNull();
  });

  it("calls onDelete with poiId when delete button clicked", async () => {
    mockUsePOI.mockReturnValue({ data: samplePOI, isLoading: false });
    const onDelete = vi.fn();
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <POIDetailModal poiId="p1" onClose={vi.fn()} onInterpret={vi.fn()} onDelete={onDelete} />
      </I18nextProvider>,
    );
    await user.click(screen.getByRole("button", { name: /delete/i }));
    expect(onDelete).toHaveBeenCalledWith("p1");
  });

  it("renders notes textarea with placeholder", () => {
    mockUsePOI.mockReturnValue({ data: samplePOI, isLoading: false });
    render(
      <I18nextProvider i18n={testI18n}>
        <POIDetailModal poiId="p1" onClose={vi.fn()} onInterpret={vi.fn()} />
      </I18nextProvider>,
    );
    expect(screen.getByRole("textbox")).toBeInTheDocument();
  });

  it("renders notes textarea pre-filled with existing notes", () => {
    const poiWithNotes = { ...samplePOI, notes: "Existing observation notes" };
    mockUsePOI.mockReturnValue({ data: poiWithNotes, isLoading: false });
    render(
      <I18nextProvider i18n={testI18n}>
        <POIDetailModal poiId="p1" onClose={vi.fn()} onInterpret={vi.fn()} />
      </I18nextProvider>,
    );
    expect(screen.getByRole("textbox")).toHaveValue("Existing observation notes");
  });

  it("disables save button when notes are unchanged", () => {
    mockUsePOI.mockReturnValue({ data: samplePOI, isLoading: false });
    render(
      <I18nextProvider i18n={testI18n}>
        <POIDetailModal poiId="p1" onClose={vi.fn()} onInterpret={vi.fn()} />
      </I18nextProvider>,
    );
    expect(screen.getByRole("button", { name: /save/i })).toBeDisabled();
  });

  it("enables save button when notes are modified", async () => {
    mockUsePOI.mockReturnValue({ data: samplePOI, isLoading: false });
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <POIDetailModal poiId="p1" onClose={vi.fn()} onInterpret={vi.fn()} />
      </I18nextProvider>,
    );
    await user.type(screen.getByRole("textbox"), "test note");
    expect(screen.getByRole("button", { name: /save/i })).toBeEnabled();
  });

  it("calls updateStatus.mutate with correct payload on save", async () => {
    mockMutate.mockClear();
    mockUsePOI.mockReturnValue({ data: samplePOI, isLoading: false });
    const user = userEvent.setup();
    render(
      <I18nextProvider i18n={testI18n}>
        <POIDetailModal poiId="p1" onClose={vi.fn()} onInterpret={vi.fn()} />
      </I18nextProvider>,
    );
    await user.type(screen.getByRole("textbox"), "my note");
    await user.click(screen.getByRole("button", { name: /save/i }));
    expect(mockMutate).toHaveBeenCalledWith(
      { poiId: "p1", body: { status: "new", notes: "my note" } },
      expect.objectContaining({ onSuccess: expect.any(Function), onError: expect.any(Function) }),
    );
  });
});
