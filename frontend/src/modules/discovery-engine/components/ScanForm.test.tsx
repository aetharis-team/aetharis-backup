import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import ScanForm from "./ScanForm";

describe("ScanForm", () => {
  it("renders target, RA, Dec, radius inputs and Scan button", () => {
    render(<ScanForm onScan={vi.fn()} />);
    expect(screen.getByLabelText("Target")).toBeInTheDocument();
    expect(screen.getByLabelText("RA")).toBeInTheDocument();
    expect(screen.getByLabelText("Dec")).toBeInTheDocument();
    expect(screen.getByLabelText("Radius (deg)")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /scan/i })).toBeInTheDocument();
  });

  it("renders match_external toggle", () => {
    render(<ScanForm onScan={vi.fn()} />);
    expect(screen.getByLabelText(/match external/i)).toBeInTheDocument();
  });

  it("disables Scan button when neither target nor RA/Dec provided", () => {
    render(<ScanForm onScan={vi.fn()} />);
    expect(screen.getByRole("button", { name: /scan/i })).toBeDisabled();
  });

  it("enables Scan button when target is provided", async () => {
    const user = userEvent.setup();
    render(<ScanForm onScan={vi.fn()} />);
    await user.type(screen.getByLabelText(/target/i), "M31");
    expect(screen.getByRole("button", { name: /scan/i })).toBeEnabled();
  });

  it("calls onScan with form data on submit", async () => {
    const onScan = vi.fn();
    const user = userEvent.setup();
    render(<ScanForm onScan={onScan} />);
    await user.type(screen.getByLabelText(/target/i), "M31");
    await user.click(screen.getByRole("button", { name: /scan/i }));
    expect(onScan).toHaveBeenCalledWith(
      expect.objectContaining({ target: "M31", radius_deg: 0.1, match_external: false }),
    );
  });

  it("accepts isLoading prop to disable button", () => {
    render(<ScanForm onScan={vi.fn()} isLoading />);
    expect(screen.getByRole("button", { name: /scan/i })).toBeDisabled();
  });
});
