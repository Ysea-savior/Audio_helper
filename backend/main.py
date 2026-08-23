import aiofiles
import base64
import json
import logging
import os
import re
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

# 只从 backend/.env 读取配置，不继承系统环境变量
load_dotenv(dotenv_path=Path(__file__).parent / ".env", override=True)

import httpx
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

STORAGE_DIR = Path(__file__).parent / "storage"

BAILIAN_ASR_URL = (
    "https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation"
)
DEEPSEEK_URL = "https://api.deepseek.com/chat/completions"

EXTRACT_SYSTEM_PROMPT = """\
你是一个精确的信息提取助手。用户会给你一段中文语音转写文字，描述两个人约碰面的场景。
你需要从中提取三项信息，并严格按照以下 JSON 格式输出，不要有任何额外文字：

{"address_a": "<第一个人的地点>", "address_b": "<第二个人的地点>", "category": "<碰面场所类型>"}

提取规则：
1. address_a：说话者自己的所在地点（通常含"我在"、"我现在在"等表述）
2. address_b：另一个人的所在地点（通常含"朋友在"、"他/她在"、"同事在"等表述）
3. category：两人想去的场所类型（如"咖啡店"、"餐厅"、"书店"、"商场"等），若文字中未提及则默认为"咖啡店"
4. 若无法识别出两个地点，输出：{"error": "无法识别地点信息，请重新描述"}
5. 只输出 JSON，不加任何解释、markdown 代码块或其他文字\
"""


def _parse_json_safe(raw: str) -> dict:
    """去掉 markdown 代码块后解析 JSON"""
    text = raw.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return json.loads(text.strip())


class ExtractRequest(BaseModel):
    text: str

app = FastAPI(title="语音约碰面后端", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5175",
        "http://127.0.0.1:5175",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    return "语音约碰面后端已启动"


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/upload")
async def upload_audio(audio: UploadFile = File(...)):
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)

    ext = Path(audio.filename).suffix if audio.filename else ".webm"
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    filename = f"recording_{timestamp}{ext}"
    dest = STORAGE_DIR / filename

    try:
        content = await audio.read()
        async with aiofiles.open(dest, "wb") as f:
            await f.write(content)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"文件保存失败：{e}")

    return {"success": True, "filename": filename}


