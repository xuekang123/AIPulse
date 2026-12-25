"""媒体内嵌能力的输出映射：把领域层的 MediaInfo 收敛成前端可直接渲染的字段。

单独抽出来是因为「原文窗口」这一块在多个阶段都要用：首屏 overview 给一次，
解析出发布方真实地址后 source 阶段又给一次（host 变了，能内嵌与否也可能变），
两处必须是同一套字段，否则前端得写两套判断。
"""

from app.services.media.media_embed_service import MediaInfo


def to_media_payload(media: MediaInfo) -> dict:
    return {
        "kind": media.kind,
        "provider": media.provider,
        "embed_url": media.embed_url,
        "can_embed": media.can_embed,
        "note": media.note,
        "transcript_supported": media.transcript_supported,
        "transcript_note": media.transcript_note,
    }
