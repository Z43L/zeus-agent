import React from "react";

interface Column<T> {
  key: string;
  header: React.ReactNode;
  render?: (row: T) => React.ReactNode;
  width?: string;
}

interface TableProps<T> {
  columns: Column<T>[];
  rows: T[];
  keyExtractor: (row: T) => string;
  className?: string;
  emptyState?: React.ReactNode;
  loading?: boolean;
}

export default function Table<T>({
  columns,
  rows,
  keyExtractor,
  className = "",
  emptyState,
  loading,
}: TableProps<T>) {
  if (!loading && rows.length === 0) {
    return emptyState ?? null;
  }

  return (
    <div style={{ overflowX: "auto", borderRadius: "var(--zeus-radius-md)" }}>
      <table className={className}>
        <thead>
          <tr>
            {columns.map((col) => (
              <th key={col.key} style={col.width ? { width: col.width } : undefined}>
                {col.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={keyExtractor(row)}>
              {columns.map((col) => (
                <td key={col.key}>
                  {col.render ? col.render(row) : (row as Record<string, unknown>)[col.key] as React.ReactNode}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
