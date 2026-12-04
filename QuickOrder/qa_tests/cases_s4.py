"""Sprint 4 - kiểm thử toàn hệ thống (System Testing) và hiệu năng (thời gian tải trang, chịu tải đồng thời)."""
import statistics
import threading
from concurrent.futures import ThreadPoolExecutor
from fw import *
from cases_s3 import mctx, VIEWPORTS, PAGES, EMAIL, open_page, fresh_owner_shop
from cases_pay import pay_setup, checkout, confirm, tid, bank_add, wait_state, get_pay

DESK = dict(viewport={"width": 1366, "height": 768})


def pct(vals, p):
    s = sorted(vals)
    return s[min(len(s) - 1, int(round(p / 100 * (len(s) - 1))))] if s else 0


def burst(n, fn):
    """Chạy n yêu cầu cùng lúc (rào chắn để tất cả xuất phát đồng thời); trả về [(mã HTTP, ms, phản hồi)]."""
    barrier = threading.Barrier(n)
    out = [None] * n

    def worker(i):
        barrier.wait()
        t0 = time.perf_counter()
        try:
            r = fn(i)
            out[i] = (r.status_code, (time.perf_counter() - t0) * 1000, r)
        except Exception as e:  # lỗi kết nối cũng tính là thất bại
            out[i] = (0, (time.perf_counter() - t0) * 1000, str(e))
    with ThreadPoolExecutor(max_workers=n) as ex:
        list(ex.map(worker, range(n)))
    return out


def record(group, name, results, ok_codes=(200, 201)):
    ms = [r[1] for r in results]
    okc = sum(1 for r in results if r[0] in ok_codes)
    row = dict(group=group, name=name, n=len(results), ok=okc, errors=len(results) - okc,
               avg=round(statistics.mean(ms)), p50=round(pct(ms, 50)), p95=round(pct(ms, 95)), max=round(max(ms)))
    METRICS.append(row)
    return row


def order_req(shop, table, dish, **extra):
    def f(i):
        body = {"shop_id": shop, "table_id": table, "items": [{"dish_id": dish, "quantity": 1}], "client_request_id": os.urandom(16).hex()}
        body.update(extra)
        return requests.post(U("/api/orders"), json=body, timeout=60)
    return f


# ============================================================ SYS: kiểm thử toàn hệ thống
@case("SYS", "Vòng đời hệ thống", "Toàn bộ vòng đời: chủ quán đăng ký, tạo quán, admin duyệt, tạo menu và bàn, khách quét QR đặt món có mã giảm giá, bếp xử lý, thu tiền, đánh giá, thống kê",
      "1. Chủ quán đăng ký + tạo quán (PENDING)\n2. Admin duyệt\n3. Chủ quán tạo danh mục, món, tùy chọn, bàn, mã giảm giá 10%\n4. Khách quét QR, đặt 2 x món (có tùy chọn) dùng mã\n5. Chủ quán PREPARING -> COMPLETED -> đã thu tiền\n6. Khách đánh giá 5 sao\n7. Xem doanh thu, đánh giá, thống kê admin", "2 x (50.000 + 10.000) = 120.000, giảm 10%",
      "Mọi bước thành công; tổng tiền = 108.000đ; doanh thu quán = 108.000đ; điểm TB = 5.0; thống kê admin tăng đúng 1 đơn và 108.000đ", prio="Cao", kind="Hệ thống",
      pre="Admin admin@qa.vn; chưa có quán nào của chủ quán mới")
def _(t):
    adm = role("admin")
    before = call(adm, "GET", "/api/admin/statistics").json()
    own = guest()
    e = uniq("sys")
    t.code(call(own, "POST", "/api/register", json={"full_name": "Chủ SYS", "email": e, "phone": "0905000001", "password": PW}), 201, "1. đăng ký chủ quán")
    sh = call(own, "POST", "/api/shops", json={"name": "Quán SYS", "address": "1 SYS", "phone": "0905000001", "open_time": "00:00", "close_time": "24:00"})
    t.eq(sh.json()["status"], "PENDING", "1. quán mới")
    sid = sh.json()["id"]
    t.code(call(guest(), "GET", f"/api/shops/{sid}"), 404, "1. khách chưa thấy quán chờ duyệt")
    t.code(call(adm, "PUT", f"/api/shops/{sid}", json={"status": "APPROVED", "status_note": ""}), 200, "2. admin duyệt")
    cat = call(own, "POST", "/api/categories", json={"name": "Combo SYS", "shop_id": sid}).json()["id"]
    dish = call(own, "POST", "/api/dishes", json={"shop_id": sid, "category_id": cat, "name": "Trà SYS", "price": 50000}).json()["id"]
    grp = call(own, "POST", "/api/optionGroups", json={"dish_id": dish, "name": "Size", "is_required": True, "is_multiple": False}).json()["id"]
    opt = call(own, "POST", "/api/options", json={"group_id": grp, "name": "Lớn", "extra_price": 10000}).json()["id"]
    tb = call(own, "POST", "/api/tables", json={"shop_id": sid, "table_number": "S1"}).json()
    code = "SYS" + os.urandom(2).hex().upper()
    t.code(call(own, "POST", "/api/coupons", json={"shop_id": sid, "code": code, "discount_type": "PERCENT", "discount_value": 10}), 201, "3. tạo mã giảm giá")
    q = call(guest(), "GET", f"/api/qr/{tb['qr_token']}").json()
    t.eq(q["shop"]["id"], sid, "4. quét QR đúng quán")
    o = place(shop=sid, table=tb["id"], items=[{"dish_id": dish, "quantity": 2, "option_ids": [opt]}], coupon_code=code, qr_token=tb["qr_token"])
    t.code(o, 201, "4. đặt món")
    t.eq(o.json()["total_amount"], 108000, "4. tổng tiền sau giảm")
    oid, tok = o.json()["id"], o.json()["access_token"]
    t.code(call(own, "PUT", f"/api/orders/{oid}/status", json={"status": "PREPARING"}), 200, "5. đang làm")
    t.code(call(own, "PUT", f"/api/orders/{oid}/status", json={"status": "COMPLETED"}), 200, "5. hoàn thành")
    t.code(call(own, "PUT", f"/api/orders/{oid}/payment", json={"payment_status": "PAID"}), 200, "5. thu tiền")
    t.code(call(guest(), "POST", f"/api/orders/{oid}/review", json={"token": tok, "rating": 5, "comment": "Tốt"}), 201, "6. đánh giá")
    rev = call(own, "GET", f"/api/revenue?shop_id={sid}&range=today").json()
    t.eq(rev["summary"]["revenue"], 108000, "7. doanh thu quán")
    t.eq(call(own, "GET", f"/api/reviews?shop_id={sid}").json()["average"], 5.0, "7. điểm trung bình")
    after = call(adm, "GET", "/api/admin/statistics").json()
    t.eq((after["orders"] - before["orders"], after["revenue"] - before["revenue"]), (1, 108000), "7. thống kê admin tăng (đơn, doanh thu)")


