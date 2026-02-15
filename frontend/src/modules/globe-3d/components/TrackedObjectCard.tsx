import { Card, Button, Badge } from "@/shared/components";
import type { TrackedObjectResponse } from "../types";

interface TrackedObjectCardProps {
  object: TrackedObjectResponse;
  onEdit: (object: TrackedObjectResponse) => void;
  onDelete: (id: string) => void;
  onToggleFavorite: (object: TrackedObjectResponse) => void;
}

export default function TrackedObjectCard({
  object,
  onEdit,
  onDelete,
  onToggleFavorite,
}: TrackedObjectCardProps) {
  return (
    <Card hoverable spectralColor={object.custom_color ?? undefined}>
      <div className="flex items-start justify-between">
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <h4 className="text-sm font-semibold text-text-primary truncate">
              {object.custom_label ?? `NORAD ${object.norad_id}`}
            </h4>
            {object.is_favorite && <Badge variant="warning" size="sm">Fav</Badge>}
          </div>
          <p className="text-xs text-text-secondary mt-0.5">
            NORAD ID: {object.norad_id}
          </p>
          {object.notes && (
            <p className="text-xs text-text-secondary mt-1 line-clamp-2">{object.notes}</p>
          )}
          {object.custom_color && (
            <div className="flex items-center gap-1.5 mt-1">
              <span
                className="inline-block h-3 w-3 rounded-full border border-graphite"
                style={{ backgroundColor: object.custom_color }}
                data-testid="color-swatch"
              />
              <span className="text-xs text-text-secondary">{object.custom_color}</span>
            </div>
          )}
        </div>
        <div className="flex gap-1 ml-2 shrink-0">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => onToggleFavorite(object)}
            aria-label={object.is_favorite ? "Unfavorite" : "Favorite"}
          >
            {object.is_favorite ? "[*]" : "[ ]"}
          </Button>
          <Button variant="ghost" size="sm" onClick={() => onEdit(object)}>
            Edit
          </Button>
          <Button variant="danger" size="sm" onClick={() => onDelete(object.id)}>
            Delete
          </Button>
        </div>
      </div>
    </Card>
  );
}
