import React, { useState, useCallback } from "react";

interface TabItem {
  id: string;
  label: React.ReactNode;
  content: React.ReactNode;
}

interface TabsProps {
  tabs: TabItem[];
  defaultTab?: string;
  className?: string;
  onChange?: (id: string) => void;
}

export default function Tabs({ tabs, defaultTab, className = "", onChange }: TabsProps) {
  const [active, setActive] = useState(defaultTab ?? tabs[0]?.id);

  const handleClick = useCallback(
    (id: string) => {
      setActive(id);
      onChange?.(id);
    },
    [onChange]
  );

  const activeTab = tabs.find((t) => t.id === active);

  return (
    <div className={className}>
      <div className="zeus-tabs" role="tablist">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            role="tab"
            aria-selected={active === tab.id}
            className={`zeus-tab ${active === tab.id ? "zeus-tab-active" : ""}`}
            onClick={() => handleClick(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </div>
      <div role="tabpanel" className="zeus-tabpanel" style={{ marginTop: "1rem" }}>
        {activeTab?.content}
      </div>
    </div>
  );
}
