# AI 技术情报雷达 — 方案设计

> **面向**：某企业 AI Lab 团队（5-8人）
> **目标**：持续扫描 AI 社区动态，识别值得关注的资源，评测其工程价值与能力边界，输出辅助决策报告
> **约束**：4 周内由 1-2 人落地可用 MVP，之后逐步演进

---

## 1. 对题目本身的质疑与假设

### 1.1 不清晰之处

| 原始描述 | 歧义点 | 我的理解与假设 |
|----------|--------|---------------|
| "评测其工程价值能力边界" | 「工程价值」和「能力边界」**没有定义衡量维度** | 拆为 5 个可评分子维度：技术新颖性、工程可用性、Lab 契合度、社区活跃度、风险等级 |
| "值不值得我们投入资源跟进" | 「值得」vs「值得关注」**未区分优先级层次** | 两阶段筛选：Phase 1 粗判"是否值得关注"（低成本），Phase 2 判断"是否值得投入资源跟进" |
| "这个新模型/框架/路线" | **未指定 Lab 的技术栈或领域偏好** | 假设为通用 AI Lab，对 LLM/NLP/CV/Agent/Infra/ML 六个方向均感兴趣，不做领域偏置 |
| "需要智能化系统帮助跟踪和评测" | **未指定自动化程度边界** | 全部自动化采集+评分+报告，不做人工审核环节，决策者仅消费最终报告 |
| "3-5 页文档" | **架构图与文档的关系未明确** | 架构图作为独立交付物（1 张），融于文档第 2 节中 |

### 1.2 我不认同的地方

**"报告仅输出给内部决策者"** —— 我建议在此基础上同时提供可查询的 API 和可视化前端。理由是：Lab 团队 5-8 人并非都是决策者身份，工程师需要按需主动搜索和筛选，而非每周收一次 pdf。MVP 中已实现 Next.js Dashboard + Articles + Reports 三页面。

### 1.3 我的假设清单

1. Lab 团队能接受以 LLM 评分替代纯人工评审（接受一定比例的评分偏差）
2. 信息源的接入成本和更新频率优先于覆盖广度（先少后多，先 RSS 后 API）
3. 数据持久化在本地的 PostgreSQL 中，不上云
4. 中文、英文来源同等对待，英文内容 LLM 翻译为简中
5. MVP 阶段不追求向量检索、RAG 增强、用户反馈回路

---

## 2. 方案设计

### 2.1 架构图

```
                       ┌─────────────────────────────────────────────┐
                       │              Tech Radar 系统边界              │
                       │                                             │
  外部信息源             │  Phase 1: 入口筛选 (低成本)                  │
  ┌───────────┐         │  ┌───────────────┐    ┌─────────────────┐  │
  │ ArXiv RSS │─────────→│  │  RSS 发现层   │    │  规则初筛引擎    │  │      ┌──────────────┐
  │ (cs / AI) │         │  │  feedparser    │───→│  39 keywords    │  │      │  Next.js     │
  └───────────┘         │  │  去重(Redis+PG)│    │  标题长度+语言   │  │      │  Dashboard   │
  ┌───────────┐         │  └───────────────┘    └───────┬─────────┘  │      │  Articles    │
  │  HN RSS   │─────────→│                              │ 通过       │      │  Reports     │
  └───────────┘         │                              ▼            │      └──────┬───────┘
  ┌───────────┐         │  ┌─────────────────────────────────────┐  │              │
  │ HF models │─────────→│  │  LLM RoughScorer (0-100)            │  │              │
  │ API       │         │  │  DeepSeek-chat, temp=0.1, 256t      │  │              │
  └───────────┘         │  │  ≥70 → screened  40-69 → candidate  │  │              │
  ┌───────────┐         │  │  <40 → discarded                    │  │              │
  │ GitHub    │─────────→│  └─────────────────────────────────────┘  │              │
  │ Trending  │         │                                             │              │
  └───────────┘         │  Phase 2: 全文抓取 + 深度分析                │              │
                        │  ┌───────────────┐    ┌─────────────────┐  │              │
                        │  │  正文抓取层    │    │  LLM 深度分析    │  │  FastAPI     │
                        │  │  ArXiv 摘要页  │───→│  Classifier     │──→│  REST API    │──┼──→
                        │  │  外部文章       │    │  Summarizer     │  │  /dashboard  │  │
                        │  │  HF model card │    │  Scorer(5维)    │  │  /articles   │  │
                        │  └───────────────┘    │  Translator     │  │  /reports    │  │
                        │                       │  final_tags     │  │  /sources    │  │
                        │                       └────────┬────────┘  └──────────────┘  │
                        │                                │                            │
                        │  ┌─────────────────────────────▼──────────────────────────┐ │
                        │  │  周报生成 (Reporter)                                   │ │
                        │  │  Jinja2 模板 + LLM 摘要 → Markdown → Report 表        │ │
                        │  └───────────────────────────────────────────────────────┘ │
                        │                                                             │
                        │  ┌───────────────────────────────────────────────────────┐  │
                        │  │  基础设施层: PostgreSQL+pgvector / Redis / Celery     │  │
                        │  └───────────────────────────────────────────────────────┘  │
                        └─────────────────────────────────────────────────────────────┘

状态流转: rss → screened → fetched → evaluated  (candidate / discarded 为终止态)
```

