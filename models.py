"""
BookmarkHub AI Organizer - 数据模型
"""
from typing import List, Optional, Dict, Any
from pydantic import BaseModel


class OrganizeStartRequest(BaseModel):
    """启动整理任务请求体"""
    gist_token: str                          # GitHub Personal Access Token (classic, gist scope)
    gist_id: str                             # Gist ID
    gist_file_name: str                      # Gist 文件名 (e.g. "BookmarkHub")
    max_concurrency: int = 5                 # 抓取页面并发数
    classify_concurrency: int = 3            # LLM 分类并发数（避免 rate limit）


class TaskStatus(BaseModel):
    """任务状态"""
    task_id: str
    status: str                              # pending / running / success / failed
    progress: Dict[str, Any] = {}            # {current, total, current_step, message}
    log: List[str] = []                      # 实时日志（最近 50 条）
    result: Optional[Dict[str, Any]] = None  # 完成后填充
    error: Optional[str] = None              # 失败时填充
    created_at: float = 0.0
    updated_at: float = 0.0
