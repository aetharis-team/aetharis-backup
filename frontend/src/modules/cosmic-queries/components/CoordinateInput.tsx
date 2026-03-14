import { useCallback, useEffect, useMemo, useState } from "react";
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

  const RadiusDisplay = useMemo(() => {
    return function RadiusDisplayInner({ degrees }: { degrees: number }) {
      let display: string;
      let unit: string;
      if (degrees < 1 / 60) {
        display = (degrees * 3600).toFixed(1);
        unit = "arcsec";
      } else if (degrees < 1) {
        display = (degrees * 60).toFixed(2);
        unit = "arcmin";
      } else {
        display = degrees.toFixed(3);
        unit = "deg";
      }
      return (
        <span className="w-24 text-right font-data text-sm text-text-primary">
          {display} <span className="text-text-tertiary">{unit}</span>
        </span>
      );
    };
  }, []);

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
        <div className="flex items-center gap-2">
          <input
            id="coord-radius"
            type="range"
            min={Math.log10(0.001)}
            max={Math.log10(5)}
            step={0.01}
            value={Math.log10(Math.max(value.radius, 0.001))}
            onChange={(e) => {
              const deg = Math.pow(10, parseFloat(e.target.value));
              const rounded = parseFloat(deg.toPrecision(3));
              handleChange("radius", String(rounded));
            }}
            className="flex-1 accent-stellar"
          />
          <RadiusDisplay degrees={value.radius} />
        </div>
        <input
          type="number"
          min={0.001}
          max={5}
          step="any"
          value={local.radius}
          onChange={(e) => handleChange("radius", e.target.value)}
          aria-label={t("cosmicQueries.coordinates.radiusExact")}
          className="mt-1 w-full rounded border border-graphite bg-slate px-3 py-2 font-data text-sm text-text-primary focus:border-stellar focus:outline-none"
        />
        {errors?.radius && (
          <p className="mt-1 text-xs text-flare" role="alert">{errors.radius}</p>
        )}
      </div>
    </div>
  );
}
