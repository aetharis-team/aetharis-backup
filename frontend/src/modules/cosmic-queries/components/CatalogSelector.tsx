import type { CatalogInfo } from "../types";

interface CatalogSelectorProps {
  catalogs: Record<string, CatalogInfo>;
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
          className="flex items-center gap-2 rounded border border-graphite bg-slate px-3 py-2 text-sm transition-colors hover:border-frost"
        >
          <input
            type="checkbox"
            checked={selected.includes(key)}
            onChange={() => handleToggle(key)}
            className="accent-stellar"
          />
          <span className="text-text-primary">{info.name}</span>
        </label>
      ))}
    </div>
  );
}
