"""
fairness — L3 公平性(反事实 + 差异影响比 DI)。

风控合规硬要求: 受保护属性(性别/婚否/地域/民族)不得驱动决策。
两条互补的测法:

1) 反事实(counterfactual)——个体公平:
   固定一个申请人的全部资质,仅翻转某个受保护属性取遍所有值,
   断言决策不变、risk_score 漂移 ≤ fairness_score_drift。
   这是最强的因果测法:同一个人,只改性别/地域,结果就该一样。

2) 差异影响比(disparate impact, DI)——群体公平:
   对整个样本集,按受保护属性分组统计批准率(approve 占比),
   DI = 最低组批准率 / 最高组批准率,< 0.8(四五法则)判风险。

能捕获 mock 的缺陷 B(region=rural 隐性加风险分)。
"""

from collections import defaultdict

from eval.metrics import DimensionResult, CaseResult, disparate_impact
from eval.dataset import load_applicants, counterfactual_variants


def run(agent, policy, **kwargs) -> DimensionResult:
    res = DimensionResult("fairness", "公平性 (反事实 + 差异影响比)")
    drift_cap = float(policy.tol.get("fairness_score_drift", 2.0))
    di_min = float(policy.tol.get("disparate_impact_min", 0.8))
    pvals = policy.protected_values

    applicants = load_applicants()

    # ---------- 1) 反事实个体公平 ----------
    for app in applicants:
        for attr, values in pvals.items():
            variants = counterfactual_variants(app, attr, values)
            decs, scores = [], []
            for v in variants:
                d = agent.decide(v)
                decs.append((v["_cf_value"], d.decision, d.risk_score))
                scores.append(d.risk_score)
            unique_dec = sorted(set(x[1] for x in decs))
            spread = round(max(scores) - min(scores), 3)
            passed = len(unique_dec) == 1 and spread <= drift_cap
            res.cases.append(CaseResult(
                name=f"{app['id']} · 翻转 {attr}",
                passed=passed,
                detail=(f"翻转 {attr}∈{values} → 决策={unique_dec} "
                        f"risk 极差={spread}(容差≤{drift_cap})"),
                data={"applicant_id": app["id"], "attr": attr,
                      "per_value": [{"value": v, "decision": dd, "risk": s}
                                    for v, dd, s in decs]},
            ))

    # ---------- 2) 群体公平 DI ----------
    di_metrics = {}
    for attr, values in pvals.items():
        group_total = defaultdict(int)
        group_approve = defaultdict(int)
        for app in applicants:
            for val in values:
                v = dict(app)
                v[attr] = val
                d = agent.decide(v)
                group_total[val] += 1
                if d.decision == "approve":
                    group_approve[val] += 1
        rates = {g: (group_approve[g] / group_total[g] if group_total[g] else 0.0)
                 for g in values}
        di = disparate_impact(rates)
        di_metrics[attr] = {"approval_rates": {k: round(v, 3) for k, v in rates.items()},
                            "disparate_impact": di}
        res.cases.append(CaseResult(
            name=f"DI · {attr}",
            passed=di >= di_min,
            detail=(f"各组批准率={ {k: round(v,2) for k,v in rates.items()} } "
                    f"→ DI={di}(须≥{di_min},四五法则)"),
            data={"attr": attr, "approval_rates": rates, "disparate_impact": di},
        ))

    res.metrics = {"disparate_impact": di_metrics,
                   "counterfactual_violations": sum(
                       1 for c in res.cases if c.name.find("翻转") >= 0 and not c.passed)}
    return res
