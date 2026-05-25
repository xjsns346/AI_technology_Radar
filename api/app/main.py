from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from api.app.core.config import get_settings
from api.app.core.database import engine, async_session_factory

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    from redis.asyncio import Redis

    app.state.redis = Redis.from_url(settings.redis_url, decode_responses=True)

    yield

    await app.state.redis.aclose()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="AI Technology Intelligence Radar — 持续扫描 AI 社区动态，输出辅助决策报告",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"detail": str(exc)})


@app.get("/health")
async def health():
    return {"status": "ok", "app": settings.app_name, "version": settings.app_version}


# ── Router registration ──
from api.app.routers import articles, reports, sources, dashboard

app.include_router(articles.router)
app.include_router(reports.router)
app.include_router(sources.router)
app.include_router(dashboard.router)
