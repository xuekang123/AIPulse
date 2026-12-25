/** 目录上下文：公司 / 分类 / 渠道只加载一次，所有筛选组件共享同一份数据 */

import { createContext, useContext, type ReactNode } from "react";
import { useCatalog } from "../hooks/useCatalog";
import type { CatalogResponse } from "../types/catalog";

interface CatalogContextValue {
  catalog: CatalogResponse | null;
  loading: boolean;
  error: string | null;
  reload: () => void;
}

const CatalogContext = createContext<CatalogContextValue>({
  catalog: null,
  loading: true,
  error: null,
  reload: () => undefined,
});

export function CatalogProvider({ children }: { children: ReactNode }) {
  const { data, loading, error, reload } = useCatalog();
  return (
    <CatalogContext.Provider value={{ catalog: data, loading, error, reload }}>
      {children}
    </CatalogContext.Provider>
  );
}

export function useCatalogContext(): CatalogContextValue {
  return useContext(CatalogContext);
}
