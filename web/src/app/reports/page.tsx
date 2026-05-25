"use client";

import { useEffect, useState } from "react";
import { getReports, ReportListItem } from "@/lib/api";

export default function ReportsPage() {
  const [reports, setReports] = useState<ReportListItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getReports()
      .then((res) => setReports(res.items))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">Reports</h1>

      {loading ? (
        <div className="text-gray-500 py-8 text-center">Loading...</div>
      ) : reports.length === 0 ? (
        <div className="text-gray-400 py-8 text-center">No reports yet</div>
      ) : (
        <div className="space-y-3">
          {reports.map((r) => (
            <a
              key={r.id}
              href={`/reports/${r.id}`}
              className="block bg-white border rounded-lg p-4 hover:shadow-sm transition-shadow"
            >
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="font-semibold text-radar-700">{r.title}</h2>
                  <p className="text-sm text-gray-500 mt-1">
                    {r.week_start.slice(0, 10)} → {r.week_end.slice(0, 10)} · {r.article_count} articles
                  </p>
                </div>
                <span className="text-xs px-2 py-1 rounded bg-gray-100 text-gray-600 capitalize">
                  {r.status}
                </span>
              </div>
            </a>
          ))}
        </div>
      )}
    </div>
  );
}