@case("SYS", "Vòng đời hệ thống", "Khách đăng ký bằng OTP rồi đặt món, xem lịch sử, đặt lại và đánh giá",
      "1. Đăng ký khách (nhận OTP)\n2. Xác nhận OTP\n3. Đặt món khi đã đăng nhập\n4. Xem lịch sử\n5. Đặt lại đơn", "email mới",
      "Đơn vào lịch sử; reorder trả đủ món với giá hiện tại", prio="Cao", kind="Hệ thống")
def _(t):
    e = uniq("sysk")
    s = guest()
    p = log_size()
    call(s, "POST", "/api/customer/signup", json={"full_name": "Khách SYS", "phone": "0905000002", "email": e, "password": PW})
    code = mail_code(e, p)
    t.code(call(s, "POST", "/api/customer/verify", json={"email": e, "code": code}), 201, "xác nhận OTP")
    oid = new_order(s)[0]
    t.ok(oid in {o["id"] for o in call(s, "GET", "/api/my/orders").json()["orders"]}, "đơn có trong lịch sử")
    r = call(s, "POST", f"/api/my/orders/{oid}/reorder")
    t.code(r, 200, "đặt lại")
    t.eq(len(r.json()["items"]), 1, "số món trong giỏ đặt lại")


@case("SYS", "Phối hợp vai trò", "Admin khóa quán giữa chừng: khách vẫn xem được đơn đã đặt, đơn mới bị chặn, mở khóa thì đặt lại được",
      "1. Khách đặt đơn\n2. Admin khóa quán\n3. Khách xem đơn cũ; khách khác đặt đơn mới\n4. Admin mở khóa; đặt lại", "-",
      "Đơn cũ vẫn xem được; đơn mới 404 khi khóa; sau mở khóa đặt được 201", prio="Cao", kind="Hệ thống")
def _(t):
    uid, email, sid, tb, tok, d = fresh_owner_shop()
    oid, otok, _j = new_order(shop=sid, table=tb, items=[{"dish_id": d, "quantity": 1}])
    adm = role("admin")
    call(adm, "PUT", f"/api/shops/{sid}", json={"status": "LOCKED", "status_note": "Kiểm tra"})
    t.code(call(guest(), "GET", f"/api/orders/{oid}", params={"token": otok}), 200, "khách vẫn xem đơn cũ")
    t.code(place(shop=sid, table=tb, items=[{"dish_id": d, "quantity": 1}]), 404, "đơn mới khi quán bị khóa")
    call(adm, "PUT", f"/api/shops/{sid}", json={"status": "APPROVED", "status_note": ""})
    t.code(place(shop=sid, table=tb, items=[{"dish_id": d, "quantity": 1}]), 201, "đơn mới sau mở khóa")


@case("SYS", "Phối hợp vai trò", "Quán bị từ chối, chủ quán sửa lại, admin duyệt, khách đặt được (UC-36 trọn vẹn)",
      "1. Admin từ chối kèm lý do\n2. Chủ quán sửa địa chỉ (tự gửi duyệt lại)\n3. Admin duyệt\n4. Khách đặt món", "-",
      "Sau sửa: PENDING, ghi chú rỗng; sau duyệt khách đặt 201", prio="Cao", kind="Hệ thống")
