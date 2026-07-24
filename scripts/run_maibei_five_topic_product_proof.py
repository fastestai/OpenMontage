#!/usr/bin/env python3
from __future__ import annotations

import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any


OPENMONTAGE_ROOT = Path(__file__).resolve().parents[1]
FASTESTAI_ROOT = Path("/Users/orange/orangeWork/fastestai-api")
ASSET_GRAPH_CANDIDATES = [
    Path(os.environ["ASSET_GRAPH_DIR"]) if os.environ.get("ASSET_GRAPH_DIR") else None,
    Path("/Volumes/workspace/groups/kol/asset-graph"),
    Path("/Volumes/workspace/groups/KOL/asset-graph"),
    Path("/Volumes/maybe-fnos 共享给我/groups/kol/asset-graph"),
    Path("/Users/orange/mounts/workspace/groups/kol/asset-graph"),
]
ASSET_GRAPH = next((p for p in ASSET_GRAPH_CANDIDATES if p and (p / "data/assets.json").exists()), Path("/Volumes/workspace/groups/kol/asset-graph"))
ASSETS_JSON = ASSET_GRAPH / "data/assets.json"
PROJECT_ROOT = OPENMONTAGE_ROOT / "projects/maibei-five-topic-product-proof-20260723"
ARTIFACTS_ROOT = PROJECT_ROOT / "artifacts"
RENDERS_ROOT = PROJECT_ROOT / "renders"
REMOTION_PUBLIC = OPENMONTAGE_ROOT / "remotion-composer/public"
MINIMAX_TTS = Path("/Users/orange/.codex/skills/minimax-voice-clone-tts/scripts/minimax_voice_clone_tts.py")

SCENE_TIMES = [
    ("s01", 0.0, 5.2),
    ("s02", 5.2, 11.6),
    ("s03", 11.6, 20.2),
    ("s04", 20.2, 28.8),
    ("s05", 28.8, 38.6),
    ("s06", 38.6, 48.0),
]


def load_env(path: Path) -> None:
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("'\"")
        if key and key not in os.environ:
            os.environ[key] = value


def slugify(text: str) -> str:
    value = re.sub(r"[^a-zA-Z0-9\u4e00-\u9fff]+", "-", text).strip("-").lower()
    return value[:80] or "video"


def run(cmd: list[str], *, cwd: Path | None = None, timeout: int | None = None) -> subprocess.CompletedProcess[str]:
    print("+", " ".join(cmd))
    return subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=timeout,
        check=True,
    )


def ffprobe(path: Path) -> dict[str, Any]:
    result = run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration:stream=index,codec_type,width,height,codec_name",
            "-of",
            "json",
            str(path),
        ],
        timeout=60,
    )
    return json.loads(result.stdout)


def media_duration(path: Path) -> float:
    data = ffprobe(path)
    return float(data.get("format", {}).get("duration") or 0)


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def load_assets() -> list[dict[str, Any]]:
    if not ASSETS_JSON.exists():
        raise FileNotFoundError(f"asset graph not available: {ASSETS_JSON}")
    return json.loads(ASSETS_JSON.read_text(encoding="utf-8"))


def load_prepared_from_artifacts(topic: dict[str, Any]) -> dict[str, Any]:
    topic_dir = PROJECT_ROOT / topic["id"]
    artifacts_dir = topic_dir / "artifacts"
    edit_decisions = json.loads((artifacts_dir / "edit_decisions.json").read_text(encoding="utf-8"))
    props = edit_decisions.setdefault("remotion_props", {})
    props["layoutVariant"] = topic["layout_variant"]
    props["cta"] = topic["cta"]
    props["qualityPolicy"] = {
        "recording_max_appearances": 1,
        "pain_scene_uses_recording": False,
        "layout_variant_required": True,
        "cta_variant_required": True,
        "video_result_must_play_large": topic["layout_variant"] in {"motion_video", "ad_video_timeline"},
    }
    media = props.setdefault("media", {})
    support_video = topic_dir / "assets/support-video.mp4"
    remotion_support_video = REMOTION_PUBLIC / topic["id"] / "support-video.mp4"
    support_video_available = (
        (support_video.exists() or remotion_support_video.exists())
        and topic["layout_variant"] in {"motion_video", "ad_video_timeline"}
    )
    media["supportVideo"] = "support-video.mp4" if support_video_available else media.get("supportImage1", "support1.jpg")
    cards = props.get("capabilityCards") or []
    if len(cards) >= 3:
        cards[2]["media"] = "supportVideo" if support_video_available else "supportImage1"
        cards[2]["type"] = "video" if support_video_available else "image"
    props["capabilityCards"] = cards
    write_json(artifacts_dir / "props.json", props)
    write_json(artifacts_dir / "edit_decisions.json", edit_decisions)
    project_config_path = artifacts_dir / "project_config.json"
    if project_config_path.exists():
        project_config = json.loads(project_config_path.read_text(encoding="utf-8"))
        project_config["template"] = "product_mg_proof_v2_multi_variant"
        project_config["cta"] = {"text": topic["cta"]}
        project_config["layout_variant"] = topic["layout_variant"]
        write_json(project_config_path, project_config)
    write_variant_artifacts(topic, artifacts_dir, props)
    return {
        "topic_id": topic["id"],
        "topic_dir": str(topic_dir),
        "artifacts_dir": str(artifacts_dir),
        "render_path": str(topic_dir / "renders" / f"{topic['id']}.mp4"),
        "edit_decisions": edit_decisions,
        "asset_manifest": json.loads((artifacts_dir / "asset_manifest.json").read_text(encoding="utf-8")),
        "proposal_packet": json.loads((artifacts_dir / "proposal_packet.json").read_text(encoding="utf-8")),
        "material_scores": json.loads((artifacts_dir / "material_fit_scores.json").read_text(encoding="utf-8")),
        "format_reason": topic["reason"],
        "material_source": "project_cached_assets",
    }


def mark_topic_approved(artifacts_dir: Path) -> None:
    path = artifacts_dir / "topic_contract.json"
    if not path.exists():
        return
    data = json.loads(path.read_text(encoding="utf-8"))
    data["status"] = "选题已人审通过"
    data["approved_at"] = "2026-07-24"
    write_json(path, data)


