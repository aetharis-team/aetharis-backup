import type { CatalogInfoSchema } from "@/api/types";

interface CatalogSelectorProps {
  catalogs: Record<string, CatalogInfoSchema>;
  selected: string[];
  onSelectionChange: (selected: string[]) => void;
}

export default function CatalogSelector({
  catalogs,
  selected,
  onSelectionChange,
}: CatalogSelectorProps) {
  const entries = Object.entries(catalogs);

  function handleToggle(name: string) {
    if (selected.includes(name)) {
      onSelectionChange(selected.filter((s) => s !== name));
    } else {
      onSelectionChange([...selected, name]);
    }
  }

  return (
    <div className="grid grid-cols-2 gap-2 md:grid-cols-3 lg:grid-cols-4">
      {entries.map(([key, info]) => (
        <label
          key={key}
          title={info.description}
          className="flex items-start gap-2 rounded border border-graphite bg-slate px-3 py-2 text-sm transition-colors hover:border-frost"
        >
          <input
            type="checkbox"
            checked={selected.includes(key)}
            onChange={() => handleToggle(key)}
            className="mt-0.5 accent-stellar"
          />
          <div className="min-w-0">
            <span className="text-text-primary">{info.name}</span>
            <div className="mt-0.5 flex flex-wrap gap-1">
              {info.bands.map((band) => (
                <span
                  key={band}
                  className="rounded bg-graphite px-1 py-px text-xs text-text-secondary"
                >
                  {band}
                </span>
              ))}
            </div>
            <p className="mt-0.5 truncate text-xs text-text-tertiary">
              {info.wavelength} · {info.coverage}
            </p>
          </div>
        </label>
      ))}
    </div>
  );
}
