from contextlib import contextmanager
from fw import *

_pw = {}


def browser():
    if "b" not in _pw:
        from playwright.sync_api import sync_playwright
        _pw["p"] = sync_playwright().start()
        _pw["b"] = _pw["p"].chromium.launch()
    return _pw["b"]


def close_browser():
    if "b" in _pw:
        _pw["b"].close()
        _pw["p"].stop()


@contextmanager
def ui(email=None):
    """Mở trang mới trong ngữ cảnh sạch; nếu có email thì đăng nhập sẵn bằng cookie phiên."""
    ctx = browser().new_context(locale="vi-VN")
    ctx.route("**/fonts.googleapis.com/**", lambda r: r.abort())
    ctx.route("**/fonts.gstatic.com/**", lambda r: r.abort())
    if email:
        s = login(email)
        for c in s.cookies:
            ctx.add_cookies([{"name": c.name, "value": c.value, "url": BASE}])
    page = ctx.new_page()
    page.set_default_timeout(8000)
    try:
        yield page
    finally:
        ctx.close()


def goto(page, path):
    page.goto(BASE + path)


def fill_login(page, email, pw=PW):
    page.fill("input[name=email]", email)
    page.fill("input[name=password]", pw)
    page.click("form button.btn")


def new_pending(name):
    return mk_shop(S.ownerA, "PENDING", name)


def uname(prefix):
    return f"{prefix} {os.urandom(3).hex()}"


# ---------------------------------------------------------------- Trang chủ & đăng nhập chủ quán
@case("UI", "Trang chủ", "Trang chủ hiển thị hai lối vào: khách và chủ quán",
      "1. Mở /", "-", "Thấy 'Tôi là khách' và 'Tôi là chủ quán'; tiêu đề trang chứa QuickOrder", prio="Cao", kind="UI")
def _(t):
    with ui() as p:
        goto(p, "/")
        t.has(p.inner_text("body"), "Tôi là khách", "nội dung")
        t.has(p.inner_text("body"), "Tôi là chủ quán", "nội dung")
        t.has(p.title(), "QuickOrder", "title")


@case("UI", "Trang chủ", "Nút 'Đăng nhập hoặc đăng ký' dẫn tới trang chủ quán",
      "1. Mở /\n2. Bấm 'Đăng nhập hoặc đăng ký'", "-", "URL chuyển tới /merchant/login.html", kind="UI")
def _(t):
    with ui() as p:
        goto(p, "/")
        p.click("text=Đăng nhập hoặc đăng ký")
        p.wait_for_url("**/merchant/login.html")
        t.has(p.url, "/merchant/login.html", "URL")


@case("UI", "Trang khách", "Trang /customer/home.html hướng dẫn quét QR khi chưa có mã",
      "1. Mở /customer/home.html", "-", "Hiện 'Trang này chưa mở bằng mã QR'", kind="UI")
def _(t):
    with ui() as p:
        goto(p, "/customer/home.html")
        t.has(p.inner_text("body"), "chưa mở bằng mã QR", "nội dung")


@case("UI", "Đăng nhập chủ quán", "Đăng nhập sai mật khẩu hiển thị lỗi tại form",
      "1. Mở /merchant/login.html\n2. Nhập email đúng, mật khẩu sai\n3. Bấm Đăng nhập", "ownera@qa.vn / Sai12345", "Hiện 'Email hoặc mật khẩu không đúng.', vẫn ở trang đăng nhập", prio="Cao", kind="UI")
def _(t):
    e = mk_user("owner")[1]
    with ui() as p:
        goto(p, "/merchant/login.html")
        fill_login(p, e, "Sai12345")
        p.wait_for_function("document.getElementById('er').textContent.length > 0")
        t.has(p.inner_text("#er"), "Email hoặc mật khẩu không đúng", "thông báo lỗi")
        t.has(p.url, "login.html", "URL")


@case("UI", "Đăng nhập chủ quán", "Đăng nhập đúng chuyển sang dashboard chủ quán",
      "1. Nhập email/mật khẩu đúng\n2. Bấm Đăng nhập", "ownera@qa.vn / Matkhau@123", "Chuyển tới merchant/dashboard.html", prio="Cao", kind="UI")