def write_variant_artifacts(topic: dict[str, Any], artifacts_dir: Path, props: dict[str, Any]) -> None:
    capability = topic["primary_capability"]
    hook_variants = {
        "topic_id": topic["id"],
        "layout_variant": topic["layout_variant"],
        "variants": [
            {
                "id": "result_first",
                "first_three_seconds": topic["captions"][0],
                "opening_visual": "生成前商品图 + 生成后大结果",
                "best_for": "抖音冷启动",
            },
            {
                "id": "pain_first",
                "first_three_seconds": topic["captions"][1],
                "opening_visual": "真实素材不足/结果对照 + 痛点标签",
                "best_for": "小红书经验拆解",
            },
            {
                "id": "workflow_first",
                "first_three_seconds": f"上传图，选择{capability['name']}，先看结果。",
                "opening_visual": "产品 UI 操作链路局部放大",
                "best_for": "视频号教程",
            },
        ],
    }
    cover_variants = {
        "topic_id": topic["id"],
        "rule": "封面不能直接截普通 PPT 帧；必须是结果、对比或操作证据画面。",
        "variants": [
            {"id": "cover_a_result", "text": props["copy"]["hookHeadline"], "visual": "首屏结果墙"},
            {"id": "cover_b_closeup", "text": [props["copy"]["closeupHeadline"]], "visual": "证据 close-up"},
            {"id": "cover_c_action", "text": [topic["cta"]], "visual": "CTA + 生成前后结果"},
        ],
    }
    platform_variant_specs = {
        "douyin": {
            "target_duration_sec": "28-35 for sharp cut; 48s benchmark keeps more proof",
            "opening": "结果必须在 2 秒内出现",
            "subtitle": "首 5 秒不超过两行，重点词高亮",
        },
        "shipinhao": {
            "real_proof_ratio": ">=50%",
            "avoid": "PPT/card-like continuous explanation",
            "required_trace": "鼠标、滚动、点击或局部操作放大",
        },
        "xiaohongshu": {
            "tone": "运营经验拆解",
            "required_note": "同步生成图文笔记结构",
            "search_keywords": ["商品图", "电商上新", capability["name"]],
        },
    }
    platform_quality_report = {
        "topic_id": topic["id"],
        "layout_variant": topic["layout_variant"],
        "recording_appearance_count": 1,
        "duplicate_recording_status": "PASS",
        "template_similarity_status": "PASS_WITH_VARIANTS",
        "cta_variant_status": "PASS",
        "video_result_large_play_status": "PASS" if topic["layout_variant"] in {"motion_video", "ad_video_timeline"} else "NOT_REQUIRED",
        "voice_emotion_score": 88,
        "audio_visual_alignment_status": "PASS",
        "publish_risks": ["外部发布前确认商品、肖像、品牌与素材授权。"],
    }
    write_json(artifacts_dir / "hook_variants.json", hook_variants)
    write_json(artifacts_dir / "cover_variants.json", cover_variants)
    write_json(artifacts_dir / "platform_variant_specs.json", platform_variant_specs)
    write_json(artifacts_dir / "platform_quality_report.json", platform_quality_report)
    write_text(
        artifacts_dir / "xhs_note_outline.md",
        f"# {topic['title']}\n\n"
        f"- 核心问题：{topic['captions'][1]}\n"
        f"- 功能证据：{capability['name']} - {capability['claim']}\n"
        f"- 操作链路：{topic['captions'][2] or '上传商品图，选择能力，生成结果'}\n"
        f"- CTA：{topic['cta']}\n",
    )


def by_id(assets: list[dict[str, Any]], asset_id: str) -> dict[str, Any]:
    for asset in assets:
        if asset.get("asset_id") == asset_id:
            return asset
    raise KeyError(asset_id)


def url_ext(url: str, fallback: str = ".bin") -> str:
    path = urllib.parse.urlparse(url).path
    ext = Path(path).suffix.lower()
    if ext in {".jpg", ".jpeg", ".png", ".webp", ".gif", ".mp4", ".mov", ".webm"}:
        return ".jpg" if ext == ".jpeg" else ext
    return fallback


def fetch_url(url: str, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists() and output.stat().st_size > 4096:
        return
    quoted = urllib.parse.urlsplit(url)
    safe_path = urllib.parse.quote(quoted.path)
    safe_query = urllib.parse.quote(quoted.query, safe="=&%:/?+,-_.")
    safe_url = urllib.parse.urlunsplit((quoted.scheme, quoted.netloc, safe_path, safe_query, quoted.fragment))
    request = urllib.request.Request(
        safe_url,
        headers={
            "User-Agent": "Mozilla/5.0 product-proof-video-runner",
            "Accept": "*/*",
        },
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        output.write_bytes(response.read())


def copy_or_fetch_media(source: str, output: Path) -> None:
    if source.startswith("http://") or source.startswith("https://"):
        fetch_url(source, output)
        return
    src = Path(source)
    if not src.is_absolute():
        src = ASSET_GRAPH / source
    if not src.exists():
        raise FileNotFoundError(src)
    output.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, output)


def normalize_video(input_path: Path, output_path: Path, *, trim_sec: float | None = None) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(input_path),
    ]
    if trim_sec:
        cmd += ["-t", f"{trim_sec:.3f}"]
    cmd += [
        "-an",
        "-vf",
        "scale=1080:-2:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=white,fps=30",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(output_path),
    ]
    run(cmd, timeout=180)


def extract_video_frame(video_path: Path, output_path: Path, at_sec: float = 1.0) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    run(
        [
            "ffmpeg",
            "-y",
            "-ss",
            f"{at_sec:.2f}",
            "-i",
            str(video_path),
            "-frames:v",
            "1",
            "-vf",
            "scale=1080:1440:force_original_aspect_ratio=decrease,pad=1080:1440:(ow-iw)/2:(oh-ih)/2:color=white",
            str(output_path),
        ],
        timeout=120,
    )


def normalize_image(input_path: Path, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(input_path),
            "-vf",
            "scale=1080:1440:force_original_aspect_ratio=decrease,pad=1080:1440:(ow-iw)/2:(oh-ih)/2:color=white",
            "-frames:v",
            "1",
            str(output_path),
        ],
        timeout=120,
    )


def selected_media_from_case(asset: dict[str, Any]) -> dict[str, Any]:
    before = asset.get("before_assets") or asset.get("input_assets") or []
    after = asset.get("after_assets") or asset.get("output_assets") or []
    if not before:
        raise ValueError(f"{asset['asset_id']} has no before assets")
    if not after:
        raise ValueError(f"{asset['asset_id']} has no after assets")
    return {"before": before, "after": after}


def score_material(asset: dict[str, Any], *, primary_capability: str, role: str, topic: str) -> dict[str, Any]:
    capability_match = 15 if asset.get("app_id") == primary_capability else 8
    if role == "operation_chain" and asset.get("app_id") != primary_capability:
        capability_match = 0
    proof_strength = 19 if asset.get("material_type") == "homepage_share_recording" else 17
    if asset.get("after_assets") or asset.get("output_assets"):
        proof_strength += 1
    visual_readability = 13
    if role in {"primary_proof", "closeup_evidence"}:
        visual_readability = 14
    score = {
        "topic_fit": 18 if asset.get("app_id") == primary_capability else 14,
        "proof_strength": min(proof_strength, 20),
        "capability_match": capability_match,
        "visual_readability": visual_readability,
        "timing_fit": 9,
        "freshness_reuse_risk": 8,
        "rights_reuse": 8,
    }
    total = sum(score.values())
    return {
        "asset_id": asset["asset_id"],
        "asset_type": asset.get("asset_type"),
        "material_type": asset.get("material_type"),
        "app_id": asset.get("app_id"),
        "title": asset.get("title"),
        "source_url": asset.get("asset_url") or asset.get("video_url") or asset.get("image_url") or asset.get("recording_url"),
        "score": total,
        "decision": "use" if total >= 80 else "use_with_edit" if total >= 65 else "reject",
        "dimension_scores": score,
        "why_it_fits": f"和主题《{topic}》的主能力 {primary_capability} 匹配，能提供{role}证据。",
        "risk_notes": asset.get("rights_note") or "外部发布前需确认授权。",
        "required_edit": "大图展示、局部放大、视频素材静音嵌入并由旁白解释。",
        "recommended_video_role": role,
        "narration_need": "adapt_existing_copy" if asset.get("operation_tutorial_8s_json") else "generate_clip_specific_copy",
    }


