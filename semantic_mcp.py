"""MCP server nhỏ: cho AI hỏi metric trong dbt Semantic Layer qua lệnh `mf`."""
# LUỒNG CHẠY:
#   AI gọi công cụ -> check() kiểm tra đầu vào -> run_mf() chạy lệnh `mf`
#   -> MetricFlow sinh SQL -> database tính -> trả kết quả cho AI

# ===== LỆNH mf LÀ GÌ? =====
# mf là lệnh terminal của MetricFlow. Nó đọc định nghĩa metric trong file yml,
# tự viết SQL, gửi cho database chạy rồi lấy kết quả về.
#
# File này dùng 2 lệnh:
#   mf list dimensions   xem metric cắt lát được theo cột nào   (công cụ 2)
#   mf query             lấy số của metric                      (công cụ 3)
#
# Tùy chọn của `mf query` dùng trong file:
#   --metrics revenue,aov        metric cần lấy, nhiều metric cách nhau bằng dấu phẩy
#   --group-by order__country    cắt theo cột nào, giống GROUP BY trong SQL
#   --start-time 2026-11-01      lấy từ ngày này, tính cả ngày đó
#   --end-time 2026-11-30        lấy đến ngày này, tính cả ngày đó
#   --limit 200                  số dòng tối đa, giống LIMIT trong SQL
#   --csv result.csv             ghi kết quả ra file CSV
#
# Lệnh khác, file này không dùng nhưng nên biết khi tự gõ trong terminal:
#   mf list metrics              xem danh sách metric
#   mf list dimension-values --metrics revenue --dimension order__country
#                                xem một cột có những giá trị nào (VN, TH...)
#   mf validate-configs          kiểm tra file yml có lỗi không
#   mf query ... --explain       xem câu SQL mà MetricFlow viết ra
#   mf query ... --order -revenue    sắp xếp, dấu - là từ lớn đến nhỏ

# ===== 1. NẠP THƯ VIỆN =====
import json                 # đọc và ghi JSON
import os                   # đọc biến môi trường
import re                   # kiểm tra chuỗi theo mẫu (regex)
import subprocess           # chạy lệnh terminal từ Python
import tempfile             # tạo thư mục tạm, tự xóa khi xong
from pathlib import Path    # xử lý đường dẫn file

from mcp.server.mcpserver import MCPServer              # khung dựng MCP server
from mcp.server.mcpserver.exceptions import ToolError   # lỗi mà AI đọc được nội dung

# ===== 2. CẤU HÌNH =====
# Thư mục project dbt, lấy từ phần "env" trong config của Claude.
# Thiếu biến này thì server không khởi động được.
PROJECT = Path(os.environ["DBT_PROJECT_DIR"])

# Đường dẫn tới lệnh mf. Không khai báo thì dùng "mf" mặc định.
MF = os.environ.get("MF_PATH", "mf")

# Tên hợp lệ: bắt đầu bằng chữ thường, sau đó là chữ thường, số hoặc _
# Ví dụ: revenue, order__country
NAME = re.compile(r"[a-z][a-z0-9_]*")

# Ngày hợp lệ: 4 số - 2 số - 2 số. Ví dụ: 2026-11-01
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")

# Tạo server, đặt tên là "semantic-layer"
mcp = MCPServer("semantic-layer")


# ===== 3. HÀM PHỤ: KIỂM TRA ĐẦU VÀO =====
# Ví dụ: ["revenue", "aov"] -> "revenue,aov"
#        ["--csv"]          -> báo lỗi, không chạy lệnh nào
# Hàm chỉ xem cách viết có hợp lệ không.
# Metric có tồn tại hay không là do MetricFlow kiểm tra.
def check(values: list[str], pattern: re.Pattern = NAME) -> str:
    for v in values:                      # duyệt từng giá trị AI gửi
        if not pattern.fullmatch(v):      # cả chuỗi phải khớp mẫu
            raise ToolError(f"Giá trị không hợp lệ: {v!r}")
    return ",".join(values)               # nối lại, cách nhau bằng dấu phẩy


# ===== 4. HÀM PHỤ: CHẠY LỆNH mf =====
# Ví dụ: run_mf("list", "dimensions", "--metrics", "revenue")
#        sẽ chạy: mf list dimensions --metrics revenue
def run_mf(*args: str) -> str:            # *args: nhận bao nhiêu tham số cũng được
    r = subprocess.run(
        [MF, *args],                      # ghép thành lệnh hoàn chỉnh
        cwd=PROJECT,                      # chạy trong thư mục project dbt
        capture_output=True,              # giữ kết quả lại, không in ra màn hình
        text=True,                        # kết quả ở dạng chữ
        stdin=subprocess.DEVNULL,         # không đọc nhầm kênh liên lạc với Claude
        timeout=180,                      # quá 180 giây thì dừng
    )
    if r.returncode != 0:                 # khác 0 nghĩa là lệnh bị lỗi
        # Gửi 3000 ký tự cuối của lỗi để AI biết sai ở đâu và tự sửa
        raise ToolError((r.stdout + r.stderr)[-3000:])
    return r.stdout                       # thành công: trả nội dung lệnh in ra


