import aiofiles
import asyncio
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

# ASR 和 TTS 共用同一个百炼多模态接口
DASHSCOPE_MULTIMODAL_URL = (
    "https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation"
)
BAILIAN_ASR_URL = DASHSCOPE_MULTIMODAL_URL  # 别名，保持向后兼容
BAILIAN_TTS_URL = DASHSCOPE_MULTIMODAL_URL
DEEPSEEK_URL = "https://api.deepseek.com/chat/completions"
AMAP_BASE_URL = "https://restapi.amap.com"

EXTRACT_SYSTEM_PROMPT = """\
你是一个精确的信息提取助手。用户会给你一段中文语音转写文字，描述两个人约碰面的场景。
你需要从中提取三项信息，并严格按照以下 JSON 格式输出，不要有任何额外文字：

{"address_a": "<第一个人的地点>", "address_b": "<第二个人的地点>", "category": "<碰面场所类型>"}

提取规则：
1. address_a：说话者自己的所在地点（通常含"我在"、"我现在在"等表述）
2. address_b：另一个人的所在地点（通常含"朋友在"、"他/她在"、"同事在"等表述）
3. category：两人想去的场所类型（如"咖啡店"、"餐厅"、"书店"、"商场"等），若文字中未提及则默认为"咖啡店"
4. 城市补全（重要）：若某个地点本身不含城市名，但从上下文或另一个地点可以推断出所在城市，必须将城市名加在地点前面。
   例如：用户说"我在杭州东站，朋友在海创园"，两处均在杭州，address_b 应输出"杭州海创园"而非"海创园"。
   再如："我在望京SOHO，朋友在国贸" 均在北京，应输出"北京望京SOHO"和"北京国贸"。
5. 若无法识别出两个地点，输出：{"error": "无法识别地点信息，请重新描述"}
6. 只输出 JSON，不加任何解释、markdown 代码块或其他文字\
"""


def _parse_json_safe(raw: str) -> dict:
    """去掉 markdown 代码块后解析 JSON"""
    text = raw.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return json.loads(text.strip())


class ExtractRequest(BaseModel):
    text: str


class SearchRequest(BaseModel):
    address_a: str
    address_b: str
    category: str


class PlaceItem(BaseModel):
    name: str
    address: str
    distance: str = ""


class FinalizeRequest(BaseModel):
    places: list[PlaceItem]


FINALIZE_SYSTEM_PROMPT = """\
你是一个语音播报助手。根据用户提供的碰面地点列表，生成一句简洁自然的中文播报语（不超过 80 字）。
播报语需包含每个地点的名称和地址，让人听一遍就知道去哪里碰面。
只输出播报内容本身，不加任何前缀、解释或标点以外的字符。
示例：你们中间附近有三个推荐地点：第一个是星巴克万象城店，地址在天目山路398号；第二个是Seesaw Coffee，在湖滨路22号；第三个是皮爷咖啡，在延安路180号，可以任选一个。\
"""


def _fmt_distance(d: str) -> str:
    """高德返回的距离字符串（米）转为可读格式"""
    try:
        m = int(d)
        return f"{m / 1000:.1f} 公里" if m >= 1000 else f"{m} 米"
    except (ValueError, TypeError):
        return ""


async def _geocode(
    client: httpx.AsyncClient, address: str, api_key: str
) -> tuple[float, float]:
    """
    调高德地理编码接口，返回 (lng, lat)。
    地址未找到时抛 ValueError，网络/API 错误时抛 RuntimeError。
    """
    try:
        resp = await client.get(
            f"{AMAP_BASE_URL}/v3/geocode/geo",
            params={"address": address, "key": api_key, "output": "JSON"},
        )
    except httpx.RequestError as e:
        raise RuntimeError(f"网络请求失败：{e}")

    if resp.status_code != 200:
        raise RuntimeError(f"HTTP {resp.status_code}")

    data = resp.json()
    if data.get("status") != "1":
        raise RuntimeError(f"status={data.get('status')}，info={data.get('info')}")

    if int(data.get("count", 0)) == 0 or not data.get("geocodes"):
        raise ValueError("地址未找到（count=0）")

    lng, lat = map(float, data["geocodes"][0]["location"].split(","))
    return lng, lat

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
        logger.error(f"[Upload] 文件保存失败：{e}")
        raise HTTPException(status_code=500, detail=f"文件保存失败：{e}")

    logger.info(f"[Upload] 音频保存成功：{filename}，大小 {len(content)} 字节")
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


