import { describe, it, expect } from "vitest";
import { render, screen, userEvent } from "@/test/test-utils";
import LanguageSelector from "./LanguageSelector";

describe("LanguageSelector", () => {
  it("renders globe icon button", () => {
    render(<LanguageSelector />);
    expect(screen.getByLabelText("Change language")).toBeInTheDocument();
  });

  it("shows language options when clicked", async () => {
    const user = userEvent.setup();
    render(<LanguageSelector />);
    await user.click(screen.getByLabelText("Change language"));
    expect(screen.getByText("EN")).toBeInTheDocument();
    expect(screen.getByText("FR")).toBeInTheDocument();
  });

  it("displays current language code", () => {
    render(<LanguageSelector />);
    expect(screen.getByTestId("language-selector")).toHaveTextContent("en");
  });
});
