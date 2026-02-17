import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

interface Coordinates {
  ra: number;
  dec: number;
  radius: number;
}

interface CoordinateInputProps {
  value: Coordinates;
  onChange: (coords: Coordinates) => void;
  errors?: { ra?: string; dec?: string; radius?: string };
}

export default function CoordinateInput({ value, onChange, errors }: CoordinateInputProps) {
  const { t } = useTranslation("modules");
  const [local, setLocal] = useState({
    ra: String(value.ra),
    dec: String(value.dec),
    radius: String(value.radius),
  });

  useEffect(() => {
    setLocal({
      ra: String(value.ra),
      dec: String(value.dec),
      radius: String(value.radius),
    });
  }, [value.ra, value.dec, value.radius]);

  const handleChange = useCallback(
    (field: keyof Coordinates, raw: string) => {
      setLocal((prev) => ({ ...prev, [field]: raw }));
      const num = parseFloat(raw);
      if (!isNaN(num)) {
        onChange({ ...value, [field]: num });
      }
    },
    [value, onChange],
  );

  return (
    <div className="grid grid-cols-3 gap-4">
      <div>
        <label htmlFor="coord-ra" className="mb-1 block text-sm text-text-secondary">
          {t("cosmicQueries.coordinates.ra")}
        </label>
        <input
          id="coord-ra"
          type="number"
          min={0}
          max={360}
          step="any"
          value={local.ra}
          onChange={(e) => handleChange("ra", e.target.value)}
          className="w-full rounded border border-graphite bg-slate px-3 py-2 font-data text-sm text-text-primary focus:border-stellar focus:outline-none"
        />
        {errors?.ra && (
          <p className="mt-1 text-xs text-flare" role="alert">{errors.ra}</p>
        )}
      </div>
      <div>
        <label htmlFor="coord-dec" className="mb-1 block text-sm text-text-secondary">
          {t("cosmicQueries.coordinates.dec")}
        </label>
        <input
          id="coord-dec"
          type="number"
          min={-90}
          max={90}
          step="any"
          value={local.dec}
          onChange={(e) => handleChange("dec", e.target.value)}
          className="w-full rounded border border-graphite bg-slate px-3 py-2 font-data text-sm text-text-primary focus:border-stellar focus:outline-none"
        />
        {errors?.dec && (
          <p className="mt-1 text-xs text-flare" role="alert">{errors.dec}</p>
        )}
      </div>
      <div>
        <label htmlFor="coord-radius" className="mb-1 block text-sm text-text-secondary">
          {t("cosmicQueries.coordinates.radius")}
        </label>
        <input
          id="coord-radius"
          type="number"
          min={0.001}
          max={5}
          step="any"
          value={local.radius}
          onChange={(e) => handleChange("radius", e.target.value)}
          className="w-full rounded border border-graphite bg-slate px-3 py-2 font-data text-sm text-text-primary focus:border-stellar focus:outline-none"
        />
        {errors?.radius && (
          <p className="mt-1 text-xs text-flare" role="alert">{errors.radius}</p>
        )}
      </div>
    </div>
  );
}
