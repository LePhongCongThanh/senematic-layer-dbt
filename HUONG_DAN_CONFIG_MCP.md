# Hướng dẫn kết nối Semantic Layer MCP với Claude

Làm xong hướng dẫn này, bạn hỏi được Claude những câu như *"Doanh thu tháng 11 theo quốc gia?"* và Claude tự lấy số từ dbt Semantic Layer.

Hướng dẫn viết cho **Claude Desktop trên Mac**. Phần cuối có cách làm cho Windows và Claude Code.

## Bước 1. Chuẩn bị

Cần có Claude Desktop và Python (đã thử với bản 3.13).

Giải nén `semantic-layer-mcp.zip` và đặt thư mục vào chỗ cố định, nên là thư mục Home. Tránh để trong Downloads, Desktop hay Documents vì macOS có thể chặn Claude đọc file ở đó.

Mở Terminal và chạy:

```bash
cd ~/semantic-layer-mcp
python3 -m venv .venv
source .venv/bin/activate
pip install "dbt-metricflow[dbt-duckdb]" "mcp>=2,<3"
```

> Đừng đổi tên hay di chuyển thư mục sau bước này, vì `.venv` ghi nhớ đường dẫn cũ. Nếu lỡ chuyển, xóa `.venv` rồi làm lại.

## Bước 2. Tạo dữ liệu mẫu và chạy thử

```bash
cd demo
dbt build
mf query --metrics revenue --group-by order__country
cd ..
```

Kết quả đúng là **VN 600, TH 250**. Nếu bước này lỗi thì sửa trước, chưa cần mở Claude.

## Bước 3. Tạo đoạn config

Vẫn đứng trong thư mục `semantic-layer-mcp`, dán cả khối này vào Terminal. Nó in ra config với **đường dẫn thật trên máy bạn**, không cần sửa tay:

```bash
cat <<EOF
{
  "mcpServers": {
    "semantic-layer": {
      "command": "$PWD/.venv/bin/python",
      "args": ["$PWD/semantic_mcp.py"],
      "env": {
        "DBT_PROJECT_DIR": "$PWD/demo",
        "DBT_PROFILES_DIR": "$PWD/demo",
        "MF_PATH": "$PWD/.venv/bin/mf"
      }
    }
  }
}
EOF
```

Nếu muốn tự viết, dùng mẫu sau và thay `/DUONG_DAN` bằng đường dẫn thật, ví dụ `/Users/ten_ban`:

```json
{
  "mcpServers": {
    "semantic-layer": {
      "command": "/DUONG_DAN/semantic-layer-mcp/.venv/bin/python",
      "args": ["/DUONG_DAN/semantic-layer-mcp/semantic_mcp.py"],
      "env": {
        "DBT_PROJECT_DIR": "/DUONG_DAN/semantic-layer-mcp/demo",
        "DBT_PROFILES_DIR": "/DUONG_DAN/semantic-layer-mcp/demo",
        "MF_PATH": "/DUONG_DAN/semantic-layer-mcp/.venv/bin/mf"
      }
    }
  }
}
```

Phải dùng đường dẫn đầy đủ, bắt đầu bằng `/`. Không dùng `~`.

## Bước 4. Dán vào Claude Desktop

1. Mở Claude Desktop, vào **Settings → Developer → Edit Config**.
2. Mở file `claude_desktop_config.json` bằng trình soạn thảo.
3. Dán config vào:
   - **File trống hoặc chỉ có `{}`**: thay bằng toàn bộ đoạn ở bước 3.
   - **File đã có nội dung**: giữ nguyên phần cũ, chỉ thêm khối `semantic-layer`, như ví dụ dưới.
4. Lưu file.
5. Thoát hẳn Claude bằng **Cmd + Q** rồi mở lại. Chỉ đóng cửa sổ là chưa đủ.

Ví dụ khi đã có sẵn một server khác. Chú ý **dấu phẩy** giữa hai server:

```json
{
  "mcpServers": {
    "server-cu": {
      "command": "..."
    },
    "semantic-layer": {
      "command": "...",
      "args": ["..."],
      "env": {}
    }
  }
}
```

## Bước 5. Kiểm tra

Vào **Settings → Developer**, `semantic-layer` phải ở trạng thái đang chạy. Sau đó hỏi Claude trong một cuộc chat mới:

| Câu hỏi | Kết quả đúng |
|---|---|
| Có những metric nào trong semantic layer? | revenue, successful_orders, paying_customers, aov |
| Doanh thu theo quốc gia? | VN 600, TH 250 |
| Doanh thu tháng 11/2026 theo quốc gia? | VN 300, TH 250 |

Claude có thể hỏi xin phép trước khi gọi công cụ.

## Ý nghĩa từng dòng config

