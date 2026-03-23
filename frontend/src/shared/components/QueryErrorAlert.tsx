import type { HTMLAttributes, ReactNode } from "react";

interface QueryErrorAlertProps extends HTMLAttributes<HTMLDivElement> {
  children: ReactNode;
}

export default function QueryErrorAlert({
  children,
  className = "",
  ...props
}: QueryErrorAlertProps) {
  return (
    <div
      className={`rounded-lg border border-alert/30 bg-alert/5 p-4 text-sm text-alert ${className}`}
      role="alert"
      {...props}
    >
      {children}
    </div>
  );
}
