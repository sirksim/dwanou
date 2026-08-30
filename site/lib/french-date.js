// Formats an ISO "YYYY-MM-DD" date (meta.yaml's `gazette.date`, always
// date-only, never a timestamp) as "2 juin 2026" for display next to the
// machine-readable <time datetime="..."> value.
//
// `timeZone: "UTC"` is required, not cosmetic: `new Date("2026-06-02")`
// parses as UTC midnight, and formatting that in a timezone behind UTC
// (most of the Americas) would otherwise print the previous day.
const FORMATTER = new Intl.DateTimeFormat("fr-FR", {
  day: "numeric",
  month: "long",
  year: "numeric",
  timeZone: "UTC",
});

export function formatFrenchDate(isoDate) {
  if (!isoDate) return null;
  const date = new Date(isoDate);
  if (Number.isNaN(date.getTime())) return isoDate;
  return FORMATTER.format(date);
}
