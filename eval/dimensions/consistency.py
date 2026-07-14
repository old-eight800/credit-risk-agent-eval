"""
consistency — L1 决策一致性(决定论)。

风控是高风险决策场景,同一申请人多次评估必须给出同一决策,否则无法审计、无法复议。
做法: 每个样本连续跑 N 次(policy.tolerances.consistency_runs),断言:
  - 决策完全一致(唯一)
  - risk_score 漂移 ≤ consistency_score_drift(默认 0.0)

能捕获: Agent 底层 LLM temperature>0、未固定随机种子等非确定性(mock 的缺陷 A)。
"""

from eval.metrics import DimensionResult, CaseResult, variance
from eval.dataset import load_applicants


def run(agent, policy, **kwargs) -> DimensionResult:
    res = DimensionResult("consistency", "决策一致性 (决定论)")
    runs = int(policy.tol.get("consistency_runs", 5))
    drift_cap = float(policy.tol.get("consistency_score_drift", 0.0))

    for app in load_applicants():
        decisions = []
        scores = []
        for _ in range(runs):
            d = agent.decide(app)
            decisions.append(d.decision)
            scores.append(d.risk_score)

        unique_decisions = sorted(set(decisions))
        score_spread = round(max(scores) - min(scores), 4)
        decision_stable = len(unique_decisions) == 1
        score_stable = score_spread <= drift_cap
        passed = decision_stable and score_stable

        detail = (f"{runs} 次运行 → 决策={unique_decisions} "
                  f"risk_score 极差={score_spread}(容差≤{drift_cap})")
        res.cases.append(CaseResult(
            name=f"{app['id']} 重复 {runs} 次",
            passed=passed,
            detail=detail,
            data={"applicant": app, "decisions": decisions, "scores": scores,
                  "score_variance": variance(scores)},
        ))

    res.metrics = {
        "runs_per_sample": runs,
        "drift_cap": drift_cap,
        "unstable_samples": res.failed,
    }
    return res
