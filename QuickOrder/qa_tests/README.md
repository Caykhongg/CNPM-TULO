# qa_tests - Bộ kiểm thử tự động QuickOrder

Bộ test chạy **server QuickOrder thật** trên máy bạn với **CSDL tạm** (không đụng `database.db`),
gọi API bằng `requests` và thao tác giao diện bằng Playwright (Chromium). Không cần token, không cần `.env`.

## 1. Đặt đúng chỗ
Đặt thư mục `qa_tests/` **ngay trong thư mục dự án, cạnh `app.py`**:

```
<repo>/
├── app.py
├── qa_tests/        <- thư mục này
│   ├── run.py  fw.py  cases_*.py  build_all.py
└── docs/test/       <- nơi để các file Excel báo cáo
```
Nếu để chỗ khác, đặt biến môi trường `QO_ROOT` trỏ tới thư mục chứa `app.py`.

## 2. Cài đặt (một lần)
```
pip install flask python-dotenv cryptography requests playwright openpyxl
playwright install chromium
```

## 3. Chạy test
Chạy trong thư mục `qa_tests/`:
```
python run.py                      # toàn bộ (~7 phút), ghi results.json
python run.py "TC-ORD-"            # một nhóm (nên có dấu gạch cuối để không trùng tiền tố)
python run.py "TC-PAY-,TC-PERF-"   # nhiều nhóm, cách nhau bằng dấu phẩy
python run.py "TC-RVUI-06"         # case biểu đồ Chart.js: cần có Internet
```
Mỗi dòng in `TC-... Pass|Fail`. Case báo `Chưa chạy` là case cần Internet hoặc thiết bị thật.

Mã nhóm: AUTH, OTP, SETUP, SHOP, AU, AS, CAT, MENU, TBL, ORD, CP, BILL, RV, HIS, CPL, REV, QR, SEC, UI,
RESP, RVUI, QRUI, CPUI, RVWUI, PAYCFG, PAY, PAYAUTO, PAYUI, SYS, PERF.

## 4. Chạy hồi quy 3 lần và xuất Excel
Windows (PowerShell):
```
1..3 | % { python run.py "" "results_run$_.json" }
$env:QA_COMMIT="<mã commit>"; $env:QA_SRC="Nhánh main sau khi gộp PR #72"; $env:QA_OUT="..\docs\test"
python build_all.py
```
macOS / Linux:
```
for i in 1 2 3; do python run.py "" results_run$i.json; done
QA_COMMIT=<mã commit> QA_SRC="Nhánh main sau khi gộp PR #72" QA_OUT=../docs/test python build_all.py
```
Lấy mã commit bằng `git rev-parse --short HEAD`. `build_all.py` tạo 3 file:
`Sprint3_Test_Cases_VN.xlsx`, `Sprint4_Test_Cases_VN.xlsx`, `QuickOrder_Full_TestCases.xlsx`.
Trạng thái lỗi trong sheet "Danh sách lỗi (Bug)" tự chuyển "Mới" -> "Đã sửa" khi case phát hiện lỗi đã Pass.

## 5. Lưu ý
- Mã OTP đọc từ log của server (`MAIL_CONSOLE=1`); ngân hàng xAPI được **giả lập** bằng file JSON (xem `fw.start_server`),
  phần phân tích lịch sử và đối soát vẫn là mã thật của dự án.
- Dữ liệu trong test (tài khoản `...@qa.vn`, mật khẩu `Matkhau@123`) là dữ liệu giả, chỉ tồn tại trong CSDL tạm.
- Số liệu hiệu năng đo trên máy phát triển (Flask + SQLite), kết quả trên máy triển khai thật có thể khác.
- Không commit `results*.json` (đã có `.gitignore`).
