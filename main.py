from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import audit_log, auth, ingest
from app.core.config import settings
from app.db.init import init_sqlite_dev

settings.validate_for_runtime()  # refuse unsafe production config (weak JWT secret)

@asynccontextmanager
async def lifespan(_: FastAPI):
    if not settings.is_production:
        init_sqlite_dev()  # no-op unless DATABASE_URL is SQLite
    yield


app = FastAPI(
    title="Financial Compliance & Audit Copilot",
    version="0.2.0",
    lifespan=lifespan,
    # no interactive docs / schema in production
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None,
    openapi_url=None if settings.is_production else "/openapi.json",
)

if settings.cors_origin_list:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,  # we use bearer tokens, not cookies
        allow_methods=["GET", "POST", "PATCH"],
        allow_headers=["Authorization", "Content-Type"],
    )

_DOC_PATHS = ("/docs", "/openapi.json")
_MULTIPART_SLACK = 64 * 1024


@app.middleware("http")
async def harden_http(request: Request, call_next):
    # reject oversized bodies before they are read
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > settings.max_upload_bytes + _MULTIPART_SLACK:
        return JSONResponse({"detail": "Request too large"}, status_code=413)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    if request.url.path not in _DOC_PATHS:  # Swagger UI needs scripts; the API itself needs none
        response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
    if settings.is_production:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


app.include_router(auth.router)
app.include_router(ingest.router)
app.include_router(audit_log.router)
# Phase 2+: findings, scans. Phase 3: kb. Phase 4: assistant.


@app.get("/health")
def health():
    return {"status": "ok"}