| Dòng | Nghĩa |
|---|---|
| `mcpServers` | Danh sách các MCP server Claude sẽ khởi động |
| `semantic-layer` | Tên server, bạn tự đặt |
| `command` | Chương trình để chạy: Python trong `.venv`, nơi đã cài thư viện |
| `args` | File cần chạy: `semantic_mcp.py` |
| `env` | Các biến gửi cho file Python |
| `DBT_PROJECT_DIR` | Thư mục có `dbt_project.yml` |
| `DBT_PROFILES_DIR` | Thư mục có `profiles.yml`, tức thông tin kết nối database |
| `MF_PATH` | Đường dẫn tới lệnh `mf` |

Tóm lại, Claude tự chạy lệnh `python semantic_mcp.py` giúp bạn mỗi khi mở app.

## Gặp lỗi thì sao?

| Hiện tượng | Nguyên nhân thường gặp | Cách sửa |
|---|---|---|
| Không thấy `semantic-layer` | JSON sai: thiếu hoặc thừa dấu phẩy, ngoặc | Chạy lệnh kiểm tra JSON bên dưới |
| `ENOENT` hoặc `No such file` | Sai đường dẫn | Làm lại bước 3 để lấy đường dẫn đúng |
| `Server disconnected` | File Python không khởi động được | Xem log bên dưới |
| `No module named 'mcp'` | `command` không trỏ vào `.venv` | Dùng `.venv/bin/python` |
| `No module named 'mcp.server.mcpserver'` | Đang cài mcp bản 1.x | `pip install "mcp>=2,<3"` |
| Không tìm thấy `semantic_manifest.json` | Chưa build project | Vào `demo`, chạy `dbt build` |
| `Operation not permitted` | macOS chặn thư mục | Chuyển sang thư mục Home, rồi tạo lại `.venv` |

Kiểm tra JSON. Nếu đúng, lệnh in lại nội dung file; nếu sai, lệnh báo lỗi ở dòng nào:

```bash
python3 -m json.tool ~/Library/Application\ Support/Claude/claude_desktop_config.json
```

Xem log:

```bash
tail -n 50 ~/Library/Logs/Claude/mcp*.log
```

## Khi thay đổi thì làm gì?

| Bạn sửa | Cần làm |
|---|---|
| Metric trong `semantic.yml` | Chạy `dbt parse` trong thư mục project |
| `semantic_mcp.py` | Khởi động lại Claude Desktop |
| File config | Khởi động lại Claude Desktop |

## Dùng với project thật trên Snowflake

1. Cài thêm: `pip install "dbt-metricflow[dbt-snowflake]"`
2. Đổi `DBT_PROJECT_DIR` sang thư mục project thật.
3. Đổi `DBT_PROFILES_DIR` sang thư mục có `profiles.yml` thật, thường là `/Users/ten_ban/.dbt`.
4. Chạy `dbt parse` trong project, rồi khởi động lại Claude.

Lưu ý bảo mật:

- Dùng tài khoản Snowflake **chỉ có quyền đọc**.
- **Không ghi mật khẩu** vào file config của Claude, và đừng đưa `profiles.yml` thật lên Git.
- Số liệu truy vấn được sẽ gửi vào cuộc chat với Claude. Hãy kiểm tra quy định dữ liệu của công ty trước khi dùng số thật.

## Windows và Claude Code

**Windows:** các bước giống trên, chỉ khác đường dẫn. Trong JSON phải viết hai dấu `\\`:

```json
{
  "mcpServers": {
    "semantic-layer": {
      "command": "C:\\semantic-layer-mcp\\.venv\\Scripts\\python.exe",
      "args": ["C:\\semantic-layer-mcp\\semantic_mcp.py"],
      "env": {
        "DBT_PROJECT_DIR": "C:\\semantic-layer-mcp\\demo",
        "DBT_PROFILES_DIR": "C:\\semantic-layer-mcp\\demo",
        "MF_PATH": "C:\\semantic-layer-mcp\\.venv\\Scripts\\mf.exe",
        "PYTHONUTF8": "1"
      }
    }
  }
}
```

**Claude Code trên Mac:** không cần sửa file, chạy lệnh này trong thư mục `semantic-layer-mcp`:

```bash
claude mcp add semantic-layer \
  -e DBT_PROJECT_DIR="$PWD/demo" \
  -e DBT_PROFILES_DIR="$PWD/demo" \
  -e MF_PATH="$PWD/.venv/bin/mf" \
  -- "$PWD/.venv/bin/python" "$PWD/semantic_mcp.py"
```

Kiểm tra bằng `claude mcp list`.

**Claude trên web và điện thoại:** không dùng được cách này, vì server chạy trên máy bạn. Muốn dùng ở đó thì cần một MCP server có địa chỉ web, ví dụ server có sẵn của dbt platform.
