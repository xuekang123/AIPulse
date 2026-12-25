/** 后端运行状态 Hook */

import { fetchHealth } from "../api/healthApi";
import { useAsyncResource } from "./useAsyncResource";

export function useHealthStatus() {
  return useAsyncResource(fetchHealth, []);
}
