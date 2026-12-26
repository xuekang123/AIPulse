"""正文抓取的兜底逻辑测试：验证页识别 + RSS 全文兜底（全部离线，不发真实请求）。

为什么要有：虎嗅等站点对脚本返回阿里云 WAF 滑块页，过去会被含糊地写成「可能由 JS 渲染」，
用户看到的是空白译文区。这里锁住两个行为：
1. 验证页能被认出来，不再误报成「JS 渲染」；
2. 页面拿不到正文时，能从该站 RSS 的 <description> 里取回真实段落，并标注来源。
"""

from app.services.content import content_extraction_service, feed_body_fallback_service


_HUXIU_CHALLENGE_HTML = """<!DOCTYPE html><html><head><title></title>
<script src="https://aliyun_waf_aa.com/aa.js"></script></head>
<body><div id="captcha">滑动验证页面</div></body></html>"""

_NORMAL_HTML = """<html><head><title>OpenAI ships new model</title></head><body>
<article><p>OpenAI today released a new model family for developers.</p></article></body></html>"""

_FEED_XML = """<?xml version="1.0" encoding="utf-8"?><rss version="2.0"><channel>
<item>
  <title>带着三个AI搭子</title>
  <link>https://www.huxiu.com/article/4917192.html</link>
  <description><![CDATA[<div><p>本文来自微信公众号：某某实验室，作者：张三</p>
  <p>他在一块 GPU 上让大模型学会自我进化，整个流程只用了三个智能体分工协作，本文复盘了方法与踩坑。</p>
  <p>实验的第一步是把任务拆成可验证的单元，再让模型自己提出改进方案并打分，只有分数提升的改动才会被保留。</p>
  <p>第二步是把训练日志压缩成结构化反馈喂回给负责改代码的智能体，避免它重复犯同一个错误，也让每一轮迭代都能追溯原因。</p>
  <p>第三步由评审智能体做交叉检查，剔除只是记住了测试用例的伪改进。作者认为这套流程在单卡环境下依然成立，成本主要花在采样与重跑上。</p>
  </div>]]></description>
</item>
<item>
  <title>另一篇</title>
  <link>https://www.huxiu.com/article/4917193.html</link>
  <description><![CDATA[<p>另一篇的正文内容，和上面那篇完全不是一回事，用来验证按链接匹配而不是取第一条。</p>]]></description>
</item>
</channel></rss>"""


def test_challenge_page_is_detected() -> None:
    assert content_extraction_service._is_challenge_page(_HUXIU_CHALLENGE_HTML) is True
    assert content_extraction_service._is_challenge_page(_NORMAL_HTML) is False


def test_feed_body_matches_item_by_url(monkeypatch) -> None:
    monkeypatch.setattr(feed_body_fallback_service, "_load_feed", lambda url: _FEED_XML)
    text, note = feed_body_fallback_service.find_feed_body(
        "虎嗅（AI 过滤）", "https://www.huxiu.com/article/4917192.html?f=rss"
    )
    assert "三个智能体" in text
    assert "另一篇" not in text
    assert "RSS 全文" in note


def test_feed_body_missing_item_is_honest(monkeypatch) -> None:
    monkeypatch.setattr(feed_body_fallback_service, "_load_feed", lambda url: _FEED_XML)
    text, note = feed_body_fallback_service.find_feed_body(
        "虎嗅（AI 过滤）", "https://www.huxiu.com/article/9999999.html"
    )
    assert text == ""
    assert "找不到" in note


def test_unknown_source_has_no_feed_fallback() -> None:
    text, note = feed_body_fallback_service.find_feed_body("不存在的源", "https://example.com/a")
    assert text == ""
    assert "不在 RSS 目录" in note