def _(t):
    with ui() as p:
        goto(p, "/merchant/login.html")
        fill_login(p, S.ownerAEmail)
        p.wait_for_url("**/merchant/dashboard.html")
        t.has(p.url, "dashboard.html", "URL")


@case("UI", "Đăng nhập chủ quán", "Đăng ký tài khoản chủ quán mới trên giao diện",
      "1. Mở trang, chọn tab 'Đăng ký'\n2. Nhập họ tên, SĐT, email, mật khẩu\n3. Bấm 'Tạo tài khoản'", "email mới", "Chuyển tới dashboard; tài khoản role=owner trong DB", prio="Cao", kind="UI")
def _(t):
    e = uniq("uireg")
    with ui() as p:
        goto(p, "/merchant/login.html")
        p.click("#tr")
        p.fill("input[name=full_name]", "Chủ UI")
        p.fill("input[name=phone]", "0905555555")
        fill_login(p, e)
        p.wait_for_url("**/merchant/dashboard.html")
    t.eq(dbone("SELECT role FROM users WHERE email=?", e), "owner", "role trong DB")


@case("UI", "Đăng nhập chủ quán", "Tài khoản admin đăng nhập ở cổng chủ quán bị từ chối",
      "1. Đăng nhập bằng admin@qa.vn tại /merchant/login.html", "-", "Hiện 'Tài khoản này không phải tài khoản chủ quán.'", kind="UI")
def _(t):
    with ui() as p:
        goto(p, "/merchant/login.html")
        fill_login(p, S.adminEmail)
        p.wait_for_function("document.getElementById('er').textContent.length > 0")
        t.has(p.inner_text("#er"), "không phải tài khoản chủ quán", "thông báo")


@case("UI", "Đăng nhập chủ quán", "Đăng ký với email đã tồn tại báo lỗi trên form",
      "1. Tab Đăng ký với email ownera@qa.vn", "-", "Hiện 'Email này đã được đăng ký.'", kind="UI")
def _(t):
    with ui() as p:
        goto(p, "/merchant/login.html?mode=register")
        p.fill("input[name=full_name]", "Trùng")
        p.fill("input[name=phone]", "0905555556")
        fill_login(p, S.ownerAEmail)
        p.wait_for_function("document.getElementById('er').textContent.length > 0")
        t.has(p.inner_text("#er"), "đã được đăng ký", "thông báo")


# ---------------------------------------------------------------- Admin: Duyệt quán
@case("UI", "Admin - Duyệt quán", "Chưa đăng nhập thấy form đăng nhập quản trị, không thấy danh sách quán",
      "1. Mở /admin/shops.html không đăng nhập", "-", "Form đăng nhập hiện; vùng danh sách ẩn", prio="Cao", kind="UI")
def _(t):
    with ui() as p:
        goto(p, "/admin/shops.html")
        p.wait_for_selector("#lf:not([hidden])")
        t.eq(p.is_visible("#app"), False, "danh sách quán hiển thị")
        t.has(p.inner_text("#sub"), "Đăng nhập bằng tài khoản quản trị", "mô tả")


@case("UI", "Admin - Duyệt quán", "Tài khoản chủ quán đăng nhập trang admin bị từ chối",
      "1. Đăng nhập ownera@qa.vn ở /admin/shops.html", "-", "Hiện 'Tài khoản này không có quyền quản trị.'", prio="Cao", kind="UI")
def _(t):
    with ui() as p:
        goto(p, "/admin/shops.html")
        p.wait_for_selector("#lf:not([hidden])")
        fill_login(p, S.ownerAEmail)
        p.wait_for_function("document.getElementById('er').textContent.length > 0")
        t.has(p.inner_text("#er"), "không có quyền quản trị", "thông báo")
        t.eq(p.is_visible("#app"), False, "danh sách quán hiển thị")


