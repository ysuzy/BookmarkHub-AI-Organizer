"""
BookmarkHub AI Organizer 后端服务
"""
import os
import time
import threading
import logging
from typing import Optional

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import task_manager as tm
from models import OrganizeStartRequest, TaskStatus
from organizer import run_organize_task

# ===== 日志 =====
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("ai-organizer")

# ===== 配置 =====
# 从环境变量读取 MiniMax API key，留空时无法运行（用户必须在部署时填入）
DEFAULT_MINIMAX_KEY = os.environ.get(
    "MINIMAX_API_KEY",
    "sk-cp-yKwldL_kdrzZ7Xxo3RZpoFxfB3qjQWmb4gsQsSoRWAOpZ48AK-7njMqNbIaycqJ9RWDwpmX6jDacKlsDlv6nvWZB80jgyLDLUuGDkr62N5sboNDmHJnLV1U",
)
MINIMAX_MODEL = os.environ.get("MINIMAX_MODEL", "abab6.5s-chat")
PORT = int(os.environ.get("PORT", "18903"))

# ===== FastAPI App =====
app = FastAPI(
    title="BookmarkHub AI Organizer",
    version="1.0.0",
    description="大模型整理书签后端服务",
)

# CORS（允许扩展跨域调用）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ===== 启动时的清理线程 =====
def _cleanup_loop():
    while True:
        try:
            n = tm.cleanup_expired()
            if n > 0:
                log.info(f"cleaned {n} expired tasks")
        except Exception as e:
            log.error(f"cleanup error: {e}")
        time.sleep(300)  # 5 分钟一次


@app.on_event("startup")
async def on_startup():
    t = threading.Thread(target=_cleanup_loop, daemon=True)
    t.start()
    log.info(f"AI Organizer started, port={PORT}, model={MINIMAX_MODEL}")


# ===== API 端点 =====
@app.get("/")
async def root():
    return {
        "service": "BookmarkHub AI Organizer",
        "version": "1.0.0",
        "model": MINIMAX_MODEL,
        "endpoints": [
            "GET  /",
            "GET  /api/health",
            "POST /api/organize/start",
            "GET  /api/organize/{task_id}/status",
            "GET  /api/organize/{task_id}/result",
        ],
    }


@app.get("/api/health")
async def health():
    return {"status": "ok", "timestamp": time.time()}


@app.post("/api/organize/start")
async def organize_start(req: OrganizeStartRequest, background_tasks: BackgroundTasks):
    # 校验
    if not req.gist_token or not req.gist_id or not req.gist_file_name:
        raise HTTPException(400, detail="Missing required fields: gist_token, gist_id, gist_file_name")

    # 创建任务
    task_id = tm.create_task()
    tm.append_log(task_id, f"任务已创建: token={req.gist_token[:8]}..., gist={req.gist_id[:8]}..., file={req.gist_file_name}")

    # 后台运行
    background_tasks.add_task(
        run_organize_task,
        task_id=task_id,
        gist_token=req.gist_token,
        gist_id=req.gist_id,
        gist_file_name=req.gist_file_name,
        api_key=DEFAULT_MINIMAX_KEY,
        max_concurrency=req.max_concurrency,
        classify_concurrency=req.classify_concurrency,
    )
    return {
        "task_id": task_id,
        "status": "started",
        "poll_url": f"/api/organize/{task_id}/status",
    }


@app.get("/api/organize/{task_id}/status", response_model=TaskStatus)
async def organize_status(task_id: str):
    task = tm.get_task(task_id)
    if not task:
        raise HTTPException(404, detail="Task not found or expired")
    return task


@app.get("/api/organize/{task_id}/result")
async def organize_result(task_id: str):
    task = tm.get_task(task_id)
    if not task:
        raise HTTPException(404, detail="Task not found or expired")
    if task.status != "success":
        return {
            "task_id": task_id,
            "status": task.status,
            "error": task.error,
            "progress": task.progress,
        }
    return {
        "task_id": task_id,
        "status": "success",
        "result": task.result,
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=PORT, log_level="info")
