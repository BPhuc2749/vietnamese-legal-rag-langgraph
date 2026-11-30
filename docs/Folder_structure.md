# Cấu trúc hiện tại

- app/api/: một FastAPI SSE chat endpoint và dependency cung cấp graph.
- app/graph/graph.py: graph ba node.
- app/graph/chat_service.py: event chat dùng chung cho FastAPI và Gradio standalone.
- app/graph/nodes/: query planning, retrieval, answer.
- app/graph/context.py: gộp context và ánh xạ citations từ metadata.
- app/retrieval/: Chroma, BM25, hybrid retrieval, FlashRank và chunk identity.
- app/models/: model manager và compiled graph manager.
- app/prompts/: planning và answer prompts.
- app/schemas/: planning, retrieval, answer, chat và cấu trúc tài liệu.
- app/state/: state dùng chung cho graph.
- app.py và app/hf_app.py: entry point Gradio SDK cho Hugging Face, gọi graph trực tiếp.
- app/hf_embeddings.py: adapter chỉ cấp phát GPU cho embedding trên ZeroGPU.
- requirements.hf.txt: dependencies của Space, tách khỏi Docker local.
- scripts/deploy_hf.py: preview/publish runtime, giữ nguyên index remote và secrets.
- app/ingestion/: PDF loading, structure detection, chunking, index builders.
- tests/: offline tests và các manual scripts; smoke_flow.py gọi API thật khi chạy rõ ràng.
- benchmark/: các thí nghiệm lịch sử, giữ nguyên datasets và outputs.
- data/, vector_store/: dữ liệu và indexes local, không commit.

Không còn module web search, review hoặc routing theo search mode.
