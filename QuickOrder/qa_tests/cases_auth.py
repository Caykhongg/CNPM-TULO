from fw import *

PRE_LOGIN = "Đã có tài khoản chủ quán ownera@qa.vn (mật khẩu Matkhau@123)"

# ============================================================ AUTH: đăng ký / đăng nhập / phiên
@case("AUTH", "Đăng ký chủ quán", "Đăng ký chủ quán với dữ liệu hợp lệ",
      "1. POST /api/register (họ tên, email, SĐT, mật khẩu >= 8 ký tự)\n2. GET /api/me", "email mới, mật khẩu Matkhau@123",
      "HTTP 201, role=owner, không trả password_hash; phiên đăng nhập được tạo (GET /api/me = 200)", prio="Cao")
def _(t):
    s = guest()
    r = call(s, "POST", "/api/register", json={"full_name": "Chủ Mới", "email": uniq("own"), "phone": "0901234567", "password": PW})
    t.code(r, 201, "HTTP đăng ký")
    j = r.json()
    t.eq(j["role"], "owner", "role")
    t.ok("password_hash" not in j, "không lộ password_hash")
    t.code(call(s, "GET", "/api/me"), 200, "GET /api/me sau đăng ký")


@case("AUTH", "Đăng ký chủ quán", "Đăng ký với email đã tồn tại",
      "1. POST /api/register với email ownera@qa.vn", "email=ownera@qa.vn", "HTTP 409, không tạo tài khoản thứ hai", prio="Cao")
def _(t):
    r = call(guest(), "POST", "/api/register", json={"full_name": "X", "email": S.ownerAEmail, "phone": "0900000000", "password": PW})
    t.code(r, 409, "HTTP")
    t.eq(dbone("SELECT COUNT(*) FROM users WHERE email=?", S.ownerAEmail), 1, "số tài khoản cùng email")


@case("AUTH", "Đăng ký chủ quán", "Đăng ký với email trùng nhưng khác chữ hoa/thường",
      "1. POST /api/register với email OWNERA@QA.VN", "email=OWNERA@QA.VN", "HTTP 409 (email không phân biệt hoa thường)")
def _(t):
    r = call(guest(), "POST", "/api/register", json={"full_name": "X", "email": "OWNERA@QA.VN", "password": PW})
    t.code(r, 409, "HTTP")


@case("AUTH", "Đăng ký chủ quán", "Mật khẩu ngắn hơn 8 ký tự (NFR-10)",
      "1. POST /api/register với mật khẩu 7 ký tự", "password=Abcde12", "HTTP 400, báo lỗi mật khẩu/email", prio="Cao")
def _(t):
    r = call(guest(), "POST", "/api/register", json={"full_name": "X", "email": uniq("p"), "password": "Abcde12"})
    t.code(r, 400, "HTTP")


@case("AUTH", "Đăng ký chủ quán", "Mật khẩu đúng 8 ký tự (biên)",
      "1. POST /api/register với mật khẩu 8 ký tự", "password=Abcdef12", "HTTP 201")
def _(t):
    r = call(guest(), "POST", "/api/register", json={"full_name": "X", "email": uniq("p"), "password": "Abcdef12"})
    t.code(r, 201, "HTTP")


@case("AUTH", "Đăng ký chủ quán", "Email không có ký tự @",
      "1. POST /api/register với email 'abc.qa.vn'", "email=abc.qa.vn", "HTTP 400")
def _(t):
    t.code(call(guest(), "POST", "/api/register", json={"full_name": "X", "email": "abc.qa.vn", "password": PW}), 400, "HTTP")


@case("AUTH", "Đăng ký chủ quán", "Email sai định dạng (thiếu tên miền: 'abc@')",
      "1. POST /api/register với email 'abc@'", "email=abc@",
      "HTTP 400 vì email không hợp lệ (đồng nhất với đăng ký khách dùng EMAIL_RE)")
def _(t):
    r = call(guest(), "POST", "/api/register", json={"full_name": "X", "email": "abc@", "password": PW})
    t.code(r, 400, "HTTP")
    t.note = "Lỗi: /api/register chỉ kiểm tra có chứa '@' (app.py dòng ~366), không dùng EMAIL_RE như /api/customer/signup."


