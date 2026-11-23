// A light client-side check on the dataset's shape, standing in for the
// backend's real time-series validation: the file needs a time column and a
// demand/quantity column, and the row count has to stay under a sane limit.
const TIME_COLUMN_KEYWORDS = ['وقت', 'تاريخ', 'date', 'time'];
const DEMAND_COLUMN_KEYWORDS = ['طلب', 'كمية', 'quantity', 'demand', 'request'];
const MAX_ALLOWED_ROWS = 5000;

/** Checks a CSV file's raw text content for the columns/size a dataset upload needs. */
export function isValidDatasetCsv(content: string): boolean {
  const lines = content.split(/\r?\n/).filter((line) => line.trim().length > 0);
  if (lines.length < 2) return false;

  const header = lines[0].toLowerCase();
  const hasTimeColumn = TIME_COLUMN_KEYWORDS.some((keyword) => header.includes(keyword));
  const hasDemandColumn = DEMAND_COLUMN_KEYWORDS.some((keyword) => header.includes(keyword));
  const rowCount = lines.length - 1;

  return hasTimeColumn && hasDemandColumn && rowCount <= MAX_ALLOWED_ROWS;
}