@app.post("/search")
async def search_places(req: SearchRequest):
    api_key = os.getenv("AMAP_KEY")
    if not api_key:
        logger.error("[Search] AMAP_KEY 未配置")
        raise HTTPException(status_code=500, detail="地图搜索服务未配置，请先填写 AMAP_KEY")

    async with httpx.AsyncClient(trust_env=False, timeout=10.0) as client:
        # ── 第一、二步：两个地址并发地理编码 ───────────────────────────────
        geo_results = await asyncio.gather(
            _geocode(client, req.address_a, api_key),
            _geocode(client, req.address_b, api_key),
            return_exceptions=True,
        )

        # 审核规则①②：分别检查每个地址的编码结果
        for i, (label, addr, result) in enumerate(
            [("A", req.address_a, geo_results[0]), ("B", req.address_b, geo_results[1])]
        ):
            if isinstance(result, ValueError):
                logger.error(
                    f"[Search] 地址{label}「{addr}」高德地理编码 count=0，未识别出该地址"
                )
                raise HTTPException(
                    status_code=422,
                    detail=f"「{addr}」这个地址没找到，换个说法再试试",
                )
            if isinstance(result, Exception):
                logger.error(
                    f"[Search] 地址{label}「{addr}」高德地理编码请求异常：{result}"
                )
                raise HTTPException(status_code=502, detail="地图服务请求失败，请重试")

        loc_a: tuple[float, float] = geo_results[0]
        loc_b: tuple[float, float] = geo_results[1]
        logger.info(
            f"[Search] 地理编码成功：A={loc_a}，B={loc_b}"
        )

        # ── 第三步：算中点（纯后端计算，无外部调用）────────────────────────
        mid_lng = (loc_a[0] + loc_b[0]) / 2
        mid_lat = (loc_a[1] + loc_b[1]) / 2
        logger.info(f"[Search] 中点坐标：({mid_lng:.5f}, {mid_lat:.5f})")

        # ── 第四步：周边 POI 搜索 ────────────────────────────────────────
        # 先用 radius=2000，若为空自动扩大到 radius=5000 重试一次
        pois = []
        for radius in (2000, 5000):
            try:
                poi_resp = await client.get(
                    f"{AMAP_BASE_URL}/v3/place/around",
                    params={
                        "location": f"{mid_lng},{mid_lat}",
                        "keywords": req.category,
                        "radius": radius,
                        "sortrule": "distance",
                        "offset": 3,
                        "key": api_key,
                        "output": "JSON",
                    },
                )
            except httpx.RequestError as e:
                # 审核规则④：网络超时/报错
                logger.error(f"[Search] POI 搜索网络请求失败（radius={radius}）：{e}")
                raise HTTPException(status_code=502, detail="周边搜索网络请求失败，请重试")

            if poi_resp.status_code != 200:
                logger.error(
                    f"[Search] 高德 POI 搜索返回 HTTP {poi_resp.status_code}（radius={radius}）"
                )
                raise HTTPException(status_code=502, detail="周边搜索服务暂时不可用，请重试")

            poi_data = poi_resp.json()

            # 审核规则①：status 不为 "1"
            if poi_data.get("status") != "1":
                logger.error(
                    f"[Search] 高德 POI 搜索 status 非1，info={poi_data.get('info')}（radius={radius}）"
                )
                raise HTTPException(status_code=502, detail="周边搜索服务异常，请重试")

            pois = poi_data.get("pois") or []
            if pois:
                logger.info(f"[Search] POI 搜索成功，radius={radius}，共 {len(pois)} 条")
                break
            logger.warning(
                f"[Search] radius={radius} 范围内未找到「{req.category}」，准备扩大搜索"
            )

        # 审核规则③：POI 列表仍为空
        if not pois:
            logger.warning(
                f"[Search] 中点（{mid_lng:.4f},{mid_lat:.4f}）5公里内未找到「{req.category}」"
            )
            raise HTTPException(
                status_code=404,
                detail=f"两人中间附近找不到{req.category}，换个类型试试",
            )

    places = [
        {
            "name": p["name"],
            "address": p.get("address", ""),
            "distance": _fmt_distance(p.get("distance", "")),
        }
        for p in pois[:3]
    ]
    logger.info(f"[Search] 审核全部通过，返回 {len(places)} 个地点")
    return {
        "midpoint": {"lng": mid_lng, "lat": mid_lat},
        "places": places,
    }


