"""
任务管理器
- 内存中保存所有任务状态
- 提供进度更新、日志追加、状态查询
"""
import time
import threading
import uuid
from typing import Dict, List, Any, Optional
from models import TaskStatus

# 内存任务存储（多线程安全）
_tasks: Dict[str, TaskStatus] = {}
_lock = threading.Lock()

# 日志最大保留数
MAX_LOG = 50

# 任务最大存活时间（秒）
TASK_TTL = 3600


def create_task() -> str:
    """创建任务，返回 task_id"""
    task_id = str(uuid.uuid4())
    now = time.time()
    with _lock:
        _tasks[task_id] = TaskStatus(
            task_id=task_id,
            status="pending",
            progress={"current": 0, "total": 0, "current_step": "初始化", "message": "任务已创建"},
            log=[],
            created_at=now,
            updated_at=now,
        )
    return task_id


def get_task(task_id: str) -> Optional[TaskStatus]:
    with _lock:
        t = _tasks.get(task_id)
        if not t:
            return None
        # 清理过期任务
        if time.time() - t.created_at > TASK_TTL:
            del _tasks[task_id]
            return None
        return t


def set_status(task_id: str, status: str):
    with _lock:
        t = _tasks.get(task_id)
        if t:
            t.status = status
            t.updated_at = time.time()


def update_progress(task_id: str, current: int, total: int, current_step: str = "", message: str = ""):
    with _lock:
        t = _tasks.get(task_id)
        if t:
            t.progress = {
                "current": current,
                "total": total,
                "current_step": current_step,
                "message": message or current_step,
            }
            t.updated_at = time.time()


def append_log(task_id: str, line: str):
    with _lock:
        t = _tasks.get(task_id)
        if t:
            ts = time.strftime("%H:%M:%S", time.localtime())
            t.log.append(f"[{ts}] {line}")
            # 限长
            if len(t.log) > MAX_LOG:
                t.log = t.log[-MAX_LOG:]
            t.updated_at = time.time()


def set_result(task_id: str, result: Dict[str, Any]):
    with _lock:
        t = _tasks.get(task_id)
        if t:
            t.result = result
            t.updated_at = time.time()


def set_error(task_id: str, error: str):
    with _lock:
        t = _tasks.get(task_id)
        if t:
            t.status = "failed"
            t.error = error
            t.updated_at = time.time()


def cleanup_expired():
    """定期清理过期任务"""
    now = time.time()
    with _lock:
        expired = [k for k, v in _tasks.items() if now - v.created_at > TASK_TTL]
        for k in expired:
            del _tasks[k]
        return len(expired)
