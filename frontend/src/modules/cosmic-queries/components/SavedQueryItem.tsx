import { Button } from "@/shared/components";
import type { SavedQueryEntry } from "../types";

interface SavedQueryItemProps {
  query: SavedQueryEntry;
  onLoad: (params: Record<string, unknown>) => void;
  onDelete: (id: string) => void;
  isDeleting?: boolean;
}

export default function SavedQueryItem({ query, onLoad, onDelete, isDeleting }: SavedQueryItemProps) {
  return (
    <div className="flex items-center justify-between rounded border border-graphite bg-slate px-4 py-3">
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-medium text-text-primary">{query.name}</p>
        {query.description && (
          <p className="truncate text-xs text-text-tertiary">{query.description}</p>
        )}
        <p className="text-xs text-text-tertiary">
          {new Date(query.created_at).toLocaleDateString()}
        </p>
      </div>
      <div className="ml-4 flex gap-2">
        <Button variant="ghost" size="sm" onClick={() => onLoad(query.query_params)}>
          Load
        </Button>
        <Button
          variant="danger"
          size="sm"
          onClick={() => onDelete(query.id)}
          isLoading={isDeleting}
        >
          Delete
        </Button>
      </div>
    </div>
  );
}
