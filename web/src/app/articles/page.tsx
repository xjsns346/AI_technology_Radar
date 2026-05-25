"use client";

import { useEffect, useState } from "react";
import { getArticles, ArticleListItem } from "@/lib/api";

export default function ArticlesPage() {
  const [items, setItems] = useState<ArticleListItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [loading, setLoading] = useState(true);

  const fetchData = (p: number) => {
    setLoading(true);
    getArticles({ page: p, page_size: 20, search: search || undefined, category: category || undefined })
      .then((res) => {
        setItems(res.items);
        setTotal(res.total);
        setPage(res.page);
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    fetchData(1);
  }, [search, category]);

  const statusBadge = (s: string) => {
    const colors: Record<string, string> = {
      raw: "bg-gray-100 text-gray-700",
      cleaned: "bg-blue-100 text-blue-700",
      classified: "bg-purple-100 text-purple-700",
      scored: "bg-green-100 text-green-700",
      evaluated: "bg-radar-100 text-radar-700",
    };
    return (
      <span className={`text-xs px-2 py-0.5 rounded ${colors[s] || "bg-gray-100 text-gray-600"}`}>
        {s}
      </span>
    );
  };

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">Articles</h1>

      <div className="flex gap-3 flex-wrap">
        <input
          type="text"
          placeholder="Search title..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="border rounded-lg px-3 py-2 text-sm w-64"
        />
        <select
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          className="border rounded-lg px-3 py-2 text-sm"
        >
          <option value="">All categories</option>
          <option value="model">Model</option>
          <option value="paper">Paper</option>
          <option value="tool">Tool</option>
          <option value="trend">Trend</option>
        </select>
      </div>

      {loading ? (
        <div className="text-gray-500 py-8 text-center">Loading...</div>
      ) : items.length === 0 ? (
        <div className="text-gray-400 py-8 text-center">No articles found</div>
      ) : (
        <>
          <div className="text-sm text-gray-500">
            {total} articles total (page {page})
          </div>
          <div className="space-y-2">
            {items.map((a) => (
              <div key={a.id} className="bg-white border rounded-lg p-4 hover:shadow-sm transition-shadow">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0 flex-1">
                    <a
                      href={a.url}
                      target="_blank"
                      rel="noreferrer"
                      className="text-sm font-medium text-radar-700 hover:underline break-all"
                    >
                      {a.title}
                    </a>
                    {a.title_zh && (
                      <p className="text-xs text-gray-500 mt-0.5">🇨🇳 {a.title_zh}</p>
                    )}
                    <div className="flex items-center gap-2 mt-1 text-xs text-gray-500">
                      <span>{a.source_name}</span>
                      <span>|</span>
                      {a.published_at ? (
                        <span>{new Date(a.published_at).toLocaleDateString()}</span>
                      ) : (
                        <span>{new Date(a.fetched_at!).toLocaleDateString()}</span>
                      )}
                    </div>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    {statusBadge(a.status)}
                    <span className="text-xs text-gray-400">{a.language?.toUpperCase()}</span>
                  </div>
                </div>
              </div>
            ))}
          </div>
          <div className="flex gap-2 justify-center mt-4">
            <button
              onClick={() => fetchData(page - 1)}
              disabled={page <= 1}
              className="px-4 py-2 border rounded-lg text-sm disabled:opacity-30 hover:bg-gray-50"
            >
              Prev
            </button>
            <button
              onClick={() => fetchData(page + 1)}
              disabled={page * 20 >= total}
              className="px-4 py-2 border rounded-lg text-sm disabled:opacity-30 hover:bg-gray-50"
            >
              Next
            </button>
          </div>
        </>
      )}
    </div>
  );
}
