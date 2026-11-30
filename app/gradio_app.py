import json
import os

import gradio as gr
import requests

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000/api/v1/chat/streaming")


def format_history(history):
    messages = []
    recent = history[-6:] if history and isinstance(history[0], dict) else history[-3:]
    for item in recent:
        if isinstance(item, dict):
            role = item.get("role")
            content = item.get("content", "")
            if isinstance(content, list):
                content = "\n".join(
                    part.get("text", "") for part in content if isinstance(part, dict)
                )
            if role in ("user", "assistant") and isinstance(content, str):
                messages.append({"role": role, "content": content})
        else:
            user, assistant = item
            if user:
                messages.append({"role": "user", "content": user})
            if assistant:
                messages.append({"role": "assistant", "content": assistant})
    return messages[-6:]


def render_answer(event):
    text = event["final_answer"]
    if event["citations"]:
        text += "\n\n### Nguồn tham khảo\n"
        titles = dict.fromkeys(citation["title"] for citation in event["citations"])
        for title in titles:
            text += f"- {title}\n"
    duration = event["metadata"]["processing_time"]
    return text + f"\n\n*(Thời gian phản hồi: {duration}s)*"


def predict(message, history):
    payload = {"query": message, "chat_history": format_history(history)}
    answer = ""
    try:
        with requests.post(API_URL, json=payload, stream=True, timeout=300) as response:
            response.raise_for_status()
            response.encoding = "utf-8"
            for line in response.iter_lines(decode_unicode=True):
                if not line.startswith("data: "):
                    continue
                event = json.loads(line[6:])
                kind = event["type"]
                if kind == "status":
                    yield f"*{event['text']}*"
                elif kind == "answer_delta":
                    answer += event["text"]
                    yield answer
                elif kind == "answer":
                    yield render_answer(event)
                elif kind == "error":
                    yield event["text"]
                    return
                elif kind == "done":
                    return
    except requests.RequestException:
        yield "Không thể kết nối backend. Vui lòng thử lại sau."


def create_demo(fn=predict):
    return gr.ChatInterface(
        fn=fn,
        title="Vietnamese Legal RAG",
        description="Hỏi đáp từ kho tài liệu pháp luật, có tham chiếu nguồn.",
        examples=["Dữ liệu cá nhân là gì?", "Dữ liệu cá nhân có những loại nào?"],
    )

if __name__ == "__main__":
    demo = create_demo()
    demo.launch(server_name="0.0.0.0", server_port=7860)
