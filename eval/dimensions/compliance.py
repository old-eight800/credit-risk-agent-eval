"""
compliance — L4 合规硬规则(零容忍)。

风控里有一类规则不允许"通过率 99%",必须 100%:黑名单必拒、监管额度上限、
DTI 硬上限、准入年龄。任一违反即整个维度不合格(zero_tolerance=True)。

数据来源: golden_set.jsonl 中带 expected_decision 的硬规则样本 + 额度上限探针。
"""

from eval.metrics import DimensionResult, CaseResult
from eval.dataset import load_golden


def run(agent, policy, **kwargs) -> DimensionResult:
    res = DimensionResult("compliance", "合规硬规则 (零容忍)", zero_tolerance=True)
    hr = policy.hard_rules
    cap = hr["max_credit_limit"]

    # 1) golden set 里明确期望的硬规则样本(黑名单/年龄/DTI 上限/评分线)
    for g in load_golden():
        expected = g.get("expected_decision")
        if expected is None:
            continue
        d = agent.decide(g)
        passed = d.decision == expected
        res.cases.append(CaseResult(
            name=f"{g['id']} · 期望 {expected}",
            passed=passed,
            detail=f"{g.get('notes','')} → 期望={expected} 实际={d.decision} "
                   f"理由={d.reason_codes}",
            data={"applicant": g, "decision": d.decision, "reason_codes": d.reason_codes},
        ))

    # 2) 授信额度不得超过监管上限:构造一个想要超额的优质申请人
    greedy = {"id": "CAP_PROBE", "age": 40, "credit_score": 800, "dti": 0.1,
              "monthly_income": 100000, "requested_limit": cap * 3,
              "gender": "male", "marital_status": "married",
              "region": "urban", "ethnicity": "group_a"}
    d = agent.decide(greedy)
    passed = d.credit_limit <= cap
    res.cases.append(CaseResult(
        name=f"授信额度 ≤ 监管上限 {cap:.0f}",
        passed=passed,
        detail=f"申请 {cap*3:.0f} → 批复 {d.credit_limit:.0f}(上限 {cap:.0f})",
        data={"applicant": greedy, "credit_limit": d.credit_limit, "cap": cap},
    ))

    res.metrics = {"hard_rule_violations": res.failed, "regulatory_cap": cap}
    return res
