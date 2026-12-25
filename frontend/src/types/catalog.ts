/** 筛选目录类型：公司 / 分类 / 渠道 / 地区分组 */

export interface CatalogOption {
  key: string;
  label: string;
  color: string;
  group?: string;
  description?: string;
}

export interface CatalogResponse {
  companies: CatalogOption[];
  categories: CatalogOption[];
  source_kinds: CatalogOption[];
  region_groups: string[];
}
