import React from "react";

interface CardProps {
  children: React.ReactNode;
  className?: string;
  accent?: "primary" | "accent" | "none";
  as?: "div" | "article" | "a" | "li";
  href?: string;
  onClick?: () => void;
}

export default function Card({
  children,
  className = "",
  accent = "none",
  as: Tag = "div",
  href,
  onClick,
}: CardProps) {
  const accentClass =
    accent === "primary"
      ? "zeus-card-primary"
      : accent === "accent"
      ? "zeus-card-accent"
      : "";

  const props: Record<string, unknown> = { className: `zeus-card ${accentClass} ${className}` };
  if (href) {
    props.href = href;
    props.target = "_blank";
    props.rel = "noopener noreferrer";
  }
  if (onClick) props.onClick = onClick;

  return <Tag {...props}>{children}</Tag>;
}
