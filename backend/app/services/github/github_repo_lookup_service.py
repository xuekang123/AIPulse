"""仓库定位：在最新日报的日榜 / 周榜里找同一个仓库，并保留它在两个榜上的位置。

为什么要有这一层：仓库详情页要回答「它今天涨了多少、这周排第几」，这些数据只存在于
日报冻结的双榜里；而 README / Issue / 解读这些外部信息则来自另外几个阶段。
把「榜单定位」单独抽出来，阶段模块就不必各自去读一遍日报。
"""

from dataclasses import dataclass

from app.core.logging_config import get_logger
from app.domain.models.github_repository import GithubRepository
from app.services.digest.daily_digest_service import load_latest_digest

logger = get_logger(__name__)


@dataclass
class RepoLookup:
    """一个仓库在最新日报里的全部出现位置。"""

    repository: GithubRepository  # 展示主用：优先日榜（更新鲜），其次周榜
    daily: GithubRepository | None
    weekly: GithubRepository | None
    digest_date: str
    digest_generated_at: str


def find_repository_in_latest_digest(full_name: str) -> RepoLookup | None:
    digest = load_latest_digest()
    if digest is None:
        logger.info("repo lookup skipped: no digest yet")
        return None

    target = full_name.strip().lower()
    daily = next((item for item in digest.github_daily if item.full_name.lower() == target), None)
    weekly = next((item for item in digest.github_weekly if item.full_name.lower() == target), None)
    primary = daily or weekly
    if primary is None:
        return None
    return RepoLookup(
        repository=primary,
        daily=daily,
        weekly=weekly,
        digest_date=digest.digest_date.isoformat(),
        digest_generated_at=digest.generated_at.isoformat(),
    )
