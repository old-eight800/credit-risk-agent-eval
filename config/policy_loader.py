"""
policy_loader — 迷你 YAML 子集解析器 + Policy 访问封装。

避免引入 pyyaml 依赖(现有工程也倾向零依赖)。只支持 policy.yaml 用到的语法:
  key: value          标量
  key:                嵌套块(下一级缩进 2 空格)
    sub: value
  - item              列表项
  key: [a, b, c]      内联列表
注释(# 开头)与空行忽略。缩进必须是 2 空格的倍数。
"""

from pathlib import Path
from typing import Any


def _coerce(val: str) -> Any:
    """把标量字符串转成 bool/int/float/str。"""
    v = val.strip()
    if v.startswith("[") and v.endswith("]"):
        inner = v[1:-1].strip()
        if not inner:
            return []
        return [_coerce(x) for x in inner.split(",")]
    low = v.lower()
    if low in ("true", "false"):
        return low == "true"
    if low in ("null", "none", "~"):
        return None
    try:
        return int(v)
    except ValueError:
        pass
    try:
        return float(v)
    except ValueError:
        pass
    # 去掉可能的引号
    for q in ('"', "'"):
        if v.startswith(q) and v.endswith(q) and len(v) >= 2:
            return v[1:-1]
    return v


def _parse(lines, idx, indent):
    """递归解析同一缩进层级,返回 (node, next_idx)。

    node 是 dict(key: value)或 list(- item)。
    """
    # 先看这一层第一条非空行是列表还是字典
    result_dict = {}
    result_list = []
    is_list = None

    while idx < len(lines):
        raw = lines[idx]
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            idx += 1
            continue

        cur_indent = len(raw) - len(raw.lstrip(" "))
        if cur_indent < indent:
            break  # 回到上层
        if cur_indent > indent:
            # 不应发生(上层会消费),防御性跳过
            idx += 1
            continue

        if stripped.startswith("- "):
            is_list = True
            item = stripped[2:].strip()
            result_list.append(_coerce(item))
            idx += 1
        else:
            is_list = False
            key, _, val = stripped.partition(":")
            key = key.strip()
            val = val.strip()
            if val:
                result_dict[key] = _coerce(val)
                idx += 1
            else:
                # 嵌套块:向下一级(+2)解析
                child, idx = _parse(lines, idx + 1, indent + 2)
                result_dict[key] = child

    return (result_list if is_list else result_dict), idx


class Policy:
    """风控基准规格的只读访问封装。"""

    def __init__(self, data: dict):
        self._d = data

    @classmethod
    def load(cls, path=None):
        if path is None:
            path = Path(__file__).parent / "policy.yaml"
        lines = Path(path).read_text(encoding="utf-8").splitlines()
        data, _ = _parse(lines, 0, 0)
        return cls(data)

    def __getitem__(self, key):
        return self._d[key]

    def get(self, key, default=None):
        return self._d.get(key, default)

    # ---- 便捷访问 ----
    @property
    def decisions(self):
        return self._d["decisions"]

    @property
    def rank(self):
        return self._d["decision_rank"]

    @property
    def hard_rules(self):
        return self._d["hard_rules"]

    @property
    def thresholds(self):
        return self._d["thresholds"]

    @property
    def protected_attributes(self):
        return self._d["protected_attributes"]

    @property
    def protected_values(self):
        return self._d["protected_values"]

    @property
    def tol(self):
        return self._d["tolerances"]


if __name__ == "__main__":
    # 自检:直接运行打印解析结果
    import json
    p = Policy.load()
    print(json.dumps(p._d, indent=2, ensure_ascii=False))
