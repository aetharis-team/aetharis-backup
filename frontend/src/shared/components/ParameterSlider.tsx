import { useTranslation } from "react-i18next";

interface ParameterSliderProps {
  name: string;
  value: number;
  defaultValue: number;
  min: number;
  max: number;
  step: number;
  unit: string;
  color: string;
  onChange: (value: number) => void;
}

export default function ParameterSlider({
  name,
  value,
  defaultValue,
  min,
  max,
  step,
  unit,
  color,
  onChange,
}: ParameterSliderProps) {
  const { t } = useTranslation("common");
  const isModified = value !== defaultValue;

  return (
    <div className="flex items-center gap-3 py-1">
      <span
        className="w-28 shrink-0 font-data text-sm font-semibold"
        style={{ color }}
      >
        {name}
      </span>

      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="h-1.5 flex-1 cursor-pointer appearance-none rounded-full bg-graphite accent-stellar"
        aria-label={name}
      />

      <span className="w-16 shrink-0 text-right font-data text-sm text-text-primary">
        {value}
      </span>

      <span className="w-10 shrink-0 text-xs text-text-secondary">{unit}</span>

      {isModified && (
        <button
          type="button"
          onClick={() => onChange(defaultValue)}
          className="shrink-0 rounded px-1.5 py-0.5 text-xs text-frost hover:bg-graphite hover:text-text-primary"
          aria-label={t("actions.reset")}
        >
          {t("actions.reset")}
        </button>
      )}
    </div>
  );
}
