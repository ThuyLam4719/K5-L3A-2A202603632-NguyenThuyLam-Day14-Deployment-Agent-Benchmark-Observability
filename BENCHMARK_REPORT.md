# Benchmark & Observability Report — Day 14

> Copy file này thành `BENCHMARK_REPORT.md` trong repo của bạn và điền đầy đủ.
> Mọi con số phải lấy từ report JSON / CSV / screenshot thật, không ước lượng.

**Họ tên:** Nguyen Thuy Lam — MSSV: 2A202603632
**Ngày chạy:** 2026-11-27
**Môi trường:** Windows 11, Python 3.11 virtual environment, một process Uvicorn cho mỗi agent; load generator và agent cùng chạy trên laptop. Thông số CPU/RAM không được ghi nhận.

---

## 1. SLO của agent

| SLI | SLO | Lý do chọn ngưỡng này |
|---|---|---|
| p95 latency `/ask` | ≤ 500 ms | Giới hạn tail latency để phần lớn request trả lời trong ngưỡng chấp nhận được; p95/p99 cho thấy nhóm request chậm mà average có thể che mất. |
| Error rate `/ask` | ≤ 2% | Giới hạn lỗi quan sát trong load test; checker của lab dùng cùng ngưỡng. |
| Accuracy trên golden dataset | ≥ 85% | Quality gate CI theo Exercise 7.3; bộ eval là kiểm tra keyword trên 23 câu. |

---

## 2. Benchmark hiệu năng (develop, `load_test.py`)

### 2.1 Concurrency vs latency (agent v2)

| Concurrency | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Error rate | SLO |
|---|---|---|---|---|---|---|
| 1 | 4.24 | 199.9 | 236.0 | 1708.2 | 1.33% | PASS |
| 10 | 46.16 | 192.6 | 239.1 | 612.0 | 2.67% | FAIL (error rate) |
| 50 | 96.54 | 221.7 | 553.3 | 1967.9 | 0.33% | FAIL (p95) |
| 100 | 38.97 | 1180.1 | 5473.0 | 6608.7 | 0.67% | FAIL (p95) |

**Nhận xét:** RPS có tăng tuyến tính theo concurrency không? Vì sao?

RPS tăng từ concurrency 1 đến 50, nhưng không tăng tuyến tính và giảm ở 100; đồng thời p95 tăng lên 5,473 ms. Tải client và agent cùng chạy trên laptop nên kết quả phản ánh giới hạn/sự tranh chấp tài nguyên của môi trường local; chưa thu thập CPU/RAM để kết luận bottleneck cụ thể. Các lỗi 503 ở tải c10 vượt ngưỡng error-rate 2%; load test vẫn lưu report đúng yêu cầu.

### 2.2 Tail latency

| `MOCK_SLOW_RATE` | avg (ms) | p95 (ms) | p99 (ms) |
|---|---|---|---|
| 0 | 208.7 | 471.5 | 495.0 |
| 0.03 (mặc định) | 251.4 | 457.5 | 1696.1 |
| 0.1 | 331.0 | 1682.8 | 1717.5 |

**Nhận xét:** Chỉ số nào nhạy nhất với request chậm? Vì sao SLO không nên đặt theo average?

Trong các lượt đo này p99 nhạy với nhóm request chậm: tăng từ 495.0 ms ở slow rate 0 lên khoảng 1.7 giây khi có slow request. Average tăng ít hơn vì phần lớn request vẫn nhanh. SLO theo p95/p99 phản ánh trải nghiệm của nhóm người dùng chờ lâu; cần nhiều mẫu và nhiều lần chạy vì số request chậm có tính ngẫu nhiên.

---

## 3. Benchmark chất lượng (develop, `eval/run_eval.py`)

