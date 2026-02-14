type BadgeVariant = "info" | "success" | "warning" | "danger";
type BadgeSize = "sm" | "md";

interface BadgeProps {
  variant?: BadgeVariant;
  size?: BadgeSize;
  children: React.ReactNode;
}

const variantClasses: Record<BadgeVariant, string> = {
  info: "bg-signal/15 text-signal",
  success: "bg-emission/15 text-emission",
  warning: "bg-caution/15 text-caution",
  danger: "bg-flare/15 text-flare",
};

const sizeClasses: Record<BadgeSize, string> = {
  sm: "text-xs px-2 py-0.5",
  md: "text-sm px-3 py-0.5",
};

export default function Badge({ variant = "info", size = "md", children }: BadgeProps) {
  return (
    <span
      className={`inline-flex items-center rounded-full font-medium ${variantClasses[variant]} ${sizeClasses[size]}`}
    >
      {children}
    </span>
  );
}
