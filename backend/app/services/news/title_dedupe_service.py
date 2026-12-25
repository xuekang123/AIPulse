"""标题去重：识别「同一件事被多家媒体各写一遍」。

首页月度榜和日报要点都会被重复报道撑爆（实测同一份 DeepMind 基准测试在三个源各出现一次，
标题只差几个词）。这里用两套指纹：
- 拉丁词：按单词切分后做 Jaccard，英文标题改写/换词也能对上；
- 中日韩文字：去符号后取连续 3 字片段做 Jaccard。
任一指纹超过阈值即视为同一事件，只保留排序更靠前的那条——不合并内容、不改写标题。
"""

import re

from app.domain.models.news_article import NewsArticle

WORD_THRESHOLD = 0.5
CJK_THRESHOLD = 0.42

_WORD_PATTERN = re.compile(r"[a-z0-9]+")
# 这些词在标题里几乎不携带信息，留着会把不相关标题判成相似
_STOPWORDS = {
    "a", "an", "the", "of", "to", "in", "on", "for", "and", "or", "is", "are", "was",
    "be", "with", "as", "at", "by", "from", "that", "this", "its", "it", "how", "why",
}


def title_features(title: str) -> tuple[set[str], set[str]]:
    """返回（拉丁词集合, CJK 三字片段集合）。"""
    lowered = title.lower()
    words = {word for word in _WORD_PATTERN.findall(lowered) if len(word) > 1 and word not in _STOPWORDS}
    cjk = "".join(char for char in lowered if "\u4e00" <= char <= "\u9fff")
    chars = {cjk[index : index + 3] for index in range(len(cjk) - 2)} if len(cjk) >= 3 else set()
    return words, chars


def _jaccard(left: set[str], right: set[str]) -> float:
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def article_features(article: NewsArticle) -> tuple[set[str], set[str]]:
    """标题 + 中文摘要一起取指纹：中文摘要里的公司、产品、数字跨语种也能对上。"""
    words, chars = title_features(article.title)
    summary_words, summary_chars = title_features(article.ai_summary or "")
    return words | summary_words, chars | summary_chars


def is_duplicate(
    features: tuple[set[str], set[str]],
    kept: list[tuple[set[str], set[str]]],
    word_threshold: float = WORD_THRESHOLD,
    cjk_threshold: float = CJK_THRESHOLD,
) -> bool:
    words, chars = features
    for other_words, other_chars in kept:
        if _jaccard(words, other_words) >= word_threshold:
            return True
        if _jaccard(chars, other_chars) >= cjk_threshold:
            return True
    return False


def pick_unique_articles(articles: list[NewsArticle], limit: int) -> list[NewsArticle]:
    """按传入顺序保序去重，凑满 limit 条即停。"""
    picked: list[NewsArticle] = []
    kept: list[tuple[set[str], set[str]]] = []
    for article in articles:
        features = article_features(article)
        if is_duplicate(features, kept):
            continue
        kept.append(features)
        picked.append(article)
        if len(picked) >= limit:
            break
    return picked
