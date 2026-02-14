import type { HTMLAttributes, ReactNode } from "react";

interface CardProps extends HTMLAttributes<HTMLDivElement> {
  spectralColor?: string;
  hoverable?: boolean;
  children: ReactNode;
}

export default function Card({
  spectralColor,
  hoverable = false,
  children,
  className = "",
  style,
  ...props
}: CardProps) {
  return (
    <div
      className={`rounded-lg border border-graphite bg-obsidian p-4 ${
        hoverable ? "transition-transform hover:scale-[1.01]" : ""
      } ${className}`}
      style={{
        borderLeftWidth: spectralColor ? 3 : undefined,
        borderLeftColor: spectralColor,
        ...style,
      }}
      {...props}
    >
      {children}
    </div>
  );
}
