import React from "react";

interface SkeletonProps {
  lines?: number;
  className?: string;
  style?: React.CSSProperties;
}

export default function Skeleton({ lines = 1, className = "", style }: SkeletonProps) {
  return (
    <div className={className} style={style}>
      {Array.from({ length: lines }).map((_, i) => (
        <div
          key={i}
          className="zeus-skeleton"
          style={{
            height: "1em",
            marginBottom: i < lines - 1 ? "0.5rem" : 0,
            width: i % 2 === 0 ? "100%" : "75%",
            borderRadius: "var(--zeus-radius-sm)",
          }}
        />
      ))}
    </div>
  );
}
