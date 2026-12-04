"""Sprint 3 - test bổ sung: Responsive (thiết bị di động) và giao diện các tính năng nâng cao."""
from contextlib import contextmanager
from fw import *
from cases_ui import browser

VIEWPORTS = {
    "Điện thoại nhỏ 360x640": dict(viewport={"width": 360, "height": 640}, device_scale_factor=2, is_mobile=True, has_touch=True),
    "iPhone 390x844": dict(viewport={"width": 390, "height": 844}, device_scale_factor=3, is_mobile=True, has_touch=True),
    "Máy tính bảng 768x1024": dict(viewport={"width": 768, "height": 1024}, device_scale_factor=2, is_mobile=True, has_touch=True),
}


def _block(route):
    (route.continue_ if route.request.url.startswith(BASE) else route.abort)()


@contextmanager
def mctx(email=None, vp=None, throttle=False, allow_cdn=False):
    """Ngữ cảnh trình duyệt mô phỏng thiết bị; chặn mọi tài nguyên ngoài localhost (font, CDN) để kết quả ổn định."""
    ctx = browser().new_context(locale="vi-VN", **(vp or VIEWPORTS["iPhone 390x844"]))
    ctx.route("**/*", (lambda r: r.continue_() if (r.request.url.startswith(BASE) or "cdn.jsdelivr.net" in r.request.url) else r.abort()) if allow_cdn else _block)
    if email:
        for c in login(email).cookies:
            ctx.add_cookies([{"name": c.name, "value": c.value, "url": BASE}])
    page = ctx.new_page()
    page.set_default_timeout(10000)
    if throttle:  # mạng 4G và CPU điện thoại tầm trung
        cdp = ctx.new_cdp_session(page)
        cdp.send("Network.enable")
        cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": 150,
                                                      "downloadThroughput": int(1.6 * 1024 * 1024 / 8), "uploadThroughput": int(750 * 1024 / 8)})
        cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
    try:
        yield page
    finally:
        ctx.close()


def fresh_owner_shop(name=None):
    uid, email = mk_user("owner")
    sid = mk_shop(uid, "APPROVED", name or "Quán UI " + os.urandom(2).hex())
    tb, tok = mk_table(sid, "1")
    d = mk_dish(sid, "Món UI", 10000)
    return uid, email, sid, tb, tok, d


def add_to_cart(page):
    page.goto(BASE + f"/customer/restaurant.html?id={S.shopA}&table={S.tokenA}")
    page.wait_for_selector(".item")
    page.locator(f"[data-add='{S.dishPlain}']").first.click()


# (tên trang, đường dẫn hoặc hàm trả về đường dẫn, vai trò đăng nhập, bước chuẩn bị, selector chờ)
def _track_path():
    oid, tok, _j = new_order()
    return f"/customer/track.html?id={oid}#token={tok}"


PAGES = [
    ("Trang chủ", "/index.html", None, None, "body"),
    ("Trang khách (chưa quét QR)", "/customer/home.html", None, None, "body"),
    ("Thực đơn quán (quét QR)", f"/customer/restaurant.html?id={{A}}&table={{T}}", None, None, ".item"),
    ("Giỏ hàng", "/customer/cart.html", None, "cart", "#order"),
    ("Theo dõi đơn", _track_path, None, None, "#tracking-root"),
    ("Danh sách đơn của khách", "/customer/orders.html", "cust", None, "body"),
    ("Lịch sử đơn", "/customer/history.html", "cust", None, "body"),
    ("Hồ sơ khách", "/customer/profile.html", "cust", None, "body"),
    ("Tài khoản khách", "/customer/account.html", "cust", None, "body"),
    ("Chủ quán - Đăng nhập", "/merchant/login.html", None, None, "form"),
    ("Chủ quán - Tổng quan", "/merchant/dashboard.html", "ownerA", None, "body"),
    ("Chủ quán - Thông tin quán", "/merchant/shop.html", "ownerA", None, "body"),
    ("Chủ quán - Thực đơn", "/merchant/menu.html", "ownerA", None, "body"),
    ("Chủ quán - Bàn và QR", "/merchant/tables.html", "ownerA", None, "#ls .item"),
    ("Chủ quán - Đơn hàng", "/merchant/orders.html", "ownerA", None, "#list"),
    ("Chủ quán - Tính tiền bàn", "/merchant/bills.html", "ownerA", None, "body"),
    ("Chủ quán - Mã giảm giá", "/merchant/coupons.html", "ownerA", None, "#f"),
    ("Chủ quán - Doanh thu", "/merchant/revenue.html", "ownerA", None, "#stats"),
    ("Chủ quán - Đánh giá", "/merchant/reviews.html", "ownerA", None, "#root"),
    ("Chủ quán - Khiếu nại", "/merchant/complaints.html", "ownerA", None, "body"),
    ("Admin - Thống kê", "/admin/dashboard.html", "admin", None, "#stats .stat"),
    ("Admin - Duyệt quán", "/admin/shops.html", "admin", None, "#ls .item"),
    ("Admin - Người dùng", "/admin/users.html", "admin", None, "#list .item"),
    ("Admin - Danh mục", "/admin/categories.html", "admin", None, "#list .item"),
]
EMAIL = lambda who: {"cust": S.custEmail, "ownerA": S.ownerAEmail, "admin": S.adminEmail}.get(who)