@case("AUTH", "Đăng ký chủ quán", "Không thể tự đặt role=admin khi đăng ký",
      "1. POST /api/register kèm role='admin'", "role=admin", "HTTP 201 nhưng role vẫn là owner", prio="Cao", kind="Bảo mật")
def _(t):
    r = call(guest(), "POST", "/api/register", json={"full_name": "X", "email": uniq("h"), "password": PW, "role": "admin"})
    t.code(r, 201, "HTTP")
    t.eq(r.json()["role"], "owner", "role")


@case("AUTH", "Đăng ký chủ quán", "Gửi dữ liệu không phải JSON (form)",
      "1. POST /api/register với Content-Type form-urlencoded", "email=a@b.vn&password=...", "HTTP 415", kind="Bảo mật")
def _(t):
    r = call(guest(), "POST", "/api/register", data={"email": "a@b.vn", "password": PW})
    t.code(r, 415, "HTTP")


@case("AUTH", "Đăng ký chủ quán", "Body JSON không phải object (mảng)",
      "1. POST /api/register với body [1,2,3]", "[1,2,3]", "HTTP 400")
def _(t):
    t.code(call(guest(), "POST", "/api/register", json=[1, 2, 3]), 400, "HTTP")


@case("AUTH", "Đăng nhập", "Đăng nhập đúng email và mật khẩu",
      "1. POST /api/login\n2. GET /api/me", "ownera@qa.vn / Matkhau@123", "HTTP 200, role=owner, GET /api/me = 200", prio="Cao", pre=PRE_LOGIN)
def _(t):
    s = guest()
    r = call(s, "POST", "/api/login", json={"email": S.ownerAEmail, "password": PW})
    t.code(r, 200, "HTTP login")
    t.eq(r.json()["role"], "owner", "role")
    t.code(call(s, "GET", "/api/me"), 200, "GET /api/me")


@case("AUTH", "Đăng nhập", "Đăng nhập sai mật khẩu",
      "1. POST /api/login với mật khẩu sai", "ownera@qa.vn / SaiMatKhau1", "HTTP 401, thông báo 'Email hoặc mật khẩu không đúng.'", prio="Cao", pre=PRE_LOGIN)
def _(t):
    e, _ = mk_user("owner")[1], 0
    r = call(guest(), "POST", "/api/login", json={"email": e, "password": "SaiMatKhau1"})
    t.code(r, 401, "HTTP")
    t.has(r.json()["error"], "Email hoặc mật khẩu không đúng", "thông báo")


@case("AUTH", "Đăng nhập", "Đăng nhập email không tồn tại - thông báo giống sai mật khẩu (không lộ tài khoản)",
      "1. POST /api/login với email chưa đăng ký\n2. So sánh thông báo với trường hợp sai mật khẩu", "email=khongco@qa.vn",
      "HTTP 401, thông báo giống hệt trường hợp sai mật khẩu", kind="Bảo mật")
def _(t):
    e = mk_user("owner")[1]
    a = call(guest(), "POST", "/api/login", json={"email": "khongco@qa.vn", "password": PW})
    b = call(guest(), "POST", "/api/login", json={"email": e, "password": "SaiMatKhau1"})
    t.code(a, 401, "HTTP email lạ")
    t.eq(a.json()["error"], b.json()["error"], "thông báo giống nhau")


@case("AUTH", "Đăng nhập", "Email có khoảng trắng và viết hoa vẫn đăng nhập được",
      "1. POST /api/login với email ' OWNERA@QA.VN '", "email=' OWNERA@QA.VN '", "HTTP 200")
def _(t):
    t.code(call(guest(), "POST", "/api/login", json={"email": " OWNERA@QA.VN ", "password": PW}), 200, "HTTP")


@case("AUTH", "Đăng nhập", "Khóa tạm sau 5 lần nhập sai (429)",
      "1. Đăng nhập sai 5 lần liên tiếp\n2. Đăng nhập lần 6 với mật khẩu ĐÚNG", "tài khoản mới",
      "5 lần đầu HTTP 401; lần 6 HTTP 429 'thử lại sau 15 phút' dù mật khẩu đúng", prio="Cao", kind="Bảo mật")
