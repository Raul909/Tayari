'use client';

import { useCallback, useEffect, useState } from 'react';
import PageHeader from '@/components/PageHeader';
import ReportFeed from './ReportFeed';
import ReportForm from './ReportForm';
import { fetchReports } from './reports-api';

/** Telling others what is happening on the ground, and reading what they say. */
export default function ReportPage() {
  const [reports, setReports] = useState([]);
  const [loading, setLoading] = useState(true);

  const loadReports = useCallback(() => {
    fetchReports()
      .then(setReports)
      .catch(() => {
        /* offline: keep the list already on screen */
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(loadReports, [loadReports]);

  function replaceReport(updated) {
    setReports((previous) => previous.map((report) => (report.id === updated.id ? updated : report)));
  }

  return (
    <div className="page-container">
      <PageHeader title="Report what you see">
        Tell others what is happening on the ground. Your report — and any photo — is shared with
        coordinators and neighbours, who can reply with advice.
      </PageHeader>

      <div className="grid-2col">
        <ReportForm onSent={loadReports} />
        <ReportFeed reports={reports} loading={loading} onUpdated={replaceReport} />
      </div>
    </div>
  );
}
