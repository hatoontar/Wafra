// Makes Arabic search forgiving: "ابها" finds "أبها", "الاحساء" finds "الأحساء",
// and typing without the final "ة" or dots over letters still matches.
// Use it only for SEARCHING. Never send a normalized value to the server.
export function normalizeArabic(text: string): string {
  return text
    .trim()
    .toLowerCase()
    .replace(/[ً-ٰٟـ]/g, '') // diacritics and tatweel
    .replace(/[أإآٱ]/g, 'ا')
    .replace(/ى/g, 'ي')
    .replace(/ة/g, 'ه');
}
