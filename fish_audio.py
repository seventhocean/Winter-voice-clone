#!/usr/bin/env python3
"""
🐟 Fish Audio 语音工具箱 — 即拿即用
===================================
功能：
  1. TTS 文字转语音（默认用免费模型）
  2. 克隆声音（上传录音创建声音模型）
  3. 列出你的声音模型
  4. 用克隆的声音说话

用法：
  # 设置 API Key（只需一次）
  export FISH_API_KEY="你的key"

  # 文字转语音
  python3 fish_audio.py tts "你好，今天天气真好" -o hello.mp3

  # 用某个声音说话
  python3 fish_audio.py tts "你好" -o hi.mp3 --voice 模型ID

  # 克隆声音
  python3 fish_audio.py clone 你的录音.wav --name "我的声音"

  # 列出已有声音模型
  python3 fish_audio.py list

依赖：
  pip install requests   (或 pip install -r requirements.txt)
"""

import os
import sys
import json
import argparse
import requests
from pathlib import Path

# ── 配置 ──────────────────────────────────────────────────
API_BASE = "https://api.fish.audio"
DEFAULT_MODEL = "s2.1-pro-free"       # S2.1 免费生产 / 测试模型
# ──────────────────────────────────────────────────────────


def get_api_key():
    """获取 API Key"""
    key = os.environ.get("FISH_API_KEY")
    if not key:
        print("❌ 请先设置环境变量: export FISH_API_KEY='你的key'")
        print("   申请地址: https://fish.audio/app/api-keys")
        sys.exit(1)
    return key


def tts(
    text,
    output="output.mp3",
    voice_id=None,
    model=None,
    emotion=None,
    audio_format="mp3",
    speed=1.0,
    temperature=0.7,
    top_p=0.7,
):
    """文字转语音"""
    key = get_api_key()
    model = model or DEFAULT_MODEL

    # 如果有情感标签，可以加在文字前面
    if emotion and not text.startswith("["):
        text = f"[{emotion}] {text}"

    payload = {
        "text": text,
        "format": audio_format,
        "normalize": True,
        "temperature": temperature,
        "top_p": top_p,
        "chunk_length": 300,
        "min_chunk_length": 50,
        "condition_on_previous_chunks": True,
        "prosody": {
            "speed": speed,
            "volume": 0,
            "normalize_loudness": True,
        },
    }
    if voice_id:
        payload["reference_id"] = voice_id

    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "model": model,
    }

    print(f"⏳ 正在生成语音... (模型: {model})")
    if voice_id:
        print(f"   使用声音: {voice_id}")

    resp = requests.post(f"{API_BASE}/v1/tts", headers=headers, json=payload, timeout=60)

    if resp.status_code != 200:
        print(f"❌ 生成失败 (HTTP {resp.status_code})")
        try:
            err = resp.json()
            print(f"   错误: {err.get('message', err)}")
        except:
            print(f"   响应: {resp.text[:200]}")
        sys.exit(1)

    with open(output, "wb") as f:
        f.write(resp.content)

    size = len(resp.content)
    print(f"✅ 语音已保存: {output} ({size/1024:.0f} KB)")
    return output


def clone_voice(audio_path, name, visibility="private", text=None):
    """克隆声音 — 上传录音创建声音模型"""
    key = get_api_key()
    audio_path = Path(audio_path)

    if not audio_path.exists():
        print(f"❌ 文件不存在: {audio_path}")
        sys.exit(1)

    # 支持的音频格式
    supported = {".wav", ".mp3", ".m4a", ".ogg", ".flac", ".webm"}
    if audio_path.suffix.lower() not in supported:
        print(f"⚠️  建议使用 WAV/MP3/M4A 格式，当前: {audio_path.suffix}")

    print(f"⏳ 正在上传音频并创建声音模型...")
    print(f"   文件: {audio_path} ({audio_path.stat().st_size/1024:.0f} KB)")
    print(f"   名称: {name}")
    print(f"   可见: {visibility}")

    files = {"voices": open(audio_path, "rb")}
    data = {
        "type": "tts",
        "title": name,
        "train_mode": "fast",       # 快速模式，几秒即可用
        "visibility": visibility,
    }
    if text:
        data["texts"] = text        # 如果录音有固定文本，提供可提高准确度

    headers = {"Authorization": f"Bearer {key}"}

    resp = requests.post(
        f"{API_BASE}/model",
        headers=headers,
        data=data,
        files=files,
        timeout=120,
    )
    files["voices"].close()

    if resp.status_code not in (200, 201):
        print(f"❌ 克隆失败 (HTTP {resp.status_code})")
        try:
            err = resp.json()
            print(f"   错误: {err.get('message', err)}")
        except:
            print(f"   响应: {resp.text[:300]}")
        sys.exit(1)

    result = resp.json()
    model_id = result.get("_id") or result.get("id", "未知")

    print(f"\n✅ 声音克隆成功！")
    print(f"   🆔 模型 ID: {model_id}")
    print(f"   📛 名称: {name}")
    print(f"")
    print(f"   📌 使用它来 TTS:")
    print(f"   python3 fish_audio.py tts \"你好\" -o hi.mp3 --voice {model_id}")
    print(f"")
    print(f"   或在 Fish Audio 网页查看:")
    print(f"   https://fish.audio/app/voices/")

    return model_id


