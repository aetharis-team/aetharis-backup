import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { I18nextProvider } from "react-i18next";
import { testI18n } from "@/test/test-utils";
import PDFExportButton from "./PDFExportButton";

// -- Mocks ------------------------------------------------------------------

const mockToBlob = vi.fn();
const mockPdf = vi.fn((_arg: unknown) => ({ toBlob: mockToBlob }));
const mockReportDocument = vi.fn((_arg: unknown) => <div>report</div>);

vi.mock("@react-pdf/renderer", () => ({
  pdf: (arg: unknown) => mockPdf(arg),
}));

vi.mock("./pdf/ReportDocument", () => ({
  default: (arg: unknown) => mockReportDocument(arg),
}));

vi.mock("@/shared/utils/errorReporter", () => ({
  report: vi.fn(),
}));

const mockHtml2canvas = vi.fn();
vi.mock("html2canvas", () => ({
  default: (...args: unknown[]) => mockHtml2canvas(...args),
}));

// -- Helpers ----------------------------------------------------------------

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

import type { CatalogRow } from "../types";

const sampleResults: CatalogRow[] = [
  { catalog: "simbad", ra: 10, dec: 20 },
];

function setup(props: Partial<React.ComponentProps<typeof PDFExportButton>> = {}) {
  const user = userEvent.setup();
  const utils = render(
    <PDFExportButton
      queryResults={sampleResults}
      anomalyResult={null}
      {...props}
    />,
    { wrapper: createWrapper() },
  );
  return { user, ...utils };
}

// ---------------------------------------------------------------------------

// Capture original before any spy
const originalCreateElement = document.createElement.bind(document);