### 2.2 关键模块说明

#### 模块 1：RSS 发现层 (`collector/rss/`)

**职责**：低成本主入口，从 3 个 RSS 源增量拉取内容。

**信息源**：
- ArXiv CS 全领域：`https://export.arxiv.org/rss/cs`（日均 ~900 篇）
- ArXiv CS.AI：`https://export.arxiv.org/rss/cs.AI`（日均 ~300 篇）
- Hacker News：`https://news.ycombinator.com/rss`（AI 关键词过滤后日均 ~30 篇）

**技术选型**：`feedparser` 解析 Atom/RSS，解析`etag`/`last-modified` 实现增量更新。

**去重**：采集端先查 Redis (`SETEX dedup:{SHA256(title|url)} 30d`)，未命中再查 PostgreSQL `content_hash` 索引。

**输出**：`RssItem`，含 title / url / summary / authors / published_at / tags。

---

#### 模块 2：规则初筛引擎 (`analyzer/phase1_rules.py`)

**职责**：不消耗 LLM token，用纯规则过滤明显不相关的内容。

**检查项**（全部通过才算通过）：
1. title 长度 ≥ 10 字符
2. 语言为 `en` 或 `zh`
3. title 含至少 1 个 AI 关键词（39 个预定义词），例如 `ai, llm, gpt, transformer, agent, rag, training, inference, 大模型, 智能体, 开源`

**配置**：`scheduler/phase1_rules.yaml`，关键词列表可热更新。

---

#### 模块 3：LLM RoughScorer (`analyzer/scorer.py`)

**职责**：Phase 1 核心——对规则通过的条目做快速粗评分。

**Prompt 设计**：
- 输入：`title + summary[:800] + source_name`
- 输出：`category + keywords + rough_score(0-100) + rough_reason(1句话)`
- 参数：`temperature=0.1, max_tokens=256, JSON mode`
- 模型：`DeepSeek-chat`

**评分指南**：90-100 里程碑级 / 70-89 值得深挖 / 40-69 候选 / 0-39 丢弃。

**分流阈值**（理由见第 3 节）：
- `rough_score ≥ 70` → `status=screened`，进入 Phase 2 全文抓取
- `40 ≤ rough_score < 70` → `status=candidate`，保留候选池
- `rough_score < 40` 或规则不通过 → `status=discarded`

---

#### 模块 4：正文抓取层 (`collector/scraper/`)

**职责**：仅对 `screened`（高分）条目触发正文抓取，每次限量 10 条，避免资源浪费。

**抓取策略按源分派**：

