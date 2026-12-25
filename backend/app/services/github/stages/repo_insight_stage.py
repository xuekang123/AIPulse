"""项目解读阶段：用模型回答「这个项目做了什么、用了什么技术、会影响谁」。

输入按可靠性排序：仓库元信息（事实）→ README 原文（作者自述）→ 热门 Issue（社区真实关注点）。
输出被拆成多个模块直接可用的字段（一句话定位、技术栈、架构、上手步骤、热门 Issue 中文注解），
前端不用再二次加工。

降级规则与文章解读一致：模型不可用时只做抽取（描述原文、README 里出现的技术名、安装命令、
Issue 标题与评论数），并在 `note` 里说明「这不是 AI 解读」，绝不拿模板句冒充分析。
"""

import hashlib
from datetime import datetime, timezone

from app.core.logging_config import get_logger
from app.domain.registry.repo_tech_catalog import detect_tech_mentions, extract_quick_start
from app.repositories.github_repo_cache_repository import (
    CACHE_KIND_INSIGHT,
    clear_repo_cache,
    load_repo_cache,
    save_repo_cache,
)
from app.services.github.stages.repo_issues_stage import build_repo_issues
from app.services.github.stages.repo_overview_stage import build_repo_overview
from app.services.github.stages.repo_readme_stage import build_repo_readme
from app.tools.llm_completion_tool import (
    active_model_label,
    chat_completion,
    last_completion_error,
    parse_json_block,
    resolve_llm_status,
)

logger = get_logger(__name__)

REPO_INSIGHT_SYSTEM_PROMPT = (
    "你是资深开源项目分析师，为中文读者快速讲清一个 GitHub 项目。硬规则："
    "只依据给出的仓库元信息、README 原文与 Issue 标题，不引入外部事实，不臆测商业化与市值；"
    "README 没写的技术不要凭空补，宁可在对应字段里写「README 未提及」；"
    "不要复述 README 的营销口号，用工程师能验证的说法。"
    "输出严格 JSON（除代码块外不要解释），字段："
    "one_liner（20~40 字一句话定位，说清它是什么、给谁用）、"
    "what_it_does（120~220 字：它到底做了什么，输入到输出是什么）、"
    "problem_solved（60~120 字：替代了什么做法、解决了什么痛）、"
    "tech_stack（3~8 个对象数组，每个 {name, role}，role 用 8~16 字说明它在这一项目里干什么；"
    "只列语言、框架、库、运行时、数据库与基础设施工具，README 的功能特性、模块名、规则条数都不算技术栈）、"
    "architecture_zh（60~140 字：模块划分与关键流程，只能基于 README 描述）、"
    "impact_zh（60~140 字：影响范围 —— 谁会用它、在生态里处于什么位置）、"
    "who_should_use（2~4 条，每条不超过 30 字）、"
    "quick_start（2~5 条可执行步骤，尽量沿用 README 的命令原文）、"
    "risks（1~4 条：上手门槛、维护状态、依赖风险等，仅基于可得信息）、"
    "keywords（4~8 个中文/英文关键词）、"
    "issues_focus（最多 4 个对象数组，每个 {title, why}，why 用 15~40 字说明这个 Issue 反映了什么问题）、"
    "maturity_level（只能是 实验性 / 可用 / 成熟 三者之一）与 maturity_reason（20~40 字）。"
)


def _basis_key(overview: dict, readme: dict, issues: dict) -> str:
    """解读的输入指纹：README 变了、Issue 换了、仓库有新推送，就该重算。"""
    material = "|".join(
        [
            str(overview.get("pushed_at") or ""),
            str(overview.get("stars") or 0),
            str(readme.get("char_count") or 0),
            (readme.get("text") or "")[:6000],
            "::".join(item.get("title", "") for item in issues.get("items") or []),
        ]
    )
    return hashlib.sha1(material.encode("utf-8")).hexdigest()


