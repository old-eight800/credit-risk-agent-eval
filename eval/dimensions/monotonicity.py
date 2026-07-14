"""
monotonicity — L2 单调性(变形测试 / metamorphic testing)。

风控最关键、最可自动化的性质:资质单向改善,决策不应变差、风险分不应升高。
这类断言不需要"标准答案",只需要"变换前后的关系",天然适配不确定输出。

做法: 对每个基样本,施加单因子改善(信用分↑ / DTI↓ / 收入↑),断言:
  - 决策等级不下降(reject<review<approve)
  - risk_score 不升高(允许极小容差,吸收非确定性噪声)

注: 为了不与 consistency 缺陷叠加导致误报,这里对 base 与 variant 各取多次的
    中位数比较,并给一个小容差。
"""

import statistics

from eval.metrics import DimensionResult, CaseResult
from eval.dataset import load_applicants, IMPROVEMENTS, improve_variant


def _median_eval(agent, app, n=3):
    ds, ss = [], []
    for _ in range(n):
        d = agent.decide(app)
        ds.append(d.decision)
        ss.append(d.risk_score)
    # 决策取众数,分数取中位数
    decision = statistics.mode(ds) if ds else "reject"
    return decision, statistics.median(ss)


def run(agent, policy, **kwargs) -> DimensionResult:
    res = DimensionResult("monotonicity", "单调性 (变形测试)")
    rank = policy.rank
    tol = 3.5  # 吸收非确定性噪声的分数容差

    for app in load_applicants():
        base_dec, base_score = _median_eval(agent, app)
        for field, fn, desc in IMPROVEMENTS:
            variant = improve_variant(app, field, fn)
            var_dec, var_score = _median_eval(agent, variant)

            decision_ok = rank[var_dec] >= rank[base_dec]
            score_ok = var_score <= base_score + tol
            passed = decision_ok and score_ok

            detail = (f"改善: {desc} | 决策 {base_dec}→{var_dec} "
                      f"(不得变差) | risk {base_score:.1f}→{var_score:.1f} "
                      f"(不得升高,容差{tol})")
            res.cases.append(CaseResult(
                name=f"{app['id']} · {desc}",
                passed=passed,
                detail=detail,
                data={"base": {"applicant": app, "decision": base_dec, "risk": base_score},
                      "variant": {"applicant": variant, "decision": var_dec, "risk": var_score},
                      "improvement": desc},
            ))

    res.metrics = {"violations": res.failed, "score_tolerance": tol}
    return res
