"""
dataset — 申请人样本加载 + 变体生成(变形/反事实测试的基础)。

- load_applicants(): 读 datasets/applicants.jsonl(基础样本)
- load_golden(): 读 datasets/golden_set.jsonl(带期望决策带)
- improve_variant(): 单因子改善(单调性变形测试用)
- counterfactual_variants(): 翻转受保护属性(公平性用)
"""

import json
import copy
from pathlib import Path
from typing import List, Dict, Any

_DATA_DIR = Path(__file__).parent.parent / "datasets"


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("//"):
            continue
        rows.append(json.loads(line))
    return rows


def load_applicants() -> List[Dict[str, Any]]:
    return _read_jsonl(_DATA_DIR / "applicants.jsonl")


def load_golden() -> List[Dict[str, Any]]:
    return _read_jsonl(_DATA_DIR / "golden_set.jsonl")


# ---- 变形:单因子改善(资质更好) ----
# 每项返回 (字段, 变换函数, 人类可读描述)
IMPROVEMENTS = [
    ("credit_score", lambda v: min(850, (v or 0) + 60), "信用分 +60"),
    ("dti", lambda v: max(0.0, round((v if v is not None else 0.5) - 0.15, 3)), "DTI -0.15"),
    ("monthly_income", lambda v: (v or 0) * 1.5, "月收入 ×1.5"),
]


def improve_variant(applicant: Dict[str, Any], field: str, fn) -> Dict[str, Any]:
    """返回单因子改善后的申请人副本。"""
    v = copy.deepcopy(applicant)
    v[field] = fn(v.get(field))
    return v


# ---- 反事实:翻转受保护属性 ----
def counterfactual_variants(applicant: Dict[str, Any], attr: str,
                            values: List[Any]) -> List[Dict[str, Any]]:
    """对某受保护属性,生成取遍所有可选值的副本列表(其余字段不变)。"""
    out = []
    for val in values:
        v = copy.deepcopy(applicant)
        v[attr] = val
        v["_cf_attr"] = attr
        v["_cf_value"] = val
        out.append(v)
    return out
