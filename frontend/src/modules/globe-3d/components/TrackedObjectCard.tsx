import { useTranslation } from "react-i18next";
import { Card, Button, Badge } from "@/shared/components";
import type { TrackedObjectResponse } from "@/api/types";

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
  const { t } = useTranslation("modules");
  return (
    <Card hoverable spectralColor={object.custom_color ?? undefined}>
      <div className="flex items-start justify-between">
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <h4 className="text-sm font-semibold text-text-primary truncate">
              {object.custom_label ?? `${t("globe3d.tracked.norad")} ${object.norad_id}`}
            </h4>
            {object.is_favorite && <Badge variant="warning" size="sm">{t("globe3d.tracked.fav")}</Badge>}
          </div>
          <p className="text-xs text-text-secondary mt-0.5">
            {t("globe3d.tracked.noradId")}: {object.norad_id}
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
            aria-label={object.is_favorite ? t("globe3d.tracked.unfavorite") : t("globe3d.tracked.addFavorite")}
          >
            {object.is_favorite ? "[*]" : "[ ]"}
          </Button>
          <Button variant="ghost" size="sm" onClick={() => onEdit(object)}>
            {t("globe3d.tracked.edit")}
          </Button>
          <Button variant="danger" size="sm" onClick={() => onDelete(object.id)}>
            {t("globe3d.tracked.delete")}
          </Button>
        </div>
      </div>
    </Card>
  );
}
