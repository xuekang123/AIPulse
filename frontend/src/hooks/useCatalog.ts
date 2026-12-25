/** 筛选目录 Hook：公司 / 分类 / 渠道，一次加载全局复用 */

import { fetchCatalog } from "../api/catalogApi";
import type { CatalogResponse } from "../types/catalog";
import { useAsyncResource } from "./useAsyncResource";

export function useCatalog() {
  return useAsyncResource<CatalogResponse>(fetchCatalog, []);
}