def _rule_insight(overview: dict, readme: dict, issues: dict) -> dict:
    """没有模型时的结构化抽取：只报「README 里出现了什么」，不做判断。"""
    text = readme.get("text") or ""
    commands = extract_quick_start(text)
    items = issues.get("items") or []
    return {
        "mode": "rule",
        "model": "rule-based",
        "one_liner": (overview.get("description") or "作者没有写简介")[:80],
        "what_it_does": "",
        "problem_solved": "",
        "tech_stack": detect_tech_mentions(text, limit=10),
        "architecture_zh": "",
        "impact_zh": "",
        "who_should_use": [],
        "quick_start": commands,
        "risks": [],
        "keywords": [topic for topic in (overview.get("topics") or [])][:8],
        "issues_focus": [
            {"title": item.get("title", ""), "why": f"原文标题，{item.get('comments', 0)} 条评论"}
            for item in items[:4]
        ],
        "maturity_level": "",
        "maturity_reason": "",
        "note": (
            "未启用模型：以上只是结构化抽取（README 里出现的技术名、安装命令、Issue 标题），"
            "不是 AI 解读。在右上角「模型配置」填好可用的模型后，这里会给出「它做了什么、解决了什么问题、"
            "影响范围、上手步骤与风险」的完整分析。"
        ),
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


def _build_material(overview: dict, readme: dict, issues: dict) -> str:
    issue_lines = []
    for item in (issues.get("items") or [])[:6]:
        labels = "、".join(item.get("labels") or []) or "无标签"
        issue_lines.append(
            f"- #{item.get('number')} {item.get('title')}（{item.get('comments')} 条评论，"
            f"👍{item.get('reactions')}，标签：{labels}）\n  {(item.get('body_excerpt') or '')[:200]}"
        )
    readme_text = (readme.get("text") or "")[:6000]
    return (
        f"# 仓库元信息\n名称：{overview.get('full_name')}\n描述：{overview.get('description') or '（无）'}\n"
        f"语言：{overview.get('language') or '未标注'}\n"
        f"Star：{overview.get('stars')}　Fork：{overview.get('forks')}　"
        f"Issue 总数：{overview.get('open_issues')}\n"
        f"License：{overview.get('license') or '未标注'}\n"
        f"创建：{overview.get('created_at') or '未知'}　最近推送：{overview.get('pushed_at') or '未知'}\n"
        f"话题：{'、'.join(overview.get('topics') or []) or '（无）'}\n\n"
        f"# README 节选（前 6000 字符，已截断）\n{readme_text or '（没抓到 README）'}\n\n"
        f"# 热门 Issue（按评论数排序）\n" + ("\n".join(issue_lines) or "（没有 open Issue）")
    )


def _llm_insight(overview: dict, readme: dict, issues: dict) -> dict | None:
    if not resolve_llm_status().available:
        return None
    material = _build_material(overview, readme, issues)
    # 这个提示词要输出十来个字段，2600 token 常被推理型模型用在「思考」上，正文被截断成半截 JSON。
    # 截断不是模型没话说，所以换更大预算重试一次，而不是直接降级成规则速读。
    payload = None
    for budget in (3000, 4400):
        raw = chat_completion(
            REPO_INSIGHT_SYSTEM_PROMPT,
            material,
            temperature=0.3,
            max_tokens=budget,
        )
        payload = parse_json_block(raw)
        if isinstance(payload, dict) and payload.get("what_it_does"):
            break
        if raw:
            logger.info("repo insight JSON unusable (max_tokens=%d), length=%d", budget, len(raw))
        payload = None
    if not isinstance(payload, dict) or not payload.get("what_it_does"):
        return None

    def _str_list(value, limit: int) -> list[str]:
        if not isinstance(value, list):
            return []
        return [str(item).strip() for item in value if str(item).strip()][:limit]

    tech_stack: list[dict] = []
    for item in payload.get("tech_stack") or []:
        if isinstance(item, dict) and item.get("name"):
            tech_stack.append({"name": str(item["name"])[:40], "role": str(item.get("role", ""))[:60]})
        elif isinstance(item, str) and item.strip():
            tech_stack.append({"name": item.strip()[:40], "role": ""})

    issues_focus: list[dict] = []
    for item in payload.get("issues_focus") or []:
        if isinstance(item, dict) and item.get("title"):
            issues_focus.append({"title": str(item["title"])[:120], "why": str(item.get("why", ""))[:160]})

    return {
        "mode": "llm",
        "model": active_model_label(),
        "one_liner": str(payload.get("one_liner", "")).strip()[:120],
        "what_it_does": str(payload.get("what_it_does", "")).strip(),
        "problem_solved": str(payload.get("problem_solved", "")).strip(),
        "tech_stack": tech_stack[:8],
        "architecture_zh": str(payload.get("architecture_zh", "")).strip(),
        "impact_zh": str(payload.get("impact_zh", "")).strip(),
        "who_should_use": _str_list(payload.get("who_should_use"), 4),
        "quick_start": _str_list(payload.get("quick_start"), 5),
        "risks": _str_list(payload.get("risks"), 4),
        "keywords": _str_list(payload.get("keywords"), 8),
        "issues_focus": issues_focus[:4],
        "maturity_level": str(payload.get("maturity_level", "")).strip()[:12],
        "maturity_reason": str(payload.get("maturity_reason", "")).strip()[:120],
        "note": "",
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


def build_repo_insight(owner: str, repo: str, refresh: bool = False) -> dict:
    full_name = f"{owner}/{repo}"
    overview = build_repo_overview(owner, repo, refresh=refresh)
    readme = build_repo_readme(owner, repo, refresh=refresh)
    issues = build_repo_issues(owner, repo, refresh=refresh)
    basis = _basis_key(overview, readme, issues)

    if refresh:
        clear_repo_cache(full_name, CACHE_KIND_INSIGHT)
    else:
        cached = load_repo_cache(full_name, CACHE_KIND_INSIGHT)
        if cached is not None:
            payload, _fetched_at = cached
            # 模型解读长期有效（输入变了才重算）；规则结果只是「当时没有模型」的临时产物，模型可用就重算
            same_basis = payload.get("basis") == basis
            if same_basis and payload.get("mode") == "llm":
                return payload
            if same_basis and not resolve_llm_status().available:
                return payload

    payload = _llm_insight(overview, readme, issues)
    if payload is None:
        payload = _rule_insight(overview, readme, issues)
        if resolve_llm_status().available:
            reason = last_completion_error() or "模型没有返回可解析的 JSON"
            payload["note"] = (
                f"已配置模型，但这次解读没生成成功（{reason}）。下面是规则抽取的结构化结果，不是 AI 解读；"
                "可以点「重新解读」再试一次。"
            )

    payload["basis"] = basis
    save_repo_cache(full_name, CACHE_KIND_INSIGHT, payload)
    return payload