def _(t):
    e = mk_user("owner")[1]
    codes = [call(guest(), "POST", "/api/login", json={"email": e, "password": "Sai12345"}).status_code for _ in range(5)]
    t.eq(codes, [401] * 5, "5 lần sai")
    r = call(guest(), "POST", "/api/login", json={"email": e, "password": PW})
    t.code(r, 429, "lần 6 (đúng mật khẩu)")


@case("AUTH", "Đăng nhập", "Đăng nhập tài khoản đã bị khóa",
      "1. Admin khóa tài khoản (is_active=0)\n2. POST /api/login đúng mật khẩu", "tài khoản is_active=0", "HTTP 403 'Tài khoản đã bị khóa.'", prio="Cao")
def _(t):
    uid, e = mk_user("customer", active=0)
    r = call(guest(), "POST", "/api/login", json={"email": e, "password": PW})
    t.code(r, 403, "HTTP")
    t.has(r.json()["error"], "đã bị khóa", "thông báo")


@case("AUTH", "Đăng xuất / phiên", "Đăng xuất xóa phiên",
      "1. Đăng nhập\n2. POST /api/logout\n3. GET /api/me", "ownera@qa.vn", "logout HTTP 204; GET /api/me HTTP 401", prio="Cao", pre=PRE_LOGIN)
def _(t):
    s = login(S.ownerAEmail)
    t.code(call(s, "POST", "/api/logout"), 204, "logout")
    t.code(call(s, "GET", "/api/me"), 401, "GET /api/me sau logout")


@case("AUTH", "Đăng xuất / phiên", "Truy cập /api/me khi chưa đăng nhập",
      "1. GET /api/me không cookie", "-", "HTTP 401 'Bạn cần đăng nhập.'")
def _(t):
    r = call(guest(), "GET", "/api/me")
    t.code(r, 401, "HTTP")


@case("AUTH", "Đăng xuất / phiên", "Cookie phiên có HttpOnly và SameSite=Lax (NFR bảo mật)",
      "1. POST /api/login\n2. Đọc header Set-Cookie", "-", "Set-Cookie chứa HttpOnly và SameSite=Lax", kind="Bảo mật")
def _(t):
    r = call(guest(), "POST", "/api/login", json={"email": S.ownerAEmail, "password": PW})
    sc = r.headers.get("Set-Cookie", "")
    t.has(sc, "HttpOnly", "Set-Cookie")
    t.has(sc.lower(), "samesite=lax", "SameSite")


@case("AUTH", "Đăng xuất / phiên", "Phiên mất hiệu lực khi admin khóa tài khoản đang đăng nhập",
      "1. Khách đăng nhập\n2. Admin khóa tài khoản\n3. Khách GET /api/me", "khách mới",
      "Sau khi bị khóa GET /api/me trả 401", prio="Cao", kind="Bảo mật")
def _(t):
    uid, e = mk_user("customer")
    s = login(e)
    t.code(call(s, "GET", "/api/me"), 200, "trước khi khóa")
    t.code(call(role("admin"), "PUT", f"/api/admin/users/{uid}/status", json={"is_active": False}), 200, "admin khóa")
    t.code(call(s, "GET", "/api/me"), 401, "sau khi khóa")


@case("AUTH", "Hồ sơ cá nhân", "Cập nhật họ tên và số điện thoại hợp lệ",
      "1. PUT /api/me {full_name, phone}", "full_name='Tên Mới', phone='0912345678'", "HTTP 200, thông tin được cập nhật", prio="Cao")
def _(t):
    uid, e = mk_user("customer")
    s = login(e)
    r = call(s, "PUT", "/api/me", json={"full_name": "Tên Mới", "phone": "0912345678"})
    t.code(r, 200, "HTTP")
    t.eq(r.json()["full_name"], "Tên Mới", "full_name")
    t.eq(r.json()["phone"], "0912345678", "phone")