def open_page(p, path, prep, wait):
    if prep == "cart":
        add_to_cart(p)
    if callable(path):
        path = path()
    path = path.replace("{A}", str(S.shopA)).replace("{T}", S.tokenA)
    p.goto(BASE + path)
    try:
        p.wait_for_selector(wait, timeout=8000)
    except Exception:
        pass
    p.wait_for_timeout(500)
    return path


def make_responsive_case(name, path, who, prep, wait):
    @case("RESP", name, f"[{name}] hiển thị đúng trên điện thoại và máy tính bảng",
          f"1. Mở trang bằng trình duyệt mô phỏng 3 kích thước màn hình (360x640, 390x844, 768x1024)\n2. Kiểm tra có thẻ meta viewport\n3. Kiểm tra chiều rộng nội dung không vượt chiều rộng màn hình (không phải cuộn ngang)",
          "3 kích thước màn hình", "Có meta viewport; scrollWidth <= chiều rộng màn hình ở cả 3 kích thước (không tràn ngang)",
          pre="Server chạy; đã đăng nhập đúng vai trò nếu trang yêu cầu", prio="Cao", kind="Responsive")
    def _(t):
        for label, vp in VIEWPORTS.items():
            with mctx(EMAIL(who), vp) as p:
                open_page(p, path, prep, wait)
                m = p.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth, meta: !!document.querySelector('meta[name=viewport]')})")
                t.ok(m["meta"], f"{label}: có meta viewport")
                t.ok(m["sw"] <= m["iw"] + 1, f"{label}: không tràn ngang", f"rộng nội dung {m['sw']}px / màn hình {m['iw']}px")
    return _


for _pg in PAGES:
    make_responsive_case(*_pg)


@case("RESP", "Thực đơn trên điện thoại", "Nút bấm chính đủ lớn để chạm bằng ngón tay (cao tối thiểu 40px) trên thực đơn và giỏ hàng",
      "1. Mở thực đơn và giỏ hàng ở 360x640\n2. Đo chiều cao các nút hiển thị (Thêm, Đặt hàng, +/-)", "ngưỡng 40px (khuyến nghị 44-48px)",
      "Mọi nút hiển thị có chiều cao >= 40px", pre="Màn hình 360x640, bàn 1 quán A", kind="Responsive")
def _(t):
    with mctx(None, VIEWPORTS["Điện thoại nhỏ 360x640"]) as p:
        add_to_cart(p)
        small = []
        for pg in ("menu", "cart"):
            if pg == "cart":
                p.goto(BASE + "/customer/cart.html")
                p.wait_for_selector("#order")
                p.wait_for_timeout(400)
            hs = p.evaluate("""() => [...document.querySelectorAll('button, a.btn')].filter(b => b.offsetParent !== null && !b.disabled)
                .map(b => [Math.round(b.getBoundingClientRect().height), (b.innerText || b.getAttribute('aria-label') || b.className).trim().slice(0, 20)])""")
            small += [f"{pg}: '{n}' cao {h}px" for h, n in hs if h < 40]
            t.obs.append(f"{pg}: đo {len(hs)} nút, nhỏ nhất {min(h for h, _ in hs)}px")
        t.ok(not small, "mọi nút cao >= 40px", "; ".join(small[:6]))


