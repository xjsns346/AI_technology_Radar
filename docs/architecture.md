┌──────────────────────────────────────────────────────────────────┐
│                      AI Technology Intelligence Radar             │
│                         两阶段筛选流水线                            │
└──────────────────────────────────────────────────────────────────┘

                             外部信息源
   ┌─────────┐  ┌─────────┐  ┌──────────────┐  ┌────────────┐
   │ ArXiv   │  │   HN    │  │  HuggingFace  │  │  GitHub    │
   │  RSS    │  │  RSS    │  │     API       │  │  Trending  │
   └────┬────┘  └────┬────┘  └──────┬───────┘  └─────┬──────┘
        │            │              │                 │
        └────────────┴──────────────┴─────────────────┘
                            │
              ┌─────────────▼─────────────┐
              │      Phase 1: 入口筛选      │
              │                           │
              │  RSS 拉取 + 去重           │
              │       (Redis/PG)           │
              │            ↓              │
              │  规则初筛 (39 keywords)     │
              │            ↓              │
              │  RoughScorer (LLM 0-100)   │
              │            ↓              │
              │  ≥70 → screened           │
              │  40-69 → candidate        │
              │  <40  → discarded         │
              └─────────────┬─────────────┘
                            │
                   screened │ entries
                            ▼
              ┌──────────────────────────┐
              │    Phase 2: 深度分析       │
              │                          │
              │  正文抓取 (ArXiv/HN/HF)     │
              │            ↓             │
              │  Classifier  (5分类)       │
              │  Summarizer (结构化摘要)    │
              │  Scorer     (5维 0-10)    │
              │  Translator (EN→简中)     │
              │  final_tags (3~8标签)     │
              │            ↓             │
              │  status: evaluated        │
              └────────────┬─────────────┘
                           │
                           ▼
              ┌──────────────────────────┐
              │      周报生成 + 展示        │
              │                          │
              │  Reporter (Jinja2 + LLM) │
              │  FastAPI (REST)          │
              │  Next.js (Web UI)        │
              └──────────────────────────┘
                           │
              ┌────────────▼────────────┐
              │     基础设施              │
              │  PostgreSQL + pgvector    │
              │  Redis + Celery          │
              │  Docker Compose          │
              └─────────────────────────┘


  状态流转:  rss ──→ screened ──→ fetched ──→ evaluated
                  ↘ candidate
                  ↘ discarded