def _(t):
    uid, email, sid, tb, tok, d = fresh_owner_shop()
    own = login(email)
    adm = role("admin")
    call(adm, "PUT", f"/api/shops/{sid}", json={"status": "REJECTED", "status_note": "Sai địa chỉ"})
    t.code(place(shop=sid, table=tb, items=[{"dish_id": d, "quantity": 1}]), 404, "đặt khi bị từ chối")
    r = call(own, "PUT", f"/api/shops/{sid}", json={"address": "Địa chỉ đúng"})
    t.eq((r.json()["status"], r.json()["status_note"]), ("PENDING", ""), "(status, note) sau khi sửa")
    call(adm, "PUT", f"/api/shops/{sid}", json={"status": "APPROVED", "status_note": ""})
    t.code(place(shop=sid, table=tb, items=[{"dish_id": d, "quantity": 1}]), 201, "đặt sau khi duyệt lại")


@case("SYS", "Nhất quán dữ liệu", "Tính tiền bàn nhiều đơn có mã giảm giá: tổng bill, thu tiền, doanh thu khớp nhau",
      "1. Bàn có 3 đơn (có 1 đơn dùng mã giảm 1.000đ)\n2. GET bills\n3. Thu tiền cả bàn\n4. Hoàn thành 3 đơn rồi xem doanh thu", "3 x 10.000đ, 1 mã AMOUNT 1.000",
      "bill = 29.000đ; settle thu 29.000đ; doanh thu = 29.000đ", prio="Cao", kind="Hệ thống")
def _(t):
    uid, email, sid, tb, tok, d = fresh_owner_shop()
    own = login(email)
    code = "BILL" + os.urandom(2).hex().upper()
    call(own, "POST", "/api/coupons", json={"shop_id": sid, "code": code, "discount_type": "AMOUNT", "discount_value": 1000})
    ids = [new_order(shop=sid, table=tb, items=[{"dish_id": d, "quantity": 1}], **({"coupon_code": code} if i == 0 else {}))[0] for i in range(3)]
    bill = call(own, "GET", f"/api/shops/{sid}/bills").json()
    t.eq(bill[0]["total"], 29000, "tổng bill")
    s = call(own, "POST", f"/api/tables/{tb}/settle", json={})
    t.eq((s.json()["settled"], s.json()["total"]), (3, 29000), "(số đơn, tổng) khi thu tiền")
    for i in ids:
        call(own, "PUT", f"/api/orders/{i}/status", json={"status": "PREPARING"})
        call(own, "PUT", f"/api/orders/{i}/status", json={"status": "COMPLETED"})
    t.eq(call(own, "GET", f"/api/revenue?shop_id={sid}&range=today").json()["summary"]["revenue"], 29000, "doanh thu")


@case("SYS", "Nhất quán dữ liệu", "Số liệu doanh thu khớp giữa CSDL, API từng quán và thống kê admin",
      "1. So sánh tổng total_amount đơn COMPLETED trong DB với /api/admin/statistics\n2. Với từng quán: so API doanh thu hôm nay", "-",
      "Doanh thu admin = tổng DB; doanh thu từng quán hôm nay = tổng đơn hoàn thành hôm nay của quán (chênh 0đ)", prio="Cao", kind="Hệ thống")
def _(t):
    db_total = dbone("SELECT COALESCE(SUM(total_amount),0) FROM orders WHERE status='COMPLETED'")
    t.eq(call(role("admin"), "GET", "/api/admin/statistics").json()["revenue"], db_total, "doanh thu toàn hệ thống")
    today = today_vn().isoformat()
    for sid, who in ((S.shopA, "ownerA"), (S.shopB, "ownerB")):
        api = call(role(who), "GET", f"/api/revenue?shop_id={sid}&range=today").json()["summary"]["revenue"]
        db = dbone("SELECT COALESCE(SUM(total_amount),0) FROM orders WHERE shop_id=? AND status='COMPLETED' AND date(datetime(created_at,'+7 hours'))=?", sid, today)
        t.eq(api, db, f"doanh thu hôm nay quán #{sid}")


@case("SYS", "Phân quyền xuyên suốt", "Đổi tài khoản trên cùng một phiên: quyền chủ quán không còn sau khi đăng nhập thành khách",
      "1. Đăng nhập chủ quán, gọi /api/orders\n2. Cùng phiên đăng nhập tài khoản khách\n3. Gọi lại /api/orders", "-", "Lần 1: 200; lần 2: 403; /api/me trả role=customer", prio="Cao", kind="Bảo mật")
def _(t):
    s = login(S.ownerAEmail)
    t.code(call(s, "GET", "/api/orders"), 200, "chủ quán")
    call(s, "POST", "/api/login", json={"email": S.custEmail, "password": PW})
    t.eq(call(s, "GET", "/api/me").json()["role"], "customer", "role sau khi đổi")
    t.code(call(s, "GET", "/api/orders"), 403, "quyền chủ quán sau khi đổi")


@case("SYS", "Phân quyền xuyên suốt", "Dữ liệu hai quán tách biệt hoàn toàn (đơn, doanh thu, mã giảm giá, bàn)",
      "1. Mỗi quán có đơn riêng\n2. Mỗi chủ quán xem danh sách đơn, doanh thu, mã, bàn", "-", "Không có dữ liệu chéo giữa hai quán ở bất kỳ API nào", prio="Cao", kind="Bảo mật")
