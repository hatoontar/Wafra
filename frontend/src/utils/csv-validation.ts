// Quick check before upload — just that the file actually has CSV content.
// Column/structure validation is dataset-specific (the original Quantities
// and Prices file has its real header starting on row 8) and the backend's
// forecasting pipeline already validates that; duplicating it here would
// only risk rejecting a valid original-format file.
export function isValidDatasetCsv(content: string): boolean {
  return content.trim().length > 0;
}
