# AI Technology Intelligence Radar (Tech Radar)

持续扫描 AI 社区动态，识别值得关注的资源（新模型、论文、开源工具、技术路线），评测其工程价值与能力边界，输出辅助决策报告。

> 设计思路参考 [BestBlogs.dev](https://github.com/ginobefun/BestBlogs) —— AI 驱动的内容聚合与评分平台（RSS 主入口、两阶段评分、多维度标签体系）。

---

## 架构

```
Phase 1: 入口筛选 (低成本)                    Phase 2: 全文抓取 + 深度分析
┌──────────────────────────┐                 ┌──────────────────────────────┐
│  collect_rss (60 min)    │                 │  fetch_phase2 (30 min)        │
│   ArXiv RSS / HN RSS     │                 │    ArXiv 摘要页 / 外部文章     │
│         ↓                │                 │    HuggingFace model card     │
│  去重: Redis + PG        │   score ≥ 70   │         ↓                    │
│         ↓                │──────────────→  │   status: fetched            │
│  screen_phase1 (15 min)  │                 │         ↓                    │
│   规则初筛 (39 keywords)  │  40 ≤ score < 70│  analyze_phase2 (10 min)     │
│   LLM RoughScorer 0-100  │──────────────→  │   Classifier + Summarizer   │
│         ↓                │   候选池         │   Scorer (5 维 0-10)        │
│   ≥ 70 → screened        │                 │   final_tags 生成            │
│   40-69 → candidate       │                 │         ↓                    │
│   < 40 → discarded        │                 │   status: evaluated         │
└──────────────────────────┘                 │         ↓                    │
                                             │  generate_weekly (24 h)      │
                                             │   Reporter + Jinja2          │
                                             └──────────────────────────────┘

状态流转:
  rss → screened → fetched → evaluated
                ↘ candidate
                ↘ discarded

API / UI:
  FastAPI REST (13 endpoints) ─── Next.js 15 (Dashboard / Articles / Reports)
```

---

## BestBlogs 设计思路参考

本项目在设计两阶段筛选架构时，参考了 [BestBlogs.dev](https://github.com/ginobefun/BestBlogs) 的核心设计，并结合企业 AI Lab 内部使用场景进行了适配：

| 借鉴点 | BestBlogs 做法 | 本项目适配 |
|--------|---------------|-----------|
| **RSS 作为主入口** | 400+ OPML 订阅源，多 content_type | 3 个 RSS 源（ArXiv + HN），以 RSS 做低成本发现层 |
| **两阶段评分** | 初筛过滤 → AI 深度分析 | Phase 1 规则 + LLM 粗评分 (0-100) → Phase 2 深度 LLM + 5 维 |
| **AI 内容分析** | 六维（选题/内容/深度/实用/创新/表达） | 五维（novelty/usability/fitness/activity/risk），按 source_type 调整 prompt |
| **阈值分流** | 评分筛选 + 兴趣标签匹配 | ≥70: Phase 2 / 40-69: 候选池 / <40: 丢弃 |
| **内容类型分流** | 文章 / 播客 / 视频 / 推文 | paper_abstract / model_card / news_article / repo_readme / link_post |
| **标签体系** | 六维兴趣标签 | rss_tags / page_tags / llm_tags 三类分存 → final_tags 合并归一 |

---

## 模块职责

| 模块 | 职责 |
|------|------|
| `scheduler/` | Celery Beat 定时触发 5 项任务，`phase1_rules.yaml` 配置关键词与阈值 |
| `collector/rss/` | RSS 发现层：ArXiv Atom feed + HN RSS，feedparser 解析，按源去重 |
| `collector/scraper/` | 正文抓取层：ArXiv 摘要页 / 外部文章 Readability / HuggingFace model card |
| `collector/sources/` | API 采集层（保留）：HuggingFace / GitHub |
| `normalizer/` | 文本清洗 + Redis 热查重 + PostgreSQL 兜底去重 + 语言检测 |
| `analyzer/` | Phase 1 规则引擎 + RoughScorer + Phase 2 Classifier / Summarizer / Scorer / final_tags |
| `reporter/` | Jinja2 模板 + LLM 摘要 → Markdown 周报 |
| `api/` | FastAPI REST 接口（articles / reports / sources / dashboard 共 13 端点） |
| `web/` | Next.js 15 前端（Dashboard / Articles / Reports） |

---

## 技术栈

| 层 | 技术 |
|----|------|
| 运行时 | Python 3.12+ / Node.js 24 |
| 包管理 | uv |
| 后端 | FastAPI + Celery + Redis |
| 数据库 | PostgreSQL 16 + pgvector |
| ORM | SQLAlchemy 2.0 (async) + Alembic |
| LLM | DeepSeek (deepseek-chat / deepseek-reasoner) |
| 前端 | Next.js 15 + Tailwind CSS |
| RSS 解析 | feedparser |
| 网页抓取 | httpx + BeautifulSoup |
| 部署 | Docker Compose (postgres / redis / api / worker / beat / web) |

---

## 项目结构

```
AI_technology_Rader/
├── api/app/
│   ├── core/              配置 + 数据库引擎
│   ├── models/            SQLAlchemy ORM (6 张表)
│   ├── schemas/           模块间契约 (Pydantic)
│   ├── routers/           REST API 路由
│   ├── services/          LLM 客户端
│   └── main.py            FastAPI 入口
├── scheduler/
│   ├── tasks.py           5 个定时任务
│   ├── celery_app.py      Celery 配置 + beat schedule
│   ├── sources_config.yaml 旧版 API 源配置
│   └── phase1_rules.yaml  Phase 1 关键词 + 阈值 + RSS 源
├── collector/
│   ├── base.py            采集器基类
│   ├── rss/               RSS 发现层 (arxiv_rss / hn_rss)
│   └── scraper/           正文抓取层 (arxiv_scraper / article_scraper / hf_scraper)
├── normalizer/            清洗器 + 去重器 + 编排器
├── analyzer/
│   ├── phase1_rules.py    规则初筛引擎
│   ├── classifier.py      分类器 (Phase 2)
│   ├── summarizer.py      摘要器 (Phase 2)
│   ├── scorer.py          打分器 (RoughScorer + Phase 2 Scorer)
│   └── analyzer.py        编排器
├── reporter/              报告生成器 + Jinja2 模板
├── web/                   Next.js 前端
├── migrations/            Alembic 数据库迁移
├── docker/                Dockerfile (api + web)
├── docker-compose.yml
├── pyproject.toml         uv 依赖管理
└── .env.example           环境变量模板
```

---

## 快速开始

### 前置依赖

- Python 3.12+
- [uv](https://docs.astral.sh/uv/) (包管理)
- Docker + Docker Compose (基础设施)
- Node.js 24+ (前端)

### 1. 克隆并配置

```bash
cd ~/projects/AI_technology_Rader
cp .env.example .env
# 编辑 .env，填入 DeepSeek API Key:
# LLM_API_KEY=sk-your-key-here
```

### 2. Python 环境

```bash
uv venv
source .venv/bin/activate
uv pip install -e .
```

### 3. 基础设施

```bash
docker compose up -d postgres redis
alembic upgrade head
```

### 4. 启动服务

```bash
# API
uvicorn api.app.main:app --host 0.0.0.0 --port 8000 --reload

# Celery Worker
celery -A scheduler.celery_app worker -l info

# Celery Beat
celery -A scheduler.celery_app beat -l info

# 前端
cd web && npm install && npm run dev
```

### 一键 Docker Compose

```bash
docker compose up -d
```

---

## 定时任务

| 任务 | 间隔 | 阶段 | 说明 |
|------|------|------|------|
| `collect_rss` | 60 min | Phase 1 | 拉取 3 个 RSS 源 → 去重 → 入库 (status=rss) |
| `screen_phase1` | 15 min | Phase 1 | 规则初筛 (39 关键词) → LLM 粗评分 → 分流 (≥70/40-69/<40) |
| `fetch_phase2` | 30 min | Phase 2 | 对 screened 文章抓正文 (每次限 10 条) → status=fetched |
| `analyze_phase2` | 10 min | Phase 2 | 深度 LLM: 分类 + 摘要 + 5 维打分 + final_tags → status=evaluated |
| `generate_weekly` | 24 h | 输出 | 本周 evaluated 文章 → Markdown 周报 |

---

## API 端点

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/health` | 健康检查 |
| GET | `/dashboard/stats` | 本周概览（采集数 / Top 5 / 分类分布） |
| GET | `/articles` | 文章列表（分页 / status / category / 搜索） |
| GET | `/articles/{id}` | 文章详情（含分类 + 评分 + tags） |
| GET | `/reports` | 报告列表 |
| GET | `/reports/{id}` | 报告详情（Markdown 全文） |
| POST | `/reports/generate` | 手动触发周报生成（Celery task） |
| GET | `/sources` | 信息源列表（含最近任务状态） |
| PUT | `/sources/{id}` | 更新信息源配置 |

---

## Prompt 设计

### Phase 1: RoughScorer（低成本粗评分）

```
输入: title + summary[:800] + source_name
输出: category + keywords + rough_score(0-100) + rough_reason(1句话)
参数: temperature=0.1, max_tokens=256, JSON mode
```

评分指南：
- **90-100**: 里程碑级突破。必读。与 AI Lab 高度相关。
- **70-89**: 重要论文/模型/工具。值得深入分析。
- **40-69**: 有趣但不急。保留候选池。
- **0-39**: 低相关度、小众或噪音。丢弃。

> 设计原则：低成本、高确定性。仅基于标题 + RSS 摘要做快速判断。不拆分维度，直接输出 0-100 总分。

### Phase 2: Classifier

```
输入: title + content[:2000] + source_type
输出: category (model|paper|tool|trend|other) + sub_category + confidence + keywords + reasoning
参数: temperature=0.1, max_tokens=512, JSON mode
```

### Phase 2: Scorer（五维 0-10，source-aware）

```
输入: title + content[:3000] + source_type + category + summary
输出: technical_novelty / engineering_usability / lab_fitness / community_activity / risk_level / overall / reasoning
参数: temperature=0.2, max_tokens=512, JSON mode
```

**核心设计：按 source_type 动态拼接评分上下文**

| source_type | Scorer 上下文指令 |
|-------------|-----------------|
| `arxiv` | 仅拿到论文摘要，不要假设看到全文。基于标题、摘要、作者、领域评分 |
| `huggingface` | 正文为空时只看结构化字段：任务类型、下载量、点赞、标签、模型卡片完整度 |
| `hackernews` | 信息源本质是链接标题帖，缺正文是正常的，根据标题关键词、HN 评分、评论数、域名权威度评分 |
| `github` | 只有 repo 名 + 短描述，描述短不等于项目弱，只有 metadata(星数/topics/语言) 支持下才提分 |

> 设计原则：不给 LLM 虚假信息期望。明确告知当前拿到的数据边界，避免幻觉式评分。

### final_tags 生成

```
1. 词形归一: 全部 lowercase + strip
2. 顺序合并: llm_tags (全部) → rss_tags (去重补充) → page_tags (去重补充)
3. 截断: >8 取前 8, ≤3 保留全部
```

---

## 去重规则设计

### 三级去重体系

| 层级 | 实现 | 说明 |
|------|------|------|
| **第 1 级：Redis 热查重** | `SETEX dedup:{SHA256} 30d "1"` | 采集端先查 Redis，命中跳过。最近 30 天内容缓存 |
| **第 2 级：PostgreSQL 兜底** | `SELECT id FROM articles WHERE content_hash = $1 LIMIT 1` | Redis 过期或未命中时查 DB。`content_hash` 列有索引 |
| **第 3 级：RSS 增量拉取** | `etag` / `last-modified` header | 源未更新时返回 304，减少重复传输 |

### Hash 算法

```
SHA-256(title|url)
```

> **为什么不用正文 hash**：不同 RSS 源可能对同一内容摘录长度不同；同一文章在不同源有不同格式。仅以 (title + url) 作为唯一性判据，简单可靠且跨源兼容。

> **已知局限**：标题轻微变化（如大小写差异、多了版本号）会导致漏判。后续可补充 pgvector 余弦相似度做语义去重。

---

## 数据库表

| 表 | 说明 | 关键列 |
|----|------|--------|
| `sources` | 信息源配置 | name, type, config, enabled |
| `articles` | 采集文章（含 Phase 1+2 全部字段） | title, url, content_hash, status, summary, content, rough_score, rss_tags, page_tags, llm_tags, final_tags, timestamp_source |
| `classifications` | LLM 分类结果 | category, sub_category, confidence, keywords, reasoning |
| `scores` | 5 维评分 | technical_novelty, engineering_usability, lab_fitness, community_activity, risk_level, overall_score |
| `reports` | 生成的周报（Markdown） | week_start, week_end, content_md, top_recommendations |
| `scheduled_tasks` | 定时任务执行记录 | source_id, status, items_fetched, items_new, error_log |

### articles 状态枚举

| status | 阶段 | 说明 |
|--------|------|------|
| `rss` | Phase 1 入口 | RSS 拉取后入库，等待粗评分 |
| `screened` | Phase 1 出口 | 粗评分 ≥70，等待正文抓取 |
| `candidate` | Phase 1 出口 | 粗评分 40-69，候选池 |
| `discarded` | Phase 1 出口 | 粗评分 <40 或规则不通过，丢弃 |
| `fetched` | Phase 2 入口 | 正文已抓取，等待深度分析 |
| `evaluated` | Phase 2 出口 | 深度分析完成，可进入周报 |

---

## 数据流契约

```
Phase 1:
  RssItem (RSS Fetcher) → Phase1RoughScore (RoughScorer)

Phase 2:
  Article(status=screened) → ScrapedContent (Scraper) → UnifiedArticle → AnalyzedArticle

Report:
  AnalyzedArticle[] → Reporter.generate_weekly() → ReportContent (Markdown)
```

---

## 信息源

### RSS 源

| 名称 | URL | 说明 |
|------|-----|------|
| `arxiv-cs-rss` | `https://export.arxiv.org/rss/cs` | ArXiv CS 全领域最新论文 |
| `arxiv-ai-rss` | `https://export.arxiv.org/rss/cs.AI` | ArXiv CS.AI 领域论文 |
| `hn-rss` | `https://news.ycombinator.com/rss` | Hacker News Top Stories（AI 关键词过滤） |

### API 源

| 名称 | 说明 |
|------|------|
| `huggingface-models` | HuggingFace 模型排行 |
| `huggingface-papers` | HuggingFace 每日论文精选 |
| `github-trending-ai` | GitHub Trending Python（AI 主题过滤） |

---

## Phase 1 规则初筛

所有 RSS 条目在调 LLM 之前先过规则检查（不花 token）：

```yaml
min_title_length: 10
languages: [en, zh]
keywords: 39 个 AI 高频词
  - ai, llm, gpt, deepseek, openai, model, paper
  - transformer, diffusion, agent, rag, benchmark
  - dataset, training, inference, fine-tuning, alignment
  - embedding, vector, search, retrieval, multimodal
  - 大模型, 智能体, 训练, 推理, 开源 ...
```

检查项（全部必须通过）：
1. 标题长度 > 10
2. 语言为 en 或 zh
3. 标题含至少 1 个关键词（大小写不敏感）

> 规则不通过 → 直接 `discarded`，不消耗 LLM token。

---

## 已知限制

- Evaluator（工程价值深度评测）暂未实现
- 向量检索 / RAG 增强分析尚未启用（pgvector 已部署）
- GitHub Trending 采集器 topic 过滤可能遗漏部分项目
- 无用户反馈回路（决策者无法标记"跟进/忽略"）
- 标题级别的 SHA-256 去重无法处理标题轻微变化的语义重复（后续用 pgvector 向量相似度补充）