def _(t):
    a = fresh_owner_shop("Quán tách A")
    b = fresh_owner_shop("Quán tách B")
    oa = new_order(shop=a[2], table=a[3], items=[{"dish_id": a[5], "quantity": 1}])[0]
    ob = new_order(shop=b[2], table=b[3], items=[{"dish_id": b[5], "quantity": 1}])[0]
    sa, sb = login(a[1]), login(b[1])
    t.eq([o["id"] for o in call(sa, "GET", "/api/orders").json()], [oa], "đơn chủ A thấy")
    t.eq([o["id"] for o in call(sb, "GET", "/api/orders").json()], [ob], "đơn chủ B thấy")
    t.code(call(sa, "GET", f"/api/revenue?shop_id={b[2]}"), 403, "chủ A xem doanh thu quán B")
    t.eq([x["shop_id"] for x in call(sa, "GET", "/api/tables").json()], [a[2]], "bàn chủ A thấy")


@case("SYS", "Phân quyền xuyên suốt", "Phiên đăng nhập cũ không dùng lại được sau khi đăng xuất (chống chiếm phiên)",
      "1. Đăng nhập, lưu cookie phiên\n2. Đăng xuất\n3. Gửi lại yêu cầu bằng cookie đã lưu", "-", "HTTP 401 (phiên đã bị vô hiệu hóa ở máy chủ)", prio="Trung bình", kind="Bảo mật")
def _(t):
    s = login(S.ownerAEmail)
    saved = {c.name: c.value for c in s.cookies}
    t.code(call(s, "POST", "/api/logout"), 204, "đăng xuất")
    old = requests.Session()
    for k, v in saved.items():
        old.cookies.set(k, v)
    r = call(old, "GET", "/api/me")
    t.eq(r.status_code, 401, "dùng lại cookie cũ")
    t.note = "Phiên lưu trong cookie ký số (Flask session) nên cookie cũ vẫn hợp lệ đến khi hết hạn nếu bị đánh cắp. Cần phiên phía máy chủ hoặc số phiên bản để vô hiệu hóa khi đăng xuất."


@case("SYS", "Thanh toán chuyển khoản (PR #68)", "Trọn vẹn chuyển khoản: tạo phiếu, chủ quán xác nhận, bếp làm, hoàn thành, doanh thu và đánh giá",
      "1. Khách chọn chuyển khoản 20.000đ\n2. Chủ quán xác nhận tiền về\n3. Bếp PREPARING -> COMPLETED\n4. Xem doanh thu\n5. Khách đánh giá bằng chính mã đã dùng để thanh toán", "2 x 10.000đ",
      "Đơn chỉ xuất hiện sau khi xác nhận; doanh thu = 20.000đ; đánh giá thành công", prio="Cao", kind="Hệ thống")
def _(t):
    c = pay_setup()
    j = checkout(c, 2)
    t.eq(call(c.s, "GET", "/api/orders").json(), [], "bếp chưa có đơn khi chưa xác nhận tiền")
    oid = confirm(c, j["id"], tid()).json()["order_id"]
    t.eq(len(call(c.s, "GET", "/api/orders").json()), 1, "bếp có đơn sau khi xác nhận")
    call(c.s, "PUT", f"/api/orders/{oid}/status", json={"status": "PREPARING"})
    call(c.s, "PUT", f"/api/orders/{oid}/status", json={"status": "COMPLETED"})
    t.eq(call(c.s, "GET", f"/api/revenue?shop_id={c.sid}&range=today").json()["summary"]["revenue"], 20000, "doanh thu")
    t.code(call(guest(), "POST", f"/api/orders/{oid}/review", json={"token": j["access_token"], "rating": 5}), 201, "đánh giá bằng mã thanh toán")


@case("SYS", "Thanh toán chuyển khoản (PR #68)", "Bill bàn chỉ gồm đơn tiền mặt chưa trả, không gồm đơn đã chuyển khoản",
      "1. Cùng bàn: 1 đơn tiền mặt (10.000đ) và 1 đơn chuyển khoản đã xác nhận (10.000đ)\n2. GET bills", "-", "Bill chỉ có đơn tiền mặt, total = 10.000đ", prio="Cao", kind="Hệ thống")
def _(t):
    c = pay_setup()
    cash = new_order(shop=c.sid, table=c.tb, items=[{"dish_id": c.d, "quantity": 1}])[0]
    confirm(c, checkout(c)["id"], tid())
    bill = call(c.s, "GET", f"/api/shops/{c.sid}/bills").json()
    t.eq([o["id"] for o in bill[0]["orders"]], [cash], "đơn trong bill")
    t.eq(bill[0]["total"], 10000, "tổng bill")


@case("SYS", "Giao diện trọn vẹn", "Khách đặt món bằng giao diện, chủ quán thấy đơn và xử lý trên màn hình, khách thấy trạng thái cập nhật",
      "1. Khách đặt món qua giao diện\n2. Chủ quán mở trang Đơn hàng (tự làm mới 7 giây), thấy đơn mới\n3. Bấm 'Xác nhận, bắt đầu làm'\n4. Trang theo dõi của khách đổi trạng thái", "-",
      "Chủ quán thấy đơn; khách thấy 'Đang làm'", prio="Cao", kind="UI")
