import React from "react";

interface EmptyStateProps {
  icon?: React.ReactNode;
  title: string;
  description?: string;
  action?: {
    label: string;
    onClick: () => void;
  };
  className?: string;
}

export default function EmptyState({
  icon,
  title,
  description,
  action,
  className = "",
}: EmptyStateProps) {
  return (
    <div className={`zeus-state ${className}`}>
      {icon ? <div className="zeus-state-icon" aria-hidden="true">{icon}</div> : null}
      <h3 className="zeus-state-title">{title}</h3>
      {description ? <p className="zeus-state-desc">{description}</p> : null}
      {action ? (
        <button className="zeus-state-action" onClick={action.onClick}>
          {action.label}
        </button>
      ) : null}
    </div>
  );
}
