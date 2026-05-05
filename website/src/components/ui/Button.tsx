import React from "react";

export type ButtonVariant = "primary" | "ghost";
export type ButtonSize = "sm" | "md";

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  icon?: React.ReactNode;
  children: React.ReactNode;
}

const variantMap: Record<ButtonVariant, string> = {
  primary: "zeus-btn-primary",
  ghost: "zeus-btn-ghost",
};

const sizeMap: Record<ButtonSize, string> = {
  sm: "zeus-btn-sm",
  md: "",
};

export default function Button({
  variant = "primary",
  size = "md",
  icon,
  children,
  className = "",
  ...props
}: ButtonProps) {
  return (
    <button
      className={`zeus-btn ${variantMap[variant]} ${sizeMap[size]} ${className}`}
      {...props}
    >
      {icon ? <span aria-hidden="true">{icon}</span> : null}
      {children}
    </button>
  );
}
