import { Fragment, useMemo, useState, type ReactNode } from "react";
import { downloadCsv } from "../csv";
import { cx } from "./ui";

export interface Column<T> {
  key: string;
  header: string;
  render?: (row: T) => ReactNode;
  sortValue?: (row: T) => string | number | null;
  csv?: (row: T) => string;
  className?: string;
  exportOnly?: boolean;
}

interface DataTableProps<T> {
  rows: T[];
  columns: Column<T>[];
  rowKey: (row: T) => string;
  searchText: (row: T) => string;
  searchPlaceholder: string;
  filename: string;
  expanded?: (row: T) => ReactNode;
  toolbar?: ReactNode;
  initialSort?: SortState;
  wrapClassName?: string;
}

export type SortState = { key: string; direction: "asc" | "desc" } | null;

export function DataTable<T>({
  rows,
  columns,
  rowKey,
  searchText,
  searchPlaceholder,
  filename,
  expanded,
  toolbar,
  initialSort = null,
  wrapClassName,
}: DataTableProps<T>) {
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState<SortState>(initialSort);
  const [open, setOpen] = useState<string | null>(null);

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    const next = needle
      ? rows.filter((row) => searchText(row).toLowerCase().includes(needle))
      : rows.slice();
    if (!sort) return next;
    const column = columns.find((item) => item.key === sort.key);
    if (!column?.sortValue) return next;
    const direction = sort.direction === "asc" ? 1 : -1;
    return next.sort((a, b) => {
      const av = column.sortValue!(a);
      const bv = column.sortValue!(b);
      if (av == null && bv == null) return 0;
      if (av == null) return 1;
      if (bv == null) return -1;
      if (typeof av === "number" && typeof bv === "number") return (av - bv) * direction;
      return String(av).localeCompare(String(bv)) * direction;
    });
  }, [columns, query, rows, searchText, sort]);

  const toggleSort = (key: string) => {
    setSort((current) => {
      if (!current || current.key !== key) return { key, direction: "asc" };
      if (current.direction === "asc") return { key, direction: "desc" };
      return null;
    });
  };

  const visibleColumns = columns.filter((column) => !column.exportOnly);

  const exportRows = () => {
    const headers = columns.filter((column) => column.csv).map((column) => column.header);
    const body = filtered.map((row) =>
      columns.filter((column) => column.csv).map((column) => column.csv!(row)),
    );
    downloadCsv(filename, headers, body);
  };

  return (
    <div>
      <div className="table-tools">
        <input
          className="search"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder={searchPlaceholder}
          aria-label={searchPlaceholder}
        />
        {toolbar}
        <button type="button" className="button" onClick={exportRows}>
          Export filtered CSV
        </button>
        <span className="fine">
          {filtered.length} of {rows.length} shown
        </span>
      </div>
      <div className={wrapClassName ? `table-wrap ${wrapClassName}` : "table-wrap"}>
        <table>
          <thead>
            <tr>
              {expanded ? <th className="fit">Open</th> : null}
              {visibleColumns.map((column) => (
                <th key={column.key} className={column.className}>
                  {column.sortValue ? (
                    <button type="button" onClick={() => toggleSort(column.key)}>
                      {column.header}
                      {sort?.key === column.key ? (sort.direction === "asc" ? " ↑" : " ↓") : ""}
                    </button>
                  ) : (
                    column.header
                  )}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {filtered.length === 0 ? (
              <tr>
                <td colSpan={visibleColumns.length + (expanded ? 1 : 0)}>
                  No rows match the current search or filter.
                </td>
              </tr>
            ) : null}
            {filtered.map((row) => {
              const key = rowKey(row);
              const isOpen = open === key;
              return (
                <Fragment key={key}>
                  <tr className={isOpen ? "row-open" : undefined}>
                    {expanded ? (
                      <td className="fit">
                        <button
                          type="button"
                          className="text-btn"
                          aria-expanded={isOpen}
                          onClick={() => setOpen(isOpen ? null : key)}
                        >
                          {isOpen ? "Hide" : "Show"}
                        </button>
                      </td>
                    ) : null}
                    {visibleColumns.map((column) => (
                      <td key={column.key} className={column.className}>
                        {column.render?.(row)}
                      </td>
                    ))}
                  </tr>
                  {expanded && isOpen ? (
                    <tr className="detail-row">
                      <td colSpan={visibleColumns.length + 1}>{expanded(row)}</td>
                    </tr>
                  ) : null}
                </Fragment>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function ExpandableText({ text }: { text: string }) {
  const [open, setOpen] = useState(false);
  const long = text.length > 220;
  return (
    <div className="expand">
      <p>{open || !long ? text : `${text.slice(0, 220).trimEnd()}…`}</p>
      {long ? (
        <button type="button" className="text-btn" onClick={() => setOpen((value) => !value)}>
          {open ? "Collapse" : "Expand"}
        </button>
      ) : null}
    </div>
  );
}

export function FilterGroup({
  label,
  value,
  onChange,
  options,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  options: { id: string; label: string }[];
}) {
  return (
    <fieldset className="filter-group">
      <legend>{label}</legend>
      <div className="segment">
        {options.map((option) => (
          <button
            key={option.id}
            type="button"
            className={cx(value === option.id && "is-active")}
            aria-pressed={value === option.id}
            onClick={() => onChange(option.id)}
          >
            {option.label}
          </button>
        ))}
      </div>
    </fieldset>
  );
}
