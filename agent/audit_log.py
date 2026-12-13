import json
from datetime import datetime


def write_log(event, details):
    entry = {
        "time": datetime.now().isoformat(timespec="seconds"),
        "event": event,
        "details": details,
    }
    with open("audit_log.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    write_log("test", {"msg": "hello"})
    print("تم الكتابة بالسجل")