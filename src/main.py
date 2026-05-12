from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
import os

from src.db.session import init_pool, close_pool
from src.api.v1 import user_auth, projects, tasks, messages, submissions, evaluations, rubrics, admin, lecturer, meetings
from src.core.config import settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_pool()
    # Ensure upload directory exists
    if not os.path.exists(settings.UPLOAD_DIR):
        os.makedirs(settings.UPLOAD_DIR)
    yield
    await close_pool()


app = FastAPI(
    title="Student Project Management System",
    description="Backend API for managing final-year student projects.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    # Catch-all so the API never returns raw stack traces.
    return JSONResponse(
        status_code=500,
        content={"detail": f"Internal server error: {exc.__class__.__name__}"},
    )


@app.get("/", tags=["Health"])
async def root():
    return {"status": "ok", "service": "student-project-ms"}


# Routers
app.include_router(user_auth.router)
app.include_router(projects.router)
app.include_router(tasks.router)
app.include_router(messages.router)
app.include_router(submissions.router)
app.include_router(evaluations.router)
app.include_router(rubrics.router)
app.include_router(admin.router)
app.include_router(lecturer.router)
app.include_router(meetings.router)

# Serve uploads
app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")
