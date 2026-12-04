import json, sys, os
from datetime import datetime
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.utils import get_column_letter

Q = os.path.dirname(os.path.abspath(__file__)) + os.sep
OUT = os.environ.get("QA_OUT", Q + "output") + os.sep
os.makedirs(OUT, exist_ok=True)
RUNS = [json.load(open(Q + f"results_run{i}.json", encoding="utf-8")) for i in (1, 2, 3)]
METR = [json.load(open(Q + f"results_run{i}_metrics.json", encoding="utf-8")) for i in (1, 2, 3)]
R = RUNS[2]                       # kết quả chính thức = lần chạy cuối
BYID = {r["id"]: r for r in R}
SRC = os.environ.get("QA_SRC", "Mã nguồn tại thời điểm chạy (xem mã commit bên dưới)")
COMMIT = os.environ.get("QA_COMMIT", "(Điền mã commit tại đây)")
RUN_AT = datetime.strptime(R[0]["run_at"], "%Y-%m-%d %H:%M:%S")
F = "Arial"
thin = Side(style="thin", color="BFBFBF")
BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
HEAD = PatternFill("solid", fgColor="1F4E78")
GREEN = dict(fill=PatternFill("solid", bgColor="C6EFCE"), font=Font(name=F, bold=True, color="006100"))
RED = dict(fill=PatternFill("solid", bgColor="FFC7CE"), font=Font(name=F, bold=True, color="9C0006"))
YEL = dict(fill=PatternFill("solid", bgColor="FFEB9C"), font=Font(name=F, bold=True, color="9C5700"))

MOD = {"AUTH": "Xác thực & hồ sơ", "OTP": "Đăng ký khách (OTP email)", "SETUP": "Cài đặt & gửi mail", "SHOP": "Quản lý & Duyệt quán",
       "AU": "Admin - Người dùng", "AS": "Admin - Thống kê", "CAT": "Danh mục món", "MENU": "Thực đơn (món, tùy chọn)", "TBL": "Bàn & mã QR",
       "ORD": "Đơn hàng", "CP": "Mã giảm giá", "BILL": "Tính tiền theo bàn", "RV": "Đánh giá", "HIS": "Lịch sử, đặt lại, gợi ý",
       "CPL": "Khiếu nại", "REV": "Thống kê doanh thu", "QR": "Ảnh QR thanh toán", "SEC": "Bảo mật & trang tĩnh", "UI": "Giao diện (trình duyệt)",
       "RESP": "Responsive (điện thoại, máy tính bảng)", "RVUI": "Thống kê doanh thu (giao diện)", "QRUI": "QR đặt tại bàn (giao diện)",
       "CPUI": "Mã giảm giá (giao diện)", "RVWUI": "Đánh giá (giao diện)", "PAYCFG": "Chuyển khoản - Cấu hình ngân hàng",
       "PAY": "Chuyển khoản - Phiếu & xác nhận thủ công", "PAYAUTO": "Chuyển khoản - Đối soát tự động (xAPI giả lập)",
       "PAYUI": "Chuyển khoản (giao diện)", "SYS": "Kiểm thử toàn hệ thống", "PERF": "Hiệu năng"}
ORIGINAL = ["AUTH", "OTP", "SETUP", "SHOP", "AU", "AS", "CAT", "MENU", "TBL", "ORD", "CP", "BILL", "RV", "HIS", "CPL", "REV", "QR", "SEC", "UI"]


def font(**k):
    return Font(name=F, size=k.pop("size", 10), **k)


def head_row(ws, row, headers, widths=None):
    for i, h in enumerate(headers, 1):
        c = ws.cell(row, i, h)
        c.font = font(bold=True, color="FFFFFF")
        c.fill = HEAD
        c.border = BOX
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        if widths:
            ws.column_dimensions[get_column_letter(i)].width = widths[i - 1]


def status_cf(ws, rng):
    ws.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=['"Pass"'], **GREEN))
    ws.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=['"Fail"'], **RED))
    ws.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=['"Chưa chạy"'], **YEL))