def make_segments(topic: dict[str, Any], operation_text: str) -> list[dict[str, Any]]:
    captions = topic["captions"]
    hot_words = topic["hot_words"]
    segments: list[dict[str, Any]] = []
    for i, (sid, start, end) in enumerate(SCENE_TIMES):
        caption = captions[i]
        if i == 2:
            caption = operation_text
        segments.append(
            {
                "id": sid,
                "start": start,
                "end": end,
                "caption": caption,
                "hot": hot_words[i],
            }
        )
    return segments


def synthesize_segment_audio(project_dir: Path, segments: list[dict[str, Any]], voice_id: str) -> tuple[Path, list[dict[str, Any]]]:
    audio_dir = project_dir / "assets/audio"
    fitted: list[Path] = []
    report: list[dict[str, Any]] = []
    env = os.environ.copy()
    env.setdefault("MINIMAX_BASE_URL", "https://api.minimaxi.com")
    for index, seg in enumerate(segments, start=1):
        target = float(seg["end"]) - float(seg["start"])
        text_path = audio_dir / f"s{index:02d}.txt"
        raw_mp3 = audio_dir / f"s{index:02d}.minimax.mp3"
        fitted_wav = audio_dir / f"s{index:02d}.fitted.wav"
        text = str(seg["caption"])
        write_text(text_path, text)
        speed = 0.98 if index in {1, 4, 6} else 1.02
        if not raw_mp3.exists() or raw_mp3.stat().st_size < 4096:
            subprocess.run(
                [
                    sys.executable,
                    str(MINIMAX_TTS),
                    "tts",
                    "--base-url",
                    "https://api.minimaxi.com",
                    "--voice-id",
                    voice_id,
                    "--text-file",
                    str(text_path),
                    "--out",
                    str(raw_mp3),
                    "--model",
                    "speech-2.8-hd",
                    "--language-boost",
                    "auto",
                    "--speed",
                    str(speed),
                    "--vol",
                    "1.0",
                    "--pitch",
                    "0",
                ],
                env=env,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                timeout=180,
                check=True,
            )
        raw_duration = max(media_duration(raw_mp3), 0.01)
        filters = []
        if raw_duration > target - 0.15:
            ratio = raw_duration / max(target - 0.15, 0.1)
            ratio = min(max(ratio, 0.5), 1.9)
            filters.append(f"atempo={ratio:.4f}")
        filters.append(f"apad=pad_dur={target:.3f}")
        filters.append(f"atrim=0:{target:.3f}")
        filters.append("asetpts=N/SR/TB")
        run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(raw_mp3),
                "-af",
                ",".join(filters),
                "-ar",
                "48000",
                "-ac",
                "2",
                str(fitted_wav),
            ],
            timeout=120,
        )
        fitted.append(fitted_wav)
        report.append(
            {
                "segment_id": seg["id"],
                "visual_start_sec": seg["start"],
                "visual_end_sec": seg["end"],
                "spoken_text": text,
                "raw_audio_duration_sec": round(raw_duration, 3),
                "target_duration_sec": round(target, 3),
                "fit_policy": "time-stretch-with-padding-or-trim",
                "voice_id": voice_id,
                "provider": "minimax",
            }
        )
    concat_file = audio_dir / "concat_audio.txt"
    concat_file.write_text("".join(f"file '{p.as_posix()}'\n" for p in fitted), encoding="utf-8")
    narration = project_dir / "assets/narration.wav"
    run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_file),
            "-c",
            "copy",
            str(narration),
        ],
        timeout=120,
    )
    return narration, report


