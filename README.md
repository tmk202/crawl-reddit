# Reddit Lead Scanner

MVP server để tìm các bài Reddit công khai có dấu hiệu nhu cầu mua dịch vụ: "looking for", "need help", "hiring", "recommend", có budget/deadline, v.v.

## Lưu ý quan trọng

Reddit yêu cầu dùng API đúng điều khoản. Tài liệu Reddit Help cập nhật ngày 2025-11-11 nói mục đích thương mại cần được Reddit cho phép trước, và Data API Terms cấm spam/harass người dùng hoặc khai thác thương mại khi chưa có phê duyệt bằng văn bản. Vì vậy server này chỉ hỗ trợ phát hiện lead công khai và lưu lại để bạn đánh giá thủ công; không tự động DM, comment, spam, hoặc né rate limit.

Nguồn:

- [Reddit Help: Developer Platform & Accessing Reddit Data](https://support.reddithelp.com/hc/en-us/articles/14945211791892-Developer-Platform-Accessing-Reddit-Data)
- [Reddit Data API Terms](https://redditinc.com/policies/data-api-terms)
- [Reddit API docs](https://www.reddit.com/dev/api/)

## Cài đặt

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Tạo Reddit app tại trang developer của Reddit, rồi điền:

```env
REDDIT_CLIENT_ID=...
REDDIT_CLIENT_SECRET=...
REDDIT_USER_AGENT=crawl-reddit-leads/0.1 by your_reddit_username
```

## Chạy server

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Mở Swagger UI:

```text
http://127.0.0.1:8000/docs
```

## Ví dụ quét

```powershell
$body = @{
  subreddits = @("forhire", "smallbusiness", "Entrepreneur")
  queries = @('"looking for" "website"', '"need help" marketing', '"hiring" freelancer')
  limit_per_query = 25
  time_filter = "week"
  min_intent_score = 2
} | ConvertTo-Json

Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/scan -ContentType "application/json" -Body $body
```

Xem lead đã lưu:

```powershell
Invoke-RestMethod "http://127.0.0.1:8000/leads?limit=50&min_intent_score=2"
```

Nếu đã đặt `API_KEY`, thêm header:

```powershell
Invoke-RestMethod "http://127.0.0.1:8000/leads?limit=50" -Headers @{"X-API-Key"="change-this-long-random-value"}
```

## Endpoint

- `GET /health`: kiểm tra cấu hình Reddit và thống kê DB.
- `GET /keywords`: xem keyword intent mặc định. Cần `X-API-Key` khi production.
- `POST /scan`: quét Reddit theo subreddit/query, chấm điểm intent, lưu lead mới. Cần `X-API-Key` khi production.
- `GET /leads`: xem lead đã lưu. Cần `X-API-Key` khi production.
- `PATCH /leads/{lead_id}`: cập nhật trạng thái lead (`new`, `reviewing`, `contacted`, `qualified`, `won`, `lost`, `ignored`) và ghi chú. Cần `X-API-Key` khi production.
- `GET /stats`: thống kê số lead. Cần `X-API-Key` khi production.

Cập nhật trạng thái lead:

```powershell
$body = @{
  status = "contacted"
  notes = "Đã phản hồi thủ công trong thread, không DM."
  mark_contacted_now = $true
} | ConvertTo-Json

Invoke-RestMethod -Method Patch `
  -Uri "http://127.0.0.1:8000/leads/1" `
  -Headers @{"X-API-Key"="replace-with-a-long-random-secret"} `
  -ContentType "application/json" `
  -Body $body
```

## Deploy production bằng Docker

Chuẩn bị `.env`:

```env
ENVIRONMENT=production
API_KEY=replace-with-a-long-random-secret
REDDIT_CLIENT_ID=...
REDDIT_CLIENT_SECRET=...
REDDIT_USER_AGENT=crawl-reddit-leads/0.1 by your_reddit_username
DATABASE_PATH=/app/data/leads.sqlite3
MIN_SECONDS_BETWEEN_REDDIT_CALLS=1.2
SCHEDULED_SCAN_ENABLED=false
```

Build và chạy:

```powershell
docker compose up -d --build
docker compose logs -f
```

Kiểm tra health:

```powershell
Invoke-RestMethod "http://127.0.0.1:8000/health"
```

Quét thủ công:

```powershell
$body = @{
  subreddits = @("forhire", "smallbusiness")
  queries = @('"looking for" "website"', '"need help" marketing')
  min_intent_score = 2
} | ConvertTo-Json

Invoke-RestMethod -Method Post `
  -Uri "http://127.0.0.1:8000/scan" `
  -Headers @{"X-API-Key"="replace-with-a-long-random-secret"} `
  -ContentType "application/json" `
  -Body $body
```

## Scan định kỳ

Chỉ bật sau khi đã có Reddit credentials, đã xác nhận use case hợp lệ, và đã chọn subreddit/query cẩn thận.

```env
SCHEDULED_SCAN_ENABLED=true
SCHEDULED_SCAN_INTERVAL_MINUTES=60
SCHEDULED_SCAN_SUBREDDITS=forhire,smallbusiness,Entrepreneur
SCHEDULED_SCAN_QUERIES="looking for" "website"|"need help" marketing|"hiring" freelancer
SCHEDULED_SCAN_LIMIT_PER_QUERY=25
SCHEDULED_SCAN_TIME_FILTER=week
SCHEDULED_SCAN_MIN_INTENT_SCORE=2
```

## Kiểm thử

```powershell
pip install -r requirements-dev.txt
pytest
```

## Production checklist

- Có approval/permission phù hợp từ Reddit nếu dùng cho mục đích thương mại.
- `ENVIRONMENT=production` và `API_KEY` đủ dài, không commit vào git.
- Chạy sau reverse proxy có HTTPS nếu expose ra internet.
- Không tự động DM/comment. Dùng lead để đánh giá thủ công và phản hồi đúng ngữ cảnh.
- Theo dõi log và giảm `limit_per_query`, tăng `MIN_SECONDS_BETWEEN_REDDIT_CALLS` nếu gặp rate limit.
- Backup thư mục `data/` vì SQLite database nằm ở đó.

## Gợi ý dùng cho marketing

Nên ưu tiên phản hồi công khai, có ích và đúng ngữ cảnh trong thread thay vì nhắn tin hàng loạt. Outreach thủ công nên minh bạch: nói rõ bạn là ai, chỉ trả lời khi người dùng thật sự đang hỏi về dịch vụ liên quan, và dừng ngay nếu họ không quan tâm.