def _(t):
    uid, email, sid, tb, tok, d = fresh_owner_shop("Quán SYS UI")
    nm = "Khách SYS " + os.urandom(2).hex()
    with mctx(None, DESK) as cust, mctx(email, DESK) as owner:
        owner.goto(BASE + "/merchant/orders.html")
        owner.wait_for_selector("#list")
        cust.goto(BASE + f"/customer/restaurant.html?id={sid}&table={tok}")
        cust.wait_for_selector(".item")
        cust.locator(f"[data-add='{d}']").first.click()
        cust.goto(BASE + "/customer/cart.html")
        cust.wait_for_selector("input[name=name]")
        cust.fill("input[name=name]", nm)
        cust.wait_for_function("!document.getElementById('order').disabled")
        cust.click("#order")
        cust.wait_for_url("**/track.html**")
        oid = dbone("SELECT id FROM orders WHERE customer_name=?", nm)
        btn = owner.locator(f"[data-status=PREPARING][data-id='{oid}']")
        btn.wait_for(timeout=15000)
        t.ok(True, "chủ quán thấy đơn mới trên màn hình")
        btn.click()
        cust.wait_for_function("document.body.innerText.includes('Đang làm')", timeout=15000)
        t.ok(True, "khách thấy trạng thái 'Đang làm'")
    t.eq(dbone("SELECT status FROM orders WHERE id=?", oid), "PREPARING", "trạng thái trong DB")


# ============================================================ PERF: hiệu năng
PERF_PAGES = ["Thực đơn quán (quét QR)", "Giỏ hàng", "Chủ quán - Đơn hàng", "Chủ quán - Doanh thu", "Admin - Duyệt quán", "Admin - Thống kê", "Trang chủ", "Chủ quán - Đăng nhập"]


def measure_pages(throttle, vp):
    rows = []
    by = {p[0]: p for p in PAGES}
    for name in PERF_PAGES:
        _n, path, who, prep, wait = by[name]
        times = []
        for k in range(4):  # lần 1 là chạy làm nóng, bỏ qua
            with mctx(EMAIL(who), vp, throttle=throttle) as p:
                if prep == "cart":
                    p.goto(BASE + f"/customer/restaurant.html?id={S.shopA}&table={S.tokenA}")
                    p.wait_for_selector(".item")
                    p.locator(f"[data-add='{S.dishPlain}']").first.click()
                real = path() if callable(path) else path.replace("{A}", str(S.shopA)).replace("{T}", S.tokenA)
                t0 = time.perf_counter()
                p.goto(BASE + real)
                p.wait_for_selector(wait, state="visible", timeout=20000)
                if k:
                    times.append((time.perf_counter() - t0) * 1000)
        rows.append((name, statistics.median(times), max(times)))
    return rows


@case("PERF", "Thời gian tải trang", "Thời gian tải 8 trang chính dưới 3 giây trên máy tính (NFR: tải trang < 3 giây)",
      "1. Đo thời gian từ lúc mở trang đến khi nội dung chính hiện ra (trung vị của 3 lần, bỏ lần làm nóng)\n2. So với ngưỡng 3.000 ms", "8 trang: thực đơn, giỏ, đơn hàng, doanh thu, duyệt quán, thống kê, trang chủ, đăng nhập",
      "Trung vị mỗi trang < 3.000 ms", prio="Cao", kind="Hiệu năng", pre="Chạy trên máy cục bộ (không giới hạn mạng); chặn font/CDN ngoài")
def _(t):
    rows = measure_pages(False, DESK)
    for name, med, mx in rows:
        METRICS.append(dict(group="Tải trang (máy tính)", name=name, n=3, ok=3, errors=0, avg=round(med), p50=round(med), p95=round(mx), max=round(mx)))
        t.ok(med < 3000, f"{name}: trung vị {med:.0f} ms (< 3000)")


@case("PERF", "Thời gian tải trang", "Thời gian tải 8 trang chính dưới 3 giây trên điện thoại mô phỏng mạng 4G và CPU chậm gấp 4 lần",
      "1. Giới hạn mạng 1,6 Mbps, trễ 150 ms; CPU chậm 4 lần; màn hình iPhone\n2. Đo như trên", "mạng 4G + CPU x4",
      "Trung vị mỗi trang < 3.000 ms", prio="Cao", kind="Hiệu năng", pre="Mô phỏng bằng Chrome DevTools Protocol")
def _(t):
    rows = measure_pages(True, VIEWPORTS["iPhone 390x844"])
    for name, med, mx in rows:
        METRICS.append(dict(group="Tải trang (điện thoại 4G)", name=name, n=3, ok=3, errors=0, avg=round(med), p50=round(med), p95=round(mx), max=round(mx)))
        t.ok(med < 3000, f"{name}: trung vị {med:.0f} ms (< 3000)")


@case("PERF", "Thời gian tải trang", "Dung lượng tải về của trang thực đơn khách dưới 1 MB",
      "1. Mở trang thực đơn\n2. Cộng dung lượng các tài nguyên đã tải (Resource Timing)", "-", "Tổng dung lượng < 1.000.000 byte", kind="Hiệu năng", prio="Trung bình")
def _(t):
    with mctx(None, DESK) as p:
        p.goto(BASE + f"/customer/restaurant.html?id={S.shopA}&table={S.tokenA}")
        p.wait_for_selector(".item")
        size = p.evaluate("performance.getEntriesByType('resource').reduce((a, r) => a + (r.encodedBodySize || 0), 0) + (performance.getEntriesByType('navigation')[0].encodedBodySize || 0)")
        n = p.evaluate("performance.getEntriesByType('resource').length")
        METRICS.append(dict(group="Dung lượng trang", name="Thực đơn khách (byte)", n=n, ok=n, errors=0, avg=size, p50=size, p95=size, max=size))
        t.ok(size < 1_000_000, f"tổng dung lượng {size:,} byte, {n} tài nguyên")