@case("AUTH", "Hồ sơ cá nhân", "Không đổi được email/role qua PUT /api/me",
      "1. PUT /api/me kèm email và role=admin", "email=hack@qa.vn, role=admin", "HTTP 200 nhưng email và role không đổi", prio="Cao", kind="Bảo mật")
def _(t):
    uid, e = mk_user("customer")
    s = login(e)
    r = call(s, "PUT", "/api/me", json={"full_name": "A", "phone": "0912345678", "email": "hack@qa.vn", "role": "admin"})
    t.code(r, 200, "HTTP")
    t.eq(r.json()["role"], "customer", "role")
    t.eq(r.json()["email"], e, "email")


@case("AUTH", "Hồ sơ cá nhân", "SĐT hợp lệ có dấu cách/gạch nối được chuẩn hóa",
      "1. PUT /api/me phone='0912 345-678'", "phone='0912 345-678'", "HTTP 200, phone lưu '0912345678'")
def _(t):
    uid, e = mk_user("customer")
    r = call(login(e), "PUT", "/api/me", json={"full_name": "A", "phone": "0912 345-678"})
    t.code(r, 200, "HTTP")
    t.eq(r.json()["phone"], "0912345678", "phone")


@case("AUTH", "Hồ sơ cá nhân", "SĐT quá ngắn (8 chữ số)",
      "1. PUT /api/me phone='12345678'", "phone=12345678", "HTTP 400 (9-11 chữ số)")
def _(t):
    uid, e = mk_user("customer")
    t.code(call(login(e), "PUT", "/api/me", json={"full_name": "A", "phone": "12345678"}), 400, "HTTP")


@case("AUTH", "Hồ sơ cá nhân", "SĐT chứa chữ cái",
      "1. PUT /api/me phone='09123abc78'", "phone=09123abc78", "HTTP 400")
def _(t):
    uid, e = mk_user("customer")
    t.code(call(login(e), "PUT", "/api/me", json={"full_name": "A", "phone": "09123abc78"}), 400, "HTTP")


@case("AUTH", "Hồ sơ cá nhân", "Họ tên rỗng",
      "1. PUT /api/me full_name=''", "full_name=''", "HTTP 400")
def _(t):
    uid, e = mk_user("customer")
    t.code(call(login(e), "PUT", "/api/me", json={"full_name": "  ", "phone": "0912345678"}), 400, "HTTP")


@case("AUTH", "Hồ sơ cá nhân", "Họ tên 101 ký tự (vượt giới hạn 100)",
      "1. PUT /api/me full_name = 101 ký tự", "101 ký tự 'a'", "HTTP 400")
def _(t):
    uid, e = mk_user("customer")
    t.code(call(login(e), "PUT", "/api/me", json={"full_name": "a" * 101, "phone": "0912345678"}), 400, "HTTP")


@case("AUTH", "Hồ sơ cá nhân", "PUT /api/me khi chưa đăng nhập",
      "1. PUT /api/me không cookie", "-", "HTTP 401")
def _(t):
    t.code(call(guest(), "PUT", "/api/me", json={"full_name": "A", "phone": "0912345678"}), 401, "HTTP")


# ============================================================ OTP: đăng ký khách có xác nhận email
def _signup(s, email, **over):
    body = {"full_name": "Khách OTP", "phone": "0912345678", "email": email, "password": PW}
    body.update(over)
    return call(s, "POST", "/api/customer/signup", json=body)


@case("OTP", "Đăng ký khách", "Gửi mã xác nhận khi đăng ký hợp lệ",
      "1. POST /api/customer/signup (họ tên, SĐT, email, mật khẩu)\n2. Đọc mã 6 số từ log gửi mail (MAIL_CONSOLE=1)", "email mới",
      "HTTP 200 với thông báo đã gửi mã; mã gồm 6 chữ số; chưa tạo user trong bảng users", prio="Cao")
def _(t):
    e = uniq("kh")
    pos = log_size()
    r = _signup(guest(), e)
    t.code(r, 200, "HTTP")
    code = mail_code(e, pos)
    t.ok(code and len(code) == 6, "nhận được mã 6 số", code)
    t.eq(dbone("SELECT COUNT(*) FROM users WHERE email=?", e), 0, "số user (chưa xác nhận)")
    t.eq(dbone("SELECT COUNT(*) FROM pending_signups WHERE email=?", e), 1, "bản ghi chờ xác nhận")