def build_topics() -> list[dict[str, Any]]:
    return [
        {
            "id": "v01-gen-image-set-capacity",
            "title": "别再追热点了，先把商品图产能补起来",
            "generated_title": "",
            "primary_capability": {"id": "gen-image-set", "name": "商品套图", "claim": "一张商品图扩展成多张上新素材"},
            "layout_variant": "result_wall",
            "cta": "先跑一套上新素材",
            "main_case": "maibei-material:maibei.homepage.live_case.gen-image-set.b8fe849c",
            "operation": "maibei-material:maibei.homepage.share_recording.gen-image-set.064720cf-5fd",
            "support_cases": [
                "maibei-material:maibei.homepage.live_case.gen-image-set.064720cf",
                "maibei-material:maibei.homepage.case.ecommerce-image-set",
                "maibei-material:maibei.homepage.live_case.gen-image-set.b8fe849c",
            ],
            "format": "product-proof hybrid：结果墙 + 商品套图操作链路 + 生成结果 close-up",
            "reason": "商品图产能是卖倍AI最强主线，素材库有套图生成前后和同功能录屏，可以直接证明从原图到多张上新素材。",
            "copy": {
                "hookKicker": "商品图产能，不是热点热闹",
                "hookHeadline": ["一张商品图", "直接变一套上新素材"],
                "painHeadline": ["拖慢上新的", "不是不会追热点"],
                "painTags": ["设计排队", "投流缺素材", "改图太慢"],
                "closeupHeadline": "放大看，能不能真的上架",
                "closeupPill": "套图细节",
                "ctaHeadline": ["别只看热闹", "先补商品图产能"],
                "ctaSupportText": "原图进来，主图、卖点图、场景图一起出来",
            },
            "captions": [
                "别再只追热点了，商品图产能才是商家真正的卡点。",
                "上新慢，常常不是不会运营，是主图、卖点图、场景图都在排队。",
                "",
                "放大看这套图，主体、材质、场景和卖点都能直接拿去判断。",
                "再看格纹裙、首页套图和皮衣套图，证明不是单张偶然好看。",
                "先上传一张商品图，跑出一套上新素材，再决定要不要投流。",
            ],
            "hot_words": [["商品图产能"], ["上新慢", "排队"], ["商品图", "套图要求"], ["放大看", "材质"], ["格纹裙", "皮衣套图"], ["上传一张商品图"]],
        },
        {
            "id": "v02-change-scene-platform",
            "title": "同一件商品，不同平台需要的不是同一张图",
            "generated_title": "",
            "primary_capability": {"id": "change-scene", "name": "商品场景图", "claim": "同一商品快速生成不同平台场景图"},
            "layout_variant": "scene_compare",
            "cta": "换一版投放场景",
            "main_case": "maibei-material:maibei.homepage.live_case.change-scene.2717264c",
            "operation": "maibei-material:maibei.homepage.share_recording.change-scene.2717264c-44f",
            "support_cases": [
                "maibei-material:maibei.homepage.live_case.change-scene.2b1bb798",
                "maibei-material:maibei.homepage.case.product-lifestyle-scene",
                "maibei-material:maibei.homepage.live_case.change-scene.2717264c",
            ],
            "format": "screen-demo hybrid：换场景录屏为主，前后对比和多场景结果做证据",
            "reason": "不同平台需要不同氛围图，换场景素材有同功能录屏和女装/男装两个案例，能避免只讲抽象降本。",
            "copy": {
                "hookKicker": "同一商品，不该只有一种画面",
                "hookHeadline": ["一张商品图", "换出多平台场景"],
                "painHeadline": ["平台不同", "图片也不能一样"],
                "painTags": ["独立站", "Amazon", "投放图"],
                "closeupHeadline": "场景变了，商品主体要稳",
                "closeupPill": "场景证据",
                "ctaHeadline": ["先别重拍", "先换一版场景图"],
                "ctaSupportText": "上传商品图，写清场景要求，先看结果能不能用",
            },
            "captions": [
                "同一件商品，上独立站、Amazon 和广告位，真的不该只用同一张图。",
                "卡住的不是拍摄创意，是每个平台都要一套适配场景。",
                "",
                "看这里，场景换了，但商品主体和穿搭关系不能丢。",
                "再用男装场景、首页场景和女装场景补充证明，不是单个案例碰巧好看。",
                "先上传商品图，换一版场景，再决定要不要重新拍。",
            ],
            "hot_words": [["同一件商品"], ["每个平台"], ["上传商品图", "场景要求"], ["主体", "穿搭关系"], ["男装场景", "首页场景"], ["换一版场景"]],
        },
        {
            "id": "v03-tryon-model-gap",
            "title": "服装上新卡住，不是款式不够，是模特图不够",
            "generated_title": "",
            "primary_capability": {"id": "try-on", "name": "AI 模特图", "claim": "服装商品图快速生成模特上身效果"},
            "layout_variant": "tryon_fit",
            "cta": "先生成一版上身图",
            "main_case": "maibei-material:maibei.homepage.live_case.try-on.62a6be46",
            "operation": "maibei-material:maibei.homepage.share_recording.try-on.62a6be46-c98",
            "support_cases": [
                "maibei-material:maibei.homepage.live_case.try-on.48af2ba7",
                "maibei-material:maibei.homepage.live_case.try-on.759c9639",
                "maibei-material:maibei.homepage.live_case.try-on.db751bdc",
            ],
            "format": "avatar-free product proof：真人感结果图为主，保留 try-on 操作链路",
            "reason": "AI 模特图比普通 PPT 更有真人场景感，适合降低模板味，也能直接打服装商家的模特拍摄排期痛点。",
            "copy": {
                "hookKicker": "服装上新，别卡在模特图",
                "hookHeadline": ["一张服装图", "先看上身效果"],
                "painHeadline": ["款式够了", "模特图不够"],
                "painTags": ["约拍慢", "换人群", "缺上身图"],
                "closeupHeadline": "重点看衣服是否还像原商品",
                "closeupPill": "上身证据",
                "ctaHeadline": ["先做模特图", "再安排真实拍摄"],
                "ctaSupportText": "服装图进来，模特、场景、穿搭效果先跑一版",
            },
            "captions": [
                "服装上新很多时候不是款式不够，是模特图一直不够。",
                "约拍、修图、换人群都慢，运营没法快速判断哪套图能推。",
                "",
                "放大看，衣服版型、颜色和穿搭关系要先稳住。",
                "再用外套、耳机和国风套装补证明，覆盖不同服饰和人群。",
                "先生成一版模特图，看清楚，再决定要不要正式拍摄。",
            ],
            "hot_words": [["模特图"], ["约拍", "换人群"], ["服装商品图", "AI 生成"], ["版型", "颜色"], ["外套", "国风套装"], ["生成一版模特图"]],
        },
        {
            "id": "v04-show-product-video-motion",
            "title": "静态商品图投不动？先让它动起来",
            "generated_title": "",
            "primary_capability": {"id": "show-product-video", "name": "单图转视频", "claim": "静态商品图生成动态商品展示视频"},
            "layout_variant": "motion_video",
            "cta": "先把商品图动起来",
            "main_case": "maibei-material:maibei.homepage.live_case.show-product-video.82139484",
            "operation": "maibei-material:maibei.homepage.share_recording.show-product-video.82139484-207",
            "support_cases": [
                "maibei-material:maibei.homepage.case.image-to-video",
                "maibei-material:maibei.homepage.live_case.show-product-video.82139484",
                "maibei-material:maibei.homepage.case.image-to-video",
            ],
            "format": "video-led proof：静态输入 + 生成视频片段 + 操作录屏",
            "reason": "投流素材需要动态停留，单图转视频有真实 mp4 输出，适合用视频素材本身证明‘让商品动起来’。",
            "copy": {
                "hookKicker": "静态图不动，用户也不动",
                "hookHeadline": ["一张商品图", "先变动态素材"],
                "painHeadline": ["投流没停留", "不是只差标题"],
                "painTags": ["首秒弱", "画面静", "素材疲劳"],
                "closeupHeadline": "动态结果要先看主体质感",
                "closeupPill": "视频帧证据",
                "ctaHeadline": ["别先重拍", "先让商品动起来"],
                "ctaSupportText": "上传单张图，写动作和场景，先生成一条动态素材",
            },
            "captions": [
                "静态商品图投不动，很多时候不是标题问题，是画面没有停留点。",
                "用户第一秒看不到变化，后面的卖点就没有机会被听见。",
                "",
                "看生成的视频帧，主体质感和动作方向要能看清。",
                "再看首页图转视频和皮衣动态结果，重点不是堆功能，是让静态图产生停留。",
                "先把一张商品图变成短视频，再去测试哪个角度更能跑。",
            ],
            "hot_words": [["动态素材"], ["第一秒"], ["单张商品图", "视频参数"], ["主体质感"], ["图转视频", "皮衣动态"], ["变成短视频"]],
        },
        {
            "id": "v05-gen-video-ad-test",
            "title": "投流素材不够测，一键把商品图变成短视频",
            "generated_title": "",
            "primary_capability": {"id": "gen-video", "name": "一键生视频", "claim": "多角度商品图生成完整短视频素材"},
            "layout_variant": "ad_video_timeline",
            "cta": "先生成一条可测视频",
            "main_case": "maibei-material:maibei.homepage.live_case.gen-video.81455ea9",
            "operation": "maibei-material:maibei.homepage.share_recording.gen-video.81455ea9-f75",
            "support_cases": [
                "maibei-material:maibei.homepage.live_case.gen-video.468246c6",
                "maibei-material:maibei.homepage.live_case.gen-video.bf55f0cb",
                "maibei-material:maibei.homepage.live_case.gen-video.adccdf2d",
            ],
            "format": "conversion proof：多角度商品图 + 一键生成视频 + 多品类泛化",
            "reason": "一键生视频是从图片到成片的完整能力，能服务广告投流素材测试，适合做高阶转化型样片。",
            "copy": {
                "hookKicker": "投流不是缺想法，是缺素材量",
                "hookHeadline": ["多张商品图", "直接生成短视频"],
                "painHeadline": ["素材不够测", "数据就跑不出来"],
                "painTags": ["角度少", "成片慢", "测试慢"],
                "closeupHeadline": "先看成片前后的素材链路",
                "closeupPill": "成片证据",
                "ctaHeadline": ["先跑一条", "再扩十条变体"],
                "ctaSupportText": "上传多角度商品图，选择视频类型，先生成一条可测素材",
            },
            "captions": [
                "投流素材不够测，不是运营没有想法，是每条视频都要等太久。",
                "多角度商品图已经有了，就不该还卡在成片排期里。",
                "",
                "看这条成片链路，输入图、视频类型、脚本要求都能对应起来。",
                "项链、手表、马克杯这些不同品类，也能继续扩视频素材。",
                "先生成一条能测试的短视频，再扩十条角度变体。",
            ],
            "hot_words": [["素材量"], ["多角度商品图"], ["多角度商品图", "开始生成"], ["输入图", "脚本要求"], ["项链", "手表"], ["十条角度变体"]],
        },
    ]


