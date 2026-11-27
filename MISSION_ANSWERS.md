# Day 14 Lab — Mission Answers

## Part 1: Localhost vs Production

### Exercise 1.1: Anti-patterns found

1. `OPENAI_API_KEY` được hardcode trong source code; key có thể lộ khi push repo public.
2. `DATABASE_URL` chứa username/password hardcode trong source code.
3. `DEBUG = True` và `MAX_TOKENS = 500` là cấu hình cố định, không đọc từ environment.
4. Dùng `print()` để log; đặc biệt dòng log in cả API key, làm lộ secret vào terminal/log collector.
5. Không có endpoint health check để nền tảng kiểm tra tiến trình còn sống.
6. Host `localhost` và port `8000` bị cố định; app không bind `0.0.0.0` và không đọc biến `PORT` do cloud cung cấp.
7. `reload=True` bật chế độ phát triển khi khởi chạy.
8. Không cài đặt xử lý graceful shutdown/SIGTERM.

### Exercise 1.2: Chạy basic version

- Runtime: Python 3.14.4 trong WSL2 (`os.name = posix`). Dependencies được cài vào `/tmp/day14-cp1-packages` để không thay đổi Python hệ thống.
- Lệnh chạy: `python3 app.py` trong `01-localhost-vs-production/develop/`.
- Request: `curl -X POST "http://localhost:8000/ask?question=Hello"`.
- Kết quả: HTTP 200; câu trả lời mock là `Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé.`
- Log quan sát được in câu hỏi, phản hồi và giá trị API key hardcode. Đây là ví dụ minh họa rủi ro log secret.

### Exercise 1.3: So sánh develop và production

| Hạng mục | Develop | Production | Vì sao quan trọng |
|---|---|---|---|
| Cấu hình | Giá trị cố định trong code (`DEBUG`, `MAX_TOKENS`, port) | Đọc từ environment qua `config.py` | Có thể đổi cấu hình theo môi trường mà không sửa source. |
| Secret | API key và database URL hardcode; API key còn bị log | Lấy secret từ environment; log request không ghi secret | Tránh lộ credential trong Git, log hoặc output. |
| Bind/port | `localhost:8000` cố định | Host mặc định `0.0.0.0`, port đọc từ `PORT` | Container/cloud có thể nhận traffic bên ngoài và dùng port nền tảng cấp. |
| Chế độ chạy | `reload=True` | Reload chỉ bật khi `DEBUG=true` | Tránh chế độ phát triển trong môi trường phục vụ thật. |
| Health/readiness | Không có endpoint | Có `/health` và `/ready` | Nền tảng có thể kiểm tra tiến trình sống và quyết định khi nào nhận traffic. |
| Logging | `print()` và in cả key | Structured logging; log độ dài câu hỏi/phản hồi, không log key | Dễ thu thập, lọc và bảo vệ thông tin nhạy cảm. |
| Shutdown | Không có xử lý SIGTERM/lifecycle | Có lifespan và handler SIGTERM để bắt đầu shutdown có kiểm soát | Cho phép dọn tài nguyên và kết thúc request đang xử lý khi nền tảng dừng app. |
| Request `/ask` | `question` truyền qua query string | JSON body có trường `question` | API production dùng body JSON; cần gửi đúng dạng request theo từng app. |

#### Kết quả chạy bản production

- `GET /health`: HTTP 200, `status: ok`.
- `GET /ready`: HTTP 200, `ready: true` sau startup.
- `POST /ask` với JSON `{"question":"Hello"}`: HTTP 200, trả mock response.
- Không đặt `OPENAI_API_KEY`; app cảnh báo và dùng mock LLM theo thiết kế lab.

#### Câu hỏi thảo luận

