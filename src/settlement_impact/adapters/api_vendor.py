"""院内厂商正式接口适配器：REST 增量 + HL7 v2 ORU^R01 回执。

认证头从环境变量读（$VENDOR_TOKEN / $VENDOR_BASE_URL）；分页拉取、回执错误码、
超时、部分成功、幂等重投都有结构化语义。测试用本地协议替身（不是最终对接方式）。
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Callable, Mapping, Sequence

from ..canonical import FEE_CATEGORIES, SettlementRow
from ..errors import Issue
from .canonical import SettlementBatch

# 请求器协议：httpx 风格，返回 (status_code, json_body)。测试替身注入。
Requester = Callable[[str, str, Mapping[str, str]], tuple[int, dict]]


@dataclass
class VendorResult:
    """一次接口取数的结构化结果。"""

    batch: SettlementBatch
    receipt_errors: list[Issue] = field(default_factory=list)
    partial: bool = False
    failed_items: list[str] = field(default_factory=list)
    idempotent_replay: bool = False

    def summary(self) -> str:
        return (
            f"取回 {len(self.batch.rows)} 行｜部分成功={self.partial}"
            f"｜失败 {len(self.failed_items)} 条｜回执错误 {len(self.receipt_errors)} 条"
        )


def _vendor_creds() -> tuple[str, str]:
    return os.environ.get("VENDOR_BASE_URL", "").rstrip("/"), os.environ.get("VENDOR_TOKEN", "")


def _headers(token: str, idempotency_key: str = "") -> dict[str, str]:
    h = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
    if idempotency_key:
        h["Idempotency-Key"] = idempotency_key
    return h


def _to_decimal(raw: object) -> Decimal:
    try:
        return Decimal(str(raw if raw is not None else "0").replace(",", ""))
    except (InvalidOperation, ValueError):
        return Decimal("0")


def _row_from_payload(item: Mapping[str, object], row_no: int, issues: list[Issue]) -> SettlementRow | None:
    """把厂商私有字段名映射到 SettlementRow；缺字段记 MISSING_COLUMN 并留行号。"""
    list_no = str(item.get("清单流水号") or item.get("list_no") or "").strip()
    if not list_no:
        issues.append(Issue("MISSING_COLUMN", "厂商条目缺结算清单流水号", row_no=row_no))
        return None
    fees_raw = item.get("费用分项") or {}
    fees: dict[str, Decimal] = {}
    for name in FEE_CATEGORIES:
        value = (fees_raw.get(name) if isinstance(fees_raw, Mapping) else None) or item.get(name) or 0
        fees[name] = _to_decimal(value)
    return SettlementRow(
        list_no=list_no,
        period=str(item.get("结算期间") or "").strip(),
        dept_name=str(item.get("科别") or "").strip(),
        main_diagnosis_name=str(item.get("主要诊断名称") or "").strip(),
        main_diagnosis_code=str(item.get("主要诊断代码") or "").strip(),
        drg_code=str(item.get("病组码") or "").strip(),
        total_amount=_to_decimal(item.get("金额合计")),
        fees=fees,
        admit_date=str(item.get("入院日期") or "").strip(),
        discharge_date=str(item.get("出院日期") or "").strip(),
        medical_type=str(item.get("医疗类型") or "").strip(),
        treatment_category=str(item.get("治疗类别") or "").strip(),
        physician="",
        remark=str(item.get("备注") or "").strip(),
        source_row_no=row_no,
        raw={str(k): str(v) for k, v in item.items()},
    )


def fetch_increments(
    period: str,
    requester: Requester | None = None,
    idempotency_key: str = "",
    max_pages: int = 20,
) -> VendorResult:
    """分页拉取增量结算；识别回执错误码、超时、部分成功、幂等重投。"""
    base_url, token = _vendor_creds()
    issues: list[Issue] = []
    receipt_errors: list[Issue] = []
    failed_items: list[str] = []
    rows: list[SettlementRow] = []
    partial = False
    replay = False

    def do_request(url: str) -> tuple[int, dict]:
        if requester is None:
            # 真实路径：httpx 同步客户端（院内网络）；无 token 时也不伪造默认凭据
            import httpx

            resp = httpx.get(url, headers=_headers(token, idempotency_key), timeout=30.0)
            return resp.status_code, resp.json()
        return requester(url, "GET", _headers(token, idempotency_key))

    page = 1
    while page <= max_pages:
        url = f"{base_url}/api/v1/settlements?period={period}&page={page}"
        try:
            status, body = do_request(url)
        except TimeoutError:
            issues.append(Issue("VENDOR_TIMEOUT", f"厂商接口第 {page} 页超时"))
            partial = True
            break
        except Exception as exc:
            issues.append(Issue("VENDOR_ERROR_CODE", f"厂商接口第 {page} 页异常：{exc}"))
            partial = True
            break

        code = str(body.get("code", status))
        if status >= 400 or (code not in ("0", "200", "OK")):
            receipt_errors.append(Issue("VENDOR_ERROR_CODE", f"回执错误码 {code}：{body.get('message', '')}", row_no=page))
            partial = True
            break

        if body.get("idempotent_replay"):
            replay = True
        for item in body.get("items", []):
            if item.get("status") == "failed":
                failed_items.append(str(item.get("id", "")))
                continue
            row = _row_from_payload(item, len(rows) + 1, issues)
            if row is not None:
                rows.append(row)
        if failed_items:
            partial = True
        if not body.get("has_more"):
            break
        page += 1

    batch = SettlementBatch(meta=None, rows=rows, issues=issues)  # type: ignore[arg-type]
    return VendorResult(
        batch=batch,
        receipt_errors=receipt_errors,
        partial=partial,
        failed_items=failed_items,
        idempotent_replay=replay,
    )


def parse_hl7_oru(message: str) -> SettlementBatch:
    """HL7 v2 ORU^R01 解析分支：段字段映射到 SettlementRow，缺字段留行号。"""
    issues: list[Issue] = []
    rows: list[SettlementRow] = []
    segments = [seg.strip() for seg in message.replace("\r", "\n").split("\n") if seg.strip()]
    if not any(seg.startswith("MSH") for seg in segments):
        issues.append(Issue("VENDOR_ERROR_CODE", "HL7 报文缺 MSH 段"))
        return SettlementBatch(meta=None, rows=rows, issues=issues)  # type: ignore[arg-type]

    current: dict[str, str] = {}
    for seg in segments:
        fields = seg.split("|")
        seg_type = fields[0]
        if seg_type == "PID":
            current["清单流水号"] = fields[3] if len(fields) > 3 else ""
        elif seg_type == "PV1":
            # 就诊科室在 PV1-3；部分厂商把科别塞在 PV1-10（住院科室）
            dept = fields[3] if len(fields) > 3 and fields[3].strip() else ""
            if not dept and len(fields) > 10:
                dept = fields[10]
            current["科别"] = dept
        elif seg_type == "OBR":
            current["结算期间"] = fields[7] if len(fields) > 7 else ""
            current["病组码"] = fields[4] if len(fields) > 4 else ""
        elif seg_type == "OBX" and current:
            obs = fields[3] if len(fields) > 3 else ""
            value = fields[5] if len(fields) > 5 else ""
            if obs in FEE_CATEGORIES:
                current[obs] = value
            elif obs == "金额合计":
                current["金额合计"] = value
        elif seg_type == "ORU" or seg_type == "NTE":
            if current:
                row = _row_from_payload(current, len(rows) + 1, issues)
                if row is not None:
                    rows.append(row)
                current = {}
    if current:
        row = _row_from_payload(current, len(rows) + 1, issues)
        if row is not None:
            rows.append(row)
    return SettlementBatch(meta=None, rows=rows, issues=issues)  # type: ignore[arg-type]
