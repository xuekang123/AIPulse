/** 首页月度板块数据 Hook：独立请求，失败不影响日报主体渲染 */

import { fetchMonthlyHighlights } from "../api/highlightApi";
import { useAsyncResource } from "./useAsyncResource";

export function useMonthlyHighlights(windowDays = 30) {
  return useAsyncResource(() => fetchMonthlyHighlights(windowDays), [windowDays]);
}
