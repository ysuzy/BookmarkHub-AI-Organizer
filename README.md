# BookmarkHub AI Organizer Backend

自托管的 FastAPI 后端，为浏览器扩展 [BookmarkHub](https://github.com/dudor/BookmarkHub) 提供"大模型整理书签"能力。

> 用户在扩展里点 **「开始整理」** → 扩展把 gist 凭证 + 分类请求 POST 到这个后端 → 后端抓页面、调 LLM 分类、写回 Gist → 实时返回进度。

---

## ✨ 功能

- 读取用户 GitHub Gist 中的书签（用户在扩展里填的 Token / Gist ID / 文件名）
- 递归遍历所有书签，抓取每个 URL 的页面内容（title / description）
- 调用大语言模型自动分类（**LLM 自由命名 + 大类聚合 + 分类上限 ≤10**，超限把最少的几个合并到「其他」）
- 同名文件夹合并 / 同一 URL 去重
- 在顶级新增第 5 个标准根 `AI分类`，将分类结果写入
- 写回 GitHub Gist
- 任务 ID + 轮询接口返回实时进度

### 分类规则说明

LLM 根据 URL/标题/域名**自动创建合适的中文分类名**（不再硬编码到固定 10 大类），同时遵循 6 条核心规则：

1. **大类聚合（最重要）**：所有加密货币 → 同一个分类；所有 AI → 同一个分类；所有视频 → 同一个分类…
2. **一个 URL 只对应一个分类**
3. **粒度原则**：宁可一类多装，不要拆得碎
4. **不要按子主题拆**（如不要拆出"加密货币钱包"、"加密货币挖矿"——直接归顶层大类）
5. **分类名简短**（2-6 个汉字最佳，避免英文/括号/斜杠）
6. **实在无法归类** → 「其他」

分类总数上限 ≤10，超限时把数量最少的若干个分类合并到「其他」。

---

## 🛠️ API

| 方法 | 路径 | 说明 |
|------|------|------|
| `GET`  | `/` | 服务信息 |
| `GET`  | `/api/health` | 健康检查 |
| `POST` | `/api/organize/start` | 启动整理任务 |
| `GET`  | `/api/organize/{task_id}/status` | 轮询任务进度 |
| `GET`  | `/api/organize/{task_id}/result` | 获取最终结果 |

完整 OpenAPI 文档：访问 `/docs`

### 请求示例

```bash
curl -X POST http://localhost:18903/api/organize/start \
  -H "Content-Type: application/json" \
  -d '{
    "gist_token": "ghp_xxxxxxxxxxxx",
    "gist_id": "abc123...",
    "gist_file_name": "BookmarkHub",
    "max_concurrency": 5,
    "classify_concurrency": 3
  }'
```

返回：

```json
{
  "task_id": "uuid-xxx",
  "status": "started",
  "poll_url": "/api/organize/uuid-xxx/status"
}
```

---

## 🚀 部署

### 1. 安装依赖

```bash
git clone https://github.com/ysuzy/BookmarkHub-AI-Organizer.git
cd BookmarkHub-AI-Organizer
pip install -r requirements.txt
```

### 2. 配置 LLM API Key

本服务**默认适配 MiniMax 平台**（API: `https://api.minimax.chat/v1/text/chatcompletion_v2`，模型: `abab6.5s-chat`）。如需替换：

```bash
# MiniMax
export MINIMAX_API_KEY="<your-api-key>"
export MINIMAX_MODEL="abab6.5s-chat"  # 或你订阅的模型
```

> **不要把 API key 硬编码到代码里**。本仓库的 `main.py` 默认从环境变量读取，留空时无法运行。

如需切换到 OpenAI / Claude / 其他 OpenAI 兼容 API，请修改 `llm_classify.py`：
- `MINIMAX_API` → 目标 API URL
- `MINIMAX_MODEL` → 目标模型名
- 如目标 API 支持 `response_format={"type": "json_object"}`，可加上以提升 LLM 输出稳定性

### 3. 启动服务

```bash
# 方式 1：直接运行
python3 main.py

# 方式 2：uvicorn
uvicorn main:app --host 0.0.0.0 --port 18903

# 方式 3：后台运行
nohup uvicorn main:app --host 0.0.0.0 --port 18903 > server.log 2>&1 &

# 方式 4：使用 manage.sh
./manage.sh start   # 启动
./manage.sh stop    # 停止
./manage.sh status  # 状态
./manage.sh logs    # 日志
```

默认端口 `18903`（可通过环境变量 `PORT` 覆盖）。

### 4. 在扩展里配置

打开 BookmarkHub 扩展 → 选项页 → **AI 整理后端地址** → 填入：

```
http://<your-server-ip>:18903
```

或本地测试：

```
http://127.0.0.1:18903
```

---

## 🧪 本地测试

### 单元测试（不需要网络/Gist）

```bash
# 测试 _clean_category 清理逻辑（27 个用例）
python3 tests/test_clean_category.py

# 测试 _enforce_category_cap 上限合并（3 个用例）
python3 tests/test_cap_fix.py
```

### 集成测试（需要 LLM API key）

```bash
export MINIMAX_API_KEY="<your-api-key>"
python3 tests/test_integration.py   # LLM 分类 + cap + 聚合验证
python3 tests/test_llm_prompt_v2.py # 30 个真实 URL 的端到端 LLM 测试
```

### E2E 测试（需要 GitHub Token）

`test_e2e.py` 跑完整端到端流程（创建测试 Gist → 调 API → 验证结果 → 清理 Gist）：

```bash
export TEST_GITHUB_TOKEN="ghp_xxxxxxxxxxxx"
python3 test_e2e.py
```

需要 GitHub Personal Access Token（`gist` scope）。

---

## 📁 项目结构

```
bookmarkhub-ai-organizer/
├── main.py              # FastAPI 入口
├── organizer.py         # 核心编排逻辑（分类上限 ≤10 / 写回 Gist）
├── llm_classify.py      # LLM 分类（自由命名 + 6 条规则 + 清理）
├── gist_io.py           # Gist 读写
├── page_fetcher.py      # 抓取页面 title/description
├── task_manager.py      # 任务状态管理（内存）
├── models.py            # Pydantic 数据模型
├── manage.sh            # 服务管理脚本
├── test_e2e.py          # 端到端测试（需要 GitHub Token）
├── tests/               # 单元测试 + 集成测试
│   ├── test_clean_category.py   # _clean_category 清理逻辑
│   ├── test_cap_fix.py          # _enforce_category_cap 上限合并
│   ├── test_integration.py      # LLM + cap 完整链路
│   └── test_llm_prompt_v2.py    # 30 个真实 URL 端到端测试
├── requirements.txt     # Python 依赖
└── README.md
```

---

## 🔒 安全说明

1. **不要把任何真实 key commit 到仓库**
2. 本仓库的 `main.py` 从环境变量读取 `MINIMAX_API_KEY`，**默认留空**
3. `.gitignore` 已排除 `server.log` / `server.pid` / `__pycache__/`
4. 用户 Gist token 由扩展在请求时传入（**不落盘**、不写日志）
5. 建议后端放在内网或反代后面（nginx + HTTPS），不要直接暴露公网

---

## 📜 License

MIT