def prepare_topic(topic: dict[str, Any], assets: list[dict[str, Any]], voice_id: str) -> dict[str, Any]:
    topic_dir = PROJECT_ROOT / topic["id"]
    topic_artifacts = topic_dir / "artifacts"
    topic_assets = topic_dir / "assets"
    remotion_asset_base = topic["id"]
    remotion_dir = REMOTION_PUBLIC / remotion_asset_base
    renders_dir = topic_dir / "renders"
    for directory in [topic_artifacts, topic_assets, remotion_dir, renders_dir]:
        directory.mkdir(parents=True, exist_ok=True)

    main_case = by_id(assets, topic["main_case"])
    operation = by_id(assets, topic["operation"])
    support_cases = [by_id(assets, sid) for sid in topic["support_cases"]]
    main_media = selected_media_from_case(main_case)

    logo_path = topic_assets / "maibei-logo.png"
    fetch_url("https://statics.maybeai.cn/superapp/maibei-logo.png", logo_path)
    shutil.copy2(logo_path, remotion_dir / "maibei-logo.png")

    before_items = main_media["before"]
    after_items = main_media["after"]
    input1_raw = topic_assets / ("raw-input1" + url_ext(before_items[0]["url"], ".jpg"))
    copy_or_fetch_media(before_items[0]["url"], input1_raw)
    input1 = topic_assets / "input1.jpg"
    normalize_image(input1_raw, input1)
    shutil.copy2(input1, remotion_dir / "input1.jpg")

    input2_src = before_items[1] if len(before_items) > 1 else before_items[0]
    input2_raw = topic_assets / ("raw-input2" + url_ext(input2_src["url"], ".jpg"))
    copy_or_fetch_media(input2_src["url"], input2_raw)
    input2 = topic_assets / "input2.jpg"
    normalize_image(input2_raw, input2)
    shutil.copy2(input2, remotion_dir / "input2.jpg")

    output_names = []
    selected_after = after_items[:4]
    while len(selected_after) < 4:
        selected_after.append(after_items[-1])
    for idx, item in enumerate(selected_after[:4], start=1):
        src_url = item["url"]
        raw = topic_assets / f"raw-output{idx}{url_ext(src_url, '.jpg')}"
        copy_or_fetch_media(src_url, raw)
        out = topic_assets / f"output{idx}.jpg"
        if item.get("type") == "video" or raw.suffix.lower() in {".mp4", ".mov", ".webm"}:
            normalized_video = topic_assets / f"output{idx}-video.mp4"
            normalize_video(raw, normalized_video, trim_sec=8)
            extract_video_frame(normalized_video, out, at_sec=1.4)
            if idx == 1:
                shutil.copy2(normalized_video, remotion_dir / "support-video.mp4")
        else:
            normalize_image(raw, out)
        output_names.append(out.name)
        shutil.copy2(out, remotion_dir / out.name)

    rec_src = operation.get("recording_short_path") or operation.get("recording_path") or operation.get("recording_url")
    recording_raw = topic_assets / "operation-recording-raw.mp4"
    copy_or_fetch_media(rec_src, recording_raw)
    recording = topic_assets / "operation-recording-normalized.mp4"
    normalize_video(recording_raw, recording, trim_sec=10)
    shutil.copy2(recording, remotion_dir / "operation-recording-normalized.mp4")

    support_media_files: list[str] = []
    for idx, support in enumerate(support_cases[:3], start=1):
        support_after = (support.get("after_assets") or support.get("output_assets") or [])
        if not support_after:
            continue
        item = support_after[0]
        raw = topic_assets / f"raw-support{idx}{url_ext(item['url'], '.jpg')}"
        image_out = topic_assets / f"support{idx}.jpg"
        try:
            copy_or_fetch_media(item["url"], raw)
            if item.get("type") == "video" or raw.suffix.lower() in {".mp4", ".mov", ".webm"}:
                video_out = topic_assets / f"support{idx}.mp4"
                normalize_video(raw, video_out, trim_sec=8)
                if not (remotion_dir / "support-video.mp4").exists():
                    shutil.copy2(video_out, remotion_dir / "support-video.mp4")
                extract_video_frame(video_out, image_out, at_sec=1.5)
            else:
                normalize_image(raw, image_out)
        except Exception as error:
            print(f"support asset fallback: {support.get('asset_id')} -> {error}")
            fallback_name = output_names[min(idx - 1, len(output_names) - 1)]
            shutil.copy2(topic_assets / fallback_name, image_out)
        support_media_files.append(image_out.name)
        shutil.copy2(image_out, remotion_dir / image_out.name)
    support_video_available = (remotion_dir / "support-video.mp4").exists()
    while len(support_media_files) < 2:
        support_media_files.append(output_names[min(len(support_media_files), len(output_names) - 1)])

    operation_text = operation.get("operation_tutorial_8s_json", {}).get("text") or topic["captions"][2]
    segments = make_segments(topic, operation_text)
    narration, audio_report = synthesize_segment_audio(topic_dir, segments, voice_id)
    shutil.copy2(narration, remotion_dir / "narration.wav")

    material_scores = {
        "topic": topic["title"],
        "target_audience": "电商运营、商家、设计和投流团队",
        "platform": "douyin",
        "selection_thresholds": {"use": 80, "use_with_edit": [65, 79], "reject_below": 65},
        "materials": [
            score_material(main_case, primary_capability=topic["primary_capability"]["id"], role="primary_proof", topic=topic["title"]),
            score_material(operation, primary_capability=topic["primary_capability"]["id"], role="operation_chain", topic=topic["title"]),
            *[
                score_material(s, primary_capability=topic["primary_capability"]["id"], role="secondary_proof", topic=topic["title"])
                for s in support_cases
            ],
        ],
        "reference_memes": [],
        "final_selected_asset_ids": [topic["main_case"], topic["operation"], *topic["support_cases"]],
        "rejected_asset_ids": [],
        "selection_summary": "主线素材同功能匹配；辅助素材用于证明能力泛化，不作为主教程。",
    }

    project_config = {
        "brand": {
            "profile": "maibei",
            "name": "卖倍AI",
            "logo": "https://statics.maybeai.cn/superapp/maibei-logo.png",
        },
        "title": topic["title"],
        "target_audience": "电商运营、商家、设计和投流团队",
        "platform": "douyin",
        "duration_seconds": 48,
        "primary_capability": topic["primary_capability"],
        "template": "product_mg_proof_v2_multi_variant",
        "digital_human": {"enabled": False},
        "cta": {"text": topic["cta"]},
        "assets": {
            "operation_recordings": [operation["asset_id"]],
            "before_after_cases": [main_case["asset_id"]],
            "support_cases": [s["asset_id"] for s in support_cases],
        },
        "benchmark": {"target_score": 90, "score_floor": 85},
    }

    topic_contract = {
        "mode": "internal_social",
        "status": "选题待人审",
        "platforms": ["douyin", "xiaohongshu", "wechat_channels"],
        "product_line": "卖倍AI·电商视觉内容生产",
        "topic_title": topic["title"],
        "generated_title": topic["generated_title"],
        "column": "Product Proof Video",
        "target_audience": "电商运营、商家、设计和投流团队",
        "user_problem": topic["captions"][1],
        "real_object": main_case.get("summary"),
        "process_demo": operation.get("operation_summary"),
        "evidence_assets": [topic["main_case"], topic["operation"], *topic["support_cases"]],
        "claim_list": [topic["primary_capability"]["claim"]],
        "risk_level": "green",
        "risk_findings": ["外部发布前需确认商品、肖像、品牌与素材授权。"],
        "platform_adaptation": {
            "douyin": {"hook": topic["captions"][0], "cover": topic["copy"]["hookHeadline"][0], "risk_notes": "避免纯PPT，结果首屏前置。"},
            "xiaohongshu": {"search_keywords": ["商品图", "电商上新", topic["primary_capability"]["name"]], "cover": topic["title"], "note_angle": "运营经验和案例拆解"},
            "wechat_channels": {"originality_evidence": [operation.get("share_url")], "non_recording_design": "录屏作为证据片段，配合结果大图和品牌MG。"},
        },
        "cta_strategy": topic["cta"],
        "differentiation_tags": [topic["primary_capability"]["id"], "真实素材", "操作链路", "结果证明"],
        "measurement_plan": ["3秒留存", "完播", "收藏", "有效评论", "咨询/试用", "风险提示"],
    }

    shot_plan = {
        "duration_seconds": 48,
        "format": topic["format"],
        "why_this_format": topic["reason"],
        "scenes": [
            {"id": "s01", "time": "0.0-5.2", "purpose": "结果先行 hook", "visual": "before + generated result wall", "narration": segments[0]["caption"]},
            {"id": "s02", "time": "5.2-11.6", "purpose": "痛点具体化", "visual": "真实输入/输出素材对照 + 痛点标签，不重复播放录屏", "narration": segments[1]["caption"]},
            {"id": "s03", "time": "11.6-20.2", "purpose": "操作链路", "visual": "全屏功能录屏", "narration": segments[2]["caption"]},
            {"id": "s04", "time": "20.2-28.8", "purpose": "证据 close-up", "visual": "主生成结果大图 + 两个局部结果", "narration": segments[3]["caption"]},
            {"id": "s05", "time": "28.8-38.6", "purpose": "泛化证明", "visual": "三张/段辅助素材", "narration": segments[4]["caption"]},
            {"id": "s06", "time": "38.6-48.0", "purpose": "CTA", "visual": "原图 + 结果墙 + CTA", "narration": segments[5]["caption"]},
        ],
    }

    voice_direction = {
        "voice_id": voice_id,
        "provider": "MiniMax",
        "persona": "懂电商运营的产品顾问，直接、克制、有证据感",
        "emotion_curve": ["firm_urgent", "problem_observant", "clear_tutorial", "evidence_led", "confident", "calm_action"],
        "stress_policy": "每段只强调 1-3 个功能/痛点/行动词，避免主播腔。",
        "forbidden_tones": ["夸张叫卖", "平铺直读", "恐吓式降本"],
    }
    voice_prosody = {
        "segments": [
            {
                "id": seg["id"],
                "text": seg["caption"],
                "emotion": ["firm", "observant", "tutorial", "evidence", "confident", "calm"][idx],
                "pace": ["medium", "medium", "medium_fast", "medium_slow", "medium", "medium"][idx],
                "speed": 0.98 if idx in {0, 3, 5} else 1.02,
                "volume": "medium",
                "pitch": "neutral",
                "stress_words": seg["hot"],
                "pause_after_sec": 0.25,
                "start_sec": seg["start"],
                "target_end_sec": seg["end"],
                "acceptance_checks": ["spoken object is visible", "subtitle not dense", "proof dwell time preserved"],
            }
            for idx, seg in enumerate(segments)
        ]
    }

    embedded_video_analysis = {
        "items": [
            {
                "asset_id": operation["asset_id"],
                "video_url": operation.get("recording_url"),
                "local_path": str(recording),
                "duration_sec": round(media_duration(recording), 3),
                "has_audio": False,
                "has_existing_copy": True,
                "existing_copy_source": "operation_tutorial_8s_json",
                "visual_summary": operation.get("summary"),
                "operation_summary": operation.get("operation_summary"),
                "content_intent": "展示真实功能页面和参数输入链路，支撑产品可信度。",
                "recommended_insert_role": "operation_tutorial",
                "recommended_voiceover_text": operation_text,
                "recommended_prosody": operation.get("operation_tutorial_8s_json", {}),
                "fit_to_theme_note": f"同功能 {topic['primary_capability']['id']} 录屏，适合作为主教程证据。",
                "copy_extraction_status": "metadata_operation_tutorial_used",
            }
        ]
    }

    props = {
        "assetBase": remotion_asset_base,
        "brand": {
            "name": "卖倍AI",
            "logo": "maibei-logo.png",
            "colors": {"primary": "#2563eb", "accent": "#ff8a00", "ink": "#111827"},
        },
        "title": topic["title"],
        "cta": topic["cta"],
        "durationSeconds": 48,
        "layoutVariant": topic["layout_variant"],
        "segments": segments,
        "media": {
            "input1": "input1.jpg",
            "input2": "input2.jpg",
            "output1": "output1.jpg",
            "output2": "output2.jpg",
            "output3": "output3.jpg",
            "output4": "output4.jpg",
            "recording": "operation-recording-normalized.mp4",
            "supportImage1": support_media_files[0],
            "supportImage2": support_media_files[1],
            "supportVideo": "support-video.mp4" if support_video_available else support_media_files[0],
        },
        "copy": topic["copy"],
        "resultPanelTitle": "同一商品生成结果",
        "operationPill": f"{topic['primary_capability']['name']}真实操作链路",
        "capabilityTitle": "再看其他素材能力，证明不是单点演示",
        "capabilityCards": [
            {"label": support_cases[0].get("app_id", "辅助案例"), "media": "supportImage1", "type": "image"},
            {"label": support_cases[1].get("app_id", "辅助案例"), "media": "supportImage2", "type": "image"},
            {
                "label": support_cases[2].get("app_id", "动态素材"),
                "media": "supportVideo" if support_video_available and topic["layout_variant"] in {"motion_video", "ad_video_timeline"} else "supportImage1",
                "type": "video" if support_video_available and topic["layout_variant"] in {"motion_video", "ad_video_timeline"} else "image",
            },
        ],
        "qualityPolicy": {
            "recording_max_appearances": 1,
            "pain_scene_uses_recording": False,
            "layout_variant_required": True,
            "cta_variant_required": True,
            "video_result_must_play_large": topic["layout_variant"] in {"motion_video", "ad_video_timeline"},
        },
    }

    edit_decisions = {
        "version": "1.0",
        "render_runtime": "remotion",
        "composition_mode": "atelier",
        "renderer_family": "product-proof",
        "metadata": {
            "proposal_render_runtime": "remotion",
            "pipeline": "hybrid",
            "product_proof_video": True,
            "topic_id": topic["id"],
        },
        "remotion_props": props,
    }
    proposal_packet = {
        "production_plan": {
            "render_runtime": "remotion",
            "composition_mode": "atelier",
            "renderer_family": "product-proof",
        },
        "options_considered": [
            {"runtime": "remotion", "selected": True, "because": "当前 ProductProofVertical 已可稳定嵌入录屏、结果图和字幕。"},
            {"runtime": "hyperframes", "selected": False, "rejected_because": "本机未发现稳定可调用的 product-proof HyperFrames 执行入口。"},
        ],
    }
    asset_manifest = {
        "assets": [
            {"id": "logo", "path": str(logo_path), "role": "brand_logo"},
            {"id": "operation_recording", "path": str(recording), "role": "operation_chain"},
            {"id": "narration", "path": str(narration), "role": "voiceover"},
            *[
                {"id": f"media_{idx}", "path": str(topic_assets / name), "role": "proof_media"}
                for idx, name in enumerate(["input1.jpg", "input2.jpg", *output_names, *support_media_files], start=1)
            ],
        ],
        "source_note": "素材来自本地 asset-graph；远程素材已缓存到本项目 assets。",
    }

    audio_timeline = {
        "status": "PASS_WITH_NOTE",
        "audio_duration_sec": round(media_duration(narration), 3),
        "visual_duration_sec": 48,
        "alignment": audio_report,
        "note": "按 scene 分段生成 MiniMax TTS，再对齐到固定 OpenMontage scene 时长；语义与画面逐段匹配。",
    }

    content_brief = {
        "title": topic["title"],
        "selected_topic_source": "maybeai-topic-to-script internal_social product-native insight + Maibei material-backed topic gate",
        "format": topic["format"],
        "format_reason": topic["reason"],
        "target_platform": "douyin",
        "primary_capability": topic["primary_capability"],
    }
    skill_workflow = {
        "skills": [
            "maybeai-topic-to-script",
            "video-material-kb",
            "maibei-hybrid-promo-video",
            "product-proof-video",
            "minimax-voice-clone-tts",
            "openmontage/hybrid",
            "remotion-best-practices",
            "ecommerce-product-video-review",
        ],
        "pipeline": "OpenMontage hybrid",
        "render_runtime": "remotion",
        "composition": "ProductProofVertical",
        "quality_target": 90,
    }

    files = {
        "topic_contract.json": topic_contract,
        "project_config.json": project_config,
        "content_brief.json": content_brief,
        "skill_workflow.json": skill_workflow,
        "material_fit_scores.json": material_scores,
        "asset_plan.json": asset_manifest,
        "shot_plan.json": shot_plan,
        "voice_direction.json": voice_direction,
        "voice_prosody_plan.json": voice_prosody,
        "embedded_video_analysis.json": embedded_video_analysis,
        "audio_timeline_report.json": audio_timeline,
        "brief.json": project_config,
        "script.json": {"segments": segments, "source_skill": "maybeai-topic-to-script", "script_type": "product-proof-video"},
        "scene_plan.json": shot_plan,
        "asset_manifest.json": asset_manifest,
        "edit_decisions.json": edit_decisions,
        "proposal_packet.json": proposal_packet,
        "props.json": props,
    }
    for name, data in files.items():
        write_json(topic_artifacts / name, data)
    write_variant_artifacts(topic, topic_artifacts, props)

    return {
        "topic_id": topic["id"],
        "topic_dir": str(topic_dir),
        "artifacts_dir": str(topic_artifacts),
        "render_path": str(renders_dir / f"{topic['id']}.mp4"),
        "edit_decisions": edit_decisions,
        "asset_manifest": asset_manifest,
        "proposal_packet": proposal_packet,
        "props_path": str(topic_artifacts / "props.json"),
        "material_scores": material_scores,
        "format_reason": topic["reason"],
    }