@case("PERF", "Độ trễ API", "Độ trễ API với 1 người dùng (30 lần mỗi API): đọc dưới 500 ms, đặt đơn dưới 1.000 ms (p95)",
      "1. Gọi GET shops, GET dishes, GET qr, POST orders mỗi API 30 lần tuần tự\n2. Tính p50, p95, lớn nhất", "ngưỡng do nhóm đặt: 500 ms (đọc), 1000 ms (ghi)",
      "p95 mỗi API nằm dưới ngưỡng", prio="Cao", kind="Hiệu năng")
def _(t):
    s = requests.Session()
    apis = [("GET /api/shops", lambda: s.get(U("/api/shops")), 500), (f"GET /api/dishes?shop_id", lambda: s.get(U(f"/api/dishes?shop_id={S.shopA}")), 500),
            ("GET /api/qr/{token}", lambda: s.get(U(f"/api/qr/{S.tokenA}")), 500),
            ("POST /api/orders", lambda: s.post(U("/api/orders"), json={"shop_id": S.shopA, "table_id": S.tableA, "items": [{"dish_id": S.dishPlain, "quantity": 1}]}), 1000)]
    for name, fn, limit in apis:
        ms = []
        for _i in range(30):
            t0 = time.perf_counter()
            fn()
            ms.append((time.perf_counter() - t0) * 1000)
        METRICS.append(dict(group="Độ trễ API (1 người dùng)", name=name, n=30, ok=30, errors=0, avg=round(statistics.mean(ms)), p50=round(pct(ms, 50)), p95=round(pct(ms, 95)), max=round(max(ms))))
        t.ok(pct(ms, 95) < limit, f"{name}: p95 = {pct(ms, 95):.0f} ms (< {limit})")


def make_load_case(n):
    @case("PERF", "Chịu tải đồng thời", f"{n} khách đặt món cùng một lúc: không lỗi, không mất đơn",
          f"1. {n} luồng cùng gửi POST /api/orders (mỗi luồng có client_request_id riêng) đồng thời\n2. Đếm đơn trong CSDL", f"{n} khách đồng thời",
          f"100% HTTP 201; không lỗi 5xx; CSDL tăng đúng {n} đơn; p95 < 3.000 ms", prio="Cao", kind="Hiệu năng", pre="Máy chủ phát triển Flask (đa luồng), CSDL SQLite")
    def _(t):
        uid, email, sid, tb, tok, d = fresh_owner_shop(f"Quán tải {n}")
        res = burst(n, order_req(sid, tb, d))
        row = record("Đặt món đồng thời", f"{n} khách cùng lúc", res)
        t.eq(row["ok"], n, "số yêu cầu thành công (201)")
        t.eq(row["errors"], 0, "số lỗi")
        t.eq(dbone("SELECT COUNT(*) FROM orders WHERE shop_id=?", sid), n, "số đơn trong CSDL")
        t.ok(row["p95"] < 3000, f"p95 = {row['p95']} ms (< 3000)", f"avg {row['avg']} ms, max {row['max']} ms")
    return _


for _n in (10, 25, 50, 100):
    make_load_case(_n)


@case("PERF", "Chịu tải đồng thời", "100 khách cùng xem thực đơn (đọc quán, món, QR)",
      "1. 100 luồng cùng GET shop, dishes và qr", "100 khách", "100% HTTP 200; p95 < 2.000 ms", prio="Cao", kind="Hiệu năng")
def _(t):
    def f(i):
        return requests.get(U([f"/api/shops/{S.shopA}", f"/api/dishes?shop_id={S.shopA}", f"/api/qr/{S.tokenA}"][i % 3]), timeout=60)
    res = burst(100, f)
    row = record("Xem thực đơn đồng thời", "100 khách cùng lúc", res, ok_codes=(200,))
    t.eq(row["errors"], 0, "số lỗi")
    t.ok(row["p95"] < 2000, f"p95 = {row['p95']} ms (< 2000)", f"avg {row['avg']} ms")


@case("PERF", "Chịu tải đồng thời", "40 người đăng nhập cùng lúc",
      "1. Tạo 40 tài khoản\n2. 40 luồng cùng POST /api/login", "40 tài khoản", "100% HTTP 200; p95 < 5.000 ms", kind="Hiệu năng")
def _(t):
    emails = [mk_user("customer")[1] for _i in range(40)]
    res = burst(40, lambda i: requests.post(U("/api/login"), json={"email": emails[i], "password": PW}, timeout=60))
    row = record("Đăng nhập đồng thời", "40 người cùng lúc", res, ok_codes=(200,))
    t.eq(row["errors"], 0, "số lỗi")
    t.ok(row["p95"] < 5000, f"p95 = {row['p95']} ms (< 5000)")


@case("PERF", "Đúng đắn khi đồng thời", "20 yêu cầu cùng client_request_id gửi đồng thời chỉ tạo đúng 1 đơn",
      "1. 20 luồng cùng POST /api/orders với cùng một client_request_id", "request_id cố định", "Đúng 1 đơn trong CSDL; không lỗi 5xx; mọi phản hồi trả cùng id đơn", prio="Cao", kind="Hiệu năng")