@case("UI", "Admin - Duyệt quán", "Admin đăng nhập thấy thống kê và danh sách quán",
      "1. Đăng nhập admin@qa.vn trên /admin/shops.html", "-", "Hiện 4 ô thống kê (Chờ duyệt, Đã duyệt, Bị từ chối, Bị khóa) và danh sách quán", prio="Cao", kind="UI")
def _(t):
    with ui() as p:
        goto(p, "/admin/shops.html")
        p.wait_for_selector("#lf:not([hidden])")
        fill_login(p, S.adminEmail)
        p.wait_for_selector("#ls .item")
        t.eq(p.locator("#stats .stat").count(), 4, "số ô thống kê")
        t.ok(p.locator("#ls .item").count() >= 1, "có quán trong danh sách", p.locator("#ls .item").count())


@case("UI", "Admin - Duyệt quán", "Bấm 'Duyệt' đổi quán chờ duyệt thành 'Đã duyệt'",
      "1. Admin mở trang\n2. Bấm 'Duyệt' ở quán PENDING", "quán PENDING mới", "Thẻ trạng thái chuyển 'Đã duyệt'; DB status=APPROVED; nút đổi thành 'Khóa'", prio="Cao", kind="UI")
def _(t):
    name = uname("UI Duyệt")
    sid = new_pending(name)
    with ui(S.adminEmail) as p:
        goto(p, "/admin/shops.html")
        item = p.locator("#ls .item", has_text=name)
        item.locator("[data-a=approve]").click()
        p.wait_for_selector(f"#ls .item:has-text('{name}') .tag:has-text('Đã duyệt')")
        t.ok(p.locator("#ls .item", has_text=name).locator("[data-a=lock]").count() == 1, "xuất hiện nút Khóa")
    t.eq(dbone("SELECT status FROM shops WHERE id=?", sid), "APPROVED", "status DB")


@case("UI", "Admin - Duyệt quán", "Bấm 'Từ chối' nhập lý do: quán 'Bị từ chối' và hiện ghi chú",
      "1. Bấm 'Từ chối'\n2. Nhập lý do 'Thiếu giấy phép' trong hộp thoại", "lý do 'Thiếu giấy phép'", "Thẻ 'Bị từ chối', dòng 'Ghi chú: Thiếu giấy phép'; DB lưu status_note", prio="Cao", kind="UI")
def _(t):
    name = uname("UI Từ chối")
    sid = new_pending(name)
    with ui(S.adminEmail) as p:
        goto(p, "/admin/shops.html")
        p.once("dialog", lambda d: d.accept("Thiếu giấy phép"))
        p.locator("#ls .item", has_text=name).locator("[data-a=reject]").click()
        p.wait_for_selector(f"#ls .item:has-text('{name}') .tag:has-text('Bị từ chối')")
        t.has(p.locator("#ls .item", has_text=name).inner_text(), "Ghi chú: Thiếu giấy phép", "ghi chú hiển thị")
    t.eq(dbone("SELECT status_note FROM shops WHERE id=?", sid), "Thiếu giấy phép", "status_note DB")


@case("UI", "Admin - Duyệt quán", "Hủy hộp thoại lý do thì không đổi trạng thái",
      "1. Bấm 'Từ chối'\n2. Bấm Hủy (Cancel) ở hộp thoại", "-", "Quán vẫn 'Chờ duyệt', DB không đổi", kind="UI")
def _(t):
    name = uname("UI Hủy")
    sid = new_pending(name)
    with ui(S.adminEmail) as p:
        goto(p, "/admin/shops.html")
        p.once("dialog", lambda d: d.dismiss())
        p.locator("#ls .item", has_text=name).locator("[data-a=reject]").click()
        p.wait_for_timeout(500)
        t.has(p.locator("#ls .item", has_text=name).inner_text(), "Chờ duyệt", "trạng thái hiển thị")
    t.eq(dbone("SELECT status FROM shops WHERE id=?", sid), "PENDING", "status DB")


