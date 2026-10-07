export function toCsv(headers: string[], rows: string[][]): string {
  const escapeCell = (value: string) => `"${value.replaceAll('"', '""')}"`;
  const lines = [headers, ...rows].map((row) => row.map((cell) => escapeCell(cell)).join(","));
  return `\uFEFF${lines.join("\n")}`;
}

export function downloadCsv(filename: string, headers: string[], rows: string[][]): void {
  const blob = new Blob([toCsv(headers, rows)], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}
