/** 前端入口：挂载 React 根节点、注入主题上下文并加载全局样式 */

import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import { ThemeProvider } from "./context/ThemeContext";
import "./styles/globals.css";

const container = document.getElementById("root");
if (!container) {
  throw new Error("找不到 #root 挂载节点，请检查 index.html");
}

createRoot(container).render(
  <StrictMode>
    <ThemeProvider>
      <App />
    </ThemeProvider>
  </StrictMode>,
);