def list_models():
    """列出所有声音模型"""
    key = get_api_key()
    headers = {"Authorization": f"Bearer {key}"}

    print("⏳ 正在获取声音模型列表...")
    resp = requests.get(f"{API_BASE}/model?self=true", headers=headers, timeout=30)

    if resp.status_code != 200:
        print(f"❌ 获取失败 (HTTP {resp.status_code})")
        sys.exit(1)

    models = resp.json()
    if isinstance(models, dict):
        models = models.get("items", [])

    if not models:
        print("\n📭 还没有声音模型。创建一个:")
        print("   python3 fish_audio.py clone 你的录音.wav --name \"我的声音\"")
        return

    print(f"\n📋 共 {len(models)} 个声音模型:\n")
    print(f"   {'ID':<40} {'名称':<20} {'可见性':<10}")
    print(f"   {'─'*40} {'─'*20} {'─'*10}")
    for m in models:
        mid = m.get("_id") or m.get("id", "?")
        title = m.get("title", "?")[:18]
        vis = m.get("visibility", "?")
        print(f"   {mid:<40} {title:<20} {vis:<10}")


def main():
    parser = argparse.ArgumentParser(
        description="🐟 Fish Audio 语音工具箱",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s tts "你好，世界"                   ← 免费TTS
  %(prog)s tts "你好" --voice 模型ID -o hi.mp3  ← 用克隆的声音
  %(prog)s tts "开心" --emotion happy            ← 带情感
  %(prog)s clone 录音.wav --name "我的声音"       ← 声音克隆
  %(prog)s list                                   ← 列出模型
        """,
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    # ── tts ──
    p_tts = sub.add_parser("tts", help="文字转语音")
    p_tts.add_argument("text", help="要朗读的文字")
    p_tts.add_argument("-o", "--output", default="output.mp3", help="输出文件 (默认: output.mp3)")
    p_tts.add_argument("--voice", help="声音模型ID (不指定则用默认声线)")
    p_tts.add_argument("--model", default=DEFAULT_MODEL, help=f"模型 (默认: {DEFAULT_MODEL})")
    p_tts.add_argument("--emotion", help="情感: happy, sad, excited, calm, whisper 等")
    p_tts.add_argument(
        "--format",
        choices=("mp3", "wav", "opus"),
        default="mp3",
        help="输出格式 (默认: mp3)",
    )
    p_tts.add_argument("--speed", type=float, default=1.0, help="语速倍率 (默认: 1.0)")
    p_tts.add_argument(
        "--temperature",
        type=float,
        default=0.7,
        help="生成随机度，越低越稳定 (默认: 0.7)",
    )
    p_tts.add_argument("--top-p", type=float, default=0.7, help="采样范围 (默认: 0.7)")

    # ── clone ──
    p_clone = sub.add_parser("clone", help="克隆声音")
    p_clone.add_argument("audio", help="录音文件路径 (WAV/MP3/M4A, 10-30秒)")
    p_clone.add_argument("--name", "-n", default="我的声音", help="声音模型名称")
    p_clone.add_argument("--public", action="store_true", help="设为公开（默认私密）")
    p_clone.add_argument("--text", help="录音对应的文字内容（可选，提供可提高准确度）")

    # ── list ──
    sub.add_parser("list", help="列出你的声音模型")

    args = parser.parse_args()

    if args.cmd == "tts":
        tts(
            args.text,
            args.output,
            args.voice,
            args.model,
            args.emotion,
            args.format,
            args.speed,
            args.temperature,
            args.top_p,
        )
    elif args.cmd == "clone":
        clone_voice(args.audio, args.name, "public" if args.public else "private", args.text)
    elif args.cmd == "list":
        list_models()


if __name__ == "__main__":
    main()
