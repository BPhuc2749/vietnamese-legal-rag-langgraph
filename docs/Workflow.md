# Luồng xử lý hiện tại

`START → query_planning → retrieval → answer → END`

## Query Planning

Nhận câu hỏi mới và tối đa 6 tin nhắn gần nhất. Gemini tạo:
- `resolved_question`: yêu cầu đầy đủ ngữ cảnh.
- `queries`: 1–3 query độc lập, mỗi query có topic.

Câu một ý đầy đủ ngữ cảnh giữ nguyên query, không tự thêm "pháp luật hiện hành".
Câu có tham chiếu chỉ bổ sung chủ thể từ memory. Câu nhiều ý mới tách query;
so sánh hai khái niệm thường tìm định nghĩa riêng của A và B, để Answer tự so sánh.
Nếu so sánh theo tiêu chí cụ thể, tìm đúng tiêu chí đó cho từng đối tượng.
Không còn search mode, web search hoặc review node.
Memory được client gửi trong request, không lưu bền tại server.

## Retrieval

Mỗi query lấy top-8 Chroma và top-8 BM25, gộp tối đa 16 candidate.
Bỏ trùng theo page_content rồi FlashRank rerank toàn bộ candidate duy nhất
một lần và lấy top-8. Không cắt 8 candidate đầu trước rerank.
RETRIEVAL_TOP_K=8 cho mỗi nguồn; CONTEXT_TOP_K=8 sau rerank.
Không còn cấu hình CANDIDATE_K.

Các query dùng cùng một implementation retrieval sync. Async wrapper chạy
trong một thread pool dùng chung; mặc định một worker, cấu hình tối đa hai.
Không tạo executor riêng cho reranker.

Gộp kết quả giữa các query, bỏ chunk trùng và giữ danh sách topic liên quan.
Không so sánh rerank score giữa các query hoặc bù chunk sau deduplication.
Một, hai, ba query tương ứng tối đa 8, 16, 24 chunk trong context.
Top-8 được chọn để ưu tiên độ phủ bằng chứng: benchmark 80 câu cũ cho
expected-document recall 90,44% và evidence coverage 46,82%, so với 87,78%
và 36,11% ở top-6 (75 câu có nhãn phù hợp). Xem current_topk_summary.json
trong benchmark/reranker/results. Benchmark không đo answer hoặc latency end-to-end.

## Answer và citation

Answer nhận câu hỏi gốc, resolved_question và context có ID C1, C2...
Chỉ context là bằng chứng; không dùng lịch sử như nguồn pháp lý.
LLM trả final_answer và citation_ids. Backend xác minh ID tồn tại và
dựng nguồn từ metadata tài liệu, điều và trang.
ID chỉ dùng nội bộ; answer viết theo phong cách prompt cũ, không chèn [C...].
Giao diện hiển thị tên nguồn, điều và trang, bỏ các tiêu đề nguồn trùng.

Không có bước LLM review hoặc retry retrieval. Nếu context rỗng,
trả thông báo thiếu căn cứ mà không gọi answer LLM.

## API

- POST /api/v1/chat/streaming: SSE với status, answer_delta, answer, done, error.
- Không còn endpoint chat thường. ChatResponse chỉ là schema event answer cuối.

answer_delta là phần answer được parser JSON của LangChain giải mã.
answer là bản cuối đầy đủ để client thay thế text tạm, kèm citations và thời gian.
Lỗi được log ở server; client nhận thông báo chung.
Riêng lỗi Gemini 503 báo model quá tải; 429 báo giới hạn quota/tần suất gọi.
Không tự động retry hoặc đổi API key.

## Hugging Face Gradio SDK

Space chạy app.py → app/hf_app.py → app/graph/chat_service.py → cùng graph ba node.
Local FastAPI SSE cũng dùng chat_service.py nên không nhân đôi retrieval hoặc
answer logic. Gradio standalone giữ cùng cách xử lý history và hiển thị nguồn.
Không cần backend server/HTTP nội bộ hoặc Docker deployment trên Space.
Models/indexes nạp một lần trước khi mở UI; queue xử lý một chat tại một thời điểm.