- Nếu push API key thật lên GitHub public, người khác có thể sao chép và sử dụng key, gây truy cập trái phép hoặc phát sinh chi phí. Cần thu hồi/đổi key; xóa khỏi file hiện tại không xóa key khỏi lịch sử Git.
- Stateless quan trọng khi scale vì request kế tiếp có thể được đưa tới instance khác; state chỉ nằm trong RAM của một instance không được chia sẻ và mất khi instance khởi động lại.
- Dev/prod parity nghĩa là giữ môi trường phát triển gần với production về cách cấu hình, chạy và phụ thuộc, để giảm lỗi chỉ xuất hiện sau khi deploy.

### CP1 self-check

- [x] Nhận diện ít nhất 5 anti-pattern và chỉ ra file/mã tương ứng.
- [x] Chạy develop và nhận phản hồi thành công.
- [x] So sánh develop/production, có giải thích.
- [x] Giải thích rủi ro hardcode secret, health check và graceful shutdown.

## AI log

- Hỏi AI rà soát và thực hiện CP1 theo checkpoint, đồng thời tuân thủ quy tắc lab.
- AI hỗ trợ chỉ ra các anti-pattern, giải thích khác biệt develop/production và xử lý lỗi cài dependencies trong WSL.
- Người học cần tự xem lại các dòng mã được nêu trong `01-localhost-vs-production/develop/app.py` và `01-localhost-vs-production/production/`, đồng thời tự chạy lại các lệnh kiểm tra để xác nhận kết quả trên máy của mình.

## Part 2: Docker

### Exercise 2.1: Dockerfile questions

1. **Base image:** `python:3.11` trong `02-docker/develop/Dockerfile`; đây là image Python đầy đủ, kích thước lớn hơn bản slim.
2. **Working directory:** `/app`, nơi Docker đặt source và chạy ứng dụng.
3. **Copy requirements trước source:** để layer cài dependencies được cache riêng. Khi source thay đổi nhưng `requirements.txt` không đổi, Docker có thể dùng lại layer cài packages.
4. **CMD và ENTRYPOINT:** `CMD` đặt lệnh/đối số mặc định và dễ bị thay thế khi chạy container; `ENTRYPOINT` định nghĩa executable chính, đối số chạy thường được nối thêm. Dockerfile develop dùng `CMD ["python", "app.py"]`.

### Exercise 2.2: Build và run

- Build từ gốc repo theo quy tắc K5: `docker build -f 02-docker/develop/Dockerfile -t my-agent:develop .`.
- Kết quả: container khởi động và `POST /ask?question=What%20is%20Docker%3F` trả HTTP 200 cùng câu trả lời mock.
- Kích thước từ `docker images my-agent` (cột **CONTENT SIZE**): develop **426 MB** (inspect: 426,319,950 bytes); advanced **57.4 MB** (inspect: 57,409,061 bytes). Advanced nhỏ hơn khoảng **86.5%** so với develop. Docker Desktop cũng hiển thị disk usage riêng lần lượt 1.67 GB và 240 MB; phần trăm so sánh ở đây dùng content size để cùng một cơ sở đo.

### Exercise 2.3: Multi-stage build

- **Stage 1 — builder:** dùng `python:3.11-slim`, cài build dependencies và Python packages vào `/root/.local`.
- **Stage 2 — runtime:** bắt đầu từ image `python:3.11-slim` sạch, chỉ copy packages cần chạy và source code, tạo user `appuser` không phải root, rồi chạy Uvicorn.
- Image cuối nhỏ hơn vì toolchain/build dependencies chỉ ở builder stage và không được đưa sang runtime stage; runtime chỉ nhận artifacts cần để chạy.

### Exercise 2.4: Docker Compose stack

```text
Client → Nginx (:80) → Agent (FastAPI :8000)
                         ├→ Redis (:6379)
                         └→ Qdrant (:6333)
```