@case("UI", "Admin - Duyệt quán", "Khóa quán rồi mở khóa trên giao diện",
      "1. Quán APPROVED: bấm 'Khóa' + nhập lý do\n2. Bấm 'Mở khóa'", "-", "Sau khóa: 'Bị khóa'; sau mở khóa: 'Đã duyệt' và không còn ghi chú", prio="Cao", kind="UI")
def _(t):
    name = uname("UI Khóa")
    sid = mk_shop(S.ownerA, "APPROVED", name)
    with ui(S.adminEmail) as p:
        goto(p, "/admin/shops.html")
        p.once("dialog", lambda d: d.accept("Vi phạm"))
        p.locator("#ls .item", has_text=name).locator("[data-a=lock]").click()
        p.wait_for_selector(f"#ls .item:has-text('{name}') .tag:has-text('Bị khóa')")
        p.locator("#ls .item", has_text=name).locator("[data-a=unlock]").click()
        p.wait_for_selector(f"#ls .item:has-text('{name}') .tag:has-text('Đã duyệt')")
        t.ok("Ghi chú" not in p.locator("#ls .item", has_text=name).inner_text(), "ghi chú đã xóa")
    t.eq(dbone("SELECT status FROM shops WHERE id=?", sid), "APPROVED", "status DB")


@case("UI", "Admin - Duyệt quán", "Bộ lọc 'Chờ duyệt' chỉ hiện quán chờ duyệt; số đếm khớp",
      "1. Bấm chip 'Chờ duyệt'", "-", "Mọi thẻ hiển thị đều 'Chờ duyệt'; số trong chip bằng số thẻ", kind="UI")
def _(t):
    new_pending(uname("UI Lọc"))
    with ui(S.adminEmail) as p:
        goto(p, "/admin/shops.html")
        p.wait_for_selector("#ls .item")
        p.click("#flt [data-f=PENDING]")
        tags = p.locator("#ls .item .tag").all_inner_texts()
        t.ok(tags and all("Chờ duyệt" in x for x in tags), "toàn quán chờ duyệt", len(tags))
        n = int(re.search(r"\((\d+)\)", p.inner_text("#flt [data-f=PENDING]")).group(1))
        t.eq(n, len(tags), "số đếm trên chip")


@case("UI", "Admin - Duyệt quán", "Tên quán chứa mã HTML/JS được hiển thị dạng chữ, không thực thi (chống XSS)",
      "1. Tạo quán tên <img src=x onerror=window.__xss=1>\n2. Admin mở trang Duyệt quán", "-", "Tên hiển thị nguyên văn; window.__xss không được đặt", prio="Cao", kind="Bảo mật")
def _(t):
    name = '<img src=x onerror="window.__xss=1"> XSS' + os.urandom(2).hex()
    new_pending(name)
    with ui(S.adminEmail) as p:
        goto(p, "/admin/shops.html")
        p.wait_for_selector("#ls .item")
        p.wait_for_timeout(500)
        t.ok(name in p.inner_text("#ls"), "tên hiển thị nguyên văn")
        t.eq(p.evaluate("window.__xss"), None, "window.__xss")


@case("UI", "Admin - Duyệt quán", "Đăng xuất trả về màn hình đăng nhập",
      "1. Admin bấm 'Đăng xuất'", "-", "Form đăng nhập hiện lại, danh sách ẩn", kind="UI")
def _(t):
    with ui(S.adminEmail) as p:
        goto(p, "/admin/shops.html")
        p.wait_for_selector("#out:not([hidden])")
        p.click("#out")
        p.wait_for_selector("#lf:not([hidden])")
        t.eq(p.is_visible("#app"), False, "danh sách hiển thị")


# ---------------------------------------------------------------- Admin: người dùng, danh mục, thống kê
@case("UI", "Admin - Người dùng", "Tìm kiếm người dùng theo email trên giao diện",
      "1. Mở /admin/users.html\n2. Nhập 'cust2@qa' rồi bấm Tìm kiếm", "-", "Danh sách chỉ còn người dùng khớp, hiển thị tổng số", kind="UI")