# ===== 5. CÔNG CỤ 1: CÓ NHỮNG METRIC NÀO? =====
# @mcp.tool() biến hàm Python thành công cụ AI gọi được.
# Dòng """...""" ngay dưới tên hàm được gửi cho AI đọc,
# để AI biết khi nào nên dùng công cụ này.
@mcp.tool()
def list_metrics() -> str:
    """Liệt kê metric có sẵn kèm mô tả. Luôn gọi đầu tiên."""
    # Công cụ này không chạy lệnh mf mà đọc thẳng file, vì nhanh hơn
    # và lấy được cả mô tả của metric.
    # File này do `dbt parse` hoặc `dbt run` tạo ra từ các file yml.
    # Sửa yml xong phải chạy lại `dbt parse` thì AI mới thấy metric mới.
    manifest = json.loads((PROJECT / "target/semantic_manifest.json").read_text("utf-8"))
    return json.dumps(
        # Với mỗi metric, chỉ lấy tên, nhãn hiển thị và mô tả
        [{k: m.get(k) for k in ("name", "label", "description")} for m in manifest["metrics"]],
        ensure_ascii=False,               # giữ nguyên tiếng Việt có dấu
    )


# ===== 6. CÔNG CỤ 2: CẮT LÁT THEO GÌ ĐƯỢC? =====
# Ví dụ AI gửi: {"metrics": ["revenue"]}
# Kết quả có:   customer__gender, metric_time, order__country...
@mcp.tool()
def get_dimensions(metrics: list[str]) -> str:
    """Các dimension dùng được với những metric này, ví dụ order__country."""
    # Lệnh chạy thật:  mf list dimensions --metrics revenue
    #   list dimensions  : liệt kê các cột cắt lát được
    #   --metrics        : chỉ lấy cột dùng được với metric này.
    #                      Gửi nhiều metric thì chỉ ra những cột chung.
    return run_mf("list", "dimensions", "--metrics", check(metrics))


# ===== 7. CÔNG CỤ 3: LẤY SỐ =====
# Ví dụ AI gửi:
#   {"metrics": ["revenue"], "group_by": ["order__country"],
#    "start_date": "2026-11-01", "end_date": "2026-11-30"}
# Kết quả:
#   order__country,revenue
#   VN,300
#   TH,250
@mcp.tool()
def query_metrics(
    metrics: list[str],                   # bắt buộc
    group_by: list[str] | None = None,    # có "= ..." nghĩa là không bắt buộc
    start_date: str | None = None,
    end_date: str | None = None,
    limit: int = 200,                     # không gửi thì lấy tối đa 200 dòng
) -> str:
    """Lấy số liệu metric, trả về CSV.

    group_by: tên từ get_dimensions, hoặc metric_time__month, metric_time__day.
    start_date, end_date: dạng YYYY-MM-DD, tính cả hai đầu.
    """
    # Lệnh chạy thật, với ví dụ ở trên:
    #   mf query --metrics revenue --limit 200 --group-by order__country
    #            --start-time 2026-11-01 --end-time 2026-11-30 --csv <file tạm>

    # query     : lấy số của metric
    # --metrics : metric cần lấy
    # --limit   : số dòng tối đa. max/min giữ số dòng trong khoảng 1 đến 1000.
    args = ["query", "--metrics", check(metrics), "--limit", str(max(1, min(limit, 1000)))]

    # AI gửi tham số nào thì nối thêm tùy chọn đó vào lệnh
    # --group-by : cắt theo cột nào
    if group_by:
        args += ["--group-by", check(group_by)]
    # --start-time, --end-time : khoảng ngày cần lấy, tính cả hai đầu
    if start_date:
        args += ["--start-time", check([start_date], DATE)]   # kiểm tra theo mẫu ngày
    if end_date:
        args += ["--end-time", check([end_date], DATE)]

    # --csv : cho mf ghi kết quả ra CSV trong thư mục tạm rồi đọc lại,
    # vì bảng mf in ra terminal có thêm chữ trang trí, khó đọc
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "result.csv"
        run_mf(*args, "--csv", str(out))
        return out.read_text("utf-8")     # trả cho AI, thư mục tạm tự xóa


# ===== 8. KHỞI ĐỘNG SERVER =====
# Chỉ chạy khi mở trực tiếp file này. Server sẽ chờ Claude gọi.
if __name__ == "__main__":
    mcp.run()