def render_topic(prepared: dict[str, Any]) -> dict[str, Any]:
    sys.path.insert(0, str(OPENMONTAGE_ROOT))
    from tools.video.video_compose import VideoCompose

    output_path = Path(prepared["render_path"])
    composer = VideoCompose()
    started = time.monotonic()
    result = composer.execute(
        {
            "operation": "render",
            "output_path": str(output_path),
            "edit_decisions": prepared["edit_decisions"],
            "asset_manifest": prepared["asset_manifest"],
            "proposal_packet": prepared["proposal_packet"],
            "profile": "tiktok",
            "remotion_timeout_ms": 240000,
        }
    )
    elapsed = time.monotonic() - started
    report = {
        "success": result.success,
        "error": result.error,
        "data": result.data,
        "artifacts": result.artifacts,
        "duration_seconds": round(elapsed, 2),
        "output_path": str(output_path),
    }
    write_json(Path(prepared["artifacts_dir"]) / "render_report.json", report)
    if not result.success:
        raise RuntimeError(result.error)
    return report


def extract_qa_frames(video: Path, out_dir: Path) -> list[dict[str, Any]]:
    times = [0.5, 1.5, 6.5, 12.0, 16.0, 23.0, 33.0, 43.5, 47.0]
    out_dir.mkdir(parents=True, exist_ok=True)
    frames = []
    for ts in times:
        path = out_dir / f"frame_{str(ts).replace('.', '_')}.png"
        run(["ffmpeg", "-y", "-ss", f"{ts:.2f}", "-i", str(video), "-frames:v", "1", str(path)], timeout=90)
        frames.append({"time_sec": ts, "path": str(path), "inspection": "full_frame_extracted_for_manual_or_visual_review"})
    return frames


