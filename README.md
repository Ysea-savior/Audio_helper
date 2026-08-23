# 语音约碰面地点助手

> 说一句话，帮你和朋友找中间的碰面地点。

对着麦克风说「我在杭州东站，朋友在西湖龙翔桥地铁站，帮我们找个中间的咖啡店」，几秒后页面显示识别文字、双方地址、中点附近的真实推荐地点，并自动播报语音结果。

---

## 链路示意

```mermaid
flowchart LR
    A([🎙 浏览器录音]) --> B[POST /upload\n保存音频]
    B --> C[POST /asr\n百炼 ASR\nqwen3-asr-flash]
    C --> D[POST /extract\nDeepSeek\ndeepseek-v4-flash\n提取双地址+目的]
    D --> E[POST /search\n高德地理编码\n算中点\nPOI 搜索]
    E --> F[POST /finalize\nDeepSeek 生成播报语\n百炼 TTS qwen3-tts-flash]
    F --> G([🔊 自动播放语音])
```

---

## 技术栈

### 前端

| 库 / 工具 | 用途 |
|-----------|------|
| React 19 + Vite | UI 框架与开发构建 |
| Axios | 前后端 HTTP 通信 |
| MediaRecorder API | 浏览器录音 |

### 后端

| 库 / 工具 | 用途 |
|-----------|------|
| Python 3.12+ | 运行时 |
| FastAPI + Uvicorn | Web 框架，监听 8003 端口 |
| httpx (async) | 调用所有外部 API |
| python-dotenv | 读取 `.env` 配置 |
| aiofiles | 异步写文件 |

### 外部服务

| 服务 | 模型 / 接口 | 用途 |
|------|-------------|------|
| 阿里百炼（DashScope） | `qwen3-asr-flash` | 语音 → 文字（ASR） |
| DeepSeek | `deepseek-v4-flash` | 信息提取 + 播报文案生成 |
| 高德地图 Web 服务 | `/v3/geocode/geo` + `/v3/place/around` | 地理编码 + POI 搜索 |
| 阿里百炼（DashScope） | `qwen3-tts-flash`，音色 Cherry | 文字 → 语音（TTS） |

---

## 本地运行

### 1. 克隆仓库

```bash
git clone <仓库地址>
cd Audio_Projects
```

### 2. 启动后端

```bash
cd backend

# 创建虚拟环境（Mac / Linux）
python3 -m venv .venv
source .venv/bin/activate

# Windows PowerShell
# python -m venv .venv
# .venv\Scripts\Activate.ps1

# 安装依赖
pip install -r requirements.txt

# 复制环境变量模板并填入真实 Key
cp .env.example .env
# 用编辑器打开 .env，填入各 API Key

# 启动服务（热重载）
python -m uvicorn main:app --reload --port 8003
```

### 3. 启动前端

新开终端：

```bash
cd frontend
npm install
npm run dev
# 默认访问 http://localhost:5175
```

### 4. 使用

打开 `http://localhost:5175`，按住圆形录音按钮说话，松开后等待几秒即可。

---

## 环境变量（`backend/.env`）

复制 `backend/.env.example` 并填入以下变量：

```env
# 阿里百炼 API Key（ASR + TTS 共用）
BAILIAN_API_KEY=

# DeepSeek API Key
DEEPSEEK_API_KEY=

# 高德地图 Web 服务 API Key
AMAP_KEY=
```

> **注意**：`.env` 已加入 `.gitignore`，不会被提交到代码仓库。

---

## 已知限制

| 限制 | 说明 |
|------|------|
| 地址歧义 | 若地名在全国有多处（如"海创园"），需说清城市（如"杭州海创园"）。当前 DeepSeek 提取时会尝试自动补全城市，但偶有失误 |
| 音频格式 | 后端直接接收浏览器录音（WebM/WAV），未做 ffmpeg 转码，极少数浏览器可能 ASR 识别率偏低 |
| 两地距离 | 未做超距校验，若两地相距数百公里，中点可能无意义 |
| POI 搜索半径 | 先 2 km 后 5 km 重试，乡村地区可能仍无结果 |
| TTS 延迟 | DeepSeek + TTS 串行调用，总耗时约 5–10 秒 |
| 并发 | 未加请求队列，多用户同时录音可能触发外部 API 限流 |

---

## 下一步计划

- [ ] **音频转码**：用 `pydub` / `ffmpeg` 将 WebM 统一转为 WAV，提升 ASR 识别率
- [ ] **地图展示**：前端嵌入高德 JS API，在地图上显示双方位置、中点和推荐地点
- [ ] **超距保护**：两地距离 > 100 km 时提示用户
- [ ] **多轮对话**：支持用户追加条件（如"换成餐厅"）
- [ ] **移动端适配**：优化录音按钮在手机浏览器上的体验
- [ ] **生产部署**：Nginx 反向代理 + 前端静态构建，统一域名消除 CORS 配置