# =====================================================================
# GHI CHÚ: AI DÙNG FILE NÀY NHƯ THẾ NÀO?
# =====================================================================
#
# ----- TRƯỚC KHI BẠN HỎI -----
# a. Mở Claude Desktop, Claude đọc file config và tự chạy file này.
# b. mcp.run() khởi động server và chờ.
# c. Claude hỏi server: "có công cụ nào?"
#    Server gửi tên 3 công cụ, đoạn mô tả """...""" và các tham số.
#    AI chỉ thấy những thứ này, không thấy code hay comment #.
#
# ----- KHI BẠN HỎI: "Doanh thu tháng 11 theo quốc gia?" -----
#
# BƯỚC 1. AI tìm metric phù hợp
#    AI gọi  : list_metrics()
#    Python  : đọc target/semantic_manifest.json
#    AI nhận : revenue, successful_orders, paying_customers, aov (kèm mô tả)
#    AI hiểu : "doanh thu" là revenue
#
# BƯỚC 2. AI tìm cột để cắt lát
#    AI gọi  : get_dimensions(metrics=["revenue"])
#    Python  : check() -> run_mf()
#    Lệnh    : mf list dimensions --metrics revenue
#    AI nhận : customer__gender, metric_time, order__country, ...
#    AI hiểu : "theo quốc gia" là order__country
#
# BƯỚC 3. AI lấy số
#    AI gọi  : query_metrics(metrics=["revenue"], group_by=["order__country"],
#                            start_date="2026-11-01", end_date="2026-11-30")
#    Python  : check() -> run_mf() -> đọc file CSV
#    Lệnh    : mf query --metrics revenue --limit 200 --group-by order__country
#              --start-time 2026-11-01 --end-time 2026-11-30 --csv <file tạm>
#    Bên dưới: MetricFlow viết SQL -> database tính
#    AI nhận : order__country,revenue
#              VN,300
#              TH,250
#
# BƯỚC 4. AI trả lời bạn
#    "Doanh thu tháng 11: Việt Nam 300, Thái Lan 250."
#
# ----- AI LÀM GÌ, CODE LÀM GÌ? -----
#    AI         : hiểu câu hỏi, chọn công cụ, chọn metric, viết câu trả lời
#    File này   : kiểm tra đầu vào, chạy lệnh mf, trả kết quả
#    MetricFlow : viết SQL theo định nghĩa trong file yml
#    Database   : tính ra con số
#
# ----- NẾU AI GỌI SAI -----
#    Ví dụ AI gửi metrics=["doanh_thu"], metric này không tồn tại.
#    mf báo lỗi kèm danh sách metric đúng -> run_mf() gửi lỗi đó cho AI
#    -> AI có thể tự sửa thành "revenue" rồi gọi lại.
#
# ----- LƯU Ý -----
#    - Thứ tự 1 -> 2 -> 3 do AI tự quyết định, code không ép buộc.
#      Hỏi tiếp trong cùng cuộc chat, AI có thể gọi thẳng bước 3.
#    - Claude có thể hỏi bạn cho phép trước khi gọi công cụ.
#    - AI vẫn có thể chọn nhầm metric. Với số quan trọng, hãy hỏi lại:
#      "Bạn dùng metric nào, khoảng ngày nào?"
#
#
# =====================================================================
# GHI CHÚ: MÔ TẢ CỦA MCP TOOL NẰM Ở ĐÂU?
# =====================================================================
#
# Là đoạn """...""" nằm ngay dưới tên hàm có @mcp.tool().
# Đoạn này được gửi cho AI đọc để biết khi nào dùng công cụ.
#
# Ví dụ với get_dimensions, AI nhận được đại khái:
#    tên     : get_dimensions
#    mô tả   : Các dimension dùng được với những metric này, ví dụ order__country.
#    tham số : metrics (danh sách chữ, bắt buộc)
#
# ----- AI THẤY GÌ TRONG FILE NÀY? -----
#    CÓ    : tên hàm có @mcp.tool()
#    CÓ    : đoạn """...""" ngay dưới tên hàm đó
#    CÓ    : các tham số, như metrics: list[str]
#    KHÔNG : comment #, gồm cả ghi chú này
#    KHÔNG : code bên trong hàm
#    KHÔNG : check() và run_mf(), vì không có @mcp.tool()
#    KHÔNG : đoạn """...""" ở dòng đầu file, đó là mô tả của file
#
# ----- CÓ 2 LOẠI MÔ TẢ, ĐỪNG NHẦM -----
#    Mô tả TOOL   : viết trong file này, giúp AI chọn đúng công cụ.
#                   AI thấy ngay từ đầu.
#    Mô tả METRIC : viết ở "description" trong semantic.yml, giúp AI chọn
#                   đúng metric. AI chỉ thấy sau khi gọi list_metrics().
#
# ----- SỬA XONG THÌ LÀM GÌ? -----
#    Sửa mô tả tool   : khởi động lại Claude Desktop.
#    Sửa mô tả metric : chạy `dbt parse`, không cần khởi động lại.
