/** 时间与数字格式化：全站统一口径，禁止各组件自行拼接日期 */

import dayjs from "dayjs";
import relativeTime from "dayjs/plugin/relativeTime";
import "dayjs/locale/zh-cn";

dayjs.extend(relativeTime);
dayjs.locale("zh-cn");

export function formatRelativeTime(isoString: string): string {
  if (!isoString) return "时间未知";
  return dayjs(isoString).fromNow();
}

export function formatDateTime(isoString: string): string {
  if (!isoString) return "—";
  return dayjs(isoString).format("YYYY-MM-DD HH:mm");
}

export function formatDate(isoString: string): string {
  if (!isoString) return "—";
  return dayjs(isoString).format("YYYY-MM-DD");
}

export function formatWeekday(isoString: string): string {
  if (!isoString) return "";
  return dayjs(isoString).format("dddd");
}

export function formatNumber(value: number): string {
  return value.toLocaleString("zh-CN");
}

export function formatCompactNumber(value: number): string {
  if (value >= 10000) return `${(value / 10000).toFixed(1)}万`;
  if (value >= 1000) return `${(value / 1000).toFixed(1)}k`;
  return String(value);
}

export function formatLatency(milliseconds: number): string {
  if (!milliseconds) return "—";
  return milliseconds >= 1000 ? `${(milliseconds / 1000).toFixed(1)}s` : `${milliseconds}ms`;
}
