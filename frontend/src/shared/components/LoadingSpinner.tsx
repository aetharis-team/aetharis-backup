type SpinnerSize = "sm" | "md" | "lg";

interface LoadingSpinnerProps {
  size?: SpinnerSize;
}

const sizeClasses: Record<SpinnerSize, string> = {
  sm: "h-4 w-16",
  md: "h-6 w-24",
  lg: "h-8 w-32",
};

export default function LoadingSpinner({ size = "md" }: LoadingSpinnerProps) {
  return (
    <div
      role="status"
      aria-label="Loading"
      className={`overflow-hidden rounded-full bg-graphite ${sizeClasses[size]}`}
    >
      <div className="h-full w-full animate-scan-line rounded-full bg-stellar/60" />
    </div>
  );
}
