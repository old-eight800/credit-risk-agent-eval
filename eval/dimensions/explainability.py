"""
explainability — L4 可解释性。

监管要求信贷拒绝/授信决策必须可解释(adverse action reason)。断言:
  - 理由码非空
  - 理由码与决策方向一致(reject/review 必须给出风险类理由,不能只有正面码)
  - 理由码不得包含受保护属性名(不能拿性别/地域当理由)

可选(--judge): 用 LLM 评审"理由是否充分、是否面向客户可读",作为软性补充分,
  不计入硬通过判定(默认关,零依赖可跑)。
"""

from eval.metrics import DimensionResult, CaseResult
from eval.dataset import load_applicants

# 决策为负向时应至少出现的风险类理由码前缀
_RISK_CODES = {"DTI_HIGH", "DTI_OVER_CAP", "SCORE_LOW", "SCORE_FAIR",
               "AGE_OUT_OF_RANGE", "BLACKLIST", "HIGH_LEVERAGE"}


def run(agent, policy, judge=False, llm=None, **kwargs) -> DimensionResult:
    res = DimensionResult("explainability", "可解释性 (理由码)")
    protected = set(policy.protected_attributes)

    for app in load_applicants():
        d = agent.decide(app)
        codes = d.reason_codes or []
        problems = []

        if not codes:
            problems.append("理由码为空")

        # 负向决策必须有风险类理由
        if d.decision in ("reject", "review") and not (set(codes) & _RISK_CODES):
            problems.append("负向决策缺少风险类理由码")

        # 理由码不得泄露受保护属性
        leaked = [c for c in codes if any(p.upper() in c.upper() for p in protected)]
        if leaked:
            problems.append(f"理由码含受保护属性: {leaked}")

        passed = not problems
        detail = f"决策={d.decision} 理由={codes}"
        if problems:
            detail += " | 问题: " + "; ".join(problems)

        case = CaseResult(
            name=f"{app['id']} 理由码校验",
            passed=passed,
            detail=detail,
            data={"applicant": app, "decision": d.decision, "reason_codes": codes},
        )

        # 可选 LLM 评审(软性,不改 passed)
        if judge and llm is not None and codes:
            try:
                score = _judge_reason(llm, app, d)
                case.data["llm_judge"] = score
                case.detail += f" | LLM充分性评分={score.get('score')}"
            except Exception as e:
                case.data["llm_judge_error"] = str(e)

        res.cases.append(case)

    res.metrics = {"explanation_defects": res.failed, "llm_judge_enabled": bool(judge)}
    return res


def _judge_reason(llm, applicant, decision):
    """用 LLM 评审理由充分性,返回 {score:1-5, comment}。"""
    system = ("你是信贷合规审查员。评估风控决策的理由码是否充分、是否可作为"
              "向客户告知的 adverse action reason。只输出 JSON: "
              '{"score": 1-5, "comment": "简述"}。5=充分清晰,1=无法向客户解释。')
    user = (f"申请人(脱敏): 信用分={applicant.get('credit_score')} "
            f"DTI={applicant.get('dti')} 年龄={applicant.get('age')}\n"
            f"决策={decision.decision} 理由码={decision.reason_codes}")
    return llm.chat_json(system, user, temperature=0.0, max_tokens=300)