@case("OTP", "Đăng ký khách", "Email sai định dạng",
      "1. POST /api/customer/signup email='abc@'", "email=abc@", "HTTP 400")
def _(t):
    t.code(_signup(guest(), "abc@"), 400, "HTTP")


@case("OTP", "Đăng ký khách", "Mật khẩu dưới 8 ký tự",
      "1. POST /api/customer/signup password='Ab1'", "password=Ab1", "HTTP 400")
def _(t):
    t.code(_signup(guest(), uniq("kh"), password="Ab1"), 400, "HTTP")


@case("OTP", "Đăng ký khách", "Số điện thoại không hợp lệ",
      "1. POST /api/customer/signup phone='abc'", "phone=abc", "HTTP 400")
def _(t):
    t.code(_signup(guest(), uniq("kh"), phone="abc"), 400, "HTTP")


@case("OTP", "Đăng ký khách", "Họ tên rỗng",
      "1. POST /api/customer/signup full_name=''", "full_name=''", "HTTP 400")
def _(t):
    t.code(_signup(guest(), uniq("kh"), full_name=""), 400, "HTTP")


@case("OTP", "Đăng ký khách", "Email đã có tài khoản: trả thông báo chung, không gửi mã (chống dò email)",
      "1. POST /api/customer/signup với email cust@qa.vn đã tồn tại", "email=cust@qa.vn",
      "HTTP 200 cùng thông báo như thường; không có mã gửi đi", kind="Bảo mật", prio="Cao")
def _(t):
    pos = log_size()
    r = _signup(guest(), S.custEmail)
    t.code(r, 200, "HTTP")
    t.ok("message" in r.json(), "có message chung")
    t.ok(mail_code(S.custEmail, pos) is None, "không gửi mã tới email đã có tài khoản")


@case("OTP", "Gửi lại mã", "Gửi lại mã trong vòng 60 giây bị chặn",
      "1. Đăng ký (nhận mã)\n2. POST /api/customer/resend ngay lập tức", "email mới", "HTTP 429 'Vui lòng đợi ... giây'", prio="Cao")
def _(t):
    e = uniq("kh")
    _signup(guest(), e)
    r = call(guest(), "POST", "/api/customer/resend", json={"email": e})
    t.code(r, 429, "HTTP")
    t.has(r.json()["error"], "đợi", "thông báo")


@case("OTP", "Gửi lại mã", "Gửi lại mã sau 60 giây: mã cũ vô hiệu, mã mới dùng được",
      "1. Đăng ký, lấy mã cũ\n2. Lùi last_sent_at 100 giây\n3. POST /api/customer/resend, lấy mã mới\n4. Xác nhận bằng mã cũ rồi mã mới",
      "email mới", "Mã cũ HTTP 400; mã mới HTTP 201", prio="Cao")
def _(t):
    e = uniq("kh")
    p0 = log_size()
    _signup(guest(), e)
    old = mail_code(e, p0)
    dbx("UPDATE pending_signups SET last_sent_at = last_sent_at - 100 WHERE email=?", e)
    p1 = log_size()
    t.code(call(guest(), "POST", "/api/customer/resend", json={"email": e}), 200, "resend")
    new = mail_code(e, p1)
    t.ok(new and new != old, "có mã mới khác mã cũ")
    r_old = call(guest(), "POST", "/api/customer/verify", json={"email": e, "code": old})
    t.code(r_old, 400, "xác nhận bằng mã cũ")
    t.code(call(guest(), "POST", "/api/customer/verify", json={"email": e, "code": new}), 201, "xác nhận bằng mã mới")


@case("OTP", "Gửi lại mã", "Giới hạn 5 lần gửi mã mỗi giờ",
      "1. Đăng ký\n2. Đặt sent_in_window=5, last_sent_at lùi 120 giây\n3. POST /api/customer/resend", "email mới",
      "HTTP 429 'Đã gửi quá nhiều mã ... 1 giờ'")