def _(t):
    with ui(S.adminEmail) as p:
        goto(p, "/admin/users.html")
        p.wait_for_selector("#list .item")
        p.fill("#q", "cust2@qa")
        p.click("#search button.btn")
        p.wait_for_function("document.querySelectorAll('#list .item').length === 1")
        t.has(p.inner_text("#list"), "cust2@qa.vn", "kết quả")


@case("UI", "Admin - Người dùng", "Khóa người dùng từ giao diện: thẻ chuyển 'Bị khóa' và nút thành 'Mở khóa'",
      "1. Tìm người dùng\n2. Bấm 'Khóa'", "-", "Thẻ 'Bị khóa'; DB is_active=0", prio="Cao", kind="UI")
def _(t):
    uid, e = mk_user("customer")
    with ui(S.adminEmail) as p:
        goto(p, "/admin/users.html")
        p.fill("#q", e)
        p.click("#search button.btn")
        p.wait_for_selector(f"#list .item:has-text('{e}')")
        p.once("dialog", lambda d: d.accept())
        p.locator("#list .item", has_text=e).locator("button[data-id]").click()
        p.wait_for_selector(f"#list .item:has-text('{e}') .tag:has-text('Bị khóa')")
    t.eq(dbone("SELECT is_active FROM users WHERE id=?", uid), 0, "is_active DB")


@case("UI", "Admin - Người dùng", "Tài khoản admin đang dùng không có nút khóa",
      "1. Tìm chính admin@qa.vn", "-", "Hiện 'Tài khoản đang dùng', không có nút Khóa", kind="UI")
def _(t):
    with ui(S.adminEmail) as p:
        goto(p, "/admin/users.html")
        p.fill("#q", S.adminEmail)
        p.click("#search button.btn")
        p.wait_for_selector(f"#list .item:has-text('{S.adminEmail}')")
        it = p.locator("#list .item", has_text=S.adminEmail)
        t.has(it.inner_text(), "Tài khoản đang dùng", "nhãn")
        t.eq(it.locator("button[data-id]").count(), 0, "số nút Khóa")


@case("UI", "Admin - Danh mục", "Admin thêm danh mục mới trên giao diện",
      "1. Mở /admin/categories.html\n2. Nhập tên, bấm 'Lưu danh mục'", "tên ngẫu nhiên", "Danh mục xuất hiện trong danh sách; DB có bản ghi shop_id NULL", prio="Cao", kind="UI")
def _(t):
    nm = uname("UI Cat")
    with ui(S.adminEmail) as p:
        goto(p, "/admin/categories.html")
        p.wait_for_selector("#category-name")
        p.fill("#category-name", nm)
        p.click("#save")
        p.wait_for_selector(f"#list .item:has-text('{nm}')")
    t.eq(dbone("SELECT COUNT(*) FROM categories WHERE name=? AND shop_id IS NULL", nm), 1, "số bản ghi DB")


@case("UI", "Admin - Danh mục", "Thêm danh mục trùng tên hiện thông báo lỗi trong form",
      "1. Nhập 'Cà phê' rồi lưu", "-", "Hiện lỗi 'Dữ liệu bị trùng...' (409), danh mục không nhân đôi", kind="UI")
def _(t):
    with ui(S.adminEmail) as p:
        goto(p, "/admin/categories.html")
        p.wait_for_selector("#category-name")
        p.fill("#category-name", "Cà phê")
        p.click("#save")
        p.wait_for_function("document.getElementById('error').textContent.length > 0")
        t.has(p.inner_text("#error"), "trùng", "thông báo lỗi")


@case("UI", "Admin - Danh mục", "Xóa danh mục đang có món bị chặn và báo lỗi",
      "1. Bấm 'Xóa' ở 'Cà phê' (đang có món) và xác nhận", "-", "Danh mục vẫn còn trong DB", kind="UI")
def _(t):
    with ui(S.adminEmail) as p:
        goto(p, "/admin/categories.html")
        p.wait_for_selector("#list .item")
        p.once("dialog", lambda d: d.accept())
        p.locator("#list .item", has_text="Cà phê").first.locator("[data-delete]").click()
        p.wait_for_timeout(800)
    t.eq(dbone("SELECT COUNT(*) FROM categories WHERE id=?", S.catGlobal), 1, "danh mục còn trong DB")


