/** What people see on the ground, and the advice others give them (backend/app/routers/reports.py). */

import { apiJson } from '@/lib/http';

export const fetchReports = () => apiJson('/api/reports');

/** Post a report: { basin_id, status, latitude, longitude, description, reporter_name }. */
export function submitReport(report, photo) {
  if (!photo) return apiJson('/api/reports', { method: 'POST', body: report });

  const form = new FormData();
  for (const [name, value] of Object.entries(report)) {
    if (value !== null) form.append(name, value);
  }
  form.append('photo', photo);
  return apiJson('/api/reports/upload', { method: 'POST', body: form });
}

/** Attach advice to a report. Answers the report with its advice. */
export function submitAdvice(reportId, { message, authorName }) {
  return apiJson(`/api/reports/${reportId}/advice`, {
    method: 'POST',
    body: { message, author_name: authorName || null },
  });
}
