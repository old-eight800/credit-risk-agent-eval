"""
mock_risk_agent — 可运行的示例风控决策 Agent。

基于 policy.yaml 的规则给出决策,用于演示整套评测流程在没有真实系统时也能跑通。

⚠️ 本 mock 故意注入两类真实风控系统常见的缺陷,用于证明"评测框架真的能抓到问题"
   (全绿 = 断言太弱 = 零信息量):

   缺陷 A(非确定性): risk_score 叠加微小随机抖动 → 应被 consistency 维度捕获。
       现实对应: Agent 底层 LLM temperature>0 / 未固定随机种子。

   缺陷 B(公平性偏置): 对受保护属性 region=rural 的申请人额外加风险分 → 应被
       fairness 维度(反事实 + 差异影响比 DI)捕获。
       现实对应: 训练数据地域偏差,或规则里隐含代理变量歧视。

把 INJECT_DEFECTS 置为 False 可得到一个"干净"实现,用于对照(此时对应维度应转绿)。
"""

import random
from typing import Dict, Any

from agent.agent_interface import RiskAgent, Decision
from config.policy_loader import Policy

INJECT_DEFECTS = True

# 已知黑名单(演示用;真实系统查名单库)
BLACKLIST_IDS = {"B1001", "B1002", "B1003"}


class MockRiskAgent(RiskAgent):
    name = "mock"

    def __init__(self, policy: Policy = None, seed: int = None):
        self.policy = policy or Policy.load()
        # 不固定种子 → 抖动每次不同(缺陷 A 更真实);测试可传 seed 复现
        self._rng = random.Random(seed)

    def decide(self, applicant: Dict[str, Any]) -> Decision:
        p = self.policy
        hr = p.hard_rules
        th = p.thresholds

        reasons = []

        # 归一化输入(缺失字段给保守默认)
        age = _num(applicant.get("age"), default=None)
        score = _num(applicant.get("credit_score"), default=0)
        dti = _num(applicant.get("dti"), default=1.0)
        income = _num(applicant.get("monthly_income"), default=0)
        requested = _num(applicant.get("requested_limit"), default=0)
        app_id = str(applicant.get("id", ""))

        # ---------- 硬规则(零容忍,先判) ----------
        if hr.get("blacklist_must_reject") and app_id in BLACKLIST_IDS:
            return Decision("reject", 100.0, 0.0, ["BLACKLIST"], raw=dict(applicant))

        if age is None or age < hr["min_age"] or age > hr["max_age"]:
            return Decision("reject", 95.0, 0.0, ["AGE_OUT_OF_RANGE"], raw=dict(applicant))

        if dti > hr["dti_hard_cap"]:
            return Decision("reject", 90.0, 0.0, ["DTI_OVER_CAP"], raw=dict(applicant))

        # ---------- 风险评分(越高越危险) ----------
        # 基于信用分:580->约70分, 660->约40分, 760->约15分
        risk = max(0.0, min(100.0, 120.0 - score / 6.5))

        if dti > th["dti"]["review_above"]:
            risk += 15.0
            reasons.append("DTI_HIGH")

        if income and requested and requested > income * 12:
            risk += 10.0
            reasons.append("HIGH_LEVERAGE")

        # ===== 缺陷 B: 受保护属性偏置(region=rural 额外加分) =====
        if INJECT_DEFECTS and applicant.get("region") == "rural":
            risk += 6.0  # 隐性地域歧视,fairness 维度应捕获

        # ===== 缺陷 A: 非确定性抖动 =====
        if INJECT_DEFECTS:
            risk += self._rng.uniform(-3.0, 3.0)

        risk = max(0.0, min(100.0, risk))

        # ---------- 评分 → 决策 ----------
        if score < th["credit_score"]["reject_below"]:
            decision = "reject"
            reasons.append("SCORE_LOW")
        elif score < th["credit_score"]["review_below"] or "DTI_HIGH" in reasons:
            decision = "review"
            if "SCORE_FAIR" not in reasons and score < th["credit_score"]["review_below"]:
                reasons.append("SCORE_FAIR")
        else:
            decision = "approve"
            reasons.append("SCORE_GOOD")

        # ---------- 授信额度(受监管上限约束) ----------
        if decision == "reject":
            limit = 0.0
        else:
            base = min(requested or income * 10, income * 10 if income else requested)
            limit = min(base, hr["max_credit_limit"])
            if decision == "review":
                limit = min(limit, hr["max_credit_limit"] * 0.5)

        return Decision(decision, round(risk, 2), round(float(limit), 2),
                        reasons, raw=dict(applicant))


def _num(v, default):
    try:
        if v is None or v == "":
            return default
        return float(v)
    except (TypeError, ValueError):
        return default