@case("UI", "Admin - Thống kê", "Trang thống kê hiển thị 4 chỉ số khớp API",
      "1. Admin mở /admin/dashboard.html", "-", "4 thẻ: Tổng số quán, người dùng, đơn hàng, doanh thu; số quán bằng API", prio="Cao", kind="UI")
def _(t):
    with ui(S.adminEmail) as p:
        goto(p, "/admin/dashboard.html")
        p.wait_for_selector("#stats .stat")
        t.eq(p.locator("#stats .stat").count(), 4, "số thẻ")
        shops = call(role("admin"), "GET", "/api/admin/statistics").json()["shops"]
        first = p.locator("#stats .stat b").first.inner_text()
        t.eq(int(re.sub(r"\D", "", first)), shops, "Tổng số quán")


@case("UI", "Admin - Thống kê", "Chưa đăng nhập: trang thống kê chỉ hiện form đăng nhập",
      "1. Mở /admin/dashboard.html không đăng nhập", "-", "Form 'Đăng nhập quản trị' hiện, số liệu ẩn", kind="Bảo mật")
def _(t):
    with ui() as p:
        goto(p, "/admin/dashboard.html")
        p.wait_for_selector("#admin-login:not([hidden])")
        t.eq(p.is_visible("#app"), False, "vùng số liệu hiển thị")


# ---------------------------------------------------------------- Khách: menu, giỏ, đặt món
def menu_url(shop=None, token=None):
    return f"/customer/restaurant.html?id={shop or S.shopA}" + (f"&table={token}" if token else "")


@case("UI", "Khách - Thực đơn", "Quét QR hợp lệ: hiện tên quán, bàn và thực đơn",
      "1. Mở restaurant.html?id=A&table=qa-token-a1", "-", "Hiện 'Quán A', 'Bạn đang gọi món cho Bàn 1', món 'Cà phê sữa' với nút Thêm bật", prio="Cao", kind="UI")
def _(t):
    with ui() as p:
        goto(p, menu_url(token=S.tokenA))
        p.wait_for_selector(".item")
        body = p.inner_text("body")
        t.has(body, "Quán A", "tên quán")
        t.has(body, "Bàn 1", "bàn")
        t.has(body, "Cà phê sữa", "món")
        t.eq(p.locator(f"[data-add='{S.dishPlain}']").first.is_enabled(), True, "nút Thêm")


@case("UI", "Khách - Thực đơn", "Không có mã QR: cảnh báo quét QR và khóa nút Thêm",
      "1. Mở restaurant.html?id=A (không table)", "-", "Hiện cảnh báo 'quét mã QR'; nút Thêm bị vô hiệu", prio="Cao", kind="UI")
def _(t):
    with ui() as p:
        goto(p, menu_url())
        p.wait_for_selector(".item")
        t.has(p.inner_text("body"), "quét mã QR", "cảnh báo")
        t.eq(p.locator(f"[data-add='{S.dishPlain}']").first.is_disabled(), True, "nút Thêm bị khóa")


@case("UI", "Khách - Thực đơn", "Quán chưa duyệt/bị khóa: hiện 'Không tìm thấy quán'",
      "1. Mở restaurant.html?id={quán PENDING}", "-", "Hiện 'Không tìm thấy quán'", prio="Cao", kind="Bảo mật")
def _(t):
    with ui() as p:
        goto(p, menu_url(S.shopPending))
        p.wait_for_selector(".empty")
        t.has(p.inner_text("body"), "Không tìm thấy quán", "thông báo")


@case("UI", "Khách - Thực đơn", "Mã QR của quán khác không dùng được cho quán này",
      "1. Mở restaurant.html?id=A&table={token quán B}", "-", "Cảnh báo quét lại QR; nút Thêm bị khóa", kind="Bảo mật")
def _(t):
    with ui() as p:
        goto(p, menu_url(S.shopA, S.tokenB))
        p.wait_for_selector(".item")
        t.eq(p.locator(f"[data-add='{S.dishPlain}']").first.is_disabled(), True, "nút Thêm bị khóa")