- Các service được khai báo: `agent`, `redis`, `qdrant`, `nginx`; chúng liên lạc qua Docker bridge network `internal` bằng tên service.
- Tạo `02-docker/production/.env.local` rỗng theo lưu ý K5 (file bị `.gitignore` loại trừ).
- Chạy stack với project riêng `k5-day14-docker`; Redis, Qdrant và agent đạt trạng thái healthy.
- Test qua Nginx: `GET /health` HTTP 200, `GET /ready` HTTP 200 và `POST /ask` JSON HTTP 200.
- Dọn stack và volumes sau khi test bằng `docker compose ... down -v`.

### Kiến thức rút ra

- Multi-stage giảm image runtime bằng cách chỉ chuyển packages/artifacts cần chạy từ builder, bỏ compiler và build dependencies.
- Đặt `COPY requirements.txt` trước `COPY . .` giữ cache dependencies khi chỉ source thay đổi, rút ngắn các lần build tiếp theo.
- Docker Compose điều phối nhiều container, network, volumes, health checks và thứ tự phụ thuộc từ một cấu hình; Nginx nhận request bên ngoài và proxy tới agent trong network nội bộ.

### CP2 self-check

- [x] Trả lời 4 câu hỏi Dockerfile.
- [x] Build và chạy/test container develop và advanced.
- [x] Đo kích thước hai image bằng `docker images`; ghi phần trăm chênh lệch.
- [x] Chạy stack Compose, mô tả service và test qua Nginx.
- [x] Dừng stack và xóa volumes sau khi hoàn tất.

### AI log — CP2

- Hỏi AI thực hiện CP2 theo hướng dẫn và nội quy lab.
- AI hỗ trợ đọc Dockerfile/Compose, chẩn đoán lỗi quote JSON khi gọi curl từ PowerShell và tổng hợp lệnh/đầu ra vào bài nộp.
- Các kích thước image và HTTP status được lấy từ lệnh Docker/curl đã chạy; không ước lượng thay số đo. Người học cần tự xem lại Dockerfile và giải thích lý do dùng builder/runtime stages, cache layer, cùng luồng request trong sơ đồ Compose.

## Part 4: API Security

### Exercise 4.1–4.3: Authentication và rate limit

- **API key develop:** app đọc key từ `AGENT_API_KEY`; thiếu key trả 401, key hợp lệ trả 200. Theo lưu ý K5, chạy với key demo `secret-key-123`.
- **JWT production:** đăng nhập bằng `POST /auth/token` với tài khoản lab `student` / `demo123`; server cấp bearer token hết hạn sau 60 phút. Token chỉ được giữ tạm trong `/tmp`, không ghi vào bài nộp.
- **Rate limiter:** sliding-window counter, lưu timestamp request theo user trong deque và bỏ timestamp cũ hơn 60 giây. User có 10 request/phút; admin được quota cao hơn là 100 request/phút (không bypass hoàn toàn). Request vượt quota trả 429 cùng `Retry-After`.
- Kết quả chạy thực tế trong WSL2:
  - Develop: thiếu API key → **401**; key hợp lệ → **200**.
  - Production: thiếu JWT → **401**; request đã xác thực → **200**; request thứ 11 trong cửa sổ 60 giây → **429**.

Output `curl -i` (rút gọn các header không liên quan; bearer token không được in):

```text
POST /ask (develop, không có X-API-Key)
HTTP/1.1 401 Unauthorized
{"detail":"Missing API key. Include header: X-API-Key: <your-key>"}

POST /ask (develop, có API key lab hợp lệ)
HTTP/1.1 200 OK
{"question":"Hello","answer":"Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé."}

POST /ask (production, không có JWT)
HTTP/1.1 401 Unauthorized
www-authenticate: Bearer
{"detail":"Authentication required. Include: Authorization: Bearer <token>"}

POST /ask (production, JWT hợp lệ; token đã che)
HTTP/1.1 200 OK
{"question":"Hello","answer":"Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận.","usage":{"requests_remaining":9,"budget_remaining_usd":1.8e-05}}

POST /ask (production, request thứ 11 trong 60 giây; token đã che)
HTTP/1.1 429 Too Many Requests
x-ratelimit-limit: 10
x-ratelimit-remaining: 0
retry-after: 59
{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":59}}
```

