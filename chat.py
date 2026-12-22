"""Read only visible local messages for the selected session."""
import json
from datetime import datetime


def visible_message(row):
    if row.get("type") != "event_msg":
        return
    payload = row["payload"]
    kind = payload.get("type")
    if kind == "item_completed":
        item = payload["item"]
        role = {"UserMessage": "你", "AgentMessage": "Codex"}.get(item["type"])
        if not role:
            return
        if role == "Codex" and item.get("phase") == "commentary":
            role = "进度"
        parts = []
        for part in item.get("content", []):
            typ = part.get("type", "").lower()
            if typ == "text":
                parts.append(part["text"])
            elif typ in ("image", "localimage"):
                parts.append("[图片]")
        body = "\n".join(parts)
    elif kind in ("user_message", "agent_message"):
        role = "你" if kind == "user_message" else "Codex"
        if payload.get("phase") == "commentary":
            role = "进度"
        body = payload.get("message", "")
        if payload.get("images") or payload.get("local_images"):
            body += "\n[图片]"
    else:
        return
    if role == "你" and "# My request:" in body and "# Files mentioned" in body:
        body = body.split("# My request:", 1)[1]
    body = body.strip()
    if not body:
        return
    timestamp = datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00")).astimezone()
    return role, timestamp.strftime("%m-%d  %H:%M"), body


class Transcript:
    def __init__(self):
        self.path = None
        self.cursor = 0
        self.messages = []
        self.last_kind = None

    def read(self, path):
        reset = self.path != path or path.stat().st_size < self.cursor
        if reset:
            self.__init__()
            self.path = path
        before = len(self.messages)
        with path.open("rb") as f:
            f.seek(self.cursor)
            for line in f:
                if not line.endswith(b"\n"):
                    break
                self.cursor += len(line)
                if b'"event_msg"' not in line[:160]:
                    continue
                try:
                    row = json.loads(line)
                    msg = visible_message(row)
                    if msg:
                        kind = row["payload"]["type"]
                        # Some clients emit both the legacy and completed forms.
                        if not (self.messages and self.messages[-1] == msg and kind != self.last_kind):
                            self.messages.append(msg)
                        self.last_kind = kind
                except (ValueError, KeyError, AttributeError, TypeError, OverflowError, OSError):
                    continue
        if reset or before != len(self.messages):
            return tuple(self.messages)
