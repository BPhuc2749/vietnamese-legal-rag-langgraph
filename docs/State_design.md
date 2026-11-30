# AgentState

| Trường | Ý nghĩa |
|---|---|
| user_query | Câu hỏi gốc |
| chat_history | Tối đa 6 tin nhắn gần nhất do client gửi |
| resolved_question | Câu hỏi được Query Planning khôi phục ngữ cảnh |
| queries | 1–3 RetrievalQuery gồm topic và query |
| rag_results | Top chunk theo từng query |
| context | Chunk duy nhất có ID C1... và các topic liên quan |
| final_answer | Câu trả lời cuối |
| citations | Nguồn được đối chiếu với context |
| retrieval_count | Số query đã chạy retrieval |

Mỗi node trả về phần state được cập nhật thay vì sửa toàn bộ state.
Không còn intent, search_mode, evidence_plan, web_results,
missing_evidence hoặc web_search_count.

Graph không dùng checkpointer. Chat history được truyền qua mỗi request.
