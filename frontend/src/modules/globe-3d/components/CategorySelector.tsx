const CATEGORIES = [
  { value: "stations", label: "Space Stations" },
  { value: "active", label: "Active Satellites" },
  { value: "starlink", label: "Starlink" },
  { value: "oneweb", label: "OneWeb" },
  { value: "visual", label: "Visible Satellites" },
  { value: "weather", label: "Weather Satellites" },
  { value: "noaa", label: "NOAA" },
  { value: "gps-ops", label: "GPS Operational" },
  { value: "galileo", label: "Galileo" },
  { value: "debris", label: "Debris (Cosmos-2251)" },
] as const;

interface CategorySelectorProps {
  value: string;
  onChange: (category: string) => void;
}

export default function CategorySelector({ value, onChange }: CategorySelectorProps) {
  return (
    <div>
      <label htmlFor="category-select" className="block text-sm font-medium text-text-secondary mb-1">
        Category
      </label>
      <select
        id="category-select"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full rounded-md border border-graphite bg-void px-3 py-2 text-sm text-text-primary focus:border-stellar focus:outline-none"
      >
        {CATEGORIES.map((cat) => (
          <option key={cat.value} value={cat.value}>
            {cat.label}
          </option>
        ))}
      </select>
    </div>
  );
}