| 源类型 | 抓取器 | 方法 | 产出 |
|--------|--------|------|------|
| ArXiv | `arxiv_scraper.py` | 请求 `arxiv.org/abs/{id}`，BeautifulSoup 提取 blockquote.abstract + subjects | `content_type=paper_abstract` |
| HN 外部链接 | `article_scraper.py` | 请求目标 URL，用 BeautifulSoup 提取 `<article>` / `<main>` / `<body>` 文本 | `content_type=news_article` |
| HuggingFace | `hf_scraper.py` | 调用 `huggingface.co/api/models/{id}`，提取 model card + tags | `content_type=model_card` |

**输出**：`ScrapedContent`，含 content / content_type / page_tags / metadata。

---

#### 模块 5：LLM 深度分析 (`analyzer/`)

**职责**：对抓取到正文的文章做完整的 LLM 分析，包括分类、摘要、打分、翻译、标签。

**Pipeline**（单条串行，批量 Semaphore=3 并发）：
```
Classifier → Summarizer → Scorer (5维) → Translator (EN→ZH) → final_tags
```

**各子模块 prompt 设计要点**：

| 子模块 | 模型 | Temperature | 要点 |
|--------|------|-------------|------|
| Classifier | DeepSeek-chat | 0.1 | 5 分类（model/paper/tool/trend/other），含 confidence + keywords |
| Summarizer | DeepSeek-chat | 0.2 | 结构化摘要：topic/methods/results/highlights/risks |
| Scorer | DeepSeek-chat | 0.2 | **按 source_type 动态拼接上下文**（见第 3 节），0-10 五维评分 |
| Translator | DeepSeek-chat | 0.1 | EN→简中，技术术语保留英文附中文注释，Markdown 格式不变 |
| final_tags | 不调 LLM | — | 词形归一 → llm_tags 全部 → rss_tags 补 → page_tags 补 → 截断至 3-8 |

**五维评分维度**：
1. `technical_novelty`：技术新颖性（0-10）
2. `engineering_usability`：工程可用性（文档/部署/集成难度）
3. `lab_fitness`：与 AI Lab 的契合度
4. `community_activity`：社区活跃度（星标/引用/讨论）
5. `risk_level`：风险等级（低/中/高）

---

#### 模块 6：周报生成 (`reporter/`)

**职责**：每周生成一次 Markdown 报告，含中英双语。

**模板**：`reporter/templates/weekly.md.j2`（Jinja2 引擎）。
**流程**：查询本周 `status=evaluated` 文章 → 按 overall_score 排序 → Top 5 重点推荐 → 详细分析（中英双语） → 渲染 → upsert 到 `reports` 表。

---

#### 模块 7：API + 前端

**后端**：FastAPI REST，13 个端点（Dashboard 概览 / Articles CRUD / Reports 查询+触发 / Sources 管理）。

**前端**：Next.js 15 + Tailwind CSS，3 个页面（Dashboard / Articles 列表+详情 / Reports 列表+详情），中英双语展示。

---

## 3. 关键设计决策

### 3.1 为什么选择单 Agent + 多工具架构而非 MAS（多智能体系统）

**决策**：单 Agent（一个调度中心）+ 多个工具（采集器/分析器/打分器/报告生成器）。

**理由**：
- **MVP 时间约束**：4 周内 1-2 人落地，多 Agent 需要协商协议、消息路由、状态同步，调试成本高 3-5x
- **线性管道可追踪**：`rss → screened → fetched → evaluated` 每个状态可回放、可审计
- **后期可演进**：当需要动态路由（例如 arXiv 论文调度给不同专业 Agent）时，可拆出 Agent 间通信层

**放弃了什么**：并行 Agent 协作（如一个 Agent 做分类同时另一个做事实核查）、动态任务规划。

---

### 3.2 为什么采用两阶段筛选

**决策**：Phase 1 低成本过滤 → Phase 2 精准分析。

**理由**：
- **token 经济学**：ArXiv RSS 日均 ~1200 篇，全部调深度 LLM 分析的成本不可接受。Phase 1 含 39 keyword 规则初筛（不花 token） + RoughScorer（仅 256t/条）。Phase 2 仅对 ≥70 分的条目调完整分析 pipeline（约 3000t/条）。
- **实测数据**：当前 ArXiv-cs RSS 单次 ~964 条 → Phase 1 规则过滤后 ~50 条（调用 LLM）→ 24 条进入 Phase 2。**token 节约比例约 40:1**。