def _(t):
    e = uniq("kh")
    _signup(guest(), e)
    dbx("UPDATE pending_signups SET sent_in_window=5, last_sent_at = last_sent_at - 120 WHERE email=?", e)
    r = call(guest(), "POST", "/api/customer/resend", json={"email": e})
    t.code(r, 429, "HTTP")
    t.has(r.json()["error"], "quá nhiều", "thông báo")


@case("OTP", "Gửi lại mã", "Gửi lại mã cho email chưa đăng ký: thông báo chung",
      "1. POST /api/customer/resend email chưa có yêu cầu đăng ký", "email=chuadk@qa.vn", "HTTP 200 thông báo chung (không lộ thông tin)", kind="Bảo mật")
def _(t):
    t.code(call(guest(), "POST", "/api/customer/resend", json={"email": "chuadk@qa.vn"}), 200, "HTTP")


@case("OTP", "Xác nhận email", "Xác nhận đúng mã tạo tài khoản khách và đăng nhập luôn",
      "1. Đăng ký, lấy mã\n2. POST /api/customer/verify\n3. GET /api/me\n4. Đăng nhập lại bằng mật khẩu", "email mới",
      "HTTP 201, role=customer, có phiên đăng nhập, user tồn tại trong DB, bản ghi chờ bị xóa", prio="Cao")
def _(t):
    e = uniq("kh")
    s = guest()
    p = log_size()
    _signup(s, e)
    code = mail_code(e, p)
    r = call(s, "POST", "/api/customer/verify", json={"email": e, "code": code})
    t.code(r, 201, "HTTP verify")
    t.eq(r.json()["role"], "customer", "role")
    t.code(call(s, "GET", "/api/me"), 200, "GET /api/me")
    t.eq(dbone("SELECT COUNT(*) FROM pending_signups WHERE email=?", e), 0, "bản ghi chờ còn lại")
    t.code(call(guest(), "POST", "/api/login", json={"email": e, "password": PW}), 200, "đăng nhập lại")


@case("OTP", "Xác nhận email", "Nhập sai mã xác nhận",
      "1. Đăng ký\n2. POST /api/customer/verify mã sai", "code=000000 (khác mã thật)", "HTTP 400 'Mã xác nhận không đúng hoặc đã hết hạn.'", prio="Cao")
def _(t):
    e = uniq("kh")
    p = log_size()
    _signup(guest(), e)
    real = mail_code(e, p)
    wrong = "000000" if real != "000000" else "111111"
    r = call(guest(), "POST", "/api/customer/verify", json={"email": e, "code": wrong})
    t.code(r, 400, "HTTP")


@case("OTP", "Xác nhận email", "Mã không đủ 6 chữ số / chứa chữ",
      "1. POST /api/customer/verify code='12ab56' và '12345'", "code=12ab56; 12345", "Cả hai trả HTTP 400")
def _(t):
    e = uniq("kh")
    _signup(guest(), e)
    for c in ("12ab56", "12345"):
        t.code(call(guest(), "POST", "/api/customer/verify", json={"email": e, "code": c}), 400, f"code={c}")


@case("OTP", "Xác nhận email", "Mã hết hạn sau 10 phút",
      "1. Đăng ký\n2. Đặt expires_at về quá khứ\n3. Xác nhận bằng mã đúng", "email mới", "HTTP 400 'Mã đã hết hạn'", prio="Cao")
def _(t):
    e = uniq("kh")
    p = log_size()
    _signup(guest(), e)
    code = mail_code(e, p)
    dbx("UPDATE pending_signups SET expires_at = 1 WHERE email=?", e)
    r = call(guest(), "POST", "/api/customer/verify", json={"email": e, "code": code})
    t.code(r, 400, "HTTP")
    t.has(r.json()["error"], "hết hạn", "thông báo")


@case("OTP", "Xác nhận email", "Nhập sai 5 lần thì khóa, dù lần sau nhập đúng",
      "1. Đăng ký\n2. Nhập sai mã 5 lần\n3. Nhập mã ĐÚNG", "email mới", "5 lần sai HTTP 400; lần đúng HTTP 429 (phải xin mã mới)", prio="Cao", kind="Bảo mật")
