# Vietnamese Legal RAG with LangGraph

Ứng dụng hỏi đáp tài liệu pháp luật Việt Nam, hỗ trợ câu hỏi tiếp nối và câu hỏi nhiều ý. Hệ thống kết hợp truy xuất ngữ nghĩa, tìm kiếm từ khóa và reranking để cung cấp context cho Gemini sinh câu trả lời kèm nguồn văn bản, điều và trang.

**[Live Demo](https://huggingface.co/spaces/BPhuc/vietnamese-legal-rag-langgraph)** · [Workflow](docs/Workflow.md) · [Thiết kế state](docs/State_design.md)

## Mục đích dự án

Đây là dự án cá nhân để thực hành xây dựng một ứng dụng RAG từ xử lý tài liệu, truy xuất và đánh giá đến API, giao diện và triển khai. Dự án chọn tài liệu pháp luật Việt Nam làm dữ liệu để thử nghiệm hỏi đáp bằng ngôn ngữ tự nhiên, xử lý câu hỏi tiếp nối và dẫn nguồn cho người dùng kiểm tra.

## Tính năng

- **Hỏi đáp theo ngữ cảnh hội thoại:** sử dụng tối đa 6 tin nhắn gần nhất để hiểu câu hỏi tiếp nối và xác định chủ thể được nhắc đến.
- **Query Planning:** giữ nguyên câu hỏi một ý đã rõ nghĩa; tạo 1–3 query phù hợp khi câu hỏi cần bổ sung ngữ cảnh hoặc tách nhiều nội dung.
- **Structure-aware chunking:** xử lý PDF theo cấu trúc văn bản pháp luật và giữ metadata để phục vụ truy xuất, dẫn nguồn.
- **Hybrid retrieval và reranking:** kết hợp Chroma/BM25, loại bỏ chunk trùng và đánh giá hai cấu hình reranker: CrossEncoder cho môi trường local có GPU và FlashRank cho demo Hugging Face có tài nguyên giới hạn.
- **Streaming answer:** hiển thị tiến trình xử lý, câu trả lời và nguồn tham khảo trên Gradio.
- **Triển khai và quan sát:** Docker Compose cho local, Gradio SDK trên Hugging Face Spaces, tích hợp LangSmith khi bật tracing.

## Kiến trúc

```mermaid
flowchart TD
    U["Câu hỏi + history"] --> P["Query Planning: 1–3 queries"]
    P --> D["Mỗi query: Chroma top-8 + BM25 top-8"]
    D --> M["Gộp và loại bỏ candidate trùng"]
    M --> R["Reranker: xếp hạng toàn bộ pool → top-8"]
    R --> C["Gộp context giữa các query, bỏ trùng"]
    C --> A["Gemini: sinh câu trả lời kèm nguồn"]
```

LangGraph điều phối ba node: `query_planning → retrieval → answer`.

1. **Query Planning** nhận câu hỏi và history, trả về câu hỏi đã giải quyết ngữ cảnh cùng 1–3 query truy xuất.
2. **Retrieval** lấy tối đa 8 candidate từ mỗi nguồn cho từng query, dedup theo nội dung rồi rerank toàn bộ pool. Mỗi query giữ tối đa 8 chunk; context được gộp và dedup giữa các query, tối đa 8/16/24 chunk cho 1/2/3 query.
3. **Answer** nhận câu hỏi gốc, query plan và context để sinh câu trả lời. Citations được ánh xạ từ các chunk được chọn sang metadata văn bản, điều và trang.

LLM calls chạy async. Các thao tác embedding, retrieval và reranking blocking được chuyển sang executor dùng chung có giới hạn để không chặn event loop. History do client gửi theo mỗi request.

### Công nghệ

| Thành phần | Công nghệ |
|---|---|
| Workflow | LangGraph, LangChain |
| LLM | Gemini (`gemini-3.1-flash-lite`) |
| Embedding | `bkai-foundation-models/vietnamese-bi-encoder` |
| Retrieval | Chroma, BM25, underthesea |
| Reranking local / GPU đã đánh giá | CrossEncoder (`BAAI/bge-reranker-v2-m3`), PyTorch |
| Reranking demo Hugging Face | FlashRank (`ms-marco-MultiBERT-L-12`), ONNX Runtime / CPU |
| Backend | FastAPI, Server-Sent Events (SSE), Pydantic |
| Frontend | Gradio |
| Deployment | Docker Compose, Hugging Face Spaces |
| Tracing | LangSmith |

## Chunking và đánh giá retrieval

### Fixed-size chunking và metadata-aware chunking

Tài liệu pháp luật được tổ chức theo chương và điều; chia chỉ theo độ dài có thể tách nội dung khỏi điều khoản chứa nó. Project so sánh hai cách chuẩn bị dữ liệu:

| Phương pháp | Cách chia và metadata |
|---|---|
| Fixed-size chunking | Dùng `RecursiveCharacterTextSplitter`, chunk size 1.000 ký tự, overlap 150; không dùng ranh giới điều khoản để chia |
| Metadata-aware / structure-aware chunking | Nhận diện cấu trúc, ưu tiên giữ nội dung trong từng điều hoặc mục cấp 1; đơn vị dài được chia nhỏ. Gắn metadata văn bản, chương/điều và khoảng trang khi có |

Chunker đang dùng giữ nguyên đơn vị cấu trúc tối đa 2.500 ký tự; đơn vị dài hơn được chia với chunk size 1.300 và overlap 150. Nếu không nhận diện được cấu trúc, sử dụng cách chia dự phòng.

Benchmark trên **80 câu hỏi** đánh giá context truy xuất từ hai Chroma indexes bằng **RAGAS Context Precision và Context Recall**, sử dụng LLM làm evaluator:

| Phương pháp | Context Precision | Context Recall |
|---|---|---|
| Fixed-size | 0,3341 | 0,7075 |
| **Metadata-aware** | **0,4609** | **0,7646** |

Trong thí nghiệm đã lưu, metadata-aware chunking tăng **37,94% Context Precision** và **8,07% Context Recall** tương đối so với fixed-size. Kết quả là cơ sở chọn cách chia theo cấu trúc kèm metadata cho project. Metadata còn giúp hiển thị nguồn theo văn bản, điều và trang để người dùng kiểm tra.

Đây là so sánh hai cấu hình chunking có cả ranh giới và kích thước chunk khác nhau, không đo riêng tác động của việc thêm metadata. Các điểm RAGAS đánh giá context trong thí nghiệm chunking, không phải độ chính xác câu trả lời của toàn bộ ứng dụng.

[Chunker](app/ingestion/structure_aware_chunker.py) · [Benchmark script](benchmark/chunking/benchmark_chunking.py) · [Kết quả chunking](benchmark/chunking/results/chunking_summary.json)

### CrossEncoder và FlashRank

Project sử dụng **CrossEncoder `BAAI/bge-reranker-v2-m3` cho cấu hình local có GPU đã được đánh giá**. Demo Hugging Face sử dụng **FlashRank `ms-marco-MultiBERT-L-12`** để phù hợp ngân sách bộ nhớ và tài nguyên triển khai.

Hai cấu hình được benchmark trên **cùng 80 câu hỏi và cùng candidate pool đã lưu**, chọn top-4; metrics relevance tính trên 75 câu có nhãn phù hợp:

| Cấu hình | Thiết bị | MRR@4 | Expected-document recall@4 | Rerank trung bình |
|---|---|---|---|---|
| CrossEncoder — `BAAI/bge-reranker-v2-m3` | RTX 5060 Laptop GPU | **0,9278** | **91,33%** | **0,467 giây/query** |
| FlashRank — `ms-marco-MultiBERT-L-12` | CPU | 0,7722 | 88,00% | 1,431 giây/query |

Đây là phép so sánh hai cấu hình model và hardware hoàn chỉnh. Kết quả không tách riêng ảnh hưởng của thư viện, model hoặc GPU/CPU.

[Script so sánh](benchmark/reranker/compare_rerankers.py) · [Kết quả và môi trường đo](benchmark/reranker/results/comparison/summary.json)

**Trạng thái runtime trong source:** `app/models/model_manager.py` và `app/retrieval/reranker.py` đang khởi tạo FlashRank cho cả local và Space. CrossEncoder có implementation trong benchmark; source chưa có cơ chế chuyển runtime local sang CrossEncoder bằng cấu hình.

### Chọn top-k cho cấu hình FlashRank

Benchmark top-k của FlashRank sử dụng **80 câu hỏi**, trong đó **75 câu có nhãn phù hợp** để tính metrics. Mỗi câu lấy 8 candidate từ Chroma và 8 từ BM25, dedup và rerank một lần; các mức top-k được chấm trên cùng ranking. Candidate pool của thí nghiệm này khác pool trong phép so sánh top-4 phía trên.

| Top-k sau rerank | Expected-document recall | Evidence coverage |
|---|---|---|
| 4 | 83,33% | 27,20% |
| 5 | 87,11% | 31,80% |
| 6 | 87,78% | 36,11% |
| **8** | **90,44%** | **46,82%** |

Cấu hình **top-8** được chọn để ưu tiên độ phủ bằng chứng. So với top-6, expected-document recall tăng **2,67 điểm phần trăm**, evidence coverage tăng **10,71 điểm phần trăm**.

Reranking trên CPU có latency trung bình **3,00 giây/query**, median **3,01 giây** trong môi trường benchmark đã lưu. Phép đo sử dụng chung một ranking nên không đo latency riêng cho từng k.

Các metrics trên đánh giá retrieval: relevance ở mức document và evidence coverage qua đối chiếu nội dung chuẩn hóa. Benchmark không chạy Query Planning, memory hoặc sinh answer; vì vậy các số liệu này không được dùng làm độ chính xác answer hay latency end-to-end.

[Benchmark script](benchmark/reranker/current_topk.py) · [Kết quả và cấu hình đo](benchmark/reranker/results/current_topk_summary.json)

## Chạy dự án

### Chuẩn bị

- Gemini API key.
- Docker Desktop, hoặc Python 3.11 nếu chạy trực tiếp.
- Bộ Chroma/BM25 indexes tương thích. Dữ liệu và indexes local không được commit trong repo GitHub.

Tạo `.env` từ file mẫu nếu chưa có:

```powershell
Copy-Item .env.example .env
```

Điền `GOOGLE_API_KEY` trong `.env`. Các cấu hình retrieval mặc định:

| Biến | Giá trị | Ý nghĩa |
|---|---|---|
| `RETRIEVAL_TOP_K` | `8` | Candidate từ mỗi nguồn, cho mỗi query |
| `CONTEXT_TOP_K` | `8` | Chunk giữ lại sau rerank, cho mỗi query |
| `RETRIEVAL_WORKERS` | `1` | Worker trong executor retrieval dùng chung |

Indexes cần có tại `vector_store/chroma/` và `vector_store/bm25/` (gồm `bm25.pkl`, `documents.pkl`). Model embedding phải khớp với model đã dùng tạo indexes.

### Docker Compose

```powershell
docker compose up --build -d
```

- Gradio: [http://localhost:7860](http://localhost:7860)
- FastAPI docs: [http://localhost:8000/docs](http://localhost:8000/docs)

Luồng local: `Gradio → FastAPI SSE → LangGraph`. Compose mount dữ liệu và indexes, dùng named volumes cho model caches và cấp `.env` lúc runtime.

```powershell
# Xem logs
docker compose logs -f

# Dừng ứng dụng
docker compose down
```

### Python trực tiếp

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Chạy hai terminal riêng tại thư mục dự án, mỗi terminal kích hoạt `.venv`:

```powershell
# Terminal 1: backend
uvicorn app.main:app --reload --port 8000
```

```powershell
# Terminal 2: frontend
python app/gradio_app.py
```

Nếu tạo corpus mới, đặt PDF trong `data/raw/`, sau đó chạy các lệnh sau trong môi trường đã cài dependencies. Sao lưu indexes hiện có trước khi tạo lại:

```powershell
python -m app.ingestion.build_chroma
python -m app.ingestion.build_bm25
```

### Hugging Face Spaces

[Live demo](https://huggingface.co/spaces/BPhuc/vietnamese-legal-rag-langgraph) dùng Gradio SDK với entry point `app.py`. Gradio gọi trực tiếp chat service dùng chung với FastAPI. Embedding chạy trên ZeroGPU; Chroma/BM25, FlashRank và các lượt gọi Gemini nằm ngoài GPU task.

Dependencies của Space được tách trong `requirements.hf.txt`; `GOOGLE_API_KEY` được cấu hình bằng Space Secrets. Script deploy dành cho Space đã có indexes và Secret, sử dụng Hugging Face login hoặc `HF_TOKEN` có quyền ghi:

```powershell
# Preview
python scripts/deploy_hf.py

# Publish runtime
python scripts/deploy_hf.py --upload
```

Script giữ nguyên indexes và secrets remote, không upload `.env` hoặc dữ liệu local.

## API và tracing

`POST /api/v1/chat/streaming` nhận câu hỏi và history, trả về SSE với các event `status`, `answer_delta`, `answer`, `done`, `error`.

```json
{
  "query": "Dữ liệu cá nhân là gì?",
  "chat_history": []
}
```

History gồm các object `role` (`user`/`assistant`) và `content`. Event `answer` chứa câu trả lời đầy đủ, citations từ metadata và thời gian xử lý. Schema chi tiết có trong FastAPI docs khi chạy backend.

Bật LangSmith bằng các biến môi trường sau; API key đặt trong `.env` ở local hoặc Secrets trên Space:

```dotenv
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=<your_langsmith_api_key>
LANGCHAIN_PROJECT=Agentic-RAG-Legal-Tech
```

Khi bật tracing, inputs/outputs của graph có thể được gửi đến LangSmith.

## Kiểm tra và tái lập benchmark

Offline tests kiểm tra planning, context/citations, retrieval, streaming, frontend và Hugging Face adapter bằng dependencies giả lập, không gọi Gemini:

```powershell
python -m unittest tests.test_planning tests.test_answer tests.test_hybrid tests.test_reranker tests.test_graph tests.test_streaming tests.test_frontend tests.test_current_topk tests.test_hf_app -q
```

Chạy retrieval benchmark bằng Docker từ PowerShell:

```powershell
docker compose run --rm --no-deps -v "${PWD}/benchmark:/app/benchmark" backend python -m benchmark.reranker.current_topk
```

Benchmark xác thực dataset bằng SHA-256, lưu mỗi lần chạy vào thư mục riêng và hỗ trợ tái sử dụng candidate qua `--candidates`. Artifact chi tiết chứa câu hỏi/chunk không được commit.

Smoke test với model/indexes thật, có sử dụng Gemini quota:

```powershell
python -m tests.smoke_flow
```

## Cấu trúc source

```text
app/
├── api/           # FastAPI SSE endpoint
├── graph/         # LangGraph nodes, context và chat service
├── ingestion/     # PDF processing, structure-aware chunking, index builders
├── retrieval/     # Chroma, BM25, dedup và runtime reranking
├── models/        # Model và graph managers
├── prompts/       # Planning và answer prompts
├── schemas/       # Pydantic schemas
├── state/         # Graph state
├── gradio_app.py  # Frontend local
└── hf_app.py      # Gradio runtime trên Hugging Face
benchmark/         # Evaluation scripts và kết quả
tests/             # Tests và smoke test
docs/              # Tài liệu thiết kế
scripts/           # Deployment script
```

Chi tiết: [cấu trúc thư mục](docs/Folder_structure.md).

## Phạm vi

Chất lượng câu trả lời phụ thuộc độ bao phủ, phiên bản tài liệu và chất lượng truy xuất. Citations hỗ trợ người dùng kiểm tra nguồn; việc có citation không tự chứng minh mọi nhận định đều chính xác. Memory giới hạn trong history của phiên chat, chưa có lưu trữ bền vững trên server. Project phục vụ nghiên cứu và thực hành kỹ thuật, không thay thế tư vấn pháp lý chuyên môn.