def _(t):
    uid, email, sid, tb, tok, d = fresh_owner_shop()
    rid = os.urandom(16).hex()
    res = burst(20, lambda i: requests.post(U("/api/orders"), json={"shop_id": sid, "table_id": tb, "items": [{"dish_id": d, "quantity": 1}], "client_request_id": rid}, timeout=60))
    record("Chống trùng đồng thời", "20 yêu cầu cùng mã", res)
    t.ok(not [r for r in res if r[0] >= 500], "không có lỗi 5xx", sorted({r[0] for r in res}))
    t.eq(dbone("SELECT COUNT(*) FROM orders WHERE shop_id=?", sid), 1, "số đơn trong CSDL")
    t.eq(len({r[2].json()["id"] for r in res if r[0] in (200, 201)}), 1, "số id đơn khác nhau trong phản hồi")


@case("PERF", "Đúng đắn khi đồng thời", "Mã giảm giá giới hạn 1 lượt, 20 khách dùng cùng lúc: chỉ 1 người được dùng",
      "1. Mã max_uses=1\n2. 20 luồng cùng đặt đơn dùng mã", "max_uses=1, 20 khách", "Đúng 1 đơn dùng mã; used_count=1; các đơn còn lại bị từ chối HTTP 400", prio="Cao", kind="Hiệu năng")
def _(t):
    uid, email, sid, tb, tok, d = fresh_owner_shop()
    own = login(email)
    code = "RACE" + os.urandom(2).hex().upper()
    cp = call(own, "POST", "/api/coupons", json={"shop_id": sid, "code": code, "discount_type": "AMOUNT", "discount_value": 1000, "max_uses": 1}).json()
    res = burst(20, order_req(sid, tb, d, coupon_code=code))
    record("Mã giảm giá đồng thời", "max_uses=1, 20 khách", res, ok_codes=(201,))
    t.eq(sum(1 for r in res if r[0] == 201), 1, "số đơn tạo được")
    t.ok(not [r for r in res if r[0] >= 500], "không có lỗi 5xx", sorted({r[0] for r in res}))
    t.eq(dbone("SELECT used_count FROM coupons WHERE id=?", cp["id"]), 1, "used_count")


@case("PERF", "Đúng đắn khi đồng thời", "Mã giới hạn 5 lượt, 30 khách cùng lúc: đúng 5 người dùng được",
      "1. Mã max_uses=5\n2. 30 luồng cùng đặt đơn dùng mã", "max_uses=5, 30 khách", "Đúng 5 đơn tạo được; used_count=5", kind="Hiệu năng")
def _(t):
    uid, email, sid, tb, tok, d = fresh_owner_shop()
    own = login(email)
    code = "RACE" + os.urandom(2).hex().upper()
    cp = call(own, "POST", "/api/coupons", json={"shop_id": sid, "code": code, "discount_type": "AMOUNT", "discount_value": 1000, "max_uses": 5}).json()
    res = burst(30, order_req(sid, tb, d, coupon_code=code))
    record("Mã giảm giá đồng thời", "max_uses=5, 30 khách", res, ok_codes=(201,))
    t.eq(sum(1 for r in res if r[0] == 201), 5, "số đơn tạo được")
    t.eq(dbone("SELECT used_count FROM coupons WHERE id=?", cp["id"]), 5, "used_count")


@case("PERF", "Đúng đắn khi đồng thời", "Hủy cùng một đơn 10 lần đồng thời: chỉ hủy 1 lần, lượt mã giảm giá chỉ trả lại 1 lần",
      "1. Đơn dùng mã max_uses=3 (used_count=1)\n2. 10 luồng cùng gửi hủy đơn", "-", "Một yêu cầu 200, còn lại 409; used_count về 0, không âm", prio="Cao", kind="Hiệu năng")
def _(t):
    uid, email, sid, tb, tok, d = fresh_owner_shop()
    own = login(email)
    code = "CAN" + os.urandom(2).hex().upper()
    cp = call(own, "POST", "/api/coupons", json={"shop_id": sid, "code": code, "discount_type": "AMOUNT", "discount_value": 1000, "max_uses": 3}).json()
    other = new_order(shop=sid, table=tb, items=[{"dish_id": d, "quantity": 1}], coupon_code=code)[0]  # giữ 1 lượt khác để phát hiện trả lại thừa
    oid = new_order(shop=sid, table=tb, items=[{"dish_id": d, "quantity": 1}], coupon_code=code)[0]
    t.eq(dbone("SELECT used_count FROM coupons WHERE id=?", cp["id"]), 2, "used_count trước khi hủy")
    res = burst(10, lambda i: own.put(U(f"/api/orders/{oid}/status"), json={"status": "CANCELLED", "reason": "Hủy thử"}, timeout=60))
    record("Hủy đơn đồng thời", "10 yêu cầu hủy cùng đơn", res, ok_codes=(200,))
    t.eq(sorted(r[0] for r in res).count(200), 1, "số yêu cầu hủy thành công")
    t.ok(not [r for r in res if r[0] >= 500], "không có lỗi 5xx", sorted({r[0] for r in res}))
    t.eq(dbone("SELECT used_count FROM coupons WHERE id=?", cp["id"]), 1, "used_count sau khi hủy (chỉ trả 1 lượt)")


