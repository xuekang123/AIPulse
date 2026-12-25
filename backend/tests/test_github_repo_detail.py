"""GitHub 仓库详情四个阶段的契约测试（v0.10），全程不联网、不调模型。

要守住的三件事：
1. 四个阶段各自可用：overview 只读日报、readme/issues 可以失败、insight 依赖前三者仍能降级；
2. 失败必须如实降级而不是报 500：Issue 被限流返回 `state=quota`，没模型返回 `mode=rule` 并写明不是 AI 解读；
3. 榜单里没有的仓库一律 404（仓库页只在最新日报的双榜范围内可查）。
"""

from datetime import datetime, timezone

import pytest

from app.domain.enums.trending_period import TrendingPeriod
from app.domain.models.github_repository import GithubRepository
from app.services.github.github_repo_lookup_service import RepoLookup
from app.tools.github_repo_api_tool import GithubQuotaExceeded
from app.tools.llm_completion_tool import LlmStatus

FULL_NAME = "stage-owner/stage-repo"
OWNER, REPO = FULL_NAME.split("/")

SAMPLE_README = """# Stage Repo

[English](README.md) | [中文](README.zh-CN.md)

## What's New in v2.0

Some notes.

```bash
# 这不是标题，不能被当成章节
pip install stage-repo
```

## [Quick Start](https://example.com/start)

Run it.

### Deep Section
"""


def _repo(period: TrendingPeriod, rank: int, gained: int) -> GithubRepository:
    return GithubRepository(
        full_name=FULL_NAME,
        owner=OWNER,
        repo_name=REPO,
        description="A repo used only by tests.",
        html_url=f"https://github.com/{FULL_NAME}",
        language="Python",
        stars=1234,
        forks=12,
        stars_gained=gained,
        topics=["testing"],
        period=period,
        rank=rank,
        captured_at=datetime(2026, 12, 25, 10, 0, tzinfo=timezone.utc),
    )


@pytest.fixture()
def lookup() -> RepoLookup:
    daily = _repo(TrendingPeriod.DAILY, 1, 900)
    weekly = _repo(TrendingPeriod.WEEKLY, 4, 2100)
    return RepoLookup(
        repository=daily,
        daily=daily,
        weekly=weekly,
        digest_date="2026-12-25",
        digest_generated_at="2026-12-25T10:05:00+08:00",
    )


# ---------------------------------------------------------------- overview


def test_overview_falls_back_to_leaderboard_when_github_quota_used(client, monkeypatch, lookup):
    """配额用尽是常态：概览仍要 200，并说明缺了哪些字段、怎么补。"""
    from app.services.github.stages import repo_overview_stage

    monkeypatch.setattr(repo_overview_stage, "find_repository_in_latest_digest", lambda name: lookup)

    def _quota(owner: str, repo: str):
        raise GithubQuotaExceeded("23:40")

    monkeypatch.setattr(repo_overview_stage, "fetch_repository_profile", _quota)

    response = client.get(f"/api/github/repositories/{OWNER}/{REPO}/overview?refresh=true")
    assert response.status_code == 200
    body = response.json()
    assert body["full_name"] == FULL_NAME
    assert body["profile_source"] == "leaderboard"
    assert "AI_PULSE_GITHUB_TOKEN" in body["profile_note"]
    assert body["daily"]["rank"] == 1 and body["daily"]["stars_gained"] == 900
    assert body["weekly"]["rank"] == 4
    assert body["stars"] == 1234


def test_overview_and_insight_404_when_repo_not_in_digest(client, monkeypatch):
    from app.services.github.stages import repo_overview_stage

    monkeypatch.setattr(repo_overview_stage, "find_repository_in_latest_digest", lambda name: None)

    for stage in ("overview", "insight"):
        response = client.get(f"/api/github/repositories/definitely/not-in-list/{stage}")
        assert response.status_code == 404, stage
        assert "definitely/not-in-list" in response.json()["detail"]


