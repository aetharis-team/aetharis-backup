import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import Table from "./Table";
import type { Column } from "./Table";

interface TestItem {
  id: string;
  name: string;
  value: number;
}

const columns: Column<TestItem>[] = [
  { key: "name", header: "Name" },
  { key: "value", header: "Value" },
];

const data: TestItem[] = [
  { id: "1", name: "Alpha", value: 10 },
  { id: "2", name: "Beta", value: 20 },
];

describe("Table", () => {
  it("renders column headers", () => {
    render(<Table columns={columns} data={data} keyExtractor={(d) => d.id} />);
    expect(screen.getByText("Name")).toBeInTheDocument();
    expect(screen.getByText("Value")).toBeInTheDocument();
  });

  it("renders data rows", () => {
    render(<Table columns={columns} data={data} keyExtractor={(d) => d.id} />);
    expect(screen.getByText("Alpha")).toBeInTheDocument();
    expect(screen.getByText("Beta")).toBeInTheDocument();
    expect(screen.getByText("10")).toBeInTheDocument();
    expect(screen.getByText("20")).toBeInTheDocument();
  });

  it("shows empty message when no data", () => {
    render(<Table columns={columns} data={[]} keyExtractor={(d) => d.id} />);
    expect(screen.getByText("No data")).toBeInTheDocument();
  });

  it("shows custom empty message", () => {
    render(
      <Table
        columns={columns}
        data={[]}
        keyExtractor={(d) => d.id}
        emptyMessage="Nothing here"
      />,
    );
    expect(screen.getByText("Nothing here")).toBeInTheDocument();
  });

  it("uses custom render function", () => {
    const customColumns: Column<TestItem>[] = [
      {
        key: "name",
        header: "Name",
        render: (item) => <span data-testid="custom">{item.name.toUpperCase()}</span>,
      },
    ];
    render(
      <Table columns={customColumns} data={data} keyExtractor={(d) => d.id} />,
    );
    const customs = screen.getAllByTestId("custom");
    expect(customs[0]).toHaveTextContent("ALPHA");
  });
});
