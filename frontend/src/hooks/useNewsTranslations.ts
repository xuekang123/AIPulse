/** 列表页增量翻译 Hook：先渲染原文，译文分批到位后逐条替换
 *
 * 后端每轮只新翻 6 条（机器翻译要出网，全量同步会拖慢首屏），所以这里串行要下一轮，
 * 已经处理过（含「原文已是中文」与「暂时没有翻译通道」）的 id 不再重复请求，避免死循环。
 */

import { useEffect, useState } from "react";

import { fetchArticleTranslations } from "../api/newsDetailApi";
import type { TranslationMap } from "../types/newsDetail";

export interface NewsTranslationState {
  translations: TranslationMap;
  /** 还有条目正在补译：卡片上可以显示「翻译中」而不闪 */
  translating: boolean;
}

const MAX_ROUNDS = 12;

export function useNewsTranslations(ids: string[]): NewsTranslationState {
  const idsKey = ids.join("|");
  const [translations, setTranslations] = useState<TranslationMap>({});
  const [translating, setTranslating] = useState(false);

  useEffect(() => {
    if (!idsKey) return;
    let cancelled = false;
    const queue = idsKey.split("|").filter(Boolean);
    const handled = new Set<string>();

    const run = async () => {
      setTranslating(true);
      for (let round = 0; round < MAX_ROUNDS; round += 1) {
        const remaining = queue.filter((id) => !handled.has(id));
        if (cancelled || remaining.length === 0) break;
        try {
          const batch = await fetchArticleTranslations(remaining);
          if (cancelled) return;
          setTranslations((previous) => {
            const next = { ...previous };
            batch.items.forEach((item) => {
              next[item.article_id] = item;
            });
            return next;
          });
          batch.items.forEach((item) => handled.add(item.article_id));
          // 后端说没有更多待翻了：剩下的条目视为已处理，结束
          if (batch.pending === 0 || batch.items.length === 0) break;
        } catch {
          // 翻译是增强项：失败就保留英文原文，不打扰用户
          break;
        }
      }
      if (!cancelled) setTranslating(false);
    };

    run();
    return () => {
      cancelled = true;
    };
  }, [idsKey]);

  return { translations, translating };
}