def testcase_sheet(wb, cases, labeler, title="Test Case"):
    ws = wb.create_sheet(title)
    cols = [("STT", 6), ("Mã TC", 14), ("Nhóm", 30), ("Chức năng", 26), ("Tên test case", 46), ("Loại", 12), ("Ưu tiên", 10),
            ("Điều kiện tiên quyết", 34), ("Các bước thực hiện", 52), ("Dữ liệu test", 28), ("Kết quả mong đợi", 46),
            ("Kết quả thực tế", 60), ("Trạng thái", 12), ("Ngày giờ chạy", 17), ("Ghi chú", 46)]
    head_row(ws, 1, [c[0] for c in cols], [c[1] for c in cols])
    ws.row_dimensions[1].height = 28
    for n, r in enumerate(cases, 1):
        row = [n, r["id"], labeler(r), r["feature"], r["title"], r["kind"], r["prio"], r["pre"], r["steps"], r["data"], r["expected"],
               r["actual"], r["status"], datetime.strptime(r["run_at"], "%Y-%m-%d %H:%M:%S"), r.get("note", "")]
        for i, v in enumerate(row, 1):
            c = ws.cell(n + 1, i, v)
            c.font = font()
            c.border = BOX
            c.alignment = Alignment(vertical="top", wrap_text=True, horizontal="center" if i in (1, 2, 6, 7, 13, 14) else "left")
        ws.cell(n + 1, 14).number_format = "dd/mm/yyyy hh:mm"
        ws.cell(n + 1, 13).font = font(bold=True)
    last = len(cases) + 1
    ws.freeze_panes = "F2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(cols))}{last}"
    dv = DataValidation(type="list", formula1='"Pass,Fail,Chưa chạy"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"M2:M{last}")
    status_cf(ws, f"M2:M{last}")
    return ws, last


def info_block(ws, title, plan, extra=()):
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 38
    for col in "BCDEFG":
        ws.column_dimensions[col].width = 16
    ws["A1"] = title
    ws["A1"].font = font(bold=True, size=16, color="1F4E78")
    rows = [("Dự án", "QuickOrder - ứng dụng đặt món cho quán nhỏ (Nhóm TULO, môn Công nghệ phần mềm)"),
            ("Phạm vi theo kế hoạch", plan),
            ("Ngày giờ chạy kiểm thử (giờ VN)", RUN_AT),
            ("Bản mã đã test", SRC),
            ("Mã commit đã test", COMMIT),
            ("Môi trường", "Chạy local: Flask server thật (127.0.0.1:5077), CSDL SQLite tạm đã seed dữ liệu mẫu, MAIL_CONSOLE=1; xAPI ngân hàng được giả lập (không có Internet)"),
            ("Công cụ", "Python requests (API, bảo mật, hiệu năng), Playwright + Chromium (giao diện, responsive, đo tải trang)"),
            ("Cách tính kết quả", "Mỗi test case được script chạy thật; Pass khi kết quả thực tế khớp kết quả mong đợi. Cột 'Kết quả thực tế' ghi giá trị đo được.")]
    rows += list(extra)
    for i, (k, v) in enumerate(rows, 3):
        ws.cell(i, 1, k).font = font(bold=True)
        c = ws.cell(i, 2, v)
        c.font = font()
        c.alignment = Alignment(horizontal="left", wrap_text=False)
        if isinstance(v, datetime):
            c.number_format = "dd/mm/yyyy hh:mm"
    return 3 + len(rows) + 1


def summary_table(ws, r0, title, groups, last, grp_col="C"):
    TC = "'Test Case'"
    ws.cell(r0, 1, title).font = font(bold=True, size=12, color="1F4E78")
    r0 += 1
    head_row(ws, r0, ["Nhóm", "Tổng", "Pass", "Fail", "Chưa chạy", "% Pass"])
    for k, g in enumerate(groups, r0 + 1):
        ws.cell(k, 1, g)
        ws.cell(k, 2, f"=COUNTIF({TC}!${grp_col}$2:${grp_col}${last},A{k})")
        for col, st in ((3, "Pass"), (4, "Fail"), (5, "Chưa chạy")):
            ws.cell(k, col, f'=COUNTIFS({TC}!${grp_col}$2:${grp_col}${last},A{k},{TC}!$M$2:$M${last},"{st}")')
        ws.cell(k, 6, f"=IFERROR(C{k}/B{k},0)")
        for i in range(1, 7):
            c = ws.cell(k, i)
            c.font = font()
            c.border = BOX
            if i > 1:
                c.alignment = Alignment(horizontal="center")
        ws.cell(k, 6).number_format = "0.0%"
    tot = r0 + len(groups) + 1
    ws.cell(tot, 1, "TỔNG CỘNG")
    for i, col in zip(range(2, 6), "BCDE"):
        ws.cell(tot, i, f"=SUM({col}{r0 + 1}:{col}{tot - 1})")
    ws.cell(tot, 6, f"=IFERROR(C{tot}/B{tot},0)")
    ws.cell(tot, 6).number_format = "0.0%"
    for i in range(1, 7):
        c = ws.cell(tot, i)
        c.font = font(bold=True)
        c.border = BOX
        c.fill = PatternFill("solid", fgColor="DDEBF7")
        if i > 1:
            c.alignment = Alignment(horizontal="center")
    ws.conditional_formatting.add(f"D{r0 + 1}:D{tot}", CellIsRule(operator="greaterThan", formula=["0"], **RED))
    return tot + 2


def table(ws, r0, headers, rows, widths=None, wrap_cols=()):
    head_row(ws, r0, headers, widths)
    for k, row in enumerate(rows, r0 + 1):
        for i, v in enumerate(row, 1):
            c = ws.cell(k, i, v)
            c.font = font()
            c.border = BOX
            c.alignment = Alignment(vertical="top", wrap_text=(i in wrap_cols))
    return r0 + len(rows) + 2


def bug_sheet(wb, bugs):
    ws = wb.create_sheet("Danh sách lỗi (Bug)")
    head_row(ws, 1, ["Mã lỗi", "Mã TC phát hiện", "Tiêu đề", "Mô tả và bước tái hiện", "Kết quả thực tế", "Kết quả mong đợi", "Vị trí trong code", "Đề xuất sửa", "Mức độ", "Người phụ trách (đề xuất)", "Trạng thái"],
             [10, 16, 38, 56, 40, 36, 32, 50, 11, 20, 12])
    for n, b in enumerate(bugs, 2):
        for i, v in enumerate(b, 1):
            c = ws.cell(n, i, v)
            c.font = font()
            c.border = BOX
            c.alignment = Alignment(vertical="top", wrap_text=True, horizontal="center" if i in (1, 2, 9, 11) else "left")
    ws.freeze_panes = "C2"
    ws.conditional_formatting.add(f"K2:K{len(bugs) + 1}", CellIsRule(operator="equal", formula=['"Mới"'], **RED))
    ws.conditional_formatting.add(f"K2:K{len(bugs) + 1}", CellIsRule(operator="equal", formula=['"Đã sửa"'], **GREEN))
    return ws


def guide_sheet(wb, lines):
    g = wb.create_sheet("Hướng dẫn chạy lại")
    g.column_dimensions["A"].width = 130
    for i, l in enumerate(lines, 1):
        g.cell(i, 1, l).font = font(bold=(i == 1), size=12 if i == 1 else 10)


GUIDE = ["CÁCH CHẠY LẠI BỘ TEST TỰ ĐỘNG",
         "1. Cài thư viện:  pip install flask python-dotenv cryptography requests playwright openpyxl   rồi   playwright install chromium",
         "2. Đặt thư mục qa_tests/ (run.py, fw.py, cases_*.py, build_all.py) ngay trong thư mục dự án, cạnh app.py (hoặc đặt biến môi trường QO_ROOT trỏ tới thư mục chứa app.py). Chạy lệnh từ trong qa_tests/.",
         "3. Chạy tất cả:  python run.py        (tự khởi động server cổng 5077 với CSDL tạm, seed dữ liệu, chạy các case, ghi results.json)",
         "4. Chạy riêng một nhóm:  python run.py TC-ORD     hoặc nhiều nhóm:  python run.py TC-PAY,TC-PERF",
         "5. Chạy hồi quy 3 lần:  for i in 1 2 3: python run.py \"\" results_run$i.json     (rồi python build_all.py)",
         "",
         "Ghi chú: script không đụng vào database.db của dự án (dùng QO_DB trỏ sang file tạm).",
         "Mã OTP được đọc từ log của server (MAIL_CONSOLE=1). Ngân hàng xAPI được giả lập bằng file JSON (xem fw.start_server); phần phân tích lịch sử và đối soát vẫn là mã thật.",
         "Case 'Chưa chạy': cần Internet (biểu đồ Chart.js tải từ CDN) hoặc thiết bị thật, nên cần kiểm tra tay."]

# ------------------------------------------------------------ nhóm tính năng Sprint 3
S3_GROUP = {"REV": "Thống kê doanh thu", "RVUI": "Thống kê doanh thu", "CP": "Mã giảm giá", "CPUI": "Mã giảm giá", "RV": "Đánh giá món/quán",
            "RVWUI": "Đánh giá món/quán", "TBL": "QR đặt tại bàn", "QRUI": "QR đặt tại bàn", "AS": "Hoàn thiện trang Admin", "AU": "Hoàn thiện trang Admin",
            "SHOP": "Hoàn thiện trang Admin", "CAT": "Hoàn thiện trang Admin", "CPL": "Khiếu nại (Admin, chủ quán)", "RESP": "Responsive trên thiết bị di động"}


def s3_label(r):
    return S3_GROUP.get(r["module"]) or {"UI": "Hoàn thiện trang Admin" if r["feature"].startswith("Admin") else "QR đặt tại bàn"}[r["module"]]


def s3_pick(r):
    if r["module"] in S3_GROUP:
        return True
    return r["module"] == "UI" and (r["feature"].startswith("Admin") or "QR" in r["title"])


# ============================================================ SPRINT 3
def build_sprint3():
    cases = [r for r in R if s3_pick(r)]
    wb = Workbook()
    ov = wb.active
    ov.title = "Tổng quan"
    ws, last = testcase_sheet(wb, cases, s3_label)
    r0 = info_block(ov, "BÁO CÁO KIỂM THỬ SPRINT 3 - TÍNH NĂNG NÂNG CAO", "Sprint 3 (tuần 8): kiểm thử thống kê doanh thu (Chart.js), mã giảm giá, đánh giá món ăn/quán, quét mã QR đặt tại bàn, hoàn thiện trang Admin; kiểm thử giao diện trên thiết bị di động (Responsive Testing)")
    groups = []
    for r in cases:
        g = s3_label(r)
        if g not in groups:
            groups.append(g)
    r0 = summary_table(ov, r0, "Tổng hợp theo nhóm tính năng", groups, last)
    kinds = [k for k in dict.fromkeys(r["kind"] for r in cases)]
    ov.cell(r0, 1, "Tổng hợp theo loại kiểm thử").font = font(bold=True, size=12, color="1F4E78")
    head_row(ov, r0 + 1, ["Loại", "Tổng", "Pass", "Fail", "Chưa chạy"])
    for k, kd in enumerate(kinds, r0 + 2):
        ov.cell(k, 1, kd)
        ov.cell(k, 2, f"=COUNTIF('Test Case'!$F$2:$F${last},A{k})")
        for col, st in ((3, "Pass"), (4, "Fail"), (5, "Chưa chạy")):
            ov.cell(k, col, f'=COUNTIFS(\'Test Case\'!$F$2:$F${last},A{k},\'Test Case\'!$M$2:$M${last},"{st}")')
        for i in range(1, 6):
            c = ov.cell(k, i)
            c.font = font()
            c.border = BOX
            if i > 1:
                c.alignment = Alignment(horizontal="center")
    r0 = r0 + len(kinds) + 4
    ov.cell(r0, 1, "Thiết bị mô phỏng cho Responsive Testing").font = font(bold=True, size=12, color="1F4E78")
    table(ov, r0 + 1, ["Thiết bị", "Kích thước", "Cảm ứng"], [["Điện thoại nhỏ", "360 x 640", "Có"], ["iPhone", "390 x 844", "Có"], ["Máy tính bảng", "768 x 1024", "Có"], ["Xoay ngang (điện thoại)", "640 x 360", "Có"]])
    bugs = [b for b in BUGS if b[1] in {c["id"] for c in cases}]
    bug_sheet(wb, bugs)
    guide_sheet(wb, GUIDE)
    wb.save(OUT + "Sprint3_Test_Cases_VN.xlsx")
    return len(cases)


# ============================================================ SPRINT 4
def build_sprint4():
    cases = [r for r in R if r["module"] in ("SYS", "PERF")]
    wb = Workbook()
    ov = wb.active
    ov.title = "Tổng quan"
    ws, last = testcase_sheet(wb, cases, lambda r: MOD[r["module"]])
    r0 = info_block(ov, "BÁO CÁO KIỂM THỬ SPRINT 4 - KIỂM THỬ TỔNG THỂ", "Sprint 4 (tuần 9): kiểm thử toàn hệ thống (System Testing, Regression Testing); đo hiệu năng (thời gian tải trang, khả năng chịu tải đồng thời); tổng hợp danh sách lỗi (bug)")
    # --- tổng hợp system + perf
    r0 = summary_table(ov, r0, "Kiểm thử toàn hệ thống và hiệu năng", ["Kiểm thử toàn hệ thống", "Hiệu năng"], last)
    # --- hồi quy
    ids = [r["id"] for r in R]
    rg = wb.create_sheet("Hồi quy (3 lần chạy)")
    head_row(rg, 1, ["STT", "Mã TC", "Nhóm", "Tên test case", "Lần chạy 1", "Lần chạy 2", "Lần chạy 3", "Ổn định?", "Ghi chú"], [6, 16, 38, 70, 12, 12, 12, 14, 46])
    for n, i in enumerate(ids, 2):
        r = BYID[i]
        vals = [n - 1, i, MOD[r["module"]], r["title"], RUNS[0][n - 2]["status"], RUNS[1][n - 2]["status"], RUNS[2][n - 2]["status"], None, r.get("note", "")]
        assert RUNS[0][n - 2]["id"] == i == RUNS[1][n - 2]["id"]
        for c, v in enumerate(vals, 1):
            cell = rg.cell(n, c, v)
            cell.font = font()
            cell.border = BOX
            cell.alignment = Alignment(vertical="top", wrap_text=c in (4, 9), horizontal="center" if c in (1, 2, 5, 6, 7, 8) else "left")
        rg.cell(n, 8, f'=IF(AND(E{n}=F{n},F{n}=G{n}),"Ổn định","Không ổn định")')
    lr = len(ids) + 1
    rg.freeze_panes = "E2"
    rg.auto_filter.ref = f"A1:I{lr}"
    for col in "EFG":
        status_cf(rg, f"{col}2:{col}{lr}")
    rg.conditional_formatting.add(f"H2:H{lr}", CellIsRule(operator="equal", formula=['"Không ổn định"'], **RED))
    ov.cell(r0, 1, "Kiểm thử hồi quy (Regression): chạy lại toàn bộ bộ test 3 lần liên tiếp").font = font(bold=True, size=12, color="1F4E78")
    head_row(ov, r0 + 1, ["Chỉ tiêu", "Lần 1", "Lần 2", "Lần 3"])
    RG = "'Hồi quy (3 lần chạy)'"
    rows = [("Tổng số test case", [f"=COUNTA({RG}!$B$2:$B${lr})"] * 3)]
    for label, st in (("Pass", "Pass"), ("Fail", "Fail"), ("Chưa chạy", "Chưa chạy")):
        rows.append((label, [f'=COUNTIF({RG}!${c}$2:${c}${lr},"{st}")' for c in "EFG"]))
    for k, (lab, vals) in enumerate(rows, r0 + 2):
        ov.cell(k, 1, lab)
        for i, v in enumerate(vals, 2):
            ov.cell(k, i, v)
        for i in range(1, 5):
            c = ov.cell(k, i)
            c.font = font()
            c.border = BOX
            if i > 1:
                c.alignment = Alignment(horizontal="center")
    k = r0 + 2 + len(rows)
    ov.cell(k, 1, "Số case kết quả ổn định cả 3 lần")
    ov.cell(k, 2, f'=COUNTIF({RG}!$H$2:$H${lr},"Ổn định")')
    ov.cell(k + 1, 1, "Số case không ổn định (kết quả đổi giữa các lần)")
    ov.cell(k + 1, 2, f'=COUNTIF({RG}!$H$2:$H${lr},"Không ổn định")')
    for kk in (k, k + 1):
        ov.cell(kk, 1).font = font(bold=True)
        ov.cell(kk, 2).font = font(bold=True)
        ov.cell(kk, 2).alignment = Alignment(horizontal="center")
    r0 = k + 4
    # --- số liệu hiệu năng
    pf = wb.create_sheet("Số liệu hiệu năng")
    key = lambda m: (m["group"], m["name"])
    thr = {"Tải trang (máy tính)": "< 3.000 ms (trung vị)", "Tải trang (điện thoại 4G)": "< 3.000 ms (trung vị)", "Độ trễ API (1 người dùng)": "p95 < 500 ms (đọc), < 1.000 ms (ghi)",
           "Đặt món đồng thời": "100% thành công; p95 < 3.000 ms", "Xem thực đơn đồng thời": "100% thành công; p95 < 2.000 ms", "Đăng nhập đồng thời": "100% thành công; p95 < 5.000 ms",
           "Tải hỗn hợp": "0 lỗi; p95 < 3.000 ms", "Tạo phiếu chuyển khoản đồng thời": "100% thành công, mã không trùng"}
    rows = []
    for m in METR[2]:
        p95s = [x["p95"] for mm in METR for x in mm if key(x) == key(m)]
        rows.append([m["group"], m["name"], m["n"], m["ok"], m["errors"], m["avg"], m["p50"], m["p95"], f"{min(p95s)} - {max(p95s)}", m["max"], thr.get(m["group"], "Kiểm tra đúng đắn (xem test case)")])
    pf["A1"] = "SỐ LIỆU HIỆU NĂNG (đơn vị ms; 'p95' = 95% yêu cầu nhanh hơn mức này)"
    pf["A1"].font = font(bold=True, size=13, color="1F4E78")
    table(pf, 3, ["Nhóm đo", "Phép đo", "Số yêu cầu", "Thành công", "Lỗi", "Trung bình", "p50", "p95 (lần cuối)", "p95 qua 3 lần chạy", "Lớn nhất", "Ngưỡng yêu cầu"], rows,
          [30, 44, 11, 11, 8, 12, 9, 14, 18, 11, 40])
    pf["A" + str(len(rows) + 6)] = "Lưu ý: chạy trên máy phát triển với máy chủ Flask (đa luồng) và SQLite; kết quả trên máy triển khai thật (PythonAnywhere/Render) có thể khác. Tải trang trên điện thoại được mô phỏng bằng mạng 1,6 Mbps, trễ 150 ms, CPU chậm gấp 4 lần."
    pf["A" + str(len(rows) + 6)].font = font(italic=True)
    # --- tóm tắt hiệu năng trên tổng quan
    ov.cell(r0, 1, "Điểm nhấn hiệu năng (lần chạy cuối)").font = font(bold=True, size=12, color="1F4E78")
    pick = [m for m in METR[2] if m["group"] in ("Đặt món đồng thời", "Đăng nhập đồng thời", "Xem thực đơn đồng thời", "Tải hỗn hợp")]
    table(ov, r0 + 1, ["Phép đo", "Số yêu cầu", "Thành công", "Trung bình (ms)", "p95 (ms)", "Lớn nhất (ms)"], [[m["name"] + " - " + m["group"], m["n"], m["ok"], m["avg"], m["p95"], m["max"]] for m in pick])
    ov.column_dimensions["A"].width = 56
    # --- bug + guide
    bug_sheet(wb, BUGS)
    guide_sheet(wb, GUIDE)
    wb.move_sheet("Hồi quy (3 lần chạy)", offset=0)
    wb.save(OUT + "Sprint4_Test_Cases_VN.xlsx")
    return len(cases)


# ============================================================ BỘ TEST TỔNG HỢP
def build_full():
    mods = ORIGINAL + ["PAYCFG", "PAY", "PAYAUTO", "PAYUI"]
    cases = [r for r in R if r["module"] in mods]
    wb = Workbook()
    ov = wb.active
    ov.title = "Tổng quan"
    ws, last = testcase_sheet(wb, cases, lambda r: MOD[r["module"]])
    r0 = info_block(ov, "BÁO CÁO KIỂM THỬ TỔNG HỢP QUICKORDER (bộ test đầy đủ)", "Toàn bộ chức năng (Sprint 1 đến Sprint 4) kèm chức năng chuyển khoản mới (PR #68, FR-27)",
                    extra=[("Ghi chú cập nhật", "Đã sửa hai cột 'Dữ liệu test' và 'Kết quả mong đợi' bị đảo; case TC-ORD-21 cập nhật theo PR #68 (chuyển khoản tạo phiếu chờ thay vì tạo đơn ngay).")])
    summary_table(ov, r0, "Tổng hợp theo module", [MOD[m] for m in mods], last)
    bug_sheet(wb, [b for b in BUGS if b[1] in {c["id"] for c in cases}])
    guide_sheet(wb, GUIDE)
    wb.save(OUT + "QuickOrder_Full_TestCases.xlsx")
    return len(cases)


# ============================================================ DANH SÁCH LỖI
def fails():
    return [r for r in R if r["status"] == "Fail"]


BUGS = []
KNOWN = {
    "TC-RESP-25": ("BUG-03", "Nút bấm trên điện thoại quá nhỏ: còn 2 nút trên thanh đầu trang cao 37px",
                   "Sau PR #72, nút 'Thêm' và chip danh mục đã đạt 44px. Còn 2 nút trên thanh đầu trang ('Người dùng', 'Chủ quán', class .dd-btn) cao 37px ở 360x640 vì quy tắc @media mới chỉ áp cho .btn và .chip.",
                   "2 nút đầu trang cao 37px (các nút còn lại >= 44px)", "Mọi nút bấm cao tối thiểu 40px (khuyến nghị 44px)", "css/style.css (.nav a, .nav button, .dd-btn)",
                   "Trong khối @media (max-width:640px) thêm: .nav a,.nav button,.dd-btn{min-height:44px}", "Thấp", "Frontend khách (TV2)"),
    "TC-RESP-26": ("BUG-04", "Ô nhập liệu cỡ chữ 15px làm iPhone tự phóng to trang khi chạm vào",
                   "Mở giỏ hàng trên iPhone: ô 'Mã giảm giá', 'Tên' và 'Ghi chú' có font-size 15px (< 16px) nên Safari iOS tự phóng to, làm lệch bố cục.",
                   "font-size = 15px", "font-size >= 16px", "css/style.css (input, textarea, select)",
                   "Đặt font-size: 16px cho input, textarea, select trên màn hình nhỏ.", "Thấp", "Frontend khách (TV2)"),
    "TC-AUTH-07": ("BUG-01", "Đăng ký chủ quán nhận email sai định dạng ('abc@')",
                   "POST /api/register với email 'abc@' vẫn tạo được tài khoản. Đăng ký khách (/api/customer/signup) dùng EMAIL_RE nên từ chối đúng.",
                   "HTTP 201, tạo tài khoản", "HTTP 400 vì email không hợp lệ", "app.py, hàm register()", "Thay điều kiện chỉ kiểm tra '@' bằng EMAIL_RE.fullmatch(email) giống customer_signup().", "Thấp", "Backend (TV4)"),
    "TC-SYS-09": ("BUG-02", "Cookie phiên cũ vẫn dùng được sau khi đăng xuất",
                  "1. Đăng nhập, lưu cookie phiên. 2. Đăng xuất. 3. Gửi lại yêu cầu bằng cookie đã lưu: vẫn đăng nhập được. Phiên là cookie Flask ký số nên không bị vô hiệu ở máy chủ; nếu cookie bị đánh cắp thì kẻ xấu dùng được đến khi cookie hết hạn.",
                  "GET /api/me trả HTTP 200", "HTTP 401 sau khi đăng xuất", "app.py, login()/logout() (cơ chế session)",
                  "Thêm trường session_version trong bảng users, lưu vào cookie khi đăng nhập và so sánh ở current_user(); tăng khi đăng xuất hoặc đổi mật khẩu. Hoặc dùng session phía máy chủ.", "Trung bình", "Backend (TV4)"),
}


def collect_bugs():
    """Lỗi đã biết: 'Đã sửa' khi case phát hiện lỗi đã Pass ở lần chạy cuối, ngược lại 'Mới'."""
    n = 0
    for cid, b in KNOWN.items():
        if cid not in BYID:
            continue
        st = "Đã sửa" if BYID[cid]["status"] == "Pass" else "Mới"
        BUGS.append([b[0], cid, b[1], b[2], b[3], b[4], b[5], b[6], b[7], b[8], st])
    for r in fails():
        if r["id"] not in KNOWN:
            n += 1
            BUGS.append([f"BUG-{90 + n}", r["id"], r["title"], r["steps"], r["actual"], r["expected"], "(cần xác định)", "(cần phân tích)", "Trung bình", "(phân công)", "Mới"])


if __name__ == "__main__":
    collect_bugs()
    print("fails:", [(r["id"], r["title"][:60]) for r in fails()])
    print("sprint3", build_sprint3(), "sprint4", build_sprint4(), "full", build_full())