@app.post("/asr")
async def speech_to_text(audio: UploadFile = File(...)):
    api_key = os.getenv("BAILIAN_API_KEY")
    if not api_key:
        logger.error("[ASR] BAILIAN_API_KEY 未配置，无法调用语音识别服务")
        raise HTTPException(status_code=500, detail="语音识别服务未配置，请先填写 BAILIAN_API_KEY")

    content = await audio.read()

    # 取 MIME 类型，去掉 codecs 附加信息（如 "audio/webm; codecs=opus" → "audio/webm"）
    mime = (audio.content_type or "audio/webm").split(";")[0].strip()
    audio_b64 = base64.b64encode(content).decode()
    data_url = f"data:{mime};base64,{audio_b64}"

    payload = {
        "model": "qwen3-asr-flash",
        "input": {
            "messages": [
                {"content": [{"text": ""}], "role": "system"},
                {"content": [{"audio": data_url}], "role": "user"},
            ]
        },
        "parameters": {
            "asr_options": {"enable_itn": False}
        },
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(trust_env=False, timeout=30.0) as client:
            resp = await client.post(BAILIAN_ASR_URL, json=payload, headers=headers)
    except httpx.RequestError as e:
        logger.error(f"[ASR] 网络请求失败：{e}")
        raise HTTPException(status_code=502, detail="语音识别服务网络请求失败，请重试")

    if resp.status_code == 401:
        logger.error("[ASR] BAILIAN_API_KEY 无效或已过期，HTTP 401")
        raise HTTPException(status_code=502, detail="语音识别鉴权失败，请检查 API Key 是否正确")
    if resp.status_code == 429:
        logger.error("[ASR] 百炼 API 触发限流，HTTP 429")
        raise HTTPException(status_code=502, detail="语音识别服务繁忙，请稍后重试")
    if resp.status_code != 200:
        logger.error(f"[ASR] 百炼返回异常状态码 {resp.status_code}，body：{resp.text[:300]}")
        raise HTTPException(status_code=502, detail="语音识别服务暂时不可用，请重试")

    try:
        data = resp.json()
        choices = data["output"]["choices"]
        if not choices:
            logger.error(f"[ASR] 百炼返回 choices 为空，完整响应：{data}")
            raise HTTPException(status_code=502, detail="语音识别未返回结果，请重新录音")

        content_list = choices[0]["message"]["content"]
        # content 列表中找第一个含 text 字段的条目
        text = next((item["text"] for item in content_list if "text" in item), None)

        if not text or not text.strip():
            logger.error(f"[ASR] 识别结果为空，完整响应：{data}")
            raise HTTPException(
                status_code=422,
                detail="未识别到语音内容，请靠近麦克风并说清楚后重新录音",
            )

        logger.info(f"[ASR] 识别成功：{text.strip()[:80]}")
        return {"text": text.strip()}

    except (KeyError, IndexError, StopIteration) as e:
        logger.error(f"[ASR] 解析百炼响应失败：{e}，完整响应：{resp.text[:300]}")
        raise HTTPException(status_code=502, detail="语音识别响应解析失败，请重试")


@app.post("/extract")
async def extract_info(req: ExtractRequest):
    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        logger.error("[Extract] DEEPSEEK_API_KEY 未配置")
        raise HTTPException(status_code=500, detail="信息提取服务未配置，请先填写 DEEPSEEK_API_KEY")

    if not req.text or not req.text.strip():
        raise HTTPException(status_code=422, detail="输入文字不能为空")

    payload = {
        "model": "deepseek-v4-flash",
        "messages": [
            {"role": "system", "content": EXTRACT_SYSTEM_PROMPT},
            {"role": "user", "content": req.text.strip()},
        ],
        "temperature": 0,
        "response_format": {"type": "json_object"},
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(trust_env=False, timeout=20.0) as client:
            resp = await client.post(DEEPSEEK_URL, json=payload, headers=headers)
    except httpx.RequestError as e:
        logger.error(f"[Extract] 网络请求失败：{e}")
        raise HTTPException(status_code=502, detail="信息提取服务网络请求失败，请重试")

    if resp.status_code == 401:
        logger.error("[Extract] DEEPSEEK_API_KEY 无效或已过期，HTTP 401")
        raise HTTPException(status_code=502, detail="信息提取鉴权失败，请检查 DEEPSEEK_API_KEY")
    if resp.status_code == 429:
        logger.error("[Extract] DeepSeek API 触发限流，HTTP 429")
        raise HTTPException(status_code=502, detail="信息提取服务繁忙，请稍后重试")
    if resp.status_code != 200:
        logger.error(f"[Extract] DeepSeek 返回异常状态码 {resp.status_code}，body：{resp.text[:300]}")
        raise HTTPException(status_code=502, detail="信息提取服务暂时不可用，请重试")

    try:
        raw_content = resp.json()["choices"][0]["message"]["content"]
        result = _parse_json_safe(raw_content)
    except Exception as e:
        logger.error(f"[Extract] 解析 DeepSeek 响应失败：{e}，原始内容：{resp.text[:300]}")
        raise HTTPException(status_code=502, detail="信息提取响应解析失败，请重试")

    # 审核：模型返回了 error 字段
    if "error" in result:
        logger.warning(f"[Extract] 模型无法提取地点：{result['error']}，输入：{req.text[:80]}")
        raise HTTPException(status_code=422, detail=result["error"])

    # 审核：必需字段完整性
    missing = [f for f in ("address_a", "address_b", "category") if not result.get(f)]
    if missing:
        logger.error(f"[Extract] 返回 JSON 缺少字段 {missing}，原始内容：{raw_content}")
        raise HTTPException(status_code=502, detail="地点信息提取不完整，请重新描述两个人的位置")

    logger.info(
        f"[Extract] 提取成功：{result['address_a']} / {result['address_b']} / {result['category']}"
    )
    return {
        "address_a": result["address_a"],
        "address_b": result["address_b"],
        "category": result["category"],
    }
