"""Query layer. Aggregates come from SQLite; scores use the active weights."""

from __future__ import annotations

import json
from datetime import datetime, timedelta

from analysis.normalize import FINAL_LABELS, OUTCOME_LABELS, THREAT_BUCKETS, display_value
from analysis.risk import summarize_buckets
from core.database import Database
from core.settings import SettingsStore

SORTABLE = {
    "timestamp", "message_id", "sender", "recipient", "subject", "direction",
    "risk_level", "action_raw", "status_raw", "final_status", "threat_type",
    "threat_name", "source_ip", "outcome_class",
}


def _like(value: str) -> str:
    return f"%{value.strip()}%"


class AnalyticsService:
    def __init__(self, db: Database, settings: SettingsStore) -> None:
        self.db = db
        self.settings = settings

    def active_session(self) -> dict | None:
        session_id = self.settings.get("active_session_id")
        if session_id:
            row = self.db.query_one("SELECT * FROM sessions WHERE id = ?", (int(session_id),))
            if row:
                return self._session_row(row)
        row = self.db.query_one("SELECT * FROM sessions ORDER BY id DESC LIMIT 1")
        return self._session_row(row) if row else None

    def set_active_session(self, session_id: int) -> None:
        self.settings.set("active_session_id", int(session_id))

    def list_sessions(self) -> list[dict]:
        rows = self.db.query("SELECT * FROM sessions ORDER BY id DESC")
        return [self._session_row(row) for row in rows]

    def _session_row(self, row: dict | None) -> dict | None:
        if not row:
            return None
        files = json.loads(row.get("source_files") or "[]")
        return {
            **row,
            "source_files": files,
            "dataset_types": json.loads(row.get("dataset_types") or "[]"),
            "source_label": ", ".join(files) if files else "Veri mevcut değil",
        }

    def has_data(self) -> bool:
        row = self.db.query_one("SELECT COUNT(*) AS n FROM messages")
        return bool(row and row["n"])

    def _scope(self, filters: dict | None, *, force_session: bool = True) -> tuple[str, list]:
        filters = dict(filters or {})
        clauses = ["1=1"]
        params: list = []
        session_id = filters.get("session_id")
        if session_id is None and force_session:
            active = self.active_session()
            session_id = active["id"] if active else None
        if session_id:
            clauses.append("m.session_id = ?")
            params.append(int(session_id))
        if filters.get("date_from"):
            clauses.append("m.timestamp >= ?")
            params.append(f"{filters['date_from']} 00:00:00")
        if filters.get("date_to"):
            clauses.append("m.timestamp <= ?")
            params.append(f"{filters['date_to']} 23:59:59")
        if filters.get("direction") and filters["direction"] != "all":
            clauses.append("m.direction = ?")
            params.append(filters["direction"])
        if filters.get("sender"):
            clauses.append("m.sender LIKE ?")
            params.append(_like(filters["sender"]))
        if filters.get("recipient"):
            clauses.append("m.recipient LIKE ?")
            params.append(_like(filters["recipient"]))
        if filters.get("source_ip"):
            clauses.append("m.source_ip LIKE ?")
            params.append(_like(filters["source_ip"]))
        if filters.get("domain"):
            clauses.append("(m.sender_domain LIKE ? OR m.recipient_domain LIKE ?)")
            params.extend([_like(filters["domain"]), _like(filters["domain"])])
        if filters.get("final_status") and filters["final_status"] != "all":
            clauses.append("m.final_status = ?")
            params.append(filters["final_status"])
        if filters.get("risk_level") and filters["risk_level"] != "all":
            clauses.append("m.risk_level = ?")
            params.append(filters["risk_level"])
        if filters.get("risk_levels"):
            marks = ",".join("?" for _ in filters["risk_levels"])
            clauses.append(f"m.risk_level IN ({marks})")
            params.extend(filters["risk_levels"])
        if filters.get("threat_type") and filters["threat_type"] != "all":
            clauses.append("m.threat_type = ?")
            params.append(filters["threat_type"])
        if filters.get("action"):
            clauses.append("m.action_raw LIKE ?")
            params.append(_like(filters["action"]))
        if filters.get("search"):
            clauses.append(
                "(IFNULL(m.sender,'') LIKE ? OR IFNULL(m.recipient,'') LIKE ? "
                "OR IFNULL(m.subject,'') LIKE ? OR IFNULL(m.message_id,'') LIKE ? "
                "OR IFNULL(m.threat_name,'') LIKE ?)"
            )
            token = _like(filters["search"])
            params.extend([token, token, token, token, token])
        if filters.get("risky_only"):
            clauses.append("m.is_risky = 1")
        if filters.get("risky_delivered_only"):
            clauses.append("m.is_risky_delivered = 1")
        if filters.get("email"):
            clauses.append("(lower(m.sender) = ? OR lower(m.recipient) = ?)")
            email = filters["email"].lower()
            params.extend([email, email])
        if filters.get("email_role") == "received":
            clauses.append("lower(m.recipient) = ?")
            params.append(filters["email"].lower())
        elif filters.get("email_role") == "sent":
            clauses.append("lower(m.sender) = ?")
            params.append(filters["email"].lower())
        if filters.get("domain_exact"):
            clauses.append("(m.sender_domain = ? OR m.recipient_domain = ?)")
            params.extend([filters["domain_exact"].lower(), filters["domain_exact"].lower()])
        return " AND ".join(clauses), params

    def count_messages(self, filters: dict | None = None) -> int:
        where, params = self._scope(filters)
        row = self.db.query_one(f"SELECT COUNT(*) AS n FROM messages m WHERE {where}", params)
        return int(row["n"]) if row else 0

    def status_counts(self, filters: dict | None = None) -> dict[str, int]:
        where, params = self._scope(filters)
        rows = self.db.query(
            f"SELECT final_status, COUNT(*) AS n FROM messages m WHERE {where} GROUP BY final_status",
            params,
        )
        counts = {row["final_status"]: row["n"] for row in rows}
        total = sum(counts.values())
        distinct = self.db.query_one(
            f"SELECT COUNT(DISTINCT message_id) AS n FROM messages m WHERE {where} AND message_id IS NOT NULL",
            params,
        )
        return {
            "total": total,
            "distinct": int(distinct["n"]) if distinct else 0,
            "delivered": counts.get("delivered", 0),
            "stripped": counts.get("stripped", 0),
            "failed": counts.get("failed", 0),
            "blocked": counts.get("blocked", 0),
            "rejected": counts.get("rejected", 0),
            "quarantined": counts.get("quarantined", 0),
            "deleted": counts.get("deleted", 0),
            "pending": counts.get("pending", 0),
            "unknown": counts.get("unknown", 0),
        }

    def _previous_filters(self, filters: dict) -> dict | None:
        if not filters.get("date_from") or not filters.get("date_to"):
            return None
        start = datetime.strptime(filters["date_from"], "%Y-%m-%d")
        end = datetime.strptime(filters["date_to"], "%Y-%m-%d")
        days = (end - start).days + 1
        prev_end = start - timedelta(days=1)
        prev_start = prev_end - timedelta(days=days - 1)
        previous = dict(filters)
        previous["date_from"] = prev_start.strftime("%Y-%m-%d")
        previous["date_to"] = prev_end.strftime("%Y-%m-%d")
        if self.count_messages(previous) <= 0:
            return None
        return previous

    def dashboard(self, filters: dict | None = None) -> dict:
        filters = dict(filters or {})
        session = self.active_session()
        if not session:
            return self._empty_dashboard()
        counts = self.status_counts(filters)
        where, params = self._scope(filters)
        direction_rows = self.db.query(
            f"SELECT direction, COUNT(*) AS n FROM messages m WHERE {where} GROUP BY direction",
            params,
        )
        directions = {row["direction"]: row["n"] for row in direction_rows}
        risky_delivered = self.db.query_one(
            f"SELECT COUNT(*) AS n FROM messages m WHERE {where} AND is_risky_delivered = 1",
            params,
        )["n"]
        previous = self._previous_filters(filters)
        previous_counts = self.status_counts(previous) if previous else None
        trend = self.db.query(
            f"""
            SELECT substr(timestamp, 1, 10) AS day,
                   SUM(CASE WHEN direction = 'incoming' THEN 1 ELSE 0 END) AS incoming,
                   SUM(CASE WHEN direction = 'outgoing' THEN 1 ELSE 0 END) AS outgoing,
                   SUM(CASE WHEN final_status = 'delivered' THEN 1 ELSE 0 END) AS delivered,
                   SUM(CASE WHEN final_status IN ('blocked', 'rejected', 'quarantined', 'deleted') THEN 1 ELSE 0 END) AS blocked
            FROM messages m
            WHERE {where} AND timestamp IS NOT NULL
            GROUP BY day
            ORDER BY day
            """,
            params,
        )
        threat = self.db.query(
            f"SELECT risk_level, COUNT(*) AS n FROM messages m WHERE {where} GROUP BY risk_level",
            params,
        )
        threat_dist = {name: 0 for name in ("High", "Medium", "Low", "No Risk", "Unrated", "Unavailable")}
        for row in threat:
            threat_dist[row["risk_level"] or "Unavailable"] = row["n"]
        return {
            "has_data": counts["total"] > 0 or session is not None,
            "empty": counts["total"] == 0 and not self.has_data(),
            "session": session,
            "counts": counts,
            "incoming": directions.get("incoming", 0),
            "outgoing": directions.get("outgoing", 0),
            "internal": directions.get("internal", 0),
            "unknown_direction": directions.get("unknown", 0),
            "risky_delivered": risky_delivered,
            "comparison": previous_counts,
            "trend": trend,
            "threat_dist": threat_dist,
            "top_users": self.top_risky_users(filters, limit=8),
            "recent": self.recent_events(filters, limit=8),
        }

    def _empty_dashboard(self) -> dict:
        return {
            "has_data": False,
            "empty": True,
            "session": None,
            "counts": {key: 0 for key in (
                "total", "distinct", "delivered", "stripped", "failed", "blocked",
                "rejected", "quarantined", "deleted", "pending", "unknown",
            )},
            "incoming": 0,
            "outgoing": 0,
            "internal": 0,
            "unknown_direction": 0,
            "risky_delivered": 0,
            "comparison": None,
            "trend": [],
            "threat_dist": {name: 0 for name in ("High", "Medium", "Low", "No Risk", "Unrated", "Unavailable")},
            "top_users": [],
            "recent": [],
        }

    def recent_events(self, filters: dict | None = None, limit: int = 12) -> list[dict]:
        where, params = self._scope(filters)
        rows = self.db.query(
            f"""
            SELECT id, timestamp, sender, recipient, subject, threat_name, threat_type,
                   risk_level, final_status, outcome_class, message_id
            FROM messages m
            WHERE {where} AND is_risky = 1
            ORDER BY timestamp DESC, id DESC
            LIMIT ?
            """,
            [*params, limit],
        )
        for row in rows:
            row["final_label"] = OUTCOME_LABELS.get(row["outcome_class"], FINAL_LABELS.get(row["final_status"], row["final_status"]))
        return rows

    def top_risky_users(self, filters: dict | None = None, limit: int = 10) -> list[dict]:
        users = self.user_rows(filters)
        risky = [user for user in users if (user["exposure"]["score"] or 0) > 0 or user["high_received"] > 0]
        risky.sort(key=lambda item: (item["exposure"]["score"] or -1, item["high_received"]), reverse=True)
        return risky[:limit]

    def user_rows(self, filters: dict | None = None) -> list[dict]:
        where, params = self._scope(filters)
        rows = self.db.query(
            f"""
            SELECT lower(recipient) AS email, risk_level, final_status, threat_type, COUNT(*) AS n
            FROM messages m
            WHERE {where} AND recipient IS NOT NULL AND recipient != ''
            GROUP BY email, risk_level, final_status, threat_type
            """,
            params,
        )
        sent_rows = self.db.query(
            f"""
            SELECT lower(sender) AS email, risk_level, final_status, threat_type, direction, COUNT(*) AS n
            FROM messages m
            WHERE {where} AND sender IS NOT NULL AND sender != ''
            GROUP BY email, risk_level, final_status, threat_type, direction
            """,
            params,
        )
        received_counts = self.db.query(
            f"""
            SELECT lower(recipient) AS email,
                   COUNT(*) AS received,
                   SUM(CASE WHEN direction = 'internal' THEN 1 ELSE 0 END) AS internal_received,
                   SUM(CASE WHEN risk_level = 'High' THEN 1 ELSE 0 END) AS high_received,
                   SUM(CASE WHEN is_risky_delivered = 1 THEN 1 ELSE 0 END) AS risky_delivered,
                   SUM(CASE WHEN final_status = 'delivered' THEN 1 ELSE 0 END) AS delivered
            FROM messages m
            WHERE {where} AND recipient IS NOT NULL AND recipient != ''
            GROUP BY email
            """,
            params,
        )
        sent_counts = self.db.query(
            f"""
            SELECT lower(sender) AS email,
                   COUNT(*) AS sent,
                   SUM(CASE WHEN direction = 'internal' THEN 1 ELSE 0 END) AS internal_sent,
                   SUM(CASE WHEN direction = 'outgoing' THEN 1 ELSE 0 END) AS external_sent,
                   SUM(CASE WHEN is_risky = 1 THEN 1 ELSE 0 END) AS risky_sent
            FROM messages m
            WHERE {where} AND sender IS NOT NULL AND sender != ''
            GROUP BY email
            """,
            params,
        )
        internal = set(self.settings.internal_domains())
        by_email: dict[str, dict] = {}

        def ensure(email: str) -> dict:
            if email not in by_email:
                domain = email.split("@")[-1] if "@" in email else ""
                by_email[email] = {
                    "email": email,
                    "domain": domain,
                    "internal": (not internal) or domain in internal,
                    "sent": 0,
                    "received": 0,
                    "internal_sent": 0,
                    "external_sent": 0,
                    "delivered": 0,
                    "high_received": 0,
                    "risky_delivered": 0,
                    "risky_sent": 0,
                    "recv_buckets": [],
                    "sent_buckets": [],
                }
            return by_email[email]

        for row in received_counts:
            item = ensure(row["email"])
            item.update({
                "received": row["received"],
                "delivered": row["delivered"] or 0,
                "high_received": row["high_received"] or 0,
                "risky_delivered": row["risky_delivered"] or 0,
            })
        for row in sent_counts:
            item = ensure(row["email"])
            item["sent"] = row["sent"]
            item["internal_sent"] = row["internal_sent"] or 0
            item["external_sent"] = row["external_sent"] or 0
            item["risky_sent"] = row["risky_sent"] or 0
        for row in rows:
            ensure(row["email"])["recv_buckets"].append({
                "risk_level": row["risk_level"],
                "final_status": row["final_status"],
                "threat_type": row["threat_type"],
                "count": row["n"],
            })
        for row in sent_rows:
            ensure(row["email"])["sent_buckets"].append({
                "risk_level": row["risk_level"],
                "final_status": row["final_status"],
                "threat_type": row["threat_type"],
                "count": row["n"],
            })
        risk_settings = self.settings.get("risk")
        result = []
        for item in by_email.values():
            if internal and not item["internal"]:
                continue
            item["exposure"] = summarize_buckets(item.pop("recv_buckets"), risk_settings)
            item["outbound"] = summarize_buckets(item.pop("sent_buckets"), risk_settings)
            result.append(item)
        return result

    def user_kpis(self, filters: dict | None = None) -> dict:
        users = self.user_rows(filters)
        return {
            "users": len(users),
            "sent": sum(user["sent"] for user in users),
            "received": sum(user["received"] for user in users),
            "high": sum(1 for user in users if user["exposure"]["category"] == "Yüksek"),
            "critical": sum(1 for user in users if user["exposure"]["category"] == "Kritik"),
            "risky_outbound": sum(1 for user in users if (user["outbound"]["score"] or 0) >= 25),
        }

    def user_detail(self, email: str, filters: dict | None = None) -> dict:
        filters = dict(filters or {})
        filters["email"] = email
        scoped = dict(filters)
        received = self.message_page({**filters, "email_role": "received", "email": email}, page=1, page_size=1)
        sent = self.message_page({**filters, "email_role": "sent", "email": email}, page=1, page_size=1)
        users = [user for user in self.user_rows(scoped) if user["email"] == email.lower()]
        profile = users[0] if users else None
        where, params = self._scope({**filters, "email": email})
        trend = self.db.query(
            f"""
            SELECT substr(timestamp, 1, 10) AS day,
                   SUM(CASE WHEN lower(recipient) = ? THEN 1 ELSE 0 END) AS incoming,
                   SUM(CASE WHEN lower(sender) = ? THEN 1 ELSE 0 END) AS outgoing
            FROM messages m
            WHERE {where} AND timestamp IS NOT NULL
            GROUP BY day ORDER BY day
            """,
            [email.lower(), email.lower(), *params],
        )
        threats = self.db.query(
            f"""
            SELECT IFNULL(threat_type, 'Yok') AS threat_type, COUNT(*) AS n
            FROM messages m WHERE {where} AND is_risky = 1
            GROUP BY threat_type ORDER BY n DESC
            """,
            params,
        )
        delivery = self.db.query(
            f"SELECT final_status, COUNT(*) AS n FROM messages m WHERE {where} GROUP BY final_status",
            params,
        )
        history = self.db.query(
            """
            SELECT s.id, s.imported_at, s.period_start, s.period_end,
                   SUM(CASE WHEN lower(m.recipient) = ? AND m.is_risky_delivered = 1 THEN 1 ELSE 0 END) AS risky_delivered,
                   SUM(CASE WHEN lower(m.recipient) = ? THEN 1 ELSE 0 END) AS received
            FROM messages m JOIN sessions s ON s.id = m.session_id
            WHERE lower(m.sender) = ? OR lower(m.recipient) = ?
            GROUP BY s.id
            ORDER BY s.id
            """,
            (email.lower(), email.lower(), email.lower(), email.lower()),
        )
        return {
            "email": email,
            "profile": profile,
            "received_total": received["total"],
            "sent_total": sent["total"],
            "trend": trend,
            "threats": threats,
            "delivery": delivery,
            "history": history,
            "domain": email.split("@")[-1] if "@" in email else "",
        }

    def message_page(self, filters: dict | None = None, *, page: int = 1, page_size: int = 50, sort: str = "timestamp", descending: bool = True) -> dict:
        where, params = self._scope(filters)
        sort_column = sort if sort in SORTABLE else "timestamp"
        direction = "DESC" if descending else "ASC"
        total = self.db.query_one(f"SELECT COUNT(*) AS n FROM messages m WHERE {where}", params)["n"]
        offset = max(page - 1, 0) * page_size
        rows = self.db.query(
            f"""
            SELECT id, timestamp, message_id, sender, recipient, subject, direction,
                   risk_level, action_raw, status_raw, final_status, outcome_class,
                   threat_type, threat_name, source_ip, policy, rule_name, description,
                   delivery_confidence
            FROM messages m
            WHERE {where}
            ORDER BY {sort_column} {direction}, id DESC
            LIMIT ? OFFSET ?
            """,
            [*params, page_size, offset],
        )
        for row in rows:
            row["final_label"] = OUTCOME_LABELS.get(row["outcome_class"], display_value(row["final_status"]))
            row["direction_label"] = {
                "incoming": "Gelen",
                "outgoing": "Giden",
                "internal": "İç",
                "unknown": "Bilinmiyor",
            }.get(row["direction"], "Veri mevcut değil")
        return {"rows": rows, "total": total, "page": page, "page_size": page_size}

    def message_detail(self, row_id: int) -> dict | None:
        row = self.db.query_one("SELECT * FROM messages WHERE id = ?", (row_id,))
        if not row:
            return None
        events = self.db.query(
            "SELECT * FROM events WHERE message_row_id = ? ORDER BY timestamp, id",
            (row_id,),
        )
        row["events"] = events
        row["final_label"] = OUTCOME_LABELS.get(row["outcome_class"], display_value(row["final_status"]))
        row["raw"] = json.loads(row.get("raw_json") or "{}")
        return row

    def risky_summary(self, filters: dict | None = None) -> dict:
        where, params = self._scope(filters)
        row = self.db.query_one(
            f"""
            SELECT
                SUM(CASE WHEN is_risky_delivered = 1 THEN 1 ELSE 0 END) AS total,
                SUM(CASE WHEN is_risky_delivered = 1 AND risk_level = 'High' THEN 1 ELSE 0 END) AS high,
                SUM(CASE WHEN is_risky_delivered = 1 AND risk_level = 'Medium' THEN 1 ELSE 0 END) AS medium,
                SUM(CASE WHEN final_status = 'delivered' AND threat_type = 'Phishing' THEN 1 ELSE 0 END) AS phishing,
                SUM(CASE WHEN final_status = 'delivered' AND threat_type = 'Malware' THEN 1 ELSE 0 END) AS malware,
                SUM(CASE WHEN final_status = 'delivered' AND threat_type = 'Suspicious URL' THEN 1 ELSE 0 END) AS url
            FROM messages m WHERE {where}
            """,
            params,
        )
        return {key: int(row[key] or 0) for key in row} if row else {}

    def security_summary(self, filters: dict | None = None) -> dict:
        where, params = self._scope(filters)
        rows = self.db.query(
            f"""
            SELECT IFNULL(threat_type, 'Belirtilmedi') AS threat_type, COUNT(*) AS n,
                   SUM(CASE WHEN is_risky_delivered = 1 THEN 1 ELSE 0 END) AS delivered
            FROM messages m
            WHERE {where} AND (is_risky = 1 OR threat_type IS NOT NULL)
            GROUP BY threat_type
            ORDER BY n DESC
            """,
            params,
        )
        names = self.db.query(
            f"""
            SELECT IFNULL(threat_name, 'Veri mevcut değil') AS threat_name,
                   IFNULL(threat_type, 'Other') AS threat_type,
                   risk_level, COUNT(*) AS n
            FROM messages m
            WHERE {where} AND threat_name IS NOT NULL AND threat_name != ''
            GROUP BY threat_name, threat_type, risk_level
            ORDER BY n DESC
            LIMIT 30
            """,
            params,
        )
        present = {row["threat_type"]: row for row in rows}
        ordered = []
        for bucket in (*THREAT_BUCKETS, "Belirtilmedi"):
            if bucket in present:
                ordered.append(present[bucket])
        return {"groups": ordered, "names": names}

    def domain_summary(self, filters: dict | None = None) -> dict:
        where, params = self._scope(filters)

        def top(column: str, extra: str = "") -> list[dict]:
            return self.db.query(
                f"""
                SELECT {column} AS domain, COUNT(*) AS n
                FROM messages m
                WHERE {where} AND {column} IS NOT NULL AND {column} != '' {extra}
                GROUP BY {column}
                ORDER BY n DESC
                LIMIT 12
                """,
                params,
            )

        return {
            "incoming": top("sender_domain", "AND direction = 'incoming'"),
            "outgoing": top("recipient_domain", "AND direction = 'outgoing'"),
            "blocked": top("sender_domain", "AND final_status IN ('blocked','rejected','quarantined','deleted')"),
            "risky": top("sender_domain", "AND is_risky = 1 AND direction = 'incoming'"),
            "phishing": top("sender_domain", "AND threat_type = 'Phishing'"),
            "malware": top("sender_domain", "AND threat_type = 'Malware'"),
        }

    def threat_intelligence(self, filters: dict | None = None) -> list[dict]:
        where, params = self._scope(filters)
        return self.db.query(
            f"""
            SELECT IFNULL(threat_name, 'Veri mevcut değil') AS threat_name,
                   IFNULL(threat_type, 'Other') AS threat_type,
                   IFNULL(engine, 'Veri mevcut değil') AS engine,
                   risk_level,
                   COUNT(*) AS detections,
                   SUM(CASE WHEN is_risky_delivered = 1 THEN 1 ELSE 0 END) AS delivered,
                   COUNT(DISTINCT recipient) AS users,
                   MAX(timestamp) AS last_seen
            FROM messages m
            WHERE {where} AND is_risky = 1
            GROUP BY threat_name, threat_type, engine, risk_level
            ORDER BY detections DESC
            LIMIT 100
            """,
            params,
        )

    def history_trends(self) -> dict:
        sessions = self.list_sessions()
        for session in sessions:
            span = _span_days(session.get("period_start"), session.get("period_end"))
            session["granularity"] = "daily" if span <= 1 else "weekly" if span <= 7 else "monthly"
            exposure = self.db.query_one(
                """
                SELECT AVG(score_proxy) AS avg_score FROM (
                    SELECT recipient, SUM(CASE WHEN risk_level = 'High' AND is_risky_delivered = 1 THEN 20
                                               WHEN risk_level = 'Medium' AND is_risky_delivered = 1 THEN 8
                                               ELSE 0 END) AS score_proxy
                    FROM messages WHERE session_id = ? AND recipient IS NOT NULL
                    GROUP BY recipient
                )
                """,
                (session["id"],),
            )
            session["exposure_proxy"] = round(exposure["avg_score"] or 0, 1) if exposure else None
        return {"sessions": sessions}

    def delete_session(self, session_id: int) -> None:
        self.db.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
        active = self.settings.get("active_session_id")
        if active and int(active) == int(session_id):
            latest = self.db.query_one("SELECT id FROM sessions ORDER BY id DESC LIMIT 1")
            self.settings.set("active_session_id", latest["id"] if latest else None)
        self.db.commit()

    def delete_all(self) -> None:
        self.db.execute("DELETE FROM sessions")
        self.settings.set("active_session_id", None)
        self.db.commit()

    def apply_retention(self) -> int:
        days = int(self.settings.get("retention_days") or 0)
        if days <= 0:
            return 0
        cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
        rows = self.db.query("SELECT id FROM sessions WHERE imported_at < ?", (cutoff,))
        for row in rows:
            self.delete_session(row["id"])
        return len(rows)

    def save_profile(self, name: str, dataset_type: str, mapping: dict) -> None:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.db.execute(
            """
            INSERT INTO column_profiles(name, dataset_type, mapping_json, created_at)
            VALUES(?,?,?,?)
            ON CONFLICT(name) DO UPDATE SET dataset_type = excluded.dataset_type,
                mapping_json = excluded.mapping_json, created_at = excluded.created_at
            """,
            (name, dataset_type, json.dumps(mapping), now),
        )
        self.db.commit()

    def profiles(self) -> list[dict]:
        rows = self.db.query("SELECT * FROM column_profiles ORDER BY name")
        for row in rows:
            row["mapping"] = json.loads(row["mapping_json"])
        return rows


def _span_days(start: str | None, end: str | None) -> int:
    if not start or not end:
        return 999
    try:
        a = datetime.strptime(start[:10], "%Y-%m-%d")
        b = datetime.strptime(end[:10], "%Y-%m-%d")
    except ValueError:
        return 999
    return abs((b - a).days)