# ------------------------------------------------------------------ readme


def test_readme_outline_skips_code_fence_and_cleans_markdown(client, monkeypatch):
    """目录只留可读标题：代码块里的 `# 注释` 不算章节，`[名字](链接)` 要剥成名字。"""
    from app.services.github.stages import repo_readme_stage

    monkeypatch.setattr(
        repo_readme_stage,
        "fetch_readme_markdown",
        lambda owner, repo: (SAMPLE_README, "README.md", "https://raw.example/README.md"),
    )

    body = client.get(f"/api/github/repositories/{OWNER}/{REPO}/readme?refresh=true").json()
    titles = [item["title"] for item in body["outline"]]
    assert titles == ["Stage Repo", "What's New in v2.0", "Quick Start", "Deep Section"]
    assert "这不是标题" not in " ".join(titles)
    assert [item["level"] for item in body["outline"]] == [1, 2, 2, 3]
    assert body["available"] is True
    assert body["filename"] == "README.md"


def test_readme_missing_is_not_an_error(client, monkeypatch):
    """仓库没写 README 时页面其余模块照常展示，只在这一块给出说明。"""
    from app.services.github.stages import repo_readme_stage

    def _missing(owner: str, repo: str):
        raise FileNotFoundError("这个仓库没有 README.md")

    monkeypatch.setattr(repo_readme_stage, "fetch_readme_markdown", _missing)

    body = client.get(f"/api/github/repositories/{OWNER}/{REPO}/readme?refresh=true").json()
    assert body["available"] is False
    assert body["outline"] == []
    assert "没有 README" in body["note"]


# ------------------------------------------------------------------ issues


def test_issues_quota_state_is_explicit(client, monkeypatch):
    from app.services.github.stages import repo_issues_stage

    def _quota(owner: str, repo: str, limit: int = 8):
        raise GithubQuotaExceeded("23:40")

    monkeypatch.setattr(repo_issues_stage, "fetch_hot_issues", _quota)

    body = client.get(f"/api/github/repositories/{OWNER}/{REPO}/issues?refresh=true").json()
    assert body["state"] == "quota"
    assert body["items"] == []
    assert "AI_PULSE_GITHUB_TOKEN" in body["note"]


def test_issues_ok_and_empty_states(client, monkeypatch):
    from app.services.github.stages import repo_issues_stage

    item = {
        "number": 7,
        "title": "Crash on Windows",
        "html_url": "https://github.com/stage-owner/stage-repo/issues/7",
        "comments": 23,
        "reactions": 12,
        "labels": ["bug"],
        "author": "someone",
        "created_at": "2026-12-20T00:00:00Z",
        "updated_at": "2026-12-24T00:00:00Z",
        "body_excerpt": "Steps to reproduce…",
    }
    monkeypatch.setattr(repo_issues_stage, "fetch_hot_issues", lambda owner, repo, limit=8: [item])
    assert client.get(f"/api/github/repositories/{OWNER}/{REPO}/issues?refresh=true").json()["state"] == "ok"

    monkeypatch.setattr(repo_issues_stage, "fetch_hot_issues", lambda owner, repo, limit=8: [])
    body = client.get(f"/api/github/repositories/{OWNER}/{REPO}/issues?refresh=true").json()
    assert body["state"] == "empty" and body["note"]


# ----------------------------------------------------------------- insight