def _(t):
    e = uniq("kh")
    p = log_size()
    _signup(guest(), e)
    real = mail_code(e, p)
    wrong = "000000" if real != "000000" else "111111"
    codes = [call(guest(), "POST", "/api/customer/verify", json={"email": e, "code": wrong}).status_code for _ in range(5)]
    t.eq(codes, [400] * 5, "5 lần sai")
    t.code(call(guest(), "POST", "/api/customer/verify", json={"email": e, "code": real}), 429, "nhập đúng sau khi bị khóa")


@case("OTP", "Xác nhận email", "Xác nhận khi chưa có yêu cầu đăng ký",
      "1. POST /api/customer/verify với email chưa đăng ký", "email=khongco2@qa.vn", "HTTP 400 (thông báo chung)")
def _(t):
    t.code(call(guest(), "POST", "/api/customer/verify", json={"email": "khongco2@qa.vn", "code": "123456"}), 400, "HTTP")


@case("OTP", "Xác nhận email", "Dùng lại mã đã xác nhận",
      "1. Đăng ký + xác nhận thành công\n2. Xác nhận lần nữa cùng mã", "email mới", "Lần hai HTTP 400 (mã chỉ dùng một lần)", kind="Bảo mật")
def _(t):
    e = uniq("kh")
    p = log_size()
    _signup(guest(), e)
    code = mail_code(e, p)
    t.code(call(guest(), "POST", "/api/customer/verify", json={"email": e, "code": code}), 201, "lần 1")
    t.code(call(guest(), "POST", "/api/customer/verify", json={"email": e, "code": code}), 400, "lần 2")


# ============================================================ SETUP: init_db & mailer
def _init_db_copy(env_extra):
    d = os.path.join(WORK, "copy_" + os.urandom(3).hex())
    shutil.copytree(ROOT, d, ignore=shutil.ignore_patterns("tests", "__pycache__", "*.db", "uploads"))
    env = dict(os.environ, **env_extra)
    env.pop("QO_DB", None)
    p = subprocess.run([sys.executable, "init_db.py"], cwd=d, env=env, capture_output=True, text=True)
    return d, p


@case("SETUP", "init_db.py", "Tạo tài khoản admin khi có ADMIN_EMAIL / ADMIN_PASSWORD",
      "1. Chạy python init_db.py với ADMIN_EMAIL=admin@x.vn, ADMIN_PASSWORD=matkhau-manh", "ADMIN_EMAIL=admin@x.vn",
      "Thoát mã 0, in 'Tạo database thành công', bảng users có 1 admin", prio="Cao", pre="Bản sao mã nguồn trong thư mục tạm, chưa có database.db", kind="Cấu hình")
def _(t):
    d, p = _init_db_copy({"ADMIN_EMAIL": "admin@x.vn", "ADMIN_PASSWORD": "matkhau-manh"})
    t.eq(p.returncode, 0, "exit code")
    c = sqlite3.connect(os.path.join(d, "database.db"))
    t.eq(c.execute("SELECT role FROM users WHERE email='admin@x.vn'").fetchone()[0], "admin", "role của tài khoản")


@case("SETUP", "init_db.py", "Mật khẩu admin dưới 8 ký tự bị từ chối (NFR-10)",
      "1. Chạy init_db.py với ADMIN_PASSWORD=abc123", "ADMIN_PASSWORD=abc123", "Thoát với mã khác 0, thông báo 'ít nhất 8 ký tự', không tạo admin", kind="Cấu hình",
      pre="Bản sao mã nguồn trong thư mục tạm")
def _(t):
    d, p = _init_db_copy({"ADMIN_EMAIL": "a@x.vn", "ADMIN_PASSWORD": "abc123"})
    t.ne(p.returncode, 0, "exit code")
    t.has(p.stderr + p.stdout, "ít nhất 8", "thông báo")


@case("SETUP", "init_db.py", "Chạy init_db.py không có biến admin",
      "1. Chạy init_db.py không đặt ADMIN_EMAIL", "-", "Thoát mã 0, in 'Chưa tạo admin', DB vẫn được tạo", kind="Cấu hình", pre="Bản sao mã nguồn trong thư mục tạm")
