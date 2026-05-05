import React from "react";

export type BadgeVariant = "primary" | "accent" | "success" | "warning" | "danger" | "muted";

interface BadgeProps {
  children: React.ReactNode;
  variant?: BadgeVariant;
  icon?: React.ReactNode;
  className?: string;
  title?: string;
}

const variantMap: Record<BadgeVariant, string> = {
  primary: "zeus-badge-primary",
  accent: "zeus-badge-accent",
  success: "zeus-badge-success",
  warning: "zeus-badge-warning",
  danger: "zeus-badge-danger",
  muted: "zeus-badge-muted",
};

export default function Badge({
  children,
  variant = "primary",
  icon,
  className = "",
  title,
}: BadgeProps) {
  return (
    <span
      className={`zeus-badge ${variantMap[variant]} ${className}`}
      title={title}
    >
      {icon ? <span aria-hidden="true">{icon}</span> : null}
      {children}
    </span>
  );
}
