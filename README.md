# Doc2Vid - 教程转视频平台

将 Markdown / PDF / PPTX 格式的技术教程自动转换为带配音和字幕的教学视频。

## 架构

```
Document (.md/.pdf/.pptx)
  → [Parser] → KnowledgeTree
  → [LLM API] → VideoScript (可编辑)
  → [TTS] → Audio
  → [Whisper] → Subtitles
  → [Manim] → Scene Videos (1280x720)
  → [FFmpeg] → Final Video
```

- **LLM**: 通过 API 调用（Qwen / Claude），不占用 GPU
- **TTS**: CosyVoice / Fish Speech（需 GPU 推理）
- **渲染**: Manim Community + Cairo（CPU 渲染，无需 GPU）
- **任务队列**: Celery + Redis
- **Web 前端**: React + Ant Design（Vite 构建）
- **后端**: FastAPI + Pydantic

## 环境要求

- Python >= 3.12
- Redis
- FFmpeg
- conda（用于系统库依赖：Cairo / Pango / GLib）
- 如需 GPU TTS 服务：NVIDIA GPU + CUDA

## 安装步骤

### 1. 系统依赖

```bash
# Ubuntu / Debian
sudo apt update
sudo apt install -y ffmpeg

# 使用 conda 安装 Cairo / Pango（避免系统库冲突）
conda install -c conda-forge cairo pango glib pkg-config
```

### 2. Python 依赖

```bash
cd server
pip install -e ".[dev]"
```

### 3. Redis

```bash
# 方式一：Docker
docker run -d -p 6379:6379 --name redis redis:7-alpine

# 方式二：从源码编译（无 Docker / 无 sudo 环境）
wget https://download.redis.io/redis-stable.tar.gz
tar -xzf redis-stable.tar.gz
cd redis-stable && make
./src/redis-server --daemonize yes
```

### 4. Manim（视频渲染）

```bash
pip install manim
```

Manim 使用 Cairo 后端渲染，**不需要 GPU**。渲染输出为 1280x720 分辨率。

### 5. TTS 服务（可选，需 GPU）

CosyVoice 或 Fish Speech 需要独立部署为 HTTP API 服务。
参考 `server/vendor/CosyVoice` 目录中的配置。

如无 TTS 服务，pipeline 中语音合成步骤会跳过，仍可生成无声视频。

### 6. Whisper 服务（可选，需 GPU）

Whisper 用于字幕对齐，同样部署为独立 HTTP API。

## 配置

```bash
cd server
cp .env.example .env
# 编辑 .env，填写 LLM API Key 和服务地址
```

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `LLM_PROVIDER` | LLM 提供商 | `qwen` |
| `LLM_API_KEY` | API Key | (必填) |
| `LLM_BASE_URL` | API 端点 | |
| `LLM_MODEL` | 模型名称 | `qwen-max` |
| `TTS_SERVICE_URL` | TTS 服务地址 | `http://localhost:8080` |
| `WHISPER_SERVICE_URL` | Whisper 服务地址 | `http://localhost:8081` |
| `REDIS_URL` | Redis 连接串 | `redis://localhost:6379/0` |
| `STORAGE_ROOT` | 文件存储根目录 | `/tmp/doc2vid_projects` |
| `RENDER_BACKEND` | 渲染后端 | `auto` (优先 Manim) |

## 启动服务

### FastAPI 服务器

```bash
cd server
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### Celery Worker

```bash
cd server
celery -A app.core.celery_app worker --loglevel=info --concurrency=2
```

### 前端开发模式

```bash
cd server/app/web
npm install
npm run dev
# 访问 http://localhost:5173，API 代理到 8000
```

### 前端生产构建

```bash
cd server/app/web
npm run build
# dist 目录会被 FastAPI 自动挂载到 /
```

## CLI 模式

无需 Web 服务，直接生成视频：

```bash
python doc2vid.py input.md -o output.mp4
```

## API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/projects/` | 创建项目 |
| GET | `/api/projects/` | 项目列表 |
| POST | `/api/pipeline/upload/{id}` | 上传文档 |
| POST | `/api/pipeline/run?project_id={id}` | 触发流水线 |
| GET | `/api/pipeline/status/{id}` | 查询进度 |
| GET | `/api/projects/{id}/video` | 获取视频 |

## 项目结构

```
server/
├── app/
│   ├── main.py                  # FastAPI 入口
│   ├── config.py                # 配置
│   ├── pipeline/                # 核心流水线
│   │   ├── types.py             # 数据模型
│   │   ├── parser.py            # 文档解析 (MD/PDF/PPTX)
│   │   ├── script_gen.py        # LLM 脚本生成
│   │   ├── tts.py               # 语音合成
│   │   ├── subtitle.py          # 字幕对齐
│   │   ├── renderer.py          # 视频渲染 (Manim/MoviePy)
│   │   └── compositor.py        # FFmpeg 合成
│   ├── api/routes/              # REST API
│   ├── workers/tasks.py         # Celery 任务链
│   ├── utils/                   # 工具模块
│   │   ├── manim_builder.py     # Manim 代码生成
│   │   ├── pdf_parser.py        # PDF 解析
│   │   └── pptx_parser.py       # PPTX 解析
│   └── web/                     # React 前端源码
└── .env.example                 # 配置模板

doc2vid.py                       # CLI 入口
```

## 测试

```bash
cd server
python -m pytest app/tests/ -v
```

## 部署到 A800

```bash
# 1. 克隆仓库
git clone https://github.com/ShoafVon/Doc2Vid.git
cd Doc2Vid

# 2. 创建 conda 环境
conda create -n doc2vid python=3.13 -y
conda activate doc2vid

# 3. 安装系统库
conda install -c conda-forge cairo pango glib pkg-config
apt install -y ffmpeg  # 或 conda install ffmpeg

# 4. 安装 Python 依赖
cd server
pip install -e ".[dev]"

# 5. 配置
cp .env.example .env
# 编辑 .env 填写 API Key

# 6. 启动 Redis → Celery → FastAPI
```
