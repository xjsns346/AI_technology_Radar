import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Tech Radar — AI 技术情报雷达",
  description: "持续扫描 AI 社区动态，输出辅助决策报告",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="zh-CN">
      <body className="bg-gray-50 text-gray-900 min-h-screen">
        <nav className="bg-radar-700 text-white shadow-md sticky top-0 z-50">
          <div className="max-w-7xl mx-auto px-4 h-14 flex items-center gap-6">
            <a href="/" className="font-bold text-lg tracking-tight">
              TechRadar
            </a>
            <a href="/articles" className="text-sm text-gray-200 hover:text-white transition-colors">
              Articles
            </a>
            <a href="/reports" className="text-sm text-gray-200 hover:text-white transition-colors">
              Reports
            </a>
          </div>
        </nav>
        <main className="max-w-7xl mx-auto px-4 py-6">{children}</main>
      </body>
    </html>
  );
}
