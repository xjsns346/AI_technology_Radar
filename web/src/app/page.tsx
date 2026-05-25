"use client";

import { useEffect, useState } from "react";
import { getDashboardStats, DashboardStats } from "@/lib/api";

export default function DashboardPage() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    getDashboardStats()
      .then(setStats)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <div className="flex items-center justify-center h-64 text-gray-500">Loading...</div>;
  }

  if (error) {
    return (
      <div className="flex items-center justify-center h-64 text-red-500">
        Failed to load: {error}
      </div>
    );
  }

  if (!stats) return null;

  const riskBadge = (level: string) => {
    const colors: Record<string, string> = {
      low: "bg-green-100 text-green-800",
      medium: "bg-yellow-100 text-yellow-800",
      high: "bg-red-100 text-red-800",
    };
    return (
      <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${colors[level] || "bg-gray-100 text-gray-800"}`}>
        {level}
      </span>
    );
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Dashboard</h1>
        <p className="text-gray-500 text-sm">
          {stats.week_start} → {stats.week_end}
        </p>
      </div>

      {/* Stats cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="bg-white rounded-lg shadow-sm border p-4">
          <div className="text-2xl font-bold text-radar-700">{stats.total_collected}</div>
          <div className="text-sm text-gray-500">本周采集</div>
        </div>
        <div className="bg-white rounded-lg shadow-sm border p-4">
          <div className="text-2xl font-bold text-radar-700">{stats.total_scored}</div>
          <div className="text-sm text-gray-500">已评分</div>
        </div>
        <div className="bg-white rounded-lg shadow-sm border p-4">
          <div className="text-2xl font-bold text-radar-700">{stats.top_recommendations.length}</div>
          <div className="text-sm text-gray-500">重点推荐</div>
        </div>
        <div className="bg-white rounded-lg shadow-sm border p-4">
          <div className="text-2xl font-bold text-radar-700">
            {Object.keys(stats.category_breakdown).length}
          </div>
          <div className="text-sm text-gray-500">覆盖类别</div>
        </div>
      </div>

      {/* Category breakdown */}
      {Object.keys(stats.category_breakdown).length > 0 && (
        <div className="bg-white rounded-lg shadow-sm border p-4">
          <h2 className="text-lg font-semibold mb-3">分类概览</h2>
          <div className="flex flex-wrap gap-3">
            {Object.entries(stats.category_breakdown).map(([cat, count]) => (
              <div key={cat} className="bg-gray-50 rounded-lg px-4 py-2 border">
                <span className="text-sm font-medium capitalize">{cat}</span>
                <span className="text-lg font-bold ml-2 text-radar-700">{count as number}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Top recommendations */}
      <div className="bg-white rounded-lg shadow-sm border p-4">
        <h2 className="text-lg font-semibold mb-3">Top 推荐</h2>
        {stats.top_recommendations.length === 0 ? (
          <p className="text-gray-400 text-sm">暂无推荐</p>
        ) : (
          <div className="space-y-3">
            {stats.top_recommendations.map((rec, i) => (
              <div key={rec.article_id} className="flex items-start gap-3 p-3 bg-gray-50 rounded-lg">
                <span className="text-sm font-bold text-gray-400 mt-0.5">#{i + 1}</span>
                <div className="flex-1 min-w-0">
                  <a
                    href={rec.url}
                    target="_blank"
                    rel="noreferrer"
                    className="text-sm font-medium text-radar-700 hover:underline break-all"
                  >
                    {rec.title}
                  </a>
                  {rec.title_zh && (
                    <p className="text-xs text-gray-500 mt-0.5">🇨🇳 {rec.title_zh}</p>
                  )}
                  <div className="flex items-center gap-2 mt-1">
                    <span className="text-xs font-semibold text-gray-600">
                      {rec.overall_score.toFixed(1)}/10
                    </span>
                    {riskBadge(rec.risk_level)}
                  </div>
                  {rec.reasoning && (
                    <p className="text-xs text-gray-500 mt-1 line-clamp-2">{rec.reasoning}</p>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
