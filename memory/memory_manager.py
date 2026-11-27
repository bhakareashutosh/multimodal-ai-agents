"""Short-term (session) and Long-term (SQLite) memory manager with transparent privacy controls."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
import re
import time
from typing import Any

from core.logging_utils import redact_secrets
from memory.database import MemoryDatabase


@dataclass
class ConversationTurn:
    """Single message turn stored in short-term memory."""

    role: str
    content: str
    modality: str = "text"
    agent_name: str = ""
    timestamp: float = field(default_factory=time.time)


class ShortTermMemory:
    """In-memory session context tracking conversation history and current troubleshooting state."""

    def __init__(self, max_turns_per_session: int = 40) -> None:
        self._max_turns = max_turns_per_session
        self._turns: dict[str, list[ConversationTurn]] = {}
        self._state: dict[str, dict[str, Any]] = {}

    def add_turn(
        self,
        session_id: str,
        role: str,
        content: str,
        modality: str = "text",
        agent_name: str = "",
    ) -> None:
        # Never persist raw secrets in memory
        clean_content = redact_secrets(content)
        bucket = self._turns.setdefault(session_id, [])
        bucket.append(
            ConversationTurn(
                role=role,
                content=clean_content,
                modality=modality,
                agent_name=agent_name,
            )
        )
        if len(bucket) > self._max_turns:
            self._turns[session_id] = bucket[-self._max_turns :]

    def get_history(self, session_id: str, limit: int = 15) -> list[dict[str, Any]]:
        turns = self._turns.get(session_id, [])[-limit:]
        return [
            {
                "role": t.role,
                "content": t.content,
                "modality": t.modality,
                "agent_name": t.agent_name,
                "timestamp": t.timestamp,
            }
            for t in turns
        ]

    def update_state(self, session_id: str, **kwargs: Any) -> dict[str, Any]:
        session_state = self._state.setdefault(session_id, {})
        for k, v in kwargs.items():
            session_state[k] = redact_secrets(v) if isinstance(v, str) else v
        return dict(session_state)

    def get_state(self, session_id: str) -> dict[str, Any]:
        return dict(self._state.get(session_id, {}))

    def clear_session(self, session_id: str) -> None:
        self._turns.pop(session_id, None)
        self._state.pop(session_id, None)


class LongTermMemory:
    """SQLite-backed long-term memory storing user preferences and sanitized lab incidents."""

    def __init__(self, database: MemoryDatabase) -> None:
        self.db = database

    def set_preference(self, user_id: str, key: str, value: str) -> None:
        clean_val = redact_secrets(str(value).strip())
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO user_preferences (user_id, pref_key, pref_value, updated_at)
                VALUES (?, ?, ?, datetime('now'))
                ON CONFLICT(user_id, pref_key)
                DO UPDATE SET pref_value = excluded.pref_value, updated_at = datetime('now')
                """,
                (user_id.strip(), key.strip(), clean_val),
            )

    def get_preferences(self, user_id: str) -> dict[str, str]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT pref_key, pref_value FROM user_preferences WHERE user_id = ? ORDER BY pref_key",
                (user_id.strip(),),
            ).fetchall()
        return {row["pref_key"]: row["pref_value"] for row in rows}

    def record_incident(
        self,
        user_id: str,
        session_id: str,
        environment: str,
        error_signature: str,
        problem_summary: str,
        root_cause: str,
        resolution_summary: str,
    ) -> int:
        """Persist sanitized diagnostic summary (never stores raw uploaded screenshots or audio)."""
        with self.db.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO past_incidents (
                    user_id, session_id, environment, error_signature,
                    problem_summary, root_cause, resolution_summary
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id.strip(),
                    session_id.strip(),
                    environment.strip(),
                    redact_secrets(error_signature.strip()[:240]),
                    redact_secrets(problem_summary.strip()[:1000]),
                    redact_secrets(root_cause.strip()[:1000]),
                    redact_secrets(resolution_summary.strip()[:1500]),
                ),
            )
            return int(cursor.lastrowid or 0)

    def search_incidents(
        self,
        query: str = "",
        user_id: str | None = None,
        environment: str | None = None,
        limit: int = 5,
    ) -> list[dict[str, Any]]:
        """Retrieve relevant previously encountered lab issues ranked by keyword overlap and recency."""
        sql = "SELECT * FROM past_incidents WHERE 1=1"
        params: list[Any] = []
        if user_id:
            sql += " AND user_id = ?"
            params.append(user_id.strip())
        if environment:
            sql += " AND LOWER(environment) = LOWER(?)"
            params.append(environment.strip())
        sql += " ORDER BY id DESC LIMIT 50"

        with self.db.connect() as conn:
            rows = [dict(r) for r in conn.execute(sql, params).fetchall()]

        tokens = [
            tok
            for tok in re.findall(r"[a-z0-9_\-]{3,}", (query or "").lower())
            if tok not in {"the", "and", "error", "for", "with", "from"}
        ]
        if not tokens:
            return rows[:limit]

        scored: list[tuple[int, dict[str, Any]]] = []
        for row in rows:
            haystack = " ".join(
                str(row.get(field, "")).lower()
                for field in ("error_signature", "problem_summary", "root_cause", "resolution_summary", "environment")
            )
            score = sum(2 if tok in str(row.get("error_signature", "")).lower() else 1 for tok in tokens if tok in haystack)
            if score > 0:
                scored.append((score, row))

        scored.sort(key=lambda item: (item[0], item[1].get("id", 0)), reverse=True)
        return [item[1] for item in scored[:limit]]

    def save_session_snapshot(
        self,
        session_id: str,
        user_id: str,
        state: dict[str, Any],
        messages: list[dict[str, Any]],
    ) -> None:
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO session_snapshots (session_id, user_id, state_json, messages_json, updated_at)
                VALUES (?, ?, ?, ?, datetime('now'))
                ON CONFLICT(session_id)
                DO UPDATE SET
                    state_json = excluded.state_json,
                    messages_json = excluded.messages_json,
                    updated_at = datetime('now')
                """,
                (
                    session_id,
                    user_id,
                    json.dumps(state, ensure_ascii=False),
                    json.dumps(messages[-30:], ensure_ascii=False),
                ),
            )

    def load_session_snapshot(self, session_id: str) -> dict[str, Any] | None:
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM session_snapshots WHERE session_id = ?",
                (session_id,),
            ).fetchone()
        if not row:
            return None
        return {
            "session_id": row["session_id"],
            "user_id": row["user_id"],
            "state": json.loads(row["state_json"]),
            "messages": json.loads(row["messages_json"]),
            "updated_at": row["updated_at"],
        }

    def clear_user_data(self, user_id: str) -> dict[str, int]:
        """Allow users to inspect and delete all persisted long-term memory."""
        with self.db.connect() as conn:
            c1 = conn.execute("DELETE FROM user_preferences WHERE user_id = ?", (user_id,)).rowcount
            c2 = conn.execute("DELETE FROM past_incidents WHERE user_id = ?", (user_id,)).rowcount
            c3 = conn.execute("DELETE FROM session_snapshots WHERE user_id = ?", (user_id,)).rowcount
        return {"preferences_deleted": c1, "incidents_deleted": c2, "snapshots_deleted": c3}


class MemoryManager:
    """Unified interface combining short-term session context and long-term SQLite memory."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self.database = MemoryDatabase(db_path=db_path)
        self.short_term = ShortTermMemory()
        self.long_term = LongTermMemory(self.database)

    def build_context_summary(
        self,
        user_id: str,
        session_id: str,
        query: str = "",
        environment: str | None = None,
    ) -> str:
        """Assemble a compact, privacy-safe memory prompt block for agent instructions/context."""
        sections: list[str] = []

        prefs = self.long_term.get_preferences(user_id)
        if prefs:
            pref_str = ", ".join(f"{k}={v}" for k, v in prefs.items())
            sections.append(f"User Preferences: {pref_str}")

        state = self.short_term.get_state(session_id)
        if state:
            state_str = ", ".join(f"{k}={v}" for k, v in state.items() if v)
            if state_str:
                sections.append(f"Current Session State: {state_str}")

        recent_turns = self.short_term.get_history(session_id, limit=6)
        if recent_turns:
            formatted_turns = [
                f"  - [{t['role']}]{' (' + t['agent_name'] + ')' if t['agent_name'] else ''}: {t['content'][:220]}"
                for t in recent_turns
            ]
            sections.append("Recent Conversation History:\n" + "\n".join(formatted_turns))

        past_incidents = self.long_term.search_incidents(
            query=query,
            user_id=user_id,
            environment=environment,
            limit=3,
        )
        if past_incidents:
            inc_lines = [
                f"  - [{inc['environment']}] {inc['error_signature']}: {inc['root_cause']} -> {inc['resolution_summary']}"
                for inc in past_incidents
            ]
            sections.append("Relevant Past Lab Incidents:\n" + "\n".join(inc_lines))

        return "\n\n".join(sections) if sections else "No prior session or long-term memory recorded yet."

    def persist_session(self, user_id: str, session_id: str) -> None:
        self.long_term.save_session_snapshot(
            session_id=session_id,
            user_id=user_id,
            state=self.short_term.get_state(session_id),
            messages=self.short_term.get_history(session_id, limit=30),
        )


GLOBAL_MEMORY = MemoryManager()