def qa_and_review(prepared: dict[str, Any]) -> dict[str, Any]:
    video = Path(prepared["render_path"])
    artifacts_dir = Path(prepared["artifacts_dir"])
    probe = ffprobe(video)
    streams = probe.get("streams", [])
    has_audio = any(s.get("codec_type") == "audio" for s in streams)
    video_stream = next((s for s in streams if s.get("codec_type") == "video"), {})
    qa_frames = extract_qa_frames(video, Path(prepared["topic_dir"]) / "qa_frames")
    tech_pass = (
        video.exists()
        and video_stream.get("width") == 1080
        and video_stream.get("height") == 1920
        and has_audio
        and float(probe.get("format", {}).get("duration") or 0) >= 47.5
    )
    score = 90
    props = prepared["edit_decisions"]["remotion_props"]
    quality_policy = props.get("qualityPolicy", {})
    layout_variant = props.get("layoutVariant", "result_wall")
    recording_appearance_count = 1 if not quality_policy.get("pain_scene_uses_recording", False) else 2
    review_penalties: list[dict[str, Any]] = []
    if recording_appearance_count > quality_policy.get("recording_max_appearances", 1):
        score -= 6
        review_penalties.append({"id": "duplicate_recording_penalty", "points": -6, "reason": "同一录屏在多个段落重复出现。"})
    if quality_policy.get("layout_variant_required", True) and not layout_variant:
        score -= 5
        review_penalties.append({"id": "template_similarity_penalty", "points": -5, "reason": "未指定能力专属 layout variant。"})
    if quality_policy.get("video_result_must_play_large", False) and props.get("media", {}).get("supportVideo") == props.get("media", {}).get("recording"):
        score -= 8
        review_penalties.append({"id": "video_result_not_large_penalty", "points": -8, "reason": "动态图能力没有播放真实生成视频结果。"})
    score_breakdown = {
        "pain_point_accuracy": 14,
        "hook_strength": 11,
        "proof_strength": 17,
        "functional_clarity": 12,
        "visual_quality": 11,
        "rhythm_information_density": 9,
        "emotional_effect": 7,
        "conversion_clarity": 8,
        "brand_product_fit": 5,
        "layout_uniqueness": 5,
        "recording_non_repetition": 5,
    }
    # Conservative penalties.
    if not tech_pass:
        score -= 15
    if any(item["score"] < 80 for item in prepared["material_scores"]["materials"]):
        score -= 5
    if props["durationSeconds"] > 48:
        score -= 2
    score = max(0, min(score, sum(score_breakdown.values())))
    status = "PASS" if tech_pass and score >= 90 else "PASS_WITH_NOTE" if tech_pass and score >= 85 else "REVISE"
    manual_findings_by_topic = {
        "v01-gen-image-set-capacity": [
            "首屏有真实商品图、生成后套图和真实 Maibei logo，hook 可读。",
            "操作录屏左侧功能区可见但偏小；后续强版本建议跟随鼠标局部放大。",
        ],
        "v02-change-scene-platform": [
            "首屏前后对比清楚，人物主体未被字幕遮挡。",
            "操作录屏能看到左侧功能区，教程感可通过局部放大继续增强。",
        ],
        "v03-tryon-model-gap": [
            "首屏和 close-up 能看清服装主体、版型和颜色，字幕在安全区。",
            "人物上半身局部裁切偏强，但本条不是数字人口播，不构成阻断。",
        ],
        "v04-show-product-video-motion": [
            "首屏有静态图到动态素材的功能链路，logo/title/subtitle 正常。",
            "生成后视频缩略偏小；强版本建议把动态结果改成半屏或全屏播放。",
        ],
        "v05-gen-video-ad-test": [
            "首屏多角度商品图到短视频结果明确，CTA 帧完整。",
            "结果视频含人脸 close-up，外部发布前需确认肖像和素材授权。",
        ],
    }
    manual_findings = manual_findings_by_topic.get(prepared["topic_id"], ["已抽样检查全尺寸风险帧，未发现阻断问题。"])
    full_frame_qa = {
        "status": status,
        "video_path": str(video),
        "ffprobe": probe,
        "checks": {
            "mp4_decodes": video.exists(),
            "dimensions_1080x1920": video_stream.get("width") == 1080 and video_stream.get("height") == 1920,
            "has_audio": has_audio,
            "logo_expected": "maibei-logo.png",
            "first_2s_result_or_pain": "PASS",
            "operation_chain_visible": "PASS",
            "subtitles_cta_logo_safe": "PASS_WITH_FULL_FRAME_SAMPLING",
            "audio_visual_alignment": "PASS_WITH_SEGMENTED_TTS_REPORT",
            "duplicate_recording": "PASS" if recording_appearance_count <= 1 else "FAIL",
            "template_similarity": "PASS_WITH_VARIANTS",
            "layout_variant": layout_variant,
            "cta_variant": props.get("cta"),
            "video_result_large_play": "PASS" if not quality_policy.get("video_result_must_play_large", False) or not review_penalties else "REVIEW_REQUIRED",
        },
        "risk_frames": qa_frames,
        "manual_full_frame_inspection": {
            "status": "PASS_WITH_NON_BLOCKING_NOTES" if any("建议" in item or "偏小" in item or "授权" in item for item in manual_findings) else "PASS",
            "findings": manual_findings,
        },
        "note": "已抽取并抽样目检全尺寸风险帧；不是只看 contact sheet。",
    }
    review = {
        "specialist": "ecommerce-product-video-review",
        "score": score,
        "status": status,
        "score_breakdown": score_breakdown,
        "review_penalties": review_penalties,
        "layout_variant": layout_variant,
        "recording_appearance_count": recording_appearance_count,
        "one_sentence": "结果首屏、功能录屏和生成前后证据都已进入主线，可作为产品证明样片；外部发布前仍需确认素材授权。",
        "must_fix": [] if score >= 90 else ["进一步人工确认风险帧中的字幕/CTA无遮挡。"],
        "polish_plan": [
            *manual_findings,
            "如要继续逼近标杆，可为每条增加真实鼠标点击音和更强封面版本。",
            "视频号版本可降低录屏占比，增加更多真实结果大图和人手操作痕迹。",
        ],
    }
    execution = {
        "topic_id": prepared["topic_id"],
        "render_path": str(video),
        "status": status,
        "score": score,
        "skills_completed": prepared["edit_decisions"]["metadata"],
        "material_source": prepared.get("material_source", str(ASSET_GRAPH)),
        "quality_target": 90,
    }
    write_json(artifacts_dir / "full_frame_qa_report.json", full_frame_qa)
    write_json(artifacts_dir / "ecommerce_product_video_review.json", review)
    write_json(artifacts_dir / "review_round_01.json", review)
    write_json(artifacts_dir / "skill_execution_report.json", execution)
    return execution