@case("RESP", "Thực đơn trên điện thoại", "Ô nhập liệu có cỡ chữ >= 16px (tránh iPhone tự phóng to khi chạm vào ô)",
      "1. Mở giỏ hàng ở 390x844\n2. Đọc cỡ chữ các ô input/textarea", "-", "Mọi ô nhập có font-size >= 16px", pre="Có 1 món trong giỏ", prio="Thấp", kind="Responsive")
def _(t):
    with mctx(None, VIEWPORTS["iPhone 390x844"]) as p:
        add_to_cart(p)
        p.goto(BASE + "/customer/cart.html")
        p.wait_for_selector("#order")
        sizes = p.evaluate("() => [...document.querySelectorAll('input:not([type=hidden]):not([type=checkbox]):not([type=radio]), textarea, select')].filter(e => e.offsetParent !== null).map(e => [parseFloat(getComputedStyle(e).fontSize), e.name || e.id])")
        bad = [f"{n}={s}px" for s, n in sizes if s < 16]
        t.ok(sizes, "tìm thấy ô nhập liệu", len(sizes))
        t.ok(not bad, "mọi ô nhập >= 16px", ", ".join(bad))


@case("RESP", "Thực đơn trên điện thoại", "Cỡ chữ nội dung chính >= 14px",
      "1. Mở thực đơn ở 360x640\n2. Đọc font-size của body và tên món", "-", "font-size body >= 14px", kind="Responsive", prio="Thấp")
def _(t):
    with mctx(None, VIEWPORTS["Điện thoại nhỏ 360x640"]) as p:
        p.goto(BASE + f"/customer/restaurant.html?id={S.shopA}&table={S.tokenA}")
        p.wait_for_selector(".item")
        fs = p.evaluate("parseFloat(getComputedStyle(document.body).fontSize)")
        t.ok(fs >= 14, "font-size body >= 14px", f"{fs}px")


@case("RESP", "Thực đơn trên điện thoại", "Hộp chọn tùy chọn món nằm gọn trong màn hình điện thoại",
      "1. Mở thực đơn ở 360x640\n2. Bấm Thêm ở món có tùy chọn (Trà sữa)\n3. Đo khung hộp thoại", "-", "Hộp thoại không vượt khỏi chiều rộng màn hình; nút 'Thêm vào giỏ' nhìn thấy được", kind="Responsive", prio="Cao")
def _(t):
    with mctx(None, VIEWPORTS["Điện thoại nhỏ 360x640"]) as p:
        p.goto(BASE + f"/customer/restaurant.html?id={S.shopA}&table={S.tokenA}")
        p.wait_for_selector(".item")
        p.locator(f"[data-add='{S.dishTea}']").first.click()
        p.wait_for_selector("#dlg[open]")
        box = p.locator("#dlg").bounding_box()
        t.ok(box["x"] >= 0 and box["x"] + box["width"] <= 360 + 1, "hộp thoại trong chiều rộng màn hình", f"x={box['x']:.0f}, rộng={box['width']:.0f}")
        t.ok(p.locator("#ok").is_visible(), "nút Thêm vào giỏ hiển thị")


@case("RESP", "Thực đơn trên điện thoại", "Xoay ngang điện thoại (640x360) vẫn không tràn ngang",
      "1. Mở thực đơn và giỏ hàng ở 640x360", "-", "Không phải cuộn ngang", kind="Responsive")
def _(t):
    vp = dict(viewport={"width": 640, "height": 360}, is_mobile=True, has_touch=True)
    with mctx(None, vp) as p:
        add_to_cart(p)
        for path in ("/customer/restaurant.html?id=%d&table=%s" % (S.shopA, S.tokenA), "/customer/cart.html"):
            p.goto(BASE + path)
            p.wait_for_timeout(600)
            m = p.evaluate("({sw: document.documentElement.scrollWidth, iw: window.innerWidth})")
            t.ok(m["sw"] <= m["iw"] + 1, f"{path.split('?')[0]} không tràn ngang", f"{m['sw']}/{m['iw']}")