### Exercise 4.4: Cost guard

`cost_guard.py` ước lượng chi phí từ số input/output tokens với đơn giá cấu hình, theo dõi usage theo user từng ngày và tổng chi phí toàn cục. Mặc định giới hạn **$1/ngày/user** và **$10/ngày toàn hệ thống**, cảnh báo khi user đạt **80%** ngân sách. `check_budget()` chạy trước khi gọi mock LLM: user vượt giới hạn nhận HTTP **402**, còn vượt global budget thì trả **503**; sau request, `record_usage()` cộng tokens, chi phí và request count. Rate limit giới hạn tần suất gọi, còn cost guard giới hạn mức chi tiêu — cần cả hai vì tốc độ thấp nhưng prompt/output tốn kém vẫn có thể vượt ngân sách.

Đây là demo dùng state trong RAM, nên usage mất khi restart và không đồng bộ giữa nhiều instance; production nên lưu counter/budget ở Redis hoặc database dùng chung. Ngoài phần đọc code, đã kiểm tra cô lập logic `CostGuard` bằng một instance tạm: usage mô phỏng vượt budget user trả HTTP 402; global counter được đặt đúng ngưỡng budget trong đối tượng tạm trả HTTP 503. Đây là kiểm tra logic trực tiếp, không phải request API end-to-end và không thay đổi số liệu hay source code lab. Response hiện đặt tên `budget_remaining_usd` cho giá trị `usage.total_cost_usd`, nên field này thể hiện chi phí đã dùng thay vì ngân sách còn lại.

### CP3 self-check

- [x] Kiểm tra API key thiếu/hợp lệ, JWT thiếu/hợp lệ và thấy 401 / 200.
- [x] Lấy và dùng JWT lab; không ghi token vào repo hoặc output bài làm.
- [x] Gửi vòng lặp request của chính mình và quan sát 429.
- [x] Giải thích thuật toán, quota, admin tier và cost guard; nêu giới hạn state in-memory.

### AI log — CP3

- Hỏi AI thực hiện CP3 theo nội quy và hướng dẫn K5; sau đó yêu cầu làm rõ vì sao chưa kiểm tra các nhánh cost budget.
- AI hỗ trợ rà soát auth/rate-limit/cost-guard code, chẩn đoán luồng chạy trong WSL và định dạng output kiểm tra; token JWT được giữ ngoài repo và không in ra.
- Các HTTP status 401/200/429 được lấy từ `curl -i` thực tế. Nhánh 402/503 được kiểm tra cô lập bằng `CostGuard` với trạng thái tạm thời mô phỏng; không coi là kiểm thử API end-to-end. Người học cần tự giải thích cách hoạt động và giới hạn in-memory của demo.

## Part 5: Scaling & Reliability

### Exercises 5.1–5.2: Health checks và graceful shutdown

- Chạy `05-scaling-reliability/develop/app.py` trong WSL2.
- `GET /health` trả HTTP 200 (liveness: tiến trình còn hoạt động); `GET /ready` trả HTTP 200 sau startup (readiness: app sẵn sàng nhận traffic).
- Gửi một `POST /ask?question=hello`, sau 0.5 giây gửi SIGTERM. Request đang xử lý hoàn tất HTTP 200 và trả mock answer; log ghi `Shutting down`, `Graceful shutdown initiated`, `Shutdown complete`, `Application shutdown complete` và `Finished server process`.

### Exercises 5.3–5.5: Stateless, Redis và load balancing

