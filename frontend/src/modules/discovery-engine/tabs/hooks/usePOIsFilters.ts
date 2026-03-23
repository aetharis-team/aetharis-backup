import { useCallback, useState } from "react";

const PAGE_SIZE = 20;

export interface POIsFiltersState {
  statusFilter: string;
  setStatusFilter: (value: string) => void;
  minScore: string;
  setMinScore: (value: string) => void;
  sortField: string;
  setSortField: (value: string) => void;
  sortDesc: boolean;
  setSortDesc: (value: boolean) => void;
  appliedFilters: Record<string, unknown>;
  handleApply: () => void;
  handlePrev: () => void;
  handleNext: () => void;
  offset: number;
  pageSize: number;
}

export function usePOIsFilters(): POIsFiltersState {
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [minScore, setMinScore] = useState<string>("");
  const [sortField, setSortField] = useState<string>("score");
  const [sortDesc, setSortDesc] = useState(true);
  const [appliedFilters, setAppliedFilters] = useState<Record<string, unknown>>({
    limit: PAGE_SIZE,
    offset: 0,
    order_by: "score",
    descending: true,
  });

  const handleApply = useCallback(() => {
    const filters: Record<string, unknown> = {
      limit: PAGE_SIZE,
      offset: 0,
      order_by: sortField,
      descending: sortDesc,
    };
    if (statusFilter !== "all") filters.status = statusFilter;
    if (minScore !== "") filters.min_score = parseFloat(minScore);
    setAppliedFilters(filters);
  }, [statusFilter, minScore, sortField, sortDesc]);

  const handlePrev = useCallback(() => {
    setAppliedFilters((prev) => ({
      ...prev,
      offset: Math.max(0, (prev.offset as number) - PAGE_SIZE),
    }));
  }, []);

  const handleNext = useCallback(() => {
    setAppliedFilters((prev) => ({
      ...prev,
      offset: (prev.offset as number) + PAGE_SIZE,
    }));
  }, []);

  const offset = (appliedFilters.offset as number) || 0;

  return {
    statusFilter,
    setStatusFilter,
    minScore,
    setMinScore,
    sortField,
    setSortField,
    sortDesc,
    setSortDesc,
    appliedFilters,
    handleApply,
    handlePrev,
    handleNext,
    offset,
    pageSize: PAGE_SIZE,
  };
}