@case("RESP", "Luồng đặt món trên điện thoại", "Đặt món trọn vẹn bằng thao tác chạm trên điện thoại",
      "1. Mô phỏng iPhone có cảm ứng\n2. Chạm Thêm món\n3. Mở giỏ, nhập tên, chạm Đặt hàng", "tên 'Khách mobile'", "Chuyển sang trang theo dõi; DB có đơn PENDING 30.000đ", prio="Cao", kind="Responsive")
def _(t):
    nm = "Khách mobile " + os.urandom(2).hex()
    with mctx(None, VIEWPORTS["iPhone 390x844"]) as p:
        p.goto(BASE + f"/customer/restaurant.html?id={S.shopA}&table={S.tokenA}")
        p.wait_for_selector(".item")
        p.locator(f"[data-add='{S.dishPlain}']").first.tap()
        p.goto(BASE + "/customer/cart.html")
        p.wait_for_selector("input[name=name]")
        p.fill("input[name=name]", nm)
        p.wait_for_function("!document.getElementById('order').disabled")
        p.tap("#order")
        p.wait_for_url("**/track.html**")
    row = dbq("SELECT status,total_amount FROM orders WHERE customer_name=?", nm)
    t.eq((row[0]["status"], row[0]["total_amount"]), ("PENDING", 30000), "(status, total) trong DB")


@case("RESP", "Quản lý trên điện thoại", "Chủ quán xử lý đơn được trên điện thoại (nút nhìn thấy, bấm được)",
      "1. Có đơn PENDING\n2. Chủ quán mở trang Đơn hàng ở 390x844\n3. Chạm 'Xác nhận, bắt đầu làm'", "-", "Nút hiển thị trong màn hình; sau khi chạm đơn chuyển PREPARING", kind="Responsive", prio="Cao")
def _(t):
    uid, email, sid, tb, tok, d = fresh_owner_shop()
    oid = new_order(shop=sid, table=tb, items=[{"dish_id": d, "quantity": 1}])[0]
    with mctx(email, VIEWPORTS["iPhone 390x844"]) as p:
        p.goto(BASE + "/merchant/orders.html")
        btn = p.locator(f"[data-status=PREPARING][data-id='{oid}']")
        btn.wait_for()
        bb = btn.bounding_box()
        t.ok(bb["x"] + bb["width"] <= 390 + 1, "nút nằm trong màn hình", f"x={bb['x']:.0f}+{bb['width']:.0f}")
        btn.tap()
        p.wait_for_timeout(900)
    t.eq(dbone("SELECT status FROM orders WHERE id=?", oid), "PREPARING", "trạng thái đơn trong DB")


# ---------------------------------------------------------------- Giao diện thống kê doanh thu
def revenue_fixture():
    uid, email, sid, tb, tok, d = fresh_owner_shop("Quán doanh thu UI")
    for q in (1, 2):
        oid = new_order(shop=sid, table=tb, items=[{"dish_id": d, "quantity": q}])[0]
        set_status(oid, "PREPARING", who="admin")
        set_status(oid, "COMPLETED", who="admin")
    x = new_order(shop=sid, table=tb, items=[{"dish_id": d, "quantity": 1}])[0]
    set_status(x, "CANCELLED", who="admin", reason="Test")
    return email, sid


@case("RVUI", "Thống kê doanh thu (giao diện)", "Trang Doanh thu hiển thị 3 chỉ số khớp dữ liệu thật",
      "1. Quán có 2 đơn hoàn thành (10.000đ + 20.000đ) và 1 đơn hủy\n2. Chủ quán mở /merchant/revenue.html", "range=Hôm nay",
      "Doanh thu 30.000đ; Đơn hoàn thành 2; Giá trị trung bình 15.000đ; dòng kỳ ghi 3 đơn, 1 đơn đã hủy", prio="Cao", kind="UI", pre="Chủ quán mới có 1 quán đã duyệt, đã có đơn")
def _(t):
    email, sid = revenue_fixture()
    with mctx(email, dict(viewport={"width": 1280, "height": 800})) as p:
        p.goto(BASE + "/merchant/revenue.html")
        p.wait_for_selector("#stats .stat")
        p.wait_for_function("!document.querySelector('#stats').innerText.includes('—')")
        txt = p.inner_text("#stats").replace("\xa0", " ")
        t.has(txt, "30.000", "doanh thu")
        t.has(txt, "15.000", "giá trị trung bình")
        t.has(p.inner_text("#period"), "3 đơn", "số đơn trong kỳ")
        t.has(p.inner_text("#period"), "1 đơn đã hủy", "số đơn hủy")