@app.post("/finalize")
async def finalize(req: FinalizeRequest):
    bailian_key = os.getenv("BAILIAN_API_KEY")
    deepseek_key = os.getenv("DEEPSEEK_API_KEY")

    if not bailian_key:
        logger.error("[Finalize] BAILIAN_API_KEY 未配置，无法生成语音播报")
        raise HTTPException(status_code=500, detail="语音播报服务未配置，请先填写 BAILIAN_API_KEY")
    if not deepseek_key:
        logger.error("[Finalize] DEEPSEEK_API_KEY 未配置，无法生成播报文案")
        raise HTTPException(status_code=500, detail="播报文案服务未配置，请先填写 DEEPSEEK_API_KEY")

    # ── 第一步：DeepSeek 生成播报文案 ────────────────────────────────────
    places_text = "；".join(
        f"{p.name}，地址{p.address}{'，距中点' + p.distance if p.distance else ''}"
        for p in req.places
    )
    user_msg = f"碰面地点列表：{places_text}"

    ds_payload = {
        "model": "deepseek-v4-flash",
        "messages": [
            {"role": "system", "content": FINALIZE_SYSTEM_PROMPT},
            {"role": "user", "content": user_msg},
        ],
        "temperature": 0.7,
    }
    ds_headers = {
        "Authorization": f"Bearer {deepseek_key}",
        "Content-Type": "application/json",
    }

    logger.info(f"[Finalize] 开始生成播报文案，地点数：{len(req.places)}")
    try:
        async with httpx.AsyncClient(trust_env=False, timeout=20.0) as client:
            ds_resp = await client.post(DEEPSEEK_URL, json=ds_payload, headers=ds_headers)
    except httpx.RequestError as e:
        logger.error(f"[Finalize] DeepSeek 网络请求失败：{e}")
        raise HTTPException(status_code=502, detail="播报文案生成网络失败，请重试")

    if ds_resp.status_code == 401:
        logger.error("[Finalize] DEEPSEEK_API_KEY 无效，HTTP 401")
        raise HTTPException(status_code=502, detail="播报文案鉴权失败，请检查 DEEPSEEK_API_KEY")
    if ds_resp.status_code != 200:
        logger.error(f"[Finalize] DeepSeek 返回异常状态码 {ds_resp.status_code}")
        raise HTTPException(status_code=502, detail="播报文案生成失败，请重试")

    try:
        broadcast_text = ds_resp.json()["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError) as e:
        logger.error(f"[Finalize] 解析 DeepSeek 响应失败：{e}，body：{ds_resp.text[:200]}")
        raise HTTPException(status_code=502, detail="播报文案解析失败，请重试")

    logger.info(f"[Finalize] 播报文案生成成功：{broadcast_text[:80]}")

    # ── 第二步：百炼 TTS 转音频 ──────────────────────────────────────────
    tts_payload = {
        "model": "qwen3-tts-flash",
        "input": {
            "text": broadcast_text,
            "voice": "Cherry",
        },
    }
    tts_headers = {
        "Authorization": f"Bearer {bailian_key}",
        "Content-Type": "application/json",
    }

    logger.info("[Finalize] 开始调用百炼 TTS")
    try:
        async with httpx.AsyncClient(trust_env=False, timeout=30.0) as client:
            tts_resp = await client.post(BAILIAN_TTS_URL, json=tts_payload, headers=tts_headers)
    except httpx.RequestError as e:
        logger.error(f"[Finalize] TTS 网络请求失败：{e}")
        raise HTTPException(status_code=502, detail="语音合成网络失败，请重试")

    if tts_resp.status_code == 401:
        logger.error("[Finalize] BAILIAN_API_KEY 无效，TTS HTTP 401")
        raise HTTPException(status_code=502, detail="语音合成鉴权失败，请检查 BAILIAN_API_KEY")
    if tts_resp.status_code != 200:
        logger.error(f"[Finalize] TTS 返回异常状态码 {tts_resp.status_code}，body：{tts_resp.text[:200]}")
        raise HTTPException(status_code=502, detail="语音合成失败，请重试")

    try:
        tts_data = tts_resp.json()
        audio_url = tts_data["output"]["audio"]["url"]
        if not audio_url:
            raise ValueError("audio.url 为空")
    except (KeyError, ValueError) as e:
        logger.error(f"[Finalize] 解析 TTS 响应失败：{e}，body：{tts_resp.text[:300]}")
        raise HTTPException(status_code=502, detail="语音合成响应解析失败，请重试")

    logger.info(f"[Finalize] TTS 生成成功，音频 URL 已获取")

    # ── 第三步：取回音频字节，返回给前端 ────────────────────────────────
    try:
        async with httpx.AsyncClient(trust_env=False, timeout=20.0) as client:
            audio_resp = await client.get(audio_url)
        audio_resp.raise_for_status()
    except Exception as e:
        logger.error(f"[Finalize] 下载 TTS 音频失败：{e}")
        raise HTTPException(status_code=502, detail="语音文件下载失败，请重试")

    audio_bytes = audio_resp.content
    logger.info(f"[Finalize] 完整流水线执行完毕，音频大小 {len(audio_bytes)} 字节，准备返回前端")

    from fastapi.responses import Response
    return Response(content=audio_bytes, media_type="audio/wav")