**放弃了什么**：可能存在高分论文因标题不含 keyword 被误杀（但 AI Lab 场景下论文标题语义与关键词高度重合，漏检率低）。

---

### 3.3 为什么按 source_type 动态拼接评分 Prompt

**决策**：不统一给所有内容一个通用评分 prompt。根据来源类型（arxiv / huggingface / hackernews / github）追加不同的评分上下文。

**理由**：
- **ArXiv** 只有论文摘要（非全文），如果告诉 LLM "你看到的是全文"，LLM 会基于不足信息给高分 → 幻觉风险
- **HuggingFace** 模型的 raw_text 可能是空字符串（只有 pipeline_tag="text-generation"），如果强行文本评分会失败，应转而看结构化字段
- **HackerNews** 的本质是链接型内容，缺正文是正常的，不应因此降分
- **GitHub** 只有 repo 描述，短描述不等于项目弱（GPT 开源的 repo 描述也很短）

**放弃了什么**：prompt 管理复杂度增加，每个 source_type 需要独立维护评分规则。

---

### 3.4 为什么 RSS 作为主入口而非 API 优先

**决策**：RSS 第一，API 补充，Web scraping 仅用于正文补全。

**理由**：
- **增量天然支持**：RSS 的 `etag`/`last-modified` 机制原生支持"上次拉取后只取新内容"
- **低传输成本**：RSS 只返回摘要（非全文），传输量小
- **标准格式**：Atom/RSS 统一解析，`feedparser` 开箱即用
- **API 作为副入口**：HuggingFace / GitHub API 没有 RSS，但数据量小，直接轮询

**放弃了什么**：RSS 覆盖的源不如全数据源 API 多（例如 Semantic Scholar API 没有 RSS），覆盖广度有限。

---

### 3.5 为什么去重只用精确匹配（SHA-256）而不用语义去重

**决策**：三级精确去重：Redis 热查重（30d TTL）→ PostgreSQL 兜底 → RSS etag 增量。

**理由**：
- **成本低**：SHA-256（title|url）毫秒级计算，无需 embedding 或向量检索
- **pgvector 已部署但暂未启用**：后续阶段可补余弦相似度语义去重，处理跨源重复（同一篇论文既在 ArXiv RSS 又出现在 HN RSS）
- **30 天 TTL**：AI 领域内容更新快，30 天窗口足够

**已知局限**：标题的轻微变化（大小写、多了 v1 / v2 版本号）会导致漏判。后续用 pgvector 补。

---

### 3.6 为什么 Evaluator（工程价值深度评测）暂缓

**决策**：MVP 阶段不实现 depth evaluator，用 Scorer 的 5 个维度参数估算。

**理由**：
- Evaluator 需要：复现难度评估、与 Lab 现有项目的依赖冲突分析、License 合规检查——这需要调用多个外部 API 或者非常专业的 prompt 调整
- MVP 期间投入 1 个人天只能覆盖一小部分，但不实现不会影响核心管道

**替代方案**：Scorer 的 `lab_fitness` 维度和 `risk_level` 字段提供了初步近似。

---

### 3.7 为什么翻译放在 analyze_phase2 而非独立阶段

**决策**：翻译与深度分析在同一个任务中完成（analyze_phase2），不独立成阶段。

**理由**：
- 只对最终进入 `evaluated` 状态的文章翻译（Phase 1 candidate 状态不翻译，节约 token）
- 翻译结果和评分同批入库，数据一致性好
- 避免了状态爆炸（如果独立成阶段需要新状态 `translated`）

---

### 3.8 架构可以如何演进