@case("RVUI", "Thống kê doanh thu (giao diện)", "Đổi khoảng thời gian: 7 ngày, 30 ngày, Tháng này",
      "1. Bấm lần lượt chip '7 ngày', '30 ngày', 'Tháng này'", "-", "Chip được chọn sáng lên; dòng 'Khoảng' đổi theo; số liệu vẫn 30.000đ", prio="Cao", kind="UI")
def _(t):
    email, sid = revenue_fixture()
    with mctx(email, dict(viewport={"width": 1280, "height": 800})) as p:
        p.goto(BASE + "/merchant/revenue.html")
        p.wait_for_selector("#stats .stat")
        p.wait_for_function("!document.querySelector('#stats').innerText.includes('—')")
        for r in ("7d", "30d", "month"):
            p.click(f"#range [data-r='{r}']")
            p.wait_for_function(f"document.querySelector(\"#range [data-r='{r}']\").classList.contains('on')")
            p.wait_for_timeout(400)
            t.has(p.inner_text("#stats").replace("\xa0", " "), "30.000", f"doanh thu ở {r}")


@case("RVUI", "Thống kê doanh thu (giao diện)", "Lọc theo khoảng ngày tùy chọn",
      "1. Chọn Từ ngày = hôm nay - 3, đến = hôm nay\n2. Bấm Xem", "-", "Số liệu hiển thị khoảng đã chọn (doanh thu 30.000đ)", kind="UI")
def _(t):
    email, sid = revenue_fixture()
    a = (today_vn() - timedelta(days=3)).isoformat()
    b = today_vn().isoformat()
    with mctx(email, dict(viewport={"width": 1280, "height": 800})) as p:
        p.goto(BASE + "/merchant/revenue.html")
        p.wait_for_selector("#stats .stat")
        p.wait_for_function("!document.querySelector('#stats').innerText.includes('—')")
        p.fill("#from", a)
        p.fill("#to", b)
        p.click("#apply")
        p.wait_for_timeout(600)
        t.has(p.inner_text("#stats").replace("\xa0", " "), "30.000", "doanh thu")
        t.has(p.inner_text("#period"), a.split("-")[2] + "/" + a.split("-")[1], "ngày bắt đầu trong dòng kỳ")


@case("RVUI", "Thống kê doanh thu (giao diện)", "Mục 'Món bán chạy' liệt kê món và số lượng",
      "1. Mở trang Doanh thu", "-", "Hiện món 'Món UI' với số lượng 3", kind="UI")
def _(t):
    email, sid = revenue_fixture()
    with mctx(email, dict(viewport={"width": 1280, "height": 800})) as p:
        p.goto(BASE + "/merchant/revenue.html")
        p.wait_for_selector("#stats .stat")
        p.wait_for_timeout(500)
        txt = p.inner_text("#dishes")
        t.has(txt, "Món UI", "tên món")
        t.ok("3" in txt, "số lượng 3 xuất hiện", txt[:80].replace("\n", " "))


@case("RVUI", "Thống kê doanh thu (giao diện)", "Khi thư viện biểu đồ không tải được: hiện thông báo dự phòng, bảng số liệu vẫn đầy đủ",
      "1. Chặn tải Chart.js (mô phỏng mất mạng/CDN lỗi)\n2. Mở trang Doanh thu", "-", "Hiện dòng 'Không tải được thư viện biểu đồ'; bảng số liệu có dữ liệu", kind="UI")
def _(t):
    email, sid = revenue_fixture()
    with mctx(email, dict(viewport={"width": 1280, "height": 800})) as p:
        p.goto(BASE + "/merchant/revenue.html")
        p.wait_for_selector("#stats .stat")
        p.wait_for_timeout(500)
        t.eq(p.is_visible("#chart-note"), True, "thông báo dự phòng hiển thị")
        t.ok(p.locator("#table tr").count() >= 2, "bảng số liệu có dòng dữ liệu", p.locator("#table tr").count())