| Chỉ số | Agent v1 | Agent v2 | Agent v2 (sau khi sửa KB) |
|---|---|---|---|
| Accuracy | 4.3% (1/23) | 91.3% (21/23) | 100.0% (23/23) |
| Avg tokens / câu | 56.6 | 109.0 | 113.7 |
| Tổng cost (USD) | 0.000397 | 0.000759 | 0.000790 |
| Cost / câu đúng (USD) | 0.00039735 | 0.00003616 | 0.00003436 |
| Quality gate | FAIL (<80%) | PASS (≥80%, không regression) | PASS (≥100%, không regression) |

**Những câu v2 trả lời sai ban đầu và cách bạn sửa:**

| ID | Keyword bị thiếu | Bạn đã sửa gì |
|---|---|---|
| security-02 | `token`, `hết hạn`, `chữ ký` | Thêm entry kích hoạt bởi `jwt`, mô tả JWT là token có chữ ký số và thời điểm hết hạn. |
| scaling-03 | `cpu`, `memory`, `custom metrics` | Thêm entry HPA kích hoạt bởi `hpa`/`kubernetes`, nêu CPU, memory và custom metrics. |

**Nhận xét về trade-off chất lượng / chi phí / latency giữa v1 và v2:**

v2 dùng retrieval nên accuracy tăng từ 4.3% lên 91.3%, rồi đạt 100% sau khi bổ sung hai tài liệu; token/cost tổng tăng do prompt có context, nhưng cost cho mỗi câu đúng giảm từ $0.00039735 xuống $0.00003436 sau khi sửa KB. p95 eval v2 ban đầu là 1,565.1 ms do một request thuộc slow tail; eval chỉ có 23 câu nên không dùng để đánh giá latency, cần load test. Không có regression so với baseline v2 sau khi sửa KB.

---

## 4. Observability stack (production)

### 4.1 Screenshot

- [ ] Dashboard Grafana khi đang có tải (thấy rõ Golden Signals)
- [ ] Một trace chậm trong Jaeger (thấy span nào chiếm thời gian)
- [ ] Một trace lỗi trong Jaeger (có event `exception`)
- [ ] Trang Alerts của Prometheus với ít nhất 1 alert đang **firing**

### 4.2 Thí nghiệm "phá hệ thống"

| # | Thay đổi | Alert nào firing | Thời gian từ lúc đổi → firing | Panel nào phản ánh rõ nhất |
|---|---|---|---|---|
| A | `MOCK_ERROR_RATE=0.2` | | | |
| B | `MOCK_SLOW_RATE=0.3` | | | |
| C | `LLM_MODEL=mock-llm-large` | | | |
| D | `docker pause` 1 instance | | | |
| E | `AGENT_VERSION=v1` | | | |

**Thí nghiệm E không làm alert nào firing. Bạn sẽ phát hiện loại sự cố này trong production bằng cách nào?**

...

### 4.3 Debug bằng trace

Chọn 1 trace chậm nhất bạn tìm được:

- `trace_id`: ...
- Tổng thời gian: ... ms
- Span chiếm nhiều thời gian nhất: ... (... ms, ...%)
- Dòng log tương ứng (grep theo `trace_id`):

```json

```

---

## 5. Benchmark scaling (production, Locust headless, 100 users, 2 phút)

| Số instance | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Failures |
|---|---|---|---|---|---|
| 1 | | | | | |
| 3 | | | | | |

**Giải thích kết quả:** Scale có cải thiện p95 không? Nút thắt nằm ở đâu?

...

---

## 6. Kết luận

- 3 điều bạn học được về benchmark & observability:
  1. p95/p99 bộc lộ tail latency mà average có thể che khuất; tăng slow rate làm p99 tăng mạnh.
  2. Tăng concurrency không đảm bảo throughput tăng tuyến tính; cần quan sát cùng lúc RPS, latency và error rate.
  3. Eval bắt được lỗi nội dung và regression; thêm hai entry KB đã đưa accuracy từ 91.3% lên 100% mà không regression.
- Nếu đưa agent này lên production thật, mình sẽ thêm metric/alert cho CPU và memory, Redis connectivity/latency, queue depth, cùng error budget burn rate; ngưỡng cần hiệu chỉnh theo tải thật.

...
