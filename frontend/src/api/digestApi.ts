/** 日报接口调用：读取最新 / 指定日期日报、触发刷新、轮询刷新状态 */

import type { DailyDigest, DigestDateList, RefreshStatus } from "../types/digest";
import { buildQueryString, requestJson } from "./httpClient";

export function fetchLatestDigest(): Promise<DailyDigest> {
  return requestJson<DailyDigest>("/digest/latest");
}

export function fetchDigestByDate(digestDate: string): Promise<DailyDigest> {
  return requestJson<DailyDigest>(`/digest/${digestDate}`);
}

export function fetchDigestDates(): Promise<DigestDateList> {
  return requestJson<DigestDateList>("/digest/dates");
}

export function triggerDigestRefresh(forceGithub = false): Promise<{ message: string }> {
  const query = buildQueryString({ force_github: forceGithub ? true : undefined });
  return requestJson<{ message: string }>(`/digest/refresh${query}`, { method: "POST" });
}

export function fetchRefreshStatus(): Promise<RefreshStatus> {
  return requestJson<RefreshStatus>("/digest/refresh-status");
}