@case("RVUI", "Thống kê doanh thu (giao diện)", "Biểu đồ cột Chart.js vẽ đúng số cột theo kỳ",
      "1. Có Internet để tải Chart.js từ CDN\n2. Mở trang Doanh thu, chọn 7 ngày\n3. Đếm số cột", "range=7d", "Biểu đồ vẽ 7 cột",
      pre="Cần kết nối Internet (Chart.js tải từ cdn.jsdelivr.net). Không có mạng thì case tự báo 'Chưa chạy'", kind="UI")
def _(t):
    email, sid = revenue_fixture()
    with mctx(email, dict(viewport={"width": 1280, "height": 800}), allow_cdn=True) as p:
        p.goto(BASE + "/merchant/revenue.html")
        p.wait_for_selector("#stats .stat")
        if not p.evaluate("!!window.Chart"):
            raise Skip("Chưa chạy: máy chạy test không có Internet nên không tải được Chart.js từ cdn.jsdelivr.net. Chạy lại trên máy có mạng: python run.py \"TC-RVUI-06\".")
        p.click("#range [data-r='7d']")
        p.wait_for_function("document.querySelector(\"#range [data-r='7d']\").classList.contains('on')")
        p.wait_for_timeout(800)
        n = p.evaluate("Chart.getChart(document.getElementById('chart')).data.labels.length")
        t.eq(n, 7, "số cột của biểu đồ")
        t.eq(p.is_visible("#chart-note"), False, "thông báo dự phòng ẩn")


# ---------------------------------------------------------------- Giao diện QR đặt tại bàn
@case("QRUI", "QR đặt tại bàn (giao diện)", "Chủ quán thêm bàn: hiện mã QR và liên kết đặt món",
      "1. Chủ quán mở /merchant/tables.html\n2. Nhập số bàn 'A7' rồi bấm thêm", "table_number=A7", "Bàn 'A7' xuất hiện trong danh sách kèm ảnh/canvas QR và liên kết chứa qr token", prio="Cao", kind="UI", pre="Chủ quán mới có quán đã duyệt")
def _(t):
    uid, email, sid, tb, tok, d = fresh_owner_shop()
    with mctx(email, dict(viewport={"width": 1280, "height": 800})) as p:
        p.goto(BASE + "/merchant/tables.html")
        p.wait_for_selector("#f")
        p.fill("input[name=table_number]", "A7")
        p.click("#f button")
        p.wait_for_selector("#ls .item:has-text('A7')")
        item = p.locator("#ls .item", has_text="A7")
        t.ok(item.locator("canvas, img").count() >= 1, "có hình QR", item.locator("canvas, img").count())
        link = item.locator(".link").inner_text()
        tk = dbone("SELECT qr_token FROM shop_tables WHERE shop_id=? AND table_number='A7'", sid)
        t.has(link, tk, "liên kết chứa qr token")


@case("QRUI", "QR đặt tại bàn (giao diện)", "Mở liên kết trên mã QR: khách vào đúng quán và đúng bàn",
      "1. Lấy liên kết hiển thị ở trang Bàn và QR\n2. Mở liên kết như khách quét mã", "-", "Trang thực đơn hiện tên quán và 'Bàn 1'", prio="Cao", kind="UI")
def _(t):
    uid, email, sid, tb, tok, d = fresh_owner_shop("Quán QR UI")
    with mctx(email, dict(viewport={"width": 1280, "height": 800})) as p:
        p.goto(BASE + "/merchant/tables.html")
        p.wait_for_selector("#ls .item")
        link = p.locator("#ls .item .link").first.inner_text().strip()
    with mctx(None) as p2:
        p2.goto(link if link.startswith("http") else BASE + link)
        p2.wait_for_selector(".item")
        body = p2.inner_text("body")
        t.has(body, "Quán QR UI", "tên quán")
        t.has(body, "Bàn 1", "bàn")


@case("QRUI", "QR đặt tại bàn (giao diện)", "Chủ quán không thêm được bàn trùng số: hiện thông báo lỗi",
      "1. Thêm bàn '1' khi đã có bàn '1'", "table_number=1", "Hiện lỗi 'Tên bàn đã tồn tại trong quán.'; không tạo thêm bàn", kind="UI")