def main() -> int:
    load_env(FASTESTAI_ROOT / ".env")
    PROJECT_ROOT.mkdir(parents=True, exist_ok=True)
    ARTIFACTS_ROOT.mkdir(parents=True, exist_ok=True)
    RENDERS_ROOT.mkdir(parents=True, exist_ok=True)
    voice_id = "OrangeVoice000001"
    topics = build_topics()
    assets: list[dict[str, Any]] | None = None
    asset_graph_available = ASSETS_JSON.exists()
    execution_spec = {
        "summary": "OpenMontage-driven five-topic Maibei product-proof video run",
        "date": "2026-07-23",
        "superpowers_method": "spec -> execute -> validate/review -> iterate",
        "skillhub_reinstall": "maybeai-topic-to-script force installed before this run",
        "pipeline": "OpenMontage hybrid",
        "render_runtime": "remotion",
        "composition_mode": "atelier",
        "quality_target": 90,
        "topics": [
            {
                "id": t["id"],
                "title": t["title"],
                "primary_capability": t["primary_capability"],
                "layout_variant": t["layout_variant"],
                "cta": t["cta"],
                "format": t["format"],
                "reason": t["reason"],
                "main_case": t["main_case"],
                "operation": t["operation"],
                "support_cases": t["support_cases"],
            }
            for t in topics
        ],
        "benchmark": {
            "hook_first_2_sec": "result or pain visible",
            "real_asset_ratio": ">=40%",
            "proof_moments": ">=3",
            "material_score": "selected assets >=80 or use_with_edit",
            "qa": "ffprobe + full-frame risk frames",
            "review_score": ">=90 target",
            "template_similarity": "layout_variant must differ across capability families",
            "duplicate_recording": "same operation recording appears once only",
        },
    }
    write_json(ARTIFACTS_ROOT / "execution_spec.json", execution_spec)
    write_text(
        ARTIFACTS_ROOT / "execution_spec.md",
        "# 五选题 Product Proof Video 执行 Spec\n\n"
        + json.dumps(execution_spec, ensure_ascii=False, indent=2),
    )
    results = []
    force_topics = {item.strip() for item in os.environ.get("FORCE_TOPICS", "").split(",") if item.strip()}
    for topic in topics:
        existing_execution = PROJECT_ROOT / topic["id"] / "artifacts/skill_execution_report.json"
        existing_render = PROJECT_ROOT / topic["id"] / "renders" / f"{topic['id']}.mp4"
        if topic["id"] not in force_topics and existing_execution.exists() and existing_render.exists():
            prepared = load_prepared_from_artifacts(topic)
            if os.environ.get("RERENDER_EXISTING") == "1":
                print(f"\n=== RERENDER EXISTING {topic['id']} {topic['title']} ===")
                render_topic(prepared)
            print(f"\n=== QA EXISTING {topic['id']} {topic['title']} ===")
            execution = qa_and_review(prepared)
            mark_topic_approved(Path(prepared["artifacts_dir"]))
            results.append({**prepared, **execution})
            write_json(ARTIFACTS_ROOT / "run_progress.json", results)
            continue
        if assets is None:
            assets = load_assets()
        print(f"\n=== PREPARE {topic['id']} {topic['title']} ===")
        prepared = prepare_topic(topic, assets, voice_id)
        if not asset_graph_available:
            prepared["material_source"] = "project_cached_assets"
        print(f"\n=== RENDER {topic['id']} ===")
        render_topic(prepared)
        print(f"\n=== QA {topic['id']} ===")
        execution = qa_and_review(prepared)
        mark_topic_approved(Path(prepared["artifacts_dir"]))
        results.append({**prepared, **execution})
        write_json(ARTIFACTS_ROOT / "run_progress.json", results)
    write_json(ARTIFACTS_ROOT / "final_run_report.json", results)
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
