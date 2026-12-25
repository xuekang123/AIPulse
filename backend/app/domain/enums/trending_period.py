"""榜单周期枚举：GitHub 涨星榜按日 / 周两个时间窗统计。"""

from enum import StrEnum


class TrendingPeriod(StrEnum):
    DAILY = "daily"
    WEEKLY = "weekly"