| 阶段 | 新增能力 | 实现方式 |
|------|---------|---------|
| 第一阶段（当前 MVP） | 核心采集→筛选→分析→报告管道 | 单 Agent，线性状态机 |
| 第二阶段 | 向量语义去重 + 跨源合并 | pgvector 余弦相似度 |
| 第三阶段 | 深度 Evaluator（复现难度/License 检查） | 新增独立 Agent |
| 第四阶段 | RAG 增强分析（基于历史知识库） | 向量检索 + 上下文增强 prompt |
| 第五阶段 | 用户反馈回路（标记跟进/忽略→修正评分模型） | 新增用户交互端点 |

---

## 4. LLM 使用说明

### 4.1 哪些段落是模型生成的

| 内容分类 | 生成方式 | 
|----------|---------|
| **方案架构框架** | 人 + LLM 共同设计。两阶段筛选、模块划分、状态机的核心设计来自我；LLM 协助整理了模块命名和文档化 |
| **全部 Python 代码** | 通过 OpenCode (CLI tool) 生成，模型为 DeepSeek-chat。每个模块的具体实现（collector / normalizer / analyzer / reporter / scheduler / api / translator）均经过代码审查后再提交 |
| **全部前端代码** | 通过 OpenCode 生成（Next.js + React + TypeScript），模型为 DeepSeek-chat。API 对接逻辑由我确认 |
| **Prompt 设计** | 全部手写。LLM 在代码生成阶段提供了 prompt 措辞建议（如 RoughScorer 的评分指南），但核心参数（temperature、max_tokens、dimension 定义、thresholds）由我设定 |
| **架构图** | 手绘思路，ASCII art 由我编写 |
| **本文档** | DeepSeek-V4 Pro 扩写，我给出 4 节大纲和关键论点，LLM 填充细节。随后我逐段审查调整 |

### 4.2 我改了什么、为什么改

| 改动点 | 原因 |
|--------|------|
| LLM 生成的初始 pipeline 只有一阶段 | 我强制拆为两阶段，目的是 token 成本优化（40:1 节约）和决策者能区分"关注"vs"跟进"两个层次 |
| LLM 建议使用多 Agent（每个模块一个 Agent） | 我驳回，改用单 Agent + 多工具架构。MAS 的调试和通信开销在 4 周内不可控 |
| LLM 对 HuggingFace 模型的打分初始化很高 | 我发现 HF 模型的 raw_text 几乎为空（仅有 "text-generation"），增加了 source-aware prompt 使评分基于结构化字段 |
| LLM 在周报生成中直接用 `datetime.now()` 代替缺失的时间 | 我建立 `timestamp_source` 机制，标记每个条目时间的来源（rss_pubDate / api_created_at / unknown），不用假数据 |
| LLM 生的 dedup 方案用正文 hash | 我改为仅用 title+url hash，理由是正文在不同源被截取长度不同，hash 不一致会导致漏判 |

### 4.3 使用的模型和工具

| 类别 | 工具/模型 | 用途 |
|------|----------|------|
| **生成代码** | OpenCode CLI (DeepSeek-chat) | Python 后端 + Next.js 前端代码生成 |
| **生成文档** | DeepSeek-V4 Pro | 架构文档扩写、README 填充 |
| **系统调用 LLM** | DeepSeek-chat | RoughScorer / Classifier / Summarizer / Scorer / Translator |
| **系统调用 LLM** | DeepSeek-reasoner | 复杂评分场景（可选） |
| **包管理** | uv (pip) | Python 依赖管理 |
| **数据库** | PostgreSQL 16 + pgvector | 数据持久化 + 向量扩展（已部署未启用） |
| **迁移** | Alembic | 数据库 schema 版本管理 |
| **消息队列** | Celery + Redis | 定时调度 + 任务队列 |
| **API 框架** | FastAPI | REST 接口 |
| **前端** | Next.js 15 + Tailwind CSS | 仪表盘界面 |
| **容器化** | Docker Compose | 本地部署（postgres + redis + api + worker + beat + web） |
| **RSS 解析** | feedparser | ArXiv / HN RSS 解析 |
| **网页抓取** | httpx + BeautifulSoup | ArXiv 摘要页 + 外部文章正文提取 |
