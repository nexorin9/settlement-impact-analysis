"""SQLite DAO：状态与审计同事务，审计链可逐条回溯三处锚点。

批次指纹与幂等键入库：重复投递同一批次产生的重复差异条数为 0。
跨期读取：按结算期间检索历史批次与结论，作为下一期历史基线入口。
"""
from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Mapping, Sequence

from ..canonical import EvidenceAnchor

SCHEMA = Path(__file__).with_name("schema.sql")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _uid(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


class Store:
    """SQLite 存储。默认内存库（测试用）；传 path 则落盘。"""

    def __init__(self, path: str | Path | None = None):
        self.path = str(path) if path else ":memory:"
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA.read_text(encoding="utf-8"))
        self.conn.commit()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """状态与审计同事务：任一方抛错则整体回滚。"""
        cur = self.conn.cursor()
        cur.execute("BEGIN")
        try:
            yield self.conn
        except Exception:
            self.conn.rollback()
            raise
        else:
            self.conn.commit()

    # --- 批次 ---
    def register_batch(
        self,
        fingerprint: str,
        period: str,
        granularity: str = "",
        region: str = "",
        source_path: str = "",
        grouping_version: str = "",
    ) -> tuple[str, bool]:
        """返回 (batch_id, 是否新登记)。重复指纹返回既有 batch_id。"""
        row = self.conn.execute(
            "SELECT batch_id FROM batches WHERE fingerprint=?", (fingerprint,)
        ).fetchone()
        if row:
            return row["batch_id"], False
        batch_id = _uid("batch")
        self.conn.execute(
            "INSERT INTO batches(batch_id,period,granularity,region,source_path,fingerprint,grouping_version,created_at)"
            " VALUES(?,?,?,?,?,?,?,?)",
            (batch_id, period, granularity, region, source_path, fingerprint, grouping_version, _now()),
        )
        self.conn.commit()
        return batch_id, True

    def history_by_period(self, period: str) -> list[dict]:
        """跨期读取：按期间检索历史批次与差异结论。"""
        rows = self.conn.execute(
            "SELECT b.batch_id, d.diff_id, d.list_no, d.dept_name, d.state, d.amount_diff"
            " FROM batches b JOIN differences d ON d.batch_id=b.batch_id"
            " WHERE b.period=? ORDER BY b.created_at",
            (period,),
        ).fetchall()
        return [dict(r) for r in rows]

    # --- 差异 + 锚点 + 审计（同事务） ---
    def put_difference(
        self,
        batch_id: str,
        list_no: str,
        dept_name: str,
        idempotency_key: str,
        anchors: Sequence[EvidenceAnchor],
        operator: str = "system",
        basis_refs: Sequence[str] = (),
        diff_type: str = "",
        drg_code: str = "",
        amount_diff: str = "",
        model_meta: Mapping[str, object] | None = None,
        state: str = "未核对",
        fail_after_difference: bool = False,
    ) -> tuple[str, bool]:
        """写差异 + 锚点 + 审计，三者在同事务；重复幂等键返回 (既有 id, False)。

        fail_after_difference=True 用于测试：写完差异后抛错，验证事务回滚。
        """
        existing = self.conn.execute(
            "SELECT diff_id FROM differences WHERE batch_id=? AND idempotency_key=?",
            (batch_id, idempotency_key),
        ).fetchone()
        if existing:
            return existing["diff_id"], False

        diff_id = _uid("diff")
        now = _now()
        with self.transaction() as conn:
            conn.execute(
                "INSERT INTO differences(diff_id,batch_id,list_no,dept_name,drg_code,diff_type,state,"
                "idempotency_key,amount_diff,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
                (diff_id, batch_id, list_no, dept_name, drg_code, diff_type, state,
                 idempotency_key, amount_diff, now),
            )
            if fail_after_difference:
                raise RuntimeError("注入失败：验证状态与审计同事务")
            for anchor in anchors:
                conn.execute(
                    "INSERT INTO anchors(anchor_id,diff_id,kind,label,source_ref,locator,excerpt)"
                    " VALUES(?,?,?,?,?,?,?)",
                    (_uid("anc"), diff_id, anchor.kind, anchor.label, anchor.source_ref,
                     anchor.locator, anchor.excerpt),
                )
            conn.execute(
                "INSERT INTO audit_log(audit_id,diff_id,who,when_at,from_state,to_state,basis_refs,model_meta,note)"
                " VALUES(?,?,?,?,?,?,?,?,?)",
                (_uid("aud"), diff_id, operator, now, "", state,
                 json.dumps(list(basis_refs), ensure_ascii=False),
                 json.dumps(dict(model_meta or {}), ensure_ascii=False), "差异落库"),
            )
        return diff_id, True

    def transition(
        self,
        diff_id: str,
        from_state: str,
        to_state: str,
        operator: str,
        basis_refs: Sequence[str] = (),
        model_meta: Mapping[str, object] | None = None,
        fail: bool = False,
    ) -> None:
        """状态迁移 + 审计同事务。"""
        now = _now()
        with self.transaction() as conn:
            conn.execute(
                "UPDATE differences SET state=? WHERE diff_id=? AND state=?",
                (to_state, diff_id, from_state),
            )
            if fail:
                raise RuntimeError("注入失败：验证状态与审计同事务")
            conn.execute(
                "INSERT INTO transitions(trx_id,diff_id,from_state,to_state,operator,basis_refs,at)"
                " VALUES(?,?,?,?,?,?,?)",
                (_uid("trx"), diff_id, from_state, to_state, operator,
                 json.dumps(list(basis_refs), ensure_ascii=False), now),
            )
            conn.execute(
                "INSERT INTO audit_log(audit_id,diff_id,who,when_at,from_state,to_state,basis_refs,model_meta,note)"
                " VALUES(?,?,?,?,?,?,?,?,?)",
                (_uid("aud"), diff_id, operator, now, from_state, to_state,
                 json.dumps(list(basis_refs), ensure_ascii=False),
                 json.dumps(dict(model_meta or {}), ensure_ascii=False), "状态迁移"),
            )

    def audit_chain(self, diff_id: str) -> dict:
        """任取一条差异 → 回溯三处锚点 + 状态历史 + 审计。"""
        diff = self.conn.execute("SELECT * FROM differences WHERE diff_id=?", (diff_id,)).fetchone()
        if diff is None:
            return {}
        anchors = [dict(r) for r in self.conn.execute(
            "SELECT kind,label,source_ref,locator,excerpt FROM anchors WHERE diff_id=?", (diff_id,)
        )]
        audits = [dict(r) for r in self.conn.execute(
            "SELECT who,when_at,from_state,to_state,basis_refs,model_meta,note FROM audit_log"
            " WHERE diff_id=? ORDER BY when_at", (diff_id,)
        )]
        return {"difference": dict(diff), "anchors": anchors, "audit": audits}

    def count_differences(self, batch_id: str) -> int:
        return self.conn.execute(
            "SELECT COUNT(*) AS n FROM differences WHERE batch_id=?", (batch_id,)
        ).fetchone()["n"]

    def close(self) -> None:
        self.conn.close()
