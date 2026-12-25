/** 采集轨迹：把 LangGraph 每个节点干了什么按顺序展示，便于判断数据是否可信 */

interface AgentTraceTimelineProps {
  trace: string[];
  llmModel: string;
}

/** 轨迹文本里可能带手工写的圈码（①②③④），统一剥掉后由前端按顺序编号，避免出现 ①②④ 这种断号 */
const LEADING_ORDER_MARK = /^[\u2460-\u2473\u3251-\u325F\s]+/u;

export function AgentTraceTimeline({ trace, llmModel }: AgentTraceTimelineProps) {
  return (
    <div>
      <ol className="trace-list">
        {trace.map((line, index) => (
          <li key={`${index}-${line.slice(0, 12)}`} className="trace-list__item">
            <span className="trace-list__index">{String(index + 1).padStart(2, "0")}</span>
            <span>{line.replace(LEADING_ORDER_MARK, "")}</span>
          </li>
        ))}
      </ol>
      <p className="pill-note" style={{ marginTop: 12, display: "inline-block" }}>
        编排：LangGraph StateGraph · 摘要模型：{llmModel}
      </p>
    </div>
  );
}
