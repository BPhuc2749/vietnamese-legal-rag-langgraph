"""One explicit live request: planning + retrieval + answer + SSE API.

Run: python -m tests.smoke_flow
This is not part of automatic test discovery.
"""

import os

# Prevent tracing from sending test prompts to another service.
os.environ["LANGCHAIN_TRACING_V2"] = "false"
os.environ["LANGSMITH_TRACING"] = "false"

import json

from fastapi.testclient import TestClient

from app.main import app
from app.config import settings


def main():
    payload = {
        "query": "Vậy dữ liệu này gồm những loại nào?",
        "chat_history": [
            {"role": "user", "content": "Dữ liệu cá nhân là gì?"},
            {"role": "assistant", "content": "Chúng ta đang trao đổi về dữ liệu cá nhân."},
        ],
    }
    with TestClient(app) as client:
        with client.stream("POST", "/api/v1/chat/streaming", json=payload) as response:
            response.raise_for_status()
            answer = None
            completed = False
            for line in response.iter_lines():
                if not line.startswith("data: "):
                    continue
                event = json.loads(line[6:])
                if event["type"] == "status":
                    print(event["text"], flush=True)
                elif event["type"] == "answer":
                    answer = event
                elif event["type"] == "done":
                    completed = True
                elif event["type"] == "error":
                    raise RuntimeError(event["text"])
    assert completed and answer, "Stream did not finish with an answer."
    assert answer["final_answer"].strip(), "Answer is empty."
    count = answer["metadata"]["retrieval_count"]
    assert 1 <= count <= 3
    assert 0 < answer["metadata"]["context_count"] <= count * settings.context_top_k
    print(json.dumps(answer, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