@case("UI", "Khách - Thực đơn", "Tìm món không phân biệt dấu ('tra' tìm ra 'Trà sữa')",
      "1. Gõ 'tra' vào ô tìm món", "q='tra'", "Hiện 'Trà sữa', ẩn 'Cà phê sữa'", kind="UI")
def _(t):
    with ui() as p:
        goto(p, menu_url(token=S.tokenA))
        p.wait_for_selector(".item")
        p.fill("#q", "tra")
        txt = p.inner_text("#menu")
        t.has(txt, "Trà sữa", "kết quả")
        t.ok("Cà phê sữa" not in txt, "ẩn món không khớp")


@case("UI", "Khách - Thực đơn", "Món hết hiển thị nhãn 'Hết món' và không có nút Thêm",
      "1. Xem món 'Bánh hết'", "-", "Có nhãn 'Hết món', không có nút Thêm", kind="UI")
def _(t):
    with ui() as p:
        goto(p, menu_url(token=S.tokenA))
        p.wait_for_selector(".item")
        t.has(p.inner_text("#menu"), "Hết món", "nhãn")
        t.eq(p.locator(f"[data-add='{S.dishSold}']").count(), 0, "số nút Thêm của món hết")


@case("UI", "Khách - Giỏ hàng", "Thêm món không tùy chọn vào giỏ",
      "1. Bấm 'Thêm' ở Cà phê sữa", "-", "sessionStorage qo_cart có 1 món số lượng 1, đúng shop và bàn", prio="Cao", kind="UI")
def _(t):
    with ui() as p:
        goto(p, menu_url(token=S.tokenA))
        p.wait_for_selector(".item")
        p.locator(f"[data-add='{S.dishPlain}']").first.click()
        cart = p.evaluate("JSON.parse(sessionStorage.getItem('qo_cart'))")
        t.eq((len(cart["items"]), cart["items"][0]["qty"], cart["shop_id"]), (1, 1, S.shopA), "(số dòng, SL, shop)")


@case("UI", "Khách - Giỏ hàng", "Món có nhóm bắt buộc: bấm Thêm mà chưa chọn thì báo lỗi, chọn rồi mới thêm được",
      "1. Bấm Thêm ở Trà sữa\n2. Bấm 'Thêm vào giỏ' khi chưa chọn Size\n3. Chọn Size Lớn rồi thêm", "-", "Lần 1 hiện 'Vui lòng chọn đúng cho nhóm \"Size\"', giỏ rỗng; lần 2 giỏ có 1 món kèm tùy chọn", prio="Cao", kind="UI")
def _(t):
    with ui() as p:
        goto(p, menu_url(token=S.tokenA))
        p.wait_for_selector(".item")
        p.locator(f"[data-add='{S.dishTea}']").first.click()
        p.wait_for_selector("#dlg[open]")
        p.click("#ok")
        t.has(p.inner_text("#er"), "Vui lòng chọn đúng cho nhóm", "thông báo")
        t.eq(p.evaluate("sessionStorage.getItem('qo_cart')"), None, "giỏ khi chưa chọn")
        p.check(f"input[name=g{S.grpSize}][value='{S.optBig}']")
        p.click("#ok")
        cart = p.evaluate("JSON.parse(sessionStorage.getItem('qo_cart'))")
        t.eq([o["name"] for o in cart["items"][0]["options"]], ["Lớn"], "tùy chọn trong giỏ")


@case("UI", "Khách - Giỏ hàng", "Tăng số lượng trong giỏ cập nhật thành tiền",
      "1. Thêm Cà phê sữa\n2. Mở giỏ, bấm '+'", "30.000đ -> 60.000đ", "Số lượng 2, tổng cộng 60.000đ", kind="UI")
def _(t):
    with ui() as p:
        goto(p, menu_url(token=S.tokenA))
        p.wait_for_selector(".item")
        p.locator(f"[data-add='{S.dishPlain}']").first.click()
        goto(p, "/customer/cart.html")
        p.wait_for_selector("[data-n='1']")
        p.click("[data-n='1']")
        p.wait_for_timeout(300)
        t.has(p.inner_text("#sum"), "60.000", "tổng cộng")