describe("PDFExportButton", () => {
  beforeEach(() => {
    vi.clearAllMocks();

    mockToBlob.mockResolvedValue(new Blob(["pdf"]));
    globalThis.URL.createObjectURL = vi.fn(() => "blob:fake");
    globalThis.URL.revokeObjectURL = vi.fn();

    const fakeAnchor = { href: "", download: "", click: vi.fn() };
    vi.spyOn(document, "createElement").mockImplementation((tag: string) => {
      if (tag === "a") return fakeAnchor as unknown as HTMLAnchorElement;
      return originalCreateElement(tag);
    });
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders export button", () => {
    render(
      <PDFExportButton queryResults={[]} anomalyResult={null} />,
      { wrapper: createWrapper() },
    );
    expect(screen.getByRole("button", { name: /export pdf/i })).toBeInTheDocument();
  });

  it("is disabled when disabled prop is true", () => {
    render(
      <PDFExportButton queryResults={[]} anomalyResult={null} disabled={true} />,
      { wrapper: createWrapper() },
    );
    expect(screen.getByRole("button", { name: /export pdf/i })).toBeDisabled();
  });

  it("is disabled when no results", () => {
    render(
      <PDFExportButton queryResults={[]} anomalyResult={null} disabled />,
      { wrapper: createWrapper() },
    );
    expect(screen.getByRole("button")).toBeDisabled();
  });

  describe("export click behavior", () => {
    it("full export flow: dynamic imports -> pdf -> download trigger", async () => {
      vi.spyOn(document, "querySelector").mockReturnValue(null);
      vi.spyOn(document, "getElementById").mockReturnValue(null);

      const { user } = setup();
      await user.click(screen.getByRole("button"));

      await waitFor(() => {
        expect(mockPdf).toHaveBeenCalled();
      });
      expect(mockToBlob).toHaveBeenCalled();
    });

    it("early return when queryResults.length === 0", async () => {
      const { user } = setup({ queryResults: [] });
      await user.click(screen.getByRole("button"));

      // pdf should never be called
      expect(mockPdf).not.toHaveBeenCalled();
    });

    it("sky view canvas found + toDataURL succeeds -> skyViewImage set", async () => {
      const fakeCanvas = { toDataURL: vi.fn(() => "data:image/png;base64,sky") };
      vi.spyOn(document, "querySelector").mockReturnValue(fakeCanvas as unknown as Element);
      vi.spyOn(document, "getElementById").mockReturnValue(null);

      const { user } = setup();
      await user.click(screen.getByRole("button"));

      await waitFor(() => {
        expect(mockReportDocument).toHaveBeenCalledWith(
          expect.objectContaining({ skyViewImage: "data:image/png;base64,sky" }),
        );
      });
    });

    it("sky view canvas not found -> skyViewImage null", async () => {
      vi.spyOn(document, "querySelector").mockReturnValue(null);
      vi.spyOn(document, "getElementById").mockReturnValue(null);

      const { user } = setup();
      await user.click(screen.getByRole("button"));

      await waitFor(() => {
        expect(mockReportDocument).toHaveBeenCalledWith(
          expect.objectContaining({ skyViewImage: null }),
        );
      });
    });

    it("toDataURL throws (WebGL) -> caught, skyViewImage null", async () => {
      const fakeCanvas = {
        toDataURL: vi.fn(() => { throw new Error("WebGL"); }),
      };
      vi.spyOn(document, "querySelector").mockReturnValue(fakeCanvas as unknown as Element);
      vi.spyOn(document, "getElementById").mockReturnValue(null);

      const { user } = setup();
      await user.click(screen.getByRole("button"));

      await waitFor(() => {
        expect(mockReportDocument).toHaveBeenCalledWith(
          expect.objectContaining({ skyViewImage: null }),
        );
      });
    });

    it("HR element found + html2canvas succeeds -> hrDiagramImage set", async () => {
      vi.spyOn(document, "querySelector").mockReturnValue(null);
      const hrTarget = document.createElement("div");
      vi.spyOn(document, "getElementById").mockReturnValue(hrTarget);
      const fakeHrCanvas = { toDataURL: vi.fn(() => "data:image/png;base64,hr") };
      mockHtml2canvas.mockResolvedValue(fakeHrCanvas);

      const { user } = setup();
      await user.click(screen.getByRole("button"));

      await waitFor(() => {
        expect(mockReportDocument).toHaveBeenCalledWith(
          expect.objectContaining({ hrDiagramImage: "data:image/png;base64,hr" }),
        );
      });
    });

    it("HR element not found -> hrDiagramImage null", async () => {
      vi.spyOn(document, "querySelector").mockReturnValue(null);
      vi.spyOn(document, "getElementById").mockReturnValue(null);

      const { user } = setup();
      await user.click(screen.getByRole("button"));

      await waitFor(() => {
        expect(mockReportDocument).toHaveBeenCalledWith(
          expect.objectContaining({ hrDiagramImage: null }),
        );
      });
    });

    it("html2canvas throws -> caught, hrDiagramImage null", async () => {
      vi.spyOn(document, "querySelector").mockReturnValue(null);
      const hrTarget = document.createElement("div");
      vi.spyOn(document, "getElementById").mockReturnValue(hrTarget);
      mockHtml2canvas.mockRejectedValue(new Error("SVG fail"));

      const { user } = setup();
      await user.click(screen.getByRole("button"));

      await waitFor(() => {
        expect(mockReportDocument).toHaveBeenCalledWith(
          expect.objectContaining({ hrDiagramImage: null }),
        );
      });
    });

    it("isExporting: button shows loading state during export", async () => {
      vi.spyOn(document, "querySelector").mockReturnValue(null);
      vi.spyOn(document, "getElementById").mockReturnValue(null);

      // Deferred promise to keep isExporting true
      let resolveBlob!: (v: Blob) => void;
      mockToBlob.mockReturnValue(new Promise<Blob>((r) => { resolveBlob = r; }));

      const { user } = setup();
      await user.click(screen.getByRole("button"));

      // While exporting, button should be disabled (isLoading)
      await waitFor(() => {
        expect(screen.getByRole("button")).toBeDisabled();
      });

      // Resolve to finish
      resolveBlob(new Blob(["pdf"]));

      await waitFor(() => {
        expect(screen.getByRole("button")).not.toBeDisabled();
      });
    });

    it("outer catch: report(err) called on unexpected error", async () => {
      vi.spyOn(document, "querySelector").mockReturnValue(null);
      vi.spyOn(document, "getElementById").mockReturnValue(null);
      mockToBlob.mockRejectedValue(new Error("unexpected"));

      const { report } = await import("@/shared/utils/errorReporter");

      const { user } = setup();
      await user.click(screen.getByRole("button"));

      await waitFor(() => {
        expect(report).toHaveBeenCalledWith(expect.any(Error));
      });
    });

    it("finally: isExporting reset after error", async () => {
      vi.spyOn(document, "querySelector").mockReturnValue(null);
      vi.spyOn(document, "getElementById").mockReturnValue(null);
      mockToBlob.mockRejectedValue(new Error("fail"));

      const { user } = setup();
      await user.click(screen.getByRole("button"));

      await waitFor(() => {
        expect(screen.getByRole("button")).not.toBeDisabled();
      });
    });

    it("anomalyResult non-null passed to ReportDocument", async () => {
      vi.spyOn(document, "querySelector").mockReturnValue(null);
      vi.spyOn(document, "getElementById").mockReturnValue(null);

      const anomaly = {
        success: true,
        total_sources: 5,
        sources_with_anomalies: 2,
        source_anomalies: {},
      };

      const { user } = setup({ anomalyResult: anomaly as never });
      await user.click(screen.getByRole("button"));

      await waitFor(() => {
        expect(mockReportDocument).toHaveBeenCalledWith(
          expect.objectContaining({ anomalyResult: anomaly }),
        );
      });
    });
  });
});