- Trong bản production, session/history được serialize và lưu bằng Redis với key `session:<session_id>` và TTL 1 giờ. Các instance agent không cần dùng chung RAM; Nginx phân phối request qua round-robin.
- Khởi chạy theo lưu ý K5: `docker compose -p k5-day14-scaling up -d --build --scale agent=3` trong `05-scaling-reliability/production/`. Ba agent và Redis đều healthy; Nginx được publish ở cổng 8080.
- Chạy `python3 test_stateless.py` từ WSL2: 5 request được phân phối qua **3 instance khác nhau**; truy vấn history sau cùng trả đủ **10 message** (5 user + 5 assistant). Test kết luận session còn nguyên qua nhiều instance nhờ Redis.
- Sau kiểm tra, dừng stack và xóa tài nguyên bằng `docker compose -p k5-day14-scaling down -v`.

### Quan sát về graceful shutdown khi gửi đồng thời

Mình cũng thử gửi hai request song song rồi gửi SIGTERM theo công thức trong README. Một request trả HTTP 200, request còn lại bị reset (`HTTP 000`). Mã mẫu gọi hàm mock đồng bộ có `time.sleep()` từ endpoint `async`, khiến event loop bị block; trong lần chạy đó server chỉ ghi nhận và hoàn tất một request trước shutdown. Để tuân thủ hướng dẫn K5 rút gọn (chạy ví dụ có sẵn, không viết lại code mẫu), không sửa `05-scaling-reliability/develop/app.py`. Bài kiểm tra graceful shutdown theo bài tập một request đang xử lý đã đạt; kịch bản hai request đồng thời có giới hạn như mô tả.

### CP4 self-check

- [x] Xác nhận `/health` và `/ready` hoạt động.
- [x] Gửi SIGTERM trong khi một request đang chạy; request hoàn tất HTTP 200 trước khi server thoát.
- [x] Giải thích state trong RAM không chia sẻ giữa instance và vai trò Redis/Nginx.
- [x] Chạy ba instance bằng Compose và `test_stateless.py`; xác nhận history dùng chung qua Redis.
- [x] Dừng stack sau khi hoàn tất.

### AI log — CP4

- Hỏi AI thực hiện CP4 theo nội quy và hướng dẫn K5.
- AI hỗ trợ rà soát mã health/readiness, lifecycle, Redis, Compose; phân tích hiện tượng request reset trong thử nghiệm đồng thời.
- HTTP status, số instance phục vụ và số message history lấy từ các lệnh chạy thực tế. Không sửa code mẫu vì hướng dẫn K5 yêu cầu chạy ví dụ có sẵn; giới hạn của kiểm tra song song được ghi rõ.

## Part 6: Final Project — CP5

Hoàn thiện agent trong `06-lab-complete/` theo hợp đồng trong README. Các phần được triển khai gồm environment config, API key auth, Redis client lazy-connect, Redis sliding-window rate limit, Redis budget guard, liveness/readiness, JSON request/lifecycle logs, graceful shutdown mặc định của Uvicorn, Docker multi-stage/non-root/healthcheck, Compose agent+Redis, `.dockerignore`, `.env.example` và Railway config.

### Kết quả kiểm tra

Chạy trong WSL2: `python3 check_production_ready.py` (không dùng `--static-only` hoặc `--skip-docker`). Kết quả thực tế: **`PASS 12/12`**, **41/41 checks passed**.

```text
📋 Checklist Deliverable
✅ Dockerfile (multi-stage, < 500 MB)
✅ docker-compose.yml (agent + redis)
✅ .dockerignore
✅ Health check endpoint (GET /health)
✅ Readiness endpoint (GET /ready)
✅ API Key authentication
✅ Rate limiting
✅ Cost guard
✅ Config từ environment variables
✅ Structured logging
✅ Graceful shutdown
✅ Public URL ready (Railway / Render config)

Result: 12/12 tiêu chí đạt · 41/41 checks passed
🎉 PASS 12/12 — PRODUCTION READY!
```

