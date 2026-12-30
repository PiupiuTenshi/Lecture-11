# Chương 11 — RESTful Order Management & OpenAPI

- **Trường** — Học viện Công nghệ Bưu chính Viễn thông - Phân viện Thành phố Hồ Chí Minh
- **Khoa** — Công nghệ Thông tin 2
- **Học phần** — INT1405 Hệ thống Phân tán
- **Sinh viên** — Phạm Minh Sáng (N23DCCN051)
- **Email trường** — n23dccn051@student.ptithcm.edu.vn

## Đề bài

Xây dựng REST API quản lý đơn hàng tại `/api/v1/orders` bằng Flask. Cài đặt GET, POST, PUT và DELETE với mã HTTP phù hợp. Trả các liên kết HATEOAS trong `_links` để client khám phá các chuyển trạng thái Pay, Cancel và Ship. Bảo vệ tài nguyên bằng JWT Bearer, trả 401 khi thiếu hoặc sai xác thực và 409 khi thao tác không phù hợp với trạng thái. Mô tả giao diện bằng OpenAPI 3.0 YAML.

## Cài đặt và chạy demo

Cài Python 3.11 trở lên. Chạy các lệnh PowerShell sau tại thư mục repo.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe demo.py
```

Trên macOS/Linux, dùng `python3 -m venv .venv` rồi thay đường dẫn Python ở hai lệnh sau bằng `.venv/bin/python`. Demo tự khởi tạo server loopback và token thử nghiệm, gửi yêu cầu HTTP thật rồi tự dừng.

### Chạy server và thử thủ công

Chạy trong PowerShell đã cấu hình môi trường ảo. Lưu secret trong biến môi trường của chính terminal này.

```powershell
$env:ORDERS_JWT_SECRET = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
$orderToken = .\.venv\Scripts\python.exe issue_token.py alice
Start-Process powershell -ArgumentList '-NoExit', '-Command', '.\.venv\Scripts\python.exe app.py'
```

Khi cửa sổ server hiện dòng `Running on http://127.0.0.1:8011`, gửi đơn mẫu từ terminal ban đầu.

```powershell
Invoke-RestMethod 'http://127.0.0.1:8011/api/v1/orders' -Headers @{ Authorization = "Bearer $orderToken" } -Method Post -ContentType 'application/json' -InFile 'sample-order.json'
```

Server chạy ở `127.0.0.1:8011`. Có thể tải mô tả API từ `GET /openapi.yaml`. Các đơn hàng của bản mô phỏng được giữ trong bộ nhớ của server.

## Giao diện và kịch bản mẫu

| Endpoint | Hành vi |
| --- | --- |
| `GET /api/v1/orders` | Danh sách đơn của người dùng đã xác thực, HTTP 200 |
| `POST /api/v1/orders` | Tạo đơn `pending`, HTTP 201 và header `Location` |
| `GET /api/v1/orders/{id}` | Lấy đơn và các liên kết hiện có, HTTP 200 |
| `PUT /api/v1/orders/{id}` | Thay danh sách mặt hàng của đơn `pending`, HTTP 200 |
| `POST /api/v1/orders/{id}/{action}` | `pay` hoặc `cancel` từ `pending`, `ship` từ `paid`, HTTP 200 |
| `DELETE /api/v1/orders/{id}` | Xóa đơn `cancelled`, HTTP 204 |

`_links` chứa URL và phương thức HTTP cho từng hành động khả dụng. Đơn `pending` cho phép chỉnh sửa, thanh toán và hủy. Đơn `paid` cho phép giao hàng. Đơn `cancelled` cho phép xóa. API xác minh chữ ký HS256, `iss`, `aud`, `iat` và `exp` bằng PyJWT. Đơn của người dùng khác trả 404.

Demo dùng [đơn mẫu](sample-order.json), đi theo các liên kết cho hai luồng `pending → paid → shipped` và `pending → cancelled → deleted`. Demo kiểm tra 401 với token thiếu hoặc hết hạn, 400 với dữ liệu sai, 404 với đơn thuộc người khác và 409 khi yêu cầu giao đơn chưa thanh toán.

- [Đặc tả OpenAPI 3.0.3](openapi.yaml)
- [Nhật ký HTTP](trace.txt)
- [Tài liệu xác minh JWT của PyJWT](https://pyjwt.readthedocs.io/en/stable/api.html)

## Ảnh chụp khi chạy

![Terminal chạy demo HTTP, JWT và các liên kết chuyển trạng thái](images/terminal.png)
