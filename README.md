# Semantic Layer MCP

MCP server nhỏ giúp Claude hỏi số liệu từ dbt Semantic Layer. AI chỉ chọn metric và cách cắt lát, còn MetricFlow viết SQL theo định nghĩa có sẵn.

```
Claude ─► semantic_mcp.py ─► mf (MetricFlow) ─► database ─► kết quả
```

## Có gì trong repo?

| File | Nội dung |
|---|---|
| `semantic_mcp.py` | MCP server, có comment tiếng Việt từng phần |
| `HUONG_DAN_CONFIG_MCP.md` | Hướng dẫn cài và kết nối với Claude |
| `requirements.txt` | Thư viện cần cài |
| `demo/` | Project dbt mẫu chạy bằng DuckDB, dữ liệu giả |
| `demo/models/semantic.yml` | Định nghĩa metric, entity, dimension |

## Công cụ cho AI

| Công cụ | Việc |
|---|---|
| `list_metrics` | Liệt kê metric và mô tả |
| `get_dimensions` | Các cột cắt lát được của metric |
| `query_metrics` | Lấy số, trả về CSV |

## Chạy thử

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cd demo
dbt build
mf query --metrics revenue --group-by order__country
```

Kết quả đúng là VN 600, TH 250. Sau đó làm theo [hướng dẫn kết nối với Claude](HUONG_DAN_CONFIG_MCP.md).

## Lưu ý

- Cần dbt 1.12 trở lên. Đã thử với Python 3.13 và DuckDB, chưa thử với Snowflake.
- Không đưa `profiles.yml` chứa mật khẩu thật lên Git. File trong `demo/` chỉ trỏ tới DuckDB trên máy.