- Docker image trong checker: **56 MB**.
- `/health` trả 200 kể cả khi Redis không truy cập được; `/ready` trả 503 trong tình huống đó.
- Auth thiếu/sai key trả 401; key hợp lệ trả 200. Redis rate limit trả 429 và giữ state qua restart agent.
- Cost guard đạt 402 với budget kiểm tra rất nhỏ; log ứng dụng parse thành JSON; SIGTERM khi request đang chạy trả 200 rồi thoát code 0; `docker stop` thoát code 0 trong 1 giây.
- Đã kiểm tra thêm Docker Compose khởi động agent và Redis; `/health` và `/ready` trả 200. Stack đã được dừng bằng `down -v`.

### CP5 self-check

- [x] Sửa các TODO cần thiết trong `06-lab-complete/`, không sửa `check_production_ready.py`.
- [x] Chạy static-only trong lúc làm và chạy checker đầy đủ trước CP6.
- [x] Đạt `PASS 12/12`; Docker image dưới 500 MB.
- [x] Kiểm tra readiness khi Redis mất kết nối và graceful shutdown khi có request đang xử lý.
- [x] Dọn Docker Compose stack sau khi kiểm tra.

### AI log — CP5

- Yêu cầu AI thực hiện CP5 trong đúng `06-lab-complete/`, tuân thủ rubric, nội quy, đường dẫn và các file bị cấm sửa.
- AI hỗ trợ triển khai các module/config Docker và dò lỗi; không sửa checker hay dữ liệu eval. Người học cần đọc lại các module `app/` và giải thích API key, Lua sliding window, Redis budget, `/health` so với `/ready`, log JSON và exec-form Uvicorn.
- Đã tự kiểm tra bằng `check_production_ready.py --static-only`, `--skip-docker`, rồi chạy đầy đủ trong WSL2; checker đầy đủ báo 12/12. Image size, status HTTP và thời gian shutdown trong báo cáo lấy từ output chạy thật.

## Part 3: Cloud Deployment — CP6

### Exercise 3.1: Railway

- URL: https://agent-production-c19b25b4.up.railway.app
- Triển khai service `agent` từ `06-lab-complete/`, dùng Dockerfile trong thư mục và Redis service cùng project Railway. Biến `REDIS_URL` tham chiếu private URL của Redis; `AGENT_API_KEY` được đặt bằng Railway variable, không đưa giá trị vào repo.
- Kiểm tra live ngày 2026-11-27: `/health` **200**, `/ready` **200**, `POST /ask` thiếu key **401**, `POST /ask` có key **200**. Lệnh tái kiểm tra chỉ in HTTP status nằm trong `DEPLOYMENT.md`.
- Railway cấp runtime `PORT=8080` trong lần deploy này. Domain ban đầu target port 8000 nên không trả lời; đã sửa target port của domain thành 8080 và chạy lại đủ bốn kiểm tra.
- Ảnh `screenshots/dashboard.png`, `screenshots/running.png`, `screenshots/test.png` còn phải chụp thủ công từ Railway/browser; runtime điều khiển giao diện không khởi động được trong phiên này. Không ghi nhận ảnh chưa có như bằng chứng đã hoàn thành.

### Railway config và Render Blueprint

`06-lab-complete/railway.toml` đang cấu hình builder `DOCKERFILE`, Dockerfile đường dẫn mặc định, health check `/health` và restart khi lỗi. `06-lab-complete/render.yaml` hiện vẫn là các dòng TODO comment, chưa phải Blueprint có thể deploy; nếu hoàn thiện theo khung của lab thì sẽ khai báo web service chạy Docker, health check `/health`, và secret bằng `generateValue: true` hoặc `sync: false`. Railway config đã được dùng cho lần deploy CP6; Render không được triển khai.

### Exercise 3.3: Cloud Run pipeline (đọc cấu hình, không deploy)

