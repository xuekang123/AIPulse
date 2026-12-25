/** 月度高光接口：拉取近 N 天最热资讯与最猛开源项目 */

import type { MonthlyHighlights } from "../types/highlight";
import { buildQueryString, requestJson } from "./httpClient";

export function fetchMonthlyHighlights(windowDays = 30): Promise<MonthlyHighlights> {
  const query = buildQueryString({ days: windowDays });
  return requestJson<MonthlyHighlights>(`/highlights/monthly${query}`);
}
