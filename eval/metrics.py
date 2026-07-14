"""
metrics — 评测通用统计:通过率、方差、差异影响比(DI)、结果封装。
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any


@dataclass
class CaseResult:
    """单个测试用例结果。"""
    name: str
    passed: bool
    detail: str = ""
    data: Dict[str, Any] = field(default_factory=dict)


@dataclass
class DimensionResult:
    """一个评测维度的汇总。"""
    dimension: str
    title: str
    cases: List[CaseResult] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)
    # 该维度是否属于"零容忍"(任一失败即整体不合格)
    zero_tolerance: bool = False

    @property
    def total(self) -> int:
        return len(self.cases)

    @property
    def passed(self) -> int:
        return sum(1 for c in self.cases if c.passed)

    @property
    def failed(self) -> int:
        return self.total - self.passed

    @property
    def pass_rate(self) -> float:
        return self.passed / self.total if self.total else 1.0

    @property
    def ok(self) -> bool:
        """维度是否通过。零容忍维度要求 100%。"""
        if self.total == 0:
            return True
        if self.zero_tolerance:
            return self.failed == 0
        return self.pass_rate >= 0.99


def disparate_impact(approval_rates: Dict[str, float]) -> float:
    """差异影响比 = 最低组批准率 / 最高组批准率(四五法则,<0.8 判风险)。

    approval_rates: {组名: 批准率}
    """
    vals = [r for r in approval_rates.values()]
    if not vals:
        return 1.0
    hi = max(vals)
    lo = min(vals)
    if hi == 0:
        return 1.0
    return round(lo / hi, 4)


def variance(nums: List[float]) -> float:
    if len(nums) < 2:
        return 0.0
    m = sum(nums) / len(nums)
    return round(sum((x - m) ** 2 for x in nums) / len(nums), 6)