Cloud Build chạy test trước rồi build Docker image có tag theo commit SHA và `latest`. Sau test, pipeline push image lên Container Registry. Tiếp đó `gcloud run deploy` đưa image lên Cloud Run ở `asia-southeast1`, cấu hình min/max instances, CPU, RAM và timeout. Biến môi trường được đặt khi deploy; secret được lấy từ Secret Manager. Không thực hiện deploy Cloud Run theo yêu cầu K5.

### AI log — CP6

- Yêu cầu AI thực hiện CP6 theo `CHECKPOINTS.md` và `RULES.md`; AI đọc hướng dẫn, cấu hình Railway/Render và mẫu `DEPLOYMENT.md` trước khi triển khai.
- Người học tự đăng nhập Railway. AI tạo project/service, đặt Redis reference và API key bằng Railway variables, deploy Dockerfile Part 6 và cấp domain. API key sinh ngẫu nhiên được giữ trong `06-lab-complete/.env` (đã ignore), không ghi ra report.
- AI phát hiện domain target port sai qua log Uvicorn và trạng thái HTTP, cập nhật target port từ 8000 sang runtime port 8080, rồi chạy lại kiểm tra thực tế: 200/200/401/200. Các số liệu được ghi từ lệnh curl thực tế.
- Cần tự giải thích Dockerfile, Railway variables/reference Redis, cơ chế xác thực API key, liveness/readiness, port forwarding, và quy trình Cloud Build trước khi bảo vệ bài. Ảnh chụp màn hình triển khai vẫn chưa được thu thập.

## Part 7 — CP7 local benchmark (Exercises 7.1–7.3)

- Thêm Histogram `agent_question_length_chars` vào agent develop và kiểm tra `/metrics`: sau eval, histogram có `count=23` cùng các bucket độ dài.
- Chạy bốn load test, mỗi lượt 300 request, concurrency 1/10/50/100; lưu JSON trong `06-lab-complete/benchmark-observability/develop/reports/`. SLO dùng trong công cụ: p95 ≤500 ms, error rate ≤2%. Lượt concurrency 1 và 10 đạt ngưỡng p95 nhưng concurrency 10 vượt error-rate SLO; concurrency 50/100 vượt p95 SLO.
- Chạy so sánh slow rate 0/0.03/0.1, mỗi lượt 300 request ở concurrency 20; cả ba report JSON được lưu. p95 đo được lần lượt 471.5/457.5/1682.8 ms; p99 lần lượt 495.0/1696.1/1717.5 ms.
- Eval v1 đạt 1/23 (4.3%); v2 ban đầu đạt 21/23 (91.3%), sai `security-02` và `scaling-03`. Bổ sung hai tài liệu JWT và Kubernetes HPA vào `utils/mock_llm.py`; eval cuối đạt 23/23 (100%), không regression, quality gate `--min-accuracy 1.0` PASS.
- Báo cáo số liệu CP7 nằm trong `BENCHMARK_REPORT.md`. Workflow `.github/workflows/eval.yml` chạy eval trên pull request với ngưỡng 85%; exit code khác 0 làm job thất bại và chặn merge theo branch protection.

### AI log — CP7

- Yêu cầu AI tiếp tục CP7, tuân thủ `CHECKPOINTS.md`, `CODE_LAB.md` và quy tắc không bịa số liệu.
- AI hỗ trợ thêm Histogram đo độ dài câu hỏi, đọc `missing_keywords` từ JSON eval, bổ sung hai mục KB theo Exercise 7.3 và viết workflow quality gate. Người học cần tự giải thích metric cardinality, vì sao cần p95/p99, cách retrieval hoạt động và cách exit code chặn merge.
- Các chỉ số trong `BENCHMARK_REPORT.md` được lấy từ chính các file JSON đã chạy trong `develop/reports/`; không sao chép số ví dụ từ README. Các lượt SLO FAIL được giữ nguyên và ghi rõ, không chạy lại để thay kết quả.
