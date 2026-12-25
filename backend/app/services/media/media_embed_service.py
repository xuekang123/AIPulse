"""音视频识别与内嵌地址：把「网页 / 视频 / 播客」区分开，详情页右栏才知道该内嵌什么。

转写能力边界（重要，不要在界面上含糊）：本项目没有 YouTube / B 站的字幕接口凭据，
当前网络下 YouTube 页面也不可达，所以**不承诺自动生成对话转写**。这里只负责给出
可内嵌的播放器地址与明确的能力说明；能拿到正文/简介时，摘要与翻译会照常做。
"""

import re
from dataclasses import dataclass, field
from urllib.parse import parse_qs, urlparse

from app.services.media.frame_policy_probe import probe_frame_policy

_YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "www.youtu.be"}
_BILIBILI_HOSTS = {"bilibili.com", "www.bilibili.com", "m.bilibili.com", "b23.tv"}
_SPOTIFY_HOSTS = {"open.spotify.com"}
_APPLE_PODCAST_HOSTS = {"podcasts.apple.com"}
_XIAOYUZHOU_HOSTS = {"www.xiaoyuzhoufm.com", "xiaoyuzhoufm.com"}
_GITHUB_HOSTS = {"github.com", "www.github.com"}

_YT_ID = re.compile(r"^[A-Za-z0-9_-]{6,20}$")
_BV_ID = re.compile(r"(BV[A-Za-z0-9]{8,12})")


@dataclass
class MediaInfo:
    kind: str = "web"  # web | video | podcast | github
    provider: str = ""
    embed_url: str = ""
    can_embed: bool | None = None  # None = 未知，交给前端试内嵌后降级
    note: str = ""
    transcript_supported: bool = False
    transcript_note: str = ""
    extra: dict = field(default_factory=dict)


def _host(url: str) -> str:
    try:
        return (urlparse(url).hostname or "").lower()
    except ValueError:
        return ""


def detect_media(url: str) -> MediaInfo:
    host = _host(url)
    parsed = urlparse(url)

    if host in _YOUTUBE_HOSTS:
        video_id = ""
        if host.endswith("youtu.be"):
            video_id = parsed.path.lstrip("/").split("/")[0]
        else:
            video_id = (parse_qs(parsed.query).get("v") or [""])[0]
            if not video_id and parsed.path.startswith("/shorts/"):
                video_id = parsed.path.split("/")[2] if len(parsed.path.split("/")) > 2 else ""
        if _YT_ID.match(video_id or ""):
            return MediaInfo(
                kind="video",
                provider="YouTube",
                embed_url=f"https://www.youtube.com/embed/{video_id}",
                can_embed=True,
                note="YouTube 官方播放器内嵌",
                transcript_supported=False,
                transcript_note="YouTube 需要字幕接口凭据，当前未接入；此网络下页面也不可达，无法自动转写",
                extra={"video_id": video_id},
            )
        return MediaInfo(
            kind="video",
            provider="YouTube",
            can_embed=False,
            note="未能解析视频 ID，只能跳转原站观看",
            transcript_note="缺少视频 ID，无法定位字幕",
        )

    if host in _BILIBILI_HOSTS:
        bv = _BV_ID.search(parsed.path + parsed.query)
        bv_id = bv.group(1) if bv else ""
        if bv_id:
            return MediaInfo(
                kind="video",
                provider="哔哩哔哩",
                embed_url=f"https://player.bilibili.com/player.html?bvid={bv_id}&high_quality=1",
                can_embed=True,
                note="B 站官方播放器内嵌",
                transcript_supported=True,
                transcript_note="B 站有公开字幕接口，但需要视频本身带字幕；未带字幕的视频无法转写",
                extra={"bvid": bv_id},
            )
        return MediaInfo(kind="video", provider="哔哩哔哩", can_embed=False, note="未能解析 BV 号")

    if host in _SPOTIFY_HOSTS:
        match = re.search(r"/(episode|show)/([A-Za-z0-9]+)", parsed.path)
        embed = f"https://open.spotify.com/embed/{match.group(1)}/{match.group(2)}" if match else ""
        return MediaInfo(
            kind="podcast",
            provider="Spotify",
            embed_url=embed,
            can_embed=bool(embed),
            note="Spotify 官方播放器内嵌（若地区受限会显示登录墙）",
            transcript_note="Spotify 不对外提供逐字稿接口，无法自动生成对话翻译",
        )

    if host in _APPLE_PODCAST_HOSTS:
        return MediaInfo(
            kind="podcast",
            provider="Apple Podcasts",
            can_embed=False,
            note="Apple Podcasts 禁止第三方内嵌，只能跳转收听",
            transcript_note="Apple Podcasts 的逐字稿不对外开放，无法自动生成对话翻译",
        )

    if host in _XIAOYUZHOU_HOSTS:
        return MediaInfo(
            kind="podcast",
            provider="小宇宙",
            can_embed=False,
            note="小宇宙未提供网页内嵌播放器",
            transcript_note="小宇宙不提供公开逐字稿接口，无法自动生成对话翻译",
        )

    if host in _GITHUB_HOSTS:
        return MediaInfo(
            kind="github",
            provider="GitHub",
            can_embed=False,
            note="GitHub 禁止 iframe 内嵌，仓库信息已在站内单独展示",
            transcript_note="",
        )

    # 未知站点：读一次响应头判断是否声明禁止内嵌（X-Frame-Options / CSP frame-ancestors）。
    # 结论按 host 缓存 6 小时，探测失败返回 None，仍由前端「先试内嵌、超时降级」兜底。
    verdict = probe_frame_policy(url, host)
    if verdict is False:
        return MediaInfo(
            kind="web",
            provider=host,
            embed_url=url,
            can_embed=False,
            note=f"{host} 通过 X-Frame-Options 或 CSP frame-ancestors 拒绝了第三方内嵌",
        )
    return MediaInfo(kind="web", provider=host, embed_url=url, can_embed=verdict, note="")


def detect_media_offline(url: str) -> MediaInfo:
    """只按 URL 判断媒体类型，**不出网**。

    为什么需要它：`detect_media` 遇到未知站点会探一次响应头（1~5 秒），
    详情页首屏只是要显示「这是网页 / 视频 / GitHub」，不能为了一句说明卡住标题。
    首屏用这个版本（can_embed=None 表示未知，前端先试内嵌再降级），
    后续 source 阶段再用 `detect_media` 拿到探测结论替换。
    """
    offline = detect_media
    host = _host(url)
    # 已知平台（YouTube / B 站 / Spotify / Apple / 小宇宙 / GitHub）都是纯本地规则，直接复用
    if (
        host in _YOUTUBE_HOSTS
        or host in _BILIBILI_HOSTS
        or host in _SPOTIFY_HOSTS
        or host in _APPLE_PODCAST_HOSTS
        or host in _XIAOYUZHOU_HOSTS
        or host in _GITHUB_HOSTS
    ):
        return offline(url)
    return MediaInfo(kind="web", provider=host, embed_url=url, can_embed=None, note="")
