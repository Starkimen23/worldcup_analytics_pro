"use client";

import { useEffect, useId, useMemo, useState, type ReactNode } from "react";
import { ArrowDown, ArrowUp, ArrowUpDown, ChevronLeft, ChevronRight, Download, Search } from "lucide-react";
import { clsx } from "clsx";
import { csvFromRows, downloadText, safeValue } from "@/lib/formatters";

type SortDirection = "asc" | "desc";

export type DataTableColumn<T> = {
  key: keyof T | string;
  label: string;
  render?: (row: T) => ReactNode;
  sortable?: boolean;
  sortValue?: (row: T) => unknown;
};

type ServerPagination = {
  page: number;
  pageSize: number;
  totalRows: number;
  onPageChange: (page: number) => void;
  onPageSizeChange?: (pageSize: number) => void;
};

type ControlledSort = {
  key: string;
  direction: SortDirection;
  onChange: (key: string, direction: SortDirection) => void;
};

export function DataTable<T extends Record<string, unknown>>({
  rows,
  columns,
  empty = "No hay datos disponibles.",
  searchable,
  searchPlaceholder = "Buscar en la tabla",
  pagination = true,
  pageSize = 50,
  pageSizeOptions = [25, 50, 100],
  serverPagination,
  sort,
  exportFileName,
  stickyFirstColumn = true
}: {
  rows: T[];
  columns: DataTableColumn<T>[];
  empty?: string;
  searchable?: boolean;
  searchPlaceholder?: string;
  pagination?: boolean;
  pageSize?: number;
  pageSizeOptions?: number[];
  serverPagination?: ServerPagination;
  sort?: ControlledSort;
  exportFileName?: string;
  stickyFirstColumn?: boolean;
}) {
  const [query, setQuery] = useState("");
  const searchListId = useId();
  const [localPage, setLocalPage] = useState(1);
  const [localPageSize, setLocalPageSize] = useState(pageSize);
  const [localSort, setLocalSort] = useState<{ key: string; direction: SortDirection } | null>(null);
  const showSearch = searchable ?? rows.length > 8;
  const activeSort = sort || localSort;
  const searchSuggestions = useMemo(() => {
    const values = rows.flatMap((row) => Object.values(row))
      .filter((value) => typeof value === "string" || typeof value === "number")
      .map((value) => String(value).trim())
      .filter((value) => value.length > 1 && value.length <= 80);
    return Array.from(new Set(values)).slice(0, 80);
  }, [rows]);

  const filteredRows = useMemo(() => {
    const normalized = normalizeSearch(query);
    if (!normalized) return rows;
    return rows.filter((row) =>
      Object.values(row).some((value) => normalizeSearch(value).includes(normalized))
    );
  }, [query, rows]);

  const sortedRows = useMemo(() => {
    if (!activeSort || sort) return filteredRows;
    const column = columns.find((item) => String(item.key) === activeSort.key);
    if (!column) return filteredRows;
    return [...filteredRows].sort((a, b) => {
      const aValue = column.sortValue ? column.sortValue(a) : a[column.key as keyof T];
      const bValue = column.sortValue ? column.sortValue(b) : b[column.key as keyof T];
      const comparison = compareValues(aValue, bValue);
      return activeSort.direction === "asc" ? comparison : -comparison;
    });
  }, [activeSort, columns, filteredRows, sort]);

  const currentPage = serverPagination?.page || localPage;
  const currentPageSize = serverPagination?.pageSize || localPageSize;
  const totalRows = serverPagination?.totalRows ?? sortedRows.length;
  const totalPages = Math.max(1, Math.ceil(totalRows / Math.max(currentPageSize, 1)));
  const visibleRows = serverPagination || !pagination
    ? sortedRows
    : sortedRows.slice((localPage - 1) * localPageSize, localPage * localPageSize);

  useEffect(() => {
    setLocalPage(1);
  }, [query, rows.length, localPageSize]);

  useEffect(() => {
    if (!serverPagination && localPage > totalPages) setLocalPage(totalPages);
  }, [localPage, serverPagination, totalPages]);

  function changeSort(key: string) {
    const nextDirection: SortDirection = activeSort?.key === key && activeSort.direction === "asc" ? "desc" : "asc";
    if (sort) sort.onChange(key, nextDirection);
    else setLocalSort({ key, direction: nextDirection });
  }

  function changePage(nextPage: number) {
    const bounded = Math.max(1, Math.min(totalPages, nextPage));
    if (serverPagination) serverPagination.onPageChange(bounded);
    else setLocalPage(bounded);
  }

  function changePageSize(nextPageSize: number) {
    if (serverPagination?.onPageSizeChange) serverPagination.onPageSizeChange(nextPageSize);
    else setLocalPageSize(nextPageSize);
    changePage(1);
  }

  const fromRow = totalRows ? (currentPage - 1) * currentPageSize + 1 : 0;
  const toRow = Math.min(currentPage * currentPageSize, totalRows);
  const showPager = Boolean(serverPagination) || (pagination && sortedRows.length > localPageSize);

  if (!rows.length) {
    return <div className="rounded-lg border border-line bg-command-850/80 p-8 text-center text-sm leading-6 text-[rgb(var(--muted))] shadow-sm">{empty}</div>;
  }

  return (
    <div className="space-y-3">
      {showSearch || exportFileName ? (
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          {showSearch ? (
            <label className="relative block w-full max-w-md">
              <span className="sr-only">{searchPlaceholder}</span>
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder={searchPlaceholder}
                list={searchSuggestions.length ? searchListId : undefined}
                aria-describedby={`${searchListId}-status`}
                className="w-full rounded-lg border border-line bg-command-850/90 py-2 pl-9 pr-3 text-sm text-[rgb(var(--ink))] outline-none placeholder:text-slate-400 focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20"
              />
              {searchSuggestions.length ? (
                <datalist id={searchListId}>
                  {searchSuggestions.map((value) => <option key={value} value={value} />)}
                </datalist>
              ) : null}
              <span id={`${searchListId}-status`} className="sr-only" aria-live="polite">
                {filteredRows.length} coincidencias
              </span>
            </label>
          ) : <span />}
          {exportFileName ? (
            <button
              type="button"
              className="inline-flex items-center justify-center gap-2 rounded-lg border border-line bg-command-850/90 px-3 py-2 text-sm font-semibold text-[rgb(var(--ink))] shadow-sm transition hover:border-blue-500/30"
              onClick={() => downloadText(exportFileName, csvFromRows(sortedRows), "text/csv")}
              title="Exportar filas filtradas a CSV"
            >
              <Download className="h-4 w-4" />
              Exportar CSV
            </button>
          ) : null}
        </div>
      ) : null}

      {!visibleRows.length ? (
        <div className="rounded-lg border border-line bg-command-850/80 p-8 text-center text-sm text-[rgb(var(--muted))] shadow-sm">{empty}</div>
      ) : (
        <>
          <div className="space-y-3 md:hidden">
            {visibleRows.map((row, rowIndex) => (
              <article key={rowKey(row, rowIndex)} className="rounded-lg border border-line bg-command-850/80 p-4 shadow-sm">
                <dl className="space-y-3">
                  {columns.map((column, columnIndex) => (
                    <div key={String(column.key)} className={clsx(columnIndex ? "border-t border-line/70 pt-3" : "")}>
                      <dt className="text-xs font-bold uppercase text-[rgb(var(--muted))]">{column.label}</dt>
                      <dd className="mt-1 break-words text-sm leading-6 text-[rgb(var(--ink))]">
                        {column.render ? column.render(row) : <HighlightedValue value={row[column.key as keyof T]} query={query} />}
                      </dd>
                    </div>
                  ))}
                </dl>
              </article>
            ))}
          </div>

          <div className="hidden max-h-[70vh] overflow-auto rounded-lg border border-line bg-command-850/70 shadow-sm md:block">
            <table className="min-w-full border-separate border-spacing-0">
              <thead>
                <tr>
                  {columns.map((column, columnIndex) => {
                    const sortable = column.sortable !== false;
                    const isActive = activeSort?.key === String(column.key);
                    return (
                      <th
                        key={String(column.key)}
                        aria-sort={isActive ? (activeSort?.direction === "asc" ? "ascending" : "descending") : "none"}
                        className={clsx(
                          "sticky top-0 z-20 max-w-[12rem] border-b border-line bg-command-900 px-3 py-3 text-left text-xs font-bold uppercase leading-4 text-[rgb(var(--muted))] md:px-4",
                          stickyFirstColumn && columnIndex === 0 && "left-0 z-30"
                        )}
                      >
                        {sortable ? (
                          <button type="button" className="inline-flex items-center gap-2 text-left hover:text-blue-700" onClick={() => changeSort(String(column.key))}>
                            <span>{column.label}</span>
                            {isActive ? (
                              activeSort?.direction === "asc" ? <ArrowUp className="h-3.5 w-3.5" /> : <ArrowDown className="h-3.5 w-3.5" />
                            ) : <ArrowUpDown className="h-3.5 w-3.5 opacity-60" />}
                          </button>
                        ) : column.label}
                      </th>
                    );
                  })}
                </tr>
              </thead>
              <tbody className="bg-command-850/40">
                {visibleRows.map((row, rowIndex) => (
                  <tr key={rowKey(row, rowIndex)} className={clsx("transition hover:bg-blue-50", rowIndex % 2 ? "bg-command-900/50" : "")}>
                    {columns.map((column, columnIndex) => (
                      <td
                        key={String(column.key)}
                        className={clsx(
                          "max-w-[20rem] border-b border-line/70 whitespace-normal break-words px-3 py-3 text-sm leading-5 text-[rgb(var(--ink))] md:px-4",
                          stickyFirstColumn && columnIndex === 0 && "sticky left-0 z-10 bg-command-850"
                        )}
                      >
                        {column.render ? column.render(row) : <HighlightedValue value={row[column.key as keyof T]} query={query} />}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      {showPager ? (
        <div className="flex flex-col gap-3 text-sm text-[rgb(var(--muted))] sm:flex-row sm:items-center sm:justify-between">
          <p aria-live="polite">Mostrando {fromRow}-{toRow} de {totalRows.toLocaleString("es-MX")}</p>
          <div className="flex flex-wrap items-center gap-2">
            <label className="inline-flex items-center gap-2">
              <span className="sr-only">Filas por página</span>
              <select
                value={currentPageSize}
                onChange={(event) => changePageSize(Number(event.target.value))}
                className="rounded-lg border border-line bg-command-850 px-2 py-1.5 text-sm text-[rgb(var(--ink))]"
                disabled={Boolean(serverPagination && !serverPagination.onPageSizeChange)}
                title="Filas por página"
              >
                {pageSizeOptions.map((option) => <option key={option} value={option}>{option} filas</option>)}
              </select>
            </label>
            <button type="button" className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-line disabled:opacity-40" onClick={() => changePage(currentPage - 1)} disabled={currentPage <= 1} aria-label="Página anterior" title="Página anterior">
              <ChevronLeft className="h-4 w-4" />
            </button>
            <span className="min-w-24 text-center">Página {currentPage} de {totalPages}</span>
            <button type="button" className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-line disabled:opacity-40" onClick={() => changePage(currentPage + 1)} disabled={currentPage >= totalPages} aria-label="Página siguiente" title="Página siguiente">
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
        </div>
      ) : null}
    </div>
  );
}

function HighlightedValue({ value, query }: { value: unknown; query: string }) {
  const text = safeValue(value);
  const normalizedQuery = query.trim();
  if (!normalizedQuery) return <>{text}</>;
  const parts = text.split(new RegExp(`(${escapeRegExp(normalizedQuery)})`, "ig"));
  return <>{parts.map((part, index) => part.toLowerCase() === normalizedQuery.toLowerCase() ? <mark key={index} className="bg-gold/30 text-inherit">{part}</mark> : part)}</>;
}

function compareValues(a: unknown, b: unknown) {
  const aNumber = Number(a);
  const bNumber = Number(b);
  if (Number.isFinite(aNumber) && Number.isFinite(bNumber)) return aNumber - bNumber;
  const aDate = Date.parse(String(a ?? ""));
  const bDate = Date.parse(String(b ?? ""));
  if (Number.isFinite(aDate) && Number.isFinite(bDate)) return aDate - bDate;
  return String(a ?? "").localeCompare(String(b ?? ""), "es", { numeric: true, sensitivity: "base" });
}

function normalizeSearch(value: unknown) {
  return String(value ?? "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();
}

function escapeRegExp(value: string) {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function rowKey(row: Record<string, unknown>, index: number) {
  return String(row.id || row.player_id || row.match_id || row.key_id || index);
}