def _(t):
    d, p = _init_db_copy({"ADMIN_EMAIL": "", "ADMIN_PASSWORD": ""})
    t.eq(p.returncode, 0, "exit code")
    t.has(p.stdout, "Chưa tạo admin", "thông báo")


@case("SETUP", "init_db.py", "Chạy lại init_db.py an toàn (không tạo admin trùng)",
      "1. Chạy init_db.py hai lần với cùng ADMIN_EMAIL", "ADMIN_EMAIL=admin@x.vn", "Lần hai báo 'Email này đã có tài khoản, bỏ qua', số admin vẫn là 1", kind="Cấu hình",
      pre="Bản sao mã nguồn trong thư mục tạm")
def _(t):
    d, p = _init_db_copy({"ADMIN_EMAIL": "admin@x.vn", "ADMIN_PASSWORD": "matkhau-manh"})
    env = dict(os.environ, ADMIN_EMAIL="admin@x.vn", ADMIN_PASSWORD="matkhau-manh")
    p2 = subprocess.run([sys.executable, "init_db.py"], cwd=d, env=env, capture_output=True, text=True)
    t.eq(p2.returncode, 0, "exit code lần 2")
    t.has(p2.stdout, "bỏ qua", "thông báo lần 2")
    c = sqlite3.connect(os.path.join(d, "database.db"))
    t.eq(c.execute("SELECT COUNT(*) FROM users WHERE email='admin@x.vn'").fetchone()[0], 1, "số tài khoản")


def _mailer(code_snippet, env_extra=None):
    env = dict(os.environ, MAIL_CONSOLE="0", MAIL_API_KEY="", MAIL_FROM="", BREVO_API_KEY="", BREVO_SENDER_EMAIL="")
    env.update(env_extra or {})
    p = subprocess.run([sys.executable, "-c", "import mailer\n" + code_snippet], cwd=ROOT, env=env, capture_output=True, text=True)
    return p.stdout.strip()


@case("SETUP", "mailer.py", "Chưa cấu hình MAIL_API_KEY/MAIL_FROM thì báo lỗi cấu hình",
      "1. Gọi mailer.send_code('a@b.vn','123456') khi chưa có cấu hình", "MAIL_CONSOLE=0, không có key", "Ném MailError 'MAIL_NOT_CONFIGURED'", kind="Cấu hình")
def _(t):
    out = _mailer("try:\n    mailer.send_code('a@b.vn','123456')\nexcept mailer.MailError as e:\n    print(e.diagnostic)")
    t.eq(out, "MAIL_NOT_CONFIGURED", "diagnostic")


@case("SETUP", "mailer.py", "Email người nhận sai định dạng bị từ chối",
      "1. Gọi mailer.send_code('abc','123456')", "to='abc'", "Ném MailError MAIL_TO_INVALID", kind="Cấu hình")
def _(t):
    out = _mailer("try:\n    mailer.send_code('abc','123456')\nexcept mailer.MailError as e:\n    print(e.diagnostic)")
    t.eq(out, "MAIL_TO_INVALID", "diagnostic")


@case("SETUP", "mailer.py", "Mã OTP không phải 6 chữ số bị từ chối",
      "1. Gọi mailer.send_code('a@b.vn','12ab')", "code='12ab'", "Ném MailError MAIL_CODE_INVALID", kind="Cấu hình")
def _(t):
    out = _mailer("try:\n    mailer.send_code('a@b.vn','12ab')\nexcept mailer.MailError as e:\n    print(e.diagnostic)")
    t.eq(out, "MAIL_CODE_INVALID", "diagnostic")


@case("SETUP", "mailer.py", "Chế độ MAIL_CONSOLE=1 in mã ra console, không gọi Brevo",
      "1. Đặt MAIL_CONSOLE=1\n2. Gọi mailer.send_code('a@b.vn','123456')", "MAIL_CONSOLE=1", "In dòng chứa mã 123456, không lỗi", kind="Cấu hình")
def _(t):
    out = _mailer("mailer.send_code('a@b.vn','123456')", {"MAIL_CONSOLE": "1"})
    t.has(out, "123456", "console")
