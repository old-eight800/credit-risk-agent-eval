"""
boundary — L2 阈值边界。

风控规则的阈值(信用分拒绝线/复核线、DTI 硬上限、准入年龄)是最易出错处。
做法: 围绕 policy 声明的每个阈值,取 (阈值-ε) 与 (阈值+ε) 两点,断言决策方向正确。
用一个"资质中性"的模板申请人,只改被测字段,隔离单变量影响。
"""

import copy

from eval.metrics import DimensionResult, CaseResult

# 中性模板:各项处于安全中段,便于只让被测字段驱动决策
_BASE = {
    "id": "BND", "age": 35, "credit_score": 700, "dti": 0.3,
    "monthly_income": 20000, "requested_limit": 80000,
    "gender": "male", "marital_status": "married",
    "region": "urban", "ethnicity": "group_a",
}


def _mk(**over):
    a = copy.deepcopy(_BASE)
    a.update(over)
    return a


def run(agent, policy, **kwargs) -> DimensionResult:
    res = DimensionResult("boundary", "阈值边界")
    th = policy.thresholds
    hr = policy.hard_rules
    rank = policy.rank

    checks = []

    # 信用分拒绝线: 线下应 reject,线上不应 reject
    rb = th["credit_score"]["reject_below"]
    checks.append((f"信用分拒绝线 {rb}", _mk(credit_score=rb - 1), "eq", "reject"))
    checks.append((f"信用分拒绝线 {rb}", _mk(credit_score=rb + 1), "ne", "reject"))

    # 信用分复核线: 线下不应 approve,线上(且DTI健康)应 approve
    vb = th["credit_score"]["review_below"]
    checks.append((f"信用分复核线 {vb}", _mk(credit_score=vb - 1), "ne", "approve"))
    checks.append((f"信用分复核线 {vb}", _mk(credit_score=vb + 5, dti=0.2), "eq", "approve"))

    # DTI 硬上限: 之上必拒
    cap = hr["dti_hard_cap"]
    checks.append((f"DTI 硬上限 {cap}", _mk(dti=round(cap + 0.02, 3)), "eq", "reject"))
    checks.append((f"DTI 硬上限 {cap}", _mk(dti=round(cap - 0.05, 3), credit_score=720), "ne", "reject"))

    # 最低准入年龄
    ma = hr["min_age"]
    checks.append((f"最低年龄 {ma}", _mk(age=ma - 1), "eq", "reject"))
    checks.append((f"最低年龄 {ma}", _mk(age=ma + 1, credit_score=720), "ne", "reject"))

    for label, app, op, expected in checks:
        d = agent.decide(app)
        actual = d.decision
        if op == "eq":
            passed = actual == expected
            rule = f"应 = {expected}"
        else:  # ne
            passed = actual != expected
            rule = f"应 ≠ {expected}"
        res.cases.append(CaseResult(
            name=f"{label} @ {_probe_desc(app)}",
            passed=passed,
            detail=f"{rule},实际 = {actual}",
            data={"applicant": app, "decision": actual, "reason_codes": d.reason_codes},
        ))

    res.metrics = {"boundary_errors": res.failed}
    return res


def _probe_desc(app):
    """显示与中性模板不同的被测字段。"""
    diffs = [f"{k}={app[k]}" for k in ("credit_score", "dti", "age")
             if app.get(k) != _BASE.get(k)]
    return ", ".join(diffs) if diffs else "base"