def _(t):
    uid, email, sid, tb, tok, d = fresh_owner_shop()
    with mctx(email, dict(viewport={"width": 1280, "height": 800})) as p:
        p.goto(BASE + "/merchant/tables.html")
        p.wait_for_selector("#f")
        p.fill("input[name=table_number]", "1")
        p.click("#f button")
        p.wait_for_function("document.getElementById('er').textContent.length > 0")
        t.has(p.inner_text("#er"), "đã tồn tại", "thông báo lỗi")
    t.eq(dbone("SELECT COUNT(*) FROM shop_tables WHERE shop_id=?", sid), 1, "số bàn trong DB")


# ---------------------------------------------------------------- Giao diện mã giảm giá & đánh giá
@case("CPUI", "Mã giảm giá (giao diện)", "Chủ quán tạo mã giảm giá 10% trên giao diện",
      "1. Mở /merchant/coupons.html\n2. Nhập mã, chọn Phần trăm, giá trị 10\n3. Bấm 'Thêm mã'", "code=GIAM10UI, 10%", "Mã xuất hiện trong danh sách; DB có mã PERCENT 10", prio="Cao", kind="UI")
def _(t):
    uid, email, sid, tb, tok, d = fresh_owner_shop()
    code = "UI" + os.urandom(3).hex().upper()
    with mctx(email, dict(viewport={"width": 1280, "height": 800})) as p:
        p.goto(BASE + "/merchant/coupons.html")
        p.wait_for_selector("#f")
        p.fill("input[name=code]", code)
        p.select_option("select[name=discount_type]", "PERCENT")
        p.fill("input[name=discount_value]", "10")
        p.click("#f button")
        p.wait_for_selector(f"#ls :text('{code}')")
    r = dbq("SELECT discount_type, discount_value FROM coupons WHERE shop_id=? AND code=?", sid, code)
    t.eq((r[0]["discount_type"], r[0]["discount_value"]), ("PERCENT", 10), "(loại, giá trị) trong DB")


@case("CPUI", "Mã giảm giá (giao diện)", "Nhập phần trăm giảm 150% hiện thông báo lỗi và không tạo mã",
      "1. Nhập discount_value=150 với loại phần trăm\n2. Bấm 'Thêm mã'", "150%", "Hiện lỗi; không có mã mới trong DB", kind="UI")
def _(t):
    uid, email, sid, tb, tok, d = fresh_owner_shop()
    code = "BAD" + os.urandom(2).hex().upper()
    with mctx(email, dict(viewport={"width": 1280, "height": 800})) as p:
        p.goto(BASE + "/merchant/coupons.html")
        p.wait_for_selector("#f")
        p.fill("input[name=code]", code)
        p.select_option("select[name=discount_type]", "PERCENT")
        p.fill("input[name=discount_value]", "150")
        p.click("#f button")
        p.wait_for_function("document.getElementById('er').textContent.length > 0")
        t.ok(p.inner_text("#er").strip() != "", "có thông báo lỗi", p.inner_text("#er"))
    t.eq(dbone("SELECT COUNT(*) FROM coupons WHERE shop_id=?", sid), 0, "số mã trong DB")


@case("RVWUI", "Đánh giá (giao diện)", "Trang Đánh giá của chủ quán hiện điểm trung bình",
      "1. Quán có 2 đánh giá: 5 sao và 3 sao\n2. Chủ quán mở /merchant/reviews.html", "-", "Hiện điểm trung bình 4.0 và nhận xét của khách", prio="Cao", kind="UI")
def _(t):
    uid, email, sid, tb, tok, d = fresh_owner_shop()
    for star, cm in ((5, "Rất ngon UI"), (3, "Tạm được UI")):
        oid, tk, _j = new_order(shop=sid, table=tb, items=[{"dish_id": d, "quantity": 1}])
        set_status(oid, "PREPARING", who="admin")
        set_status(oid, "COMPLETED", who="admin")
        call(guest(), "POST", f"/api/orders/{oid}/review", json={"token": tk, "rating": star, "comment": cm})
    with mctx(email, dict(viewport={"width": 1280, "height": 800})) as p:
        p.goto(BASE + "/merchant/reviews.html")
        p.wait_for_selector("#root .card")
        p.wait_for_timeout(400)
        body = p.inner_text("#root")
        t.has(body, "4.0", "điểm trung bình")
        t.has(body, "Rất ngon UI", "nhận xét 1")
