import React from "react";

export type AlertVariant = "info" | "success" | "warning" | "danger";

interface AlertProps {
  children: React.ReactNode;
  variant?: AlertVariant;
  title?: string;
  className?: string;
}

const variantIcon: Record<AlertVariant, string> = {
  info: "ℹ️",
  success: "✅",
  warning: "⚠️",
  danger: "🚨",
};

export default function Alert({
  children,
  variant = "info",
  title,
  className = "",
}: AlertProps) {
  return (
    <div
      className={`alert alert--${variant} ${className}`}
      role="alert"
      style={{ margin: "1rem 0" }}
    >
      <div className="alert__heading" style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
        <span aria-hidden="true">{variantIcon[variant]}</span>
        {title ? <strong>{title}</strong> : null}
      </div>
      <div className="alert__content">{children}</div>
    </div>
  );
}