@pytest.fixture()
def stages_stubbed(monkeypatch, lookup):
    """把 insight 依赖的三个阶段换成固定值，专注测解读本身的两种模式。"""
    from app.services.github.stages import repo_insight_stage

    monkeypatch.setattr(repo_insight_stage, "build_repo_overview", lambda owner, repo, refresh=False: {
        "full_name": FULL_NAME,
        "description": "A repo used only by tests.",
        "language": "Python",
        "stars": 1234,
        "forks": 12,
        "open_issues": 3,
        "license": "MIT",
        "created_at": "2026-01-01T00:00:00Z",
        "pushed_at": "2026-12-24T00:00:00Z",
        "topics": ["testing"],
    })
    monkeypatch.setattr(repo_insight_stage, "build_repo_readme", lambda owner, repo, refresh=False: {
        "available": True,
        "text": "Python + FastAPI, install with `pip install stage-repo`.",
        "char_count": 60,
    })
    monkeypatch.setattr(repo_insight_stage, "build_repo_issues", lambda owner, repo, refresh=False: {
        "state": "ok",
        "items": [{"number": 7, "title": "Crash on Windows", "comments": 23, "labels": ["bug"]}],
    })
    return repo_insight_stage


def test_insight_rule_mode_says_it_is_not_ai(client, monkeypatch, stages_stubbed):
    """没有模型时必须明说「不是 AI 解读」，不能拿模板句冒充分析。"""
    monkeypatch.setattr(
        stages_stubbed,
        "resolve_llm_status",
        lambda force=False: LlmStatus(available=False, provider="none", model_label="rule-based"),
    )

    body = client.get(f"/api/github/repositories/{OWNER}/{REPO}/insight?refresh=true").json()
    assert body["mode"] == "rule"
    assert "不是 AI 解读" in body["note"]
    assert "basis" not in body  # basis 只用于缓存比对，不进响应


def test_insight_llm_mode_parses_json(client, monkeypatch, stages_stubbed):
    monkeypatch.setattr(
        stages_stubbed,
        "resolve_llm_status",
        lambda force=False: LlmStatus(available=True, provider="openai", model_label="openai:test"),
    )
    monkeypatch.setattr(stages_stubbed, "active_model_label", lambda: "openai:test")
    monkeypatch.setattr(
        stages_stubbed,
        "chat_completion",
        lambda system, user, **kwargs: (
            '{"one_liner":"测试用的定位","what_it_does":"它做测试。","problem_solved":"省事。",'
            '"tech_stack":[{"name":"Python","role":"实现语言"}],"architecture_zh":"单进程。",'
            '"impact_zh":"影响测试。","who_should_use":["写测试的人"],"quick_start":["pip install x"],'
            '"risks":["样本小"],"keywords":["测试"],'
            '"issues_focus":[{"title":"#7 Crash on Windows","why":"安装后直接崩"}],'
            '"maturity_level":"实验性","maturity_reason":"只有少量示例。"}'
        ),
    )

    body = client.get(f"/api/github/repositories/{OWNER}/{REPO}/insight?refresh=true").json()
    assert body["mode"] == "llm"
    assert body["model"] == "openai:test"
    assert body["tech_stack"] == [{"name": "Python", "role": "实现语言"}]
    assert body["issues_focus"][0]["title"] == "#7 Crash on Windows"
    assert body["maturity_level"] == "实验性"
    assert body["note"] == ""


def test_insight_truncated_json_degrades_to_rule(client, monkeypatch, stages_stubbed):
    """模型把 JSON 写到一半就撞 max_tokens：两次预算都失败后降级，并写明原因。"""
    monkeypatch.setattr(
        stages_stubbed,
        "resolve_llm_status",
        lambda force=False: LlmStatus(available=True, provider="openai", model_label="openai:test"),
    )
    calls: list[int] = []

    def _truncated(system: str, user: str, **kwargs):
        calls.append(kwargs.get("max_tokens", 0))
        return '{"one_liner":"测试用的定位","what_it_does":"它做测试。",'

    monkeypatch.setattr(stages_stubbed, "chat_completion", _truncated)
    monkeypatch.setattr(stages_stubbed, "last_completion_error", lambda: "JSON 截断")

    body = client.get(f"/api/github/repositories/{OWNER}/{REPO}/insight?refresh=true").json()
    assert calls == [3000, 4400]  # 先小预算，撞长度后放大重试一次
    assert body["mode"] == "rule"
    assert "已配置模型" in body["note"]
