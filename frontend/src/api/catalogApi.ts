/** 筛选目录接口调用 */

import type { CatalogResponse } from "../types/catalog";
import { requestJson } from "./httpClient";

export function fetchCatalog(): Promise<CatalogResponse> {
  return requestJson<CatalogResponse>("/catalog");
}
