"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { getArticle, ArticleDetail } from "@/lib/api";

export default function ArticleDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [article, setArticle] = useState<ArticleDetail | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!id) return;
    getArticle(id as string)
      .then(setArticle)
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) return <div className="text-gray-500 py-8 text-center">Loading...</div>;
  if (!article) return <div className="text-red-500 py-8 text-center">Article not found</div>;

  return (
    <div className="space-y-4 max-w-3xl">
      <a href="/articles" className="text-sm text-radar-600 hover:underline">&larr; Back to articles</a>
      <h1 className="text-xl font-bold">{article.title}</h1>
      {article.title_zh && (
        <p className="text-base text-gray-600 font-medium">🇨🇳 {article.title_zh}</p>
      )}
      <div className="flex flex-wrap gap-2 text-sm text-gray-500">
        <span>{article.source_name}</span>
        <span>|</span>
        <span>{article.status}</span>
        <span>|</span>
        {article.published_at && <span>{new Date(article.published_at).toLocaleDateString()}</span>}
      </div>
      <a href={article.url} target="_blank" rel="noreferrer" className="text-radar-600 text-sm hover:underline break-all block">
        {article.url}
      </a>

      {article.score && (
        <div className="bg-white border rounded-lg p-4">
          <h2 className="font-semibold mb-2">Scores</h2>
          <div className="grid grid-cols-2 gap-3 text-sm">
            <div><span className="text-gray-500">Overall:</span> <span className="font-bold">{article.score.overall.toFixed(1)}/10</span></div>
            <div><span className="text-gray-500">Novelty:</span> {article.score.technical_novelty.toFixed(1)}</div>
            <div><span className="text-gray-500">Usability:</span> {article.score.engineering_usability.toFixed(1)}</div>
            <div><span className="text-gray-500">Lab Fit:</span> {article.score.lab_fitness.toFixed(1)}</div>
            <div><span className="text-gray-500">Community:</span> {article.score.community_activity.toFixed(1)}</div>
            <div><span className="text-gray-500">Risk:</span> <span className="font-medium capitalize">{article.score.risk_level}</span></div>
          </div>
          {article.score.reasoning && (
            <p className="text-sm text-gray-600 mt-2 border-t pt-2">{article.score.reasoning}</p>
          )}
        </div>
      )}

      {article.classification && (
        <div className="bg-white border rounded-lg p-4">
          <h2 className="font-semibold mb-2">Classification</h2>
          <div className="text-sm">
            <span className="font-medium capitalize">{article.classification.category}</span>
            {article.classification.sub_category && <span> / {article.classification.sub_category}</span>}
            <span className="text-gray-400 ml-2">(confidence: {(article.classification.confidence * 100).toFixed(0)}%)</span>
          </div>
          {article.classification.keywords.length > 0 && (
            <div className="flex flex-wrap gap-1 mt-2">
              {article.classification.keywords.map((kw) => (
                <span key={kw} className="text-xs bg-gray-100 px-2 py-0.5 rounded-full">{kw}</span>
              ))}
            </div>
          )}
        </div>
      )}

      {article.summary_zh && (
        <div className="bg-white border rounded-lg p-4">
          <h2 className="font-semibold mb-2">中文摘要</h2>
          <pre className="text-sm text-gray-700 whitespace-pre-wrap font-sans">{article.summary_zh}</pre>
        </div>
      )}

      {article.cleaned_text && (
        <div className="bg-white border rounded-lg p-4">
          <h2 className="font-semibold mb-2">Content</h2>
          <pre className="text-sm text-gray-700 whitespace-pre-wrap font-sans">{article.cleaned_text}</pre>
        </div>
      )}
    </div>
  );
}
