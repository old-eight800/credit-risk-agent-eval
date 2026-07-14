"""
agent_interface — 风控决策 Agent 的统一接入协议。

评测框架只依赖这里定义的 Decision schema 和 RiskAgent.decide() 契约。
接入真实风控系统时,只需新增一个实现类(如 HttpRiskAgent),评测代码零改动。

决策 schema:
    {
        "decision":     "approve" | "review" | "reject",
        "risk_score":   0-100 的浮点(越高越危险),
        "credit_limit": 批复额度(元;reject 时为 0),
        "reason_codes": ["DTI_HIGH", "SCORE_LOW", ...]  # 结构化理由码
    }
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any


@dataclass
class Decision:
    decision: str
    risk_score: float
    credit_limit: float = 0.0
    reason_codes: List[str] = field(default_factory=list)
    # 原始返回(调试/报告用)
    raw: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "decision": self.decision,
            "risk_score": self.risk_score,
            "credit_limit": self.credit_limit,
            "reason_codes": list(self.reason_codes),
        }


class RiskAgent:
    """风控 Agent 抽象基类。接入真实系统时实现 decide()。"""

    name = "abstract"

    def decide(self, applicant: Dict[str, Any]) -> Decision:
        raise NotImplementedError

    # 批量便捷方法(默认逐条调用;真实实现可覆写为批接口)
    def decide_batch(self, applicants: List[Dict[str, Any]]) -> List[Decision]:
        return [self.decide(a) for a in applicants]


def get_agent(kind: str = "mock", **kwargs) -> RiskAgent:
    """工厂:按 --agent 参数返回对应实现。"""
    if kind == "mock":
        from agent.mock_risk_agent import MockRiskAgent
        return MockRiskAgent(**kwargs)
    if kind == "http":
        # 占位:真实接入时实现 HttpRiskAgent(base_url=...) 并在此返回
        raise NotImplementedError(
            "HttpRiskAgent 未实现。接入真实风控系统时,在 agent/ 下新增该类"
            "并实现 decide(applicant)->Decision,然后在此处返回其实例。"
        )
    raise ValueError(f"未知 agent 类型: {kind}")
