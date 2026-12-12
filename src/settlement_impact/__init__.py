"""医保清算科室影响分析系统。

把医保办投递的清算反馈与院内成本口径对齐，逐行给出带三处依据锚点的差异清单，
供医保办结算专员逐条人工确认后再装订成经营分析会材料。
"""

__version__ = "0.1.0"
__all__ = ["analysis", "canonical", "core", "adapters", "dictionaries", "errors", "export"]
