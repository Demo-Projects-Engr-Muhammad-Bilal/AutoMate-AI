import { cn } from "@/lib/utils";

export interface FilterTab<T extends string> {
  id: T;
  label: string;
  count?: number;
}

/** Underlined tabs that filter the list below them. */
export function FilterTabs<T extends string>({ tabs, value, onChange, ariaLabel, className }: {
  tabs: readonly FilterTab<T>[];
  value: T;
  onChange: (id: T) => void;
  ariaLabel: string;
  className?: string;
}) {
  return (
    <div role="tablist" aria-label={ariaLabel} className={cn("scroll-x flex gap-5 overflow-x-auto", className)}>
      {tabs.map((tab) => (
        <button
          key={tab.id}
          role="tab"
          aria-selected={value === tab.id}
          onClick={() => onChange(tab.id)}
          className={cn(
            "-mb-px inline-flex shrink-0 items-center gap-1.5 border-b-2 border-transparent py-2 text-sm text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring",
            value === tab.id && "border-foreground font-medium text-foreground",
          )}
        >
          {tab.label}
          {tab.count !== undefined && <span className="tabular t-small text-muted-foreground">{tab.count}</span>}
        </button>
      ))}
    </div>
  );
}