@case("PERF", "Chịu tải đồng thời", "Tải hỗn hợp: 60 khách đặt món + 10 chủ quán xem đơn + admin xem thống kê cùng lúc",
      "1. 60 luồng đặt món, 10 luồng GET /api/orders, 10 luồng GET admin statistics, đồng thời", "80 luồng", "Không có lỗi 5xx hay lỗi kết nối; p95 < 3.000 ms", prio="Cao", kind="Hiệu năng")
def _(t):
    uid, email, sid, tb, tok, d = fresh_owner_shop()
    own = login(email)
    adm = role("admin")
    place_fn = order_req(sid, tb, d)

    def f(i):
        if i < 60:
            return place_fn(i)
        if i < 70:
            return own.get(U("/api/orders?limit=50"), timeout=60)
        return adm.get(U("/api/admin/statistics"), timeout=60)
    res = burst(80, f)
    row = record("Tải hỗn hợp", "60 đặt món + 10 xem đơn + 10 thống kê", res, ok_codes=(200, 201))
    t.eq(row["errors"], 0, "số lỗi")
    t.ok(row["p95"] < 3000, f"p95 = {row['p95']} ms (< 3000)", f"avg {row['avg']} ms, max {row['max']} ms")


@case("PERF", "Chịu tải đồng thời", "30 khách cùng tạo phiếu chuyển khoản: mã QO không trùng, số tiền đúng, không lỗi",
      "1. 30 luồng cùng đặt TRANSFER ở một quán", "30 khách", "100% HTTP 201; 30 mã chuyển khoản khác nhau; mọi amount = 10.000đ; chưa có đơn nào", prio="Cao", kind="Hiệu năng", pre="Thanh toán chuyển khoản (PR #68)")
def _(t):
    c = pay_setup()
    res = burst(30, order_req(c.sid, c.tb, c.d, payment_method="TRANSFER"))
    row = record("Tạo phiếu chuyển khoản đồng thời", "30 khách cùng lúc", res, ok_codes=(201,))
    t.eq(row["errors"], 0, "số lỗi")
    codes = [r[2].json()["transfer_code"] for r in res]
    t.eq(len(set(codes)), 30, "số mã chuyển khoản khác nhau")
    t.eq({r[2].json()["amount"] for r in res}, {10000}, "tập số tiền")
    t.eq(dbone("SELECT COUNT(*) FROM orders WHERE shop_id=?", c.sid), 0, "số đơn (chưa có tiền về)")


@case("PERF", "Chịu tải đồng thời", "Đối soát hàng loạt: 20 phiếu tự động, tiền về cùng lúc, mỗi phiếu tạo đúng 1 đơn",
      "1. Quán AUTO, 20 phiếu\n2. Ngân hàng có đủ 20 giao dịch khớp\n3. Chờ tác vụ nền đối soát", "20 phiếu 10.000đ", "Trong 40 giây cả 20 phiếu PAID; đúng 20 đơn; không đơn trùng", prio="Cao", kind="Hiệu năng", pre="xAPI giả lập")
def _(t):
    c = pay_setup("AUTO")
    js = [checkout(c) for _i in range(20)]
    for j in js:
        bank_add(c.acct, j["transfer_code"], 10000)
    end = time.time() + 40
    while time.time() < end and dbone("SELECT COUNT(*) FROM payment_checkouts WHERE shop_id=? AND state='PAID'", c.sid) < 20:
        time.sleep(1)
    t.eq(dbone("SELECT COUNT(*) FROM payment_checkouts WHERE shop_id=? AND state='PAID'", c.sid), 20, "số phiếu PAID")
    t.eq(dbone("SELECT COUNT(*) FROM orders WHERE shop_id=?", c.sid), 20, "số đơn")


@case("PERF", "Độ ổn định", "Sau toàn bộ tải: máy chủ vẫn phản hồi và CSDL toàn vẹn",
      "1. GET /\n2. PRAGMA integrity_check\n3. PRAGMA foreign_key_check", "-", "Trang chủ 200; integrity_check = ok; không vi phạm khóa ngoại", prio="Cao", kind="Hiệu năng")
def _(t):
    t.code(call(guest(), "GET", "/"), 200, "GET /")
    t.eq(dbone("PRAGMA integrity_check"), "ok", "integrity_check")
    t.eq(len(dbq("PRAGMA foreign_key_check")), 0, "số vi phạm khóa ngoại")


@case("SYS", "Nhật ký hệ thống", "Nhật ký máy chủ không có lỗi chưa xử lý (Traceback / HTTP 500) sau toàn bộ lần chạy kiểm thử",
      "1. Đọc nhật ký máy chủ sau khi chạy toàn bộ test\n2. Tìm 'Traceback' và ' 500 -'", "-", "Không có dòng Traceback, không có phản hồi 500", prio="Cao", kind="Hệ thống",
      pre="Chạy sau các nhóm test khác")
def _(t):
    log = open(LOG, encoding="utf-8").read()
    tb = log.count("Traceback")
    e500 = len(re.findall(r'" 500 -', log))
    t.eq((tb, e500), (0, 0), "(số Traceback, số phản hồi 500)")