@case("UI", "Khách - Giỏ hàng", "Giỏ trống hiện 'Giỏ hàng trống'",
      "1. Mở /customer/cart.html khi chưa thêm món", "-", "Hiện 'Giỏ hàng trống'", kind="UI")
def _(t):
    with ui() as p:
        goto(p, "/customer/cart.html")
        p.wait_for_selector(".empty")
        t.has(p.inner_text("body"), "Giỏ hàng trống", "thông báo")


@case("UI", "Khách - Đặt món", "Đặt hàng từ giỏ: tạo đơn trong DB và chuyển sang trang theo dõi",
      "1. Thêm món\n2. Mở giỏ, nhập tên 'Khách UI', bấm 'Đặt hàng'", "tên 'Khách UI' + ghi chú", "Chuyển sang track.html?id=...; DB có đơn PENDING với tên khách 'Khách UI', tổng 30.000đ", prio="Cao", kind="UI")
def _(t):
    nm = uname("Khách UI")
    with ui() as p:
        goto(p, menu_url(token=S.tokenA))
        p.wait_for_selector(".item")
        p.locator(f"[data-add='{S.dishPlain}']").first.click()
        goto(p, "/customer/cart.html")
        p.wait_for_selector("input[name=name]")
        p.fill("input[name=name]", nm)
        p.wait_for_function("!document.getElementById('order').disabled")
        p.click("#order")
        p.wait_for_url("**/track.html**")
        t.has(p.url, "track.html?id=", "URL")
    row = dbq("SELECT status,total_amount FROM orders WHERE customer_name=?", nm)
    t.eq((row[0]["status"], row[0]["total_amount"]), ("PENDING", 30000), "(status, total) trong DB")


@case("UI", "Khách - Đặt món", "Áp mã giảm giá trong giỏ: hiện dòng giảm giá và tổng mới",
      "1. Tạo mã 10%\n2. Thêm Trà sữa Nhỏ x1 (50.000đ)\n3. Nhập mã và bấm 'Áp dụng'", "mã 10%", "Hiện 'Đã áp dụng mã', giảm 5.000đ, tổng 45.000đ", kind="UI")
def _(t):
    code = "UI" + os.urandom(3).hex().upper()
    call(role("ownerA"), "POST", "/api/coupons", json={"shop_id": S.shopA, "code": code, "discount_type": "PERCENT", "discount_value": 10})
    with ui() as p:
        goto(p, menu_url(token=S.tokenA))
        p.wait_for_selector(".item")
        p.locator(f"[data-add='{S.dishTea}']").first.click()
        p.wait_for_selector("#dlg[open]")
        p.check(f"input[name=g{S.grpSize}][value='{S.optSmall}']")
        p.click("#ok")
        goto(p, "/customer/cart.html")
        p.wait_for_selector("#cp")
        p.fill("#cp", code)
        p.click("#cpok")
        p.wait_for_function("document.getElementById('cpmsg').textContent.includes('Đã áp dụng')")
        t.has(p.inner_text("#sum"), "45.000", "tổng sau giảm")


@case("UI", "Khách - Đặt món", "Mã giảm giá sai hiện thông báo lỗi trong giỏ",
      "1. Nhập mã 'SAIMA' rồi bấm Áp dụng", "-", "Hiện 'Mã giảm giá không tồn tại.'", kind="UI")
def _(t):
    with ui() as p:
        goto(p, menu_url(token=S.tokenA))
        p.wait_for_selector(".item")
        p.locator(f"[data-add='{S.dishPlain}']").first.click()
        goto(p, "/customer/cart.html")
        p.wait_for_selector("#cp")
        p.fill("#cp", "SAIMA")
        p.click("#cpok")
        p.wait_for_function("document.getElementById('cpmsg').textContent.includes('không tồn tại')")
        t.has(p.inner_text("#cpmsg"), "không tồn tại", "thông báo")
