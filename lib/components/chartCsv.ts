/**
 * Parse a CSV string into Remotion DataChart shapes (same contract as
 * `uv run tools/chart_csv.py` / lib/production/chart_csv.py).
 *
 * Prefer the Python tool to write `public/data/*.json` and import that in a
 * scene. Use this helper when the CSV is already in memory (tests, small
 * fixtures, or a build step that inlines text).
 */
import type { ChartBar, LinePoint, LineSeries } from './DataChart';

export type ChartCsvColumns = {
  period?: string;
  series?: string;
  value?: string;
};

export type ChartCsvLineResult = {
  kind: 'line';
  dateAxis: boolean;
  points?: LinePoint[];
  series?: LineSeries[];
  xTicks: { x: number; label: string }[];
  source: 'chart_csv';
};

export type ChartCsvBarsResult = {
  kind: 'bars';
  seriesName: string;
  bars: ChartBar[];
  source: 'chart_csv';
};

const DEFAULT_COLS = { period: 'period', series: 'series', value: 'value' };

function parseCsvRows(text: string): Record<string, string>[] {
  const lines = text.replace(/^\uFEFF/, '').trim().split(/\r?\n/);
  if (lines.length < 2) throw new Error('CSV needs a header and at least one row');
  const headers = splitCsvLine(lines[0]);
  if (new Set(headers).size !== headers.length) throw new Error('CSV needs unique header names');
  return lines.slice(1).filter(Boolean).map((line, i) => {
    const cells = splitCsvLine(line);
    if (cells.length !== headers.length) {
      throw new Error(`Row ${i + 1} has ${cells.length} cells, expected ${headers.length}`);
    }
    const row: Record<string, string> = {};
    headers.forEach((h, j) => {
      row[h] = cells[j];
    });
    return row;
  });
}

/** Minimal RFC4180-ish splitter (quotes + commas). */
function splitCsvLine(line: string): string[] {
  const out: string[] = [];
  let cur = '';
  let inQuotes = false;
  for (let i = 0; i < line.length; i++) {
    const c = line[i];
    if (inQuotes) {
      if (c === '"' && line[i + 1] === '"') {
        cur += '"';
        i++;
      } else if (c === '"') {
        inQuotes = false;
      } else {
        cur += c;
      }
    } else if (c === '"') {
      inQuotes = true;
    } else if (c === ',') {
      out.push(cur.trim());
      cur = '';
    } else {
      cur += c;
    }
  }
  out.push(cur.trim());
  return out;
}

function parseDateMs(label: string): number | null {
  const s = label.trim();
  if (/^\d{4}-\d{2}-\d{2}/.test(s)) {
    const t = Date.parse(`${s.slice(0, 10)}T00:00:00Z`);
    return Number.isFinite(t) ? t : null;
  }
  const m = s.match(/^([A-Za-z]+)\s+(\d{4})$/);
  if (m) {
    const t = Date.parse(`${m[1]} 1, ${m[2]}`);
    return Number.isFinite(t) ? t : null;
  }
  if (/^\d{4}-\d{2}$/.test(s)) {
    const t = Date.parse(`${s}-01T00:00:00Z`);
    return Number.isFinite(t) ? t : null;
  }
  return null;
}

function resolveColumns(
  fieldnames: string[],
  columns: ChartCsvColumns,
): { period: string; series: string; value: string; hasSeries: boolean } {
  const lower = Object.fromEntries(fieldnames.map((f) => [f.toLowerCase(), f]));
  let period = columns.period ?? DEFAULT_COLS.period;
  let value = columns.value ?? DEFAULT_COLS.value;
  let series = columns.series ?? DEFAULT_COLS.series;
  if (!fieldnames.includes(period) && lower.date) period = lower.date;
  if (!fieldnames.includes(period) && lower[period.toLowerCase()]) period = lower[period.toLowerCase()];
  if (!fieldnames.includes(value) && lower[value.toLowerCase()]) value = lower[value.toLowerCase()];
  const hasSeries = fieldnames.includes(series) || Boolean(lower[series.toLowerCase()]);
  if (hasSeries && !fieldnames.includes(series)) series = lower[series.toLowerCase()];
  if (!fieldnames.includes(period) || !fieldnames.includes(value)) {
    throw new Error(`Need period/date and value columns; got ${fieldnames.join(',')}`);
  }
  return { period, series, value, hasSeries };
}

export function parseChartCsv(
  text: string,
  opts: {
    kind?: 'line' | 'bars';
    columns?: ChartCsvColumns;
    seriesName?: string;
    seriesIndex?: number;
  } = {},
): ChartCsvLineResult | ChartCsvBarsResult {
  const kind = opts.kind ?? 'line';
  const seriesName = opts.seriesName ?? 'Value';
  const seriesIndex = opts.seriesIndex ?? 0;
  const rows = parseCsvRows(text);
  const cols = resolveColumns(Object.keys(rows[0]), opts.columns ?? {});

  const periods: string[] = [];
  const names: string[] = [];
  const cells = new Map<string, number>();
  for (let i = 0; i < rows.length; i++) {
    const period = String(rows[i][cols.period] ?? '').trim();
    const name = cols.hasSeries ? String(rows[i][cols.series] ?? '').trim() : seriesName;
    const raw = rows[i][cols.value];
    const value = Number(raw);
    if (!period || !name) throw new Error(`Row ${i}: empty period or series`);
    if (!Number.isFinite(value)) throw new Error(`Row ${i} value must be numeric`);
    const key = `${period}\0${name}`;
    if (cells.has(key)) throw new Error(`Duplicate value for ${period}/${name}`);
    cells.set(key, value);
    if (!periods.includes(period)) periods.push(period);
    if (!names.includes(name)) names.push(name);
  }

  const dates = periods.map(parseDateMs);
  if (dates.some((d) => d !== null) && dates.some((d) => d === null)) {
    throw new Error('Periods must all be dates or all categorical labels');
  }
  const dateAxis = dates.every((d) => d !== null);
  let order = periods.map((_, i) => i);
  if (dateAxis) {
    order = order.sort((a, b) => (dates[a]! - dates[b]!));
  }
  const orderedPeriods = order.map((i) => periods[i]);
  const positions = dateAxis
    ? order.map((i) => dates[i]!)
    : orderedPeriods.map((_, i) => i);

  for (const n of names) {
    for (const p of orderedPeriods) {
      if (!cells.has(`${p}\0${n}`)) throw new Error(`Missing value for ${p}/${n}`);
    }
  }

  if (kind === 'bars') {
    if (seriesIndex < 0 || seriesIndex >= names.length) {
      throw new Error(`seriesIndex ${seriesIndex} out of range`);
    }
    const n = names[seriesIndex];
    return {
      kind: 'bars',
      seriesName: n,
      bars: orderedPeriods.map((p) => ({ label: p, value: cells.get(`${p}\0${n}`)! })),
      source: 'chart_csv',
    };
  }

  const lines: LineSeries[] = names.map((n) => ({
    name: n,
    points: orderedPeriods.map((p, i) => ({
      x: positions[i],
      y: cells.get(`${p}\0${n}`)!,
    })),
  }));
  const xTicks = orderedPeriods.map((p, i) => ({ x: positions[i], label: p }));
  if (lines.length === 1) {
    return { kind: 'line', dateAxis, points: lines[0].points, xTicks, source: 'chart_csv' };
  }
  return { kind: 'line', dateAxis, series: lines, xTicks, source: 'chart_csv' };
}
