"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { getReport, ReportDetail } from "@/lib/api";
import ReactMarkdown from "react-markdown";

export default function ReportDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [report, setReport] = useState<ReportDetail | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!id) return;
    getReport(id as string)
      .then(setReport)
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) return <div className="text-gray-500 py-8 text-center">Loading...</div>;
  if (!report) return <div className="text-red-500 py-8 text-center">Report not found</div>;

  return (
    <div className="space-y-4 max-w-4xl">
      <a href="/reports" className="text-sm text-radar-600 hover:underline">&larr; Back to reports</a>

      <div className="flex items-center justify-between">
        <h1 className="text-xl font-bold">{report.title}</h1>
        <span className="text-xs px-2 py-1 rounded bg-gray-100 text-gray-600 capitalize">{report.status}</span>
      </div>

      <p className="text-sm text-gray-500">
        {report.week_start.slice(0, 10)} → {report.week_end.slice(0, 10)} · {report.article_count} articles
      </p>

      <div className="bg-white border rounded-lg p-6">
        <article className="prose prose-sm max-w-none">
          <ReactMarkdown>{report.content_md}</ReactMarkdown>
        </article>
      </div>
    </div>
  );
}
