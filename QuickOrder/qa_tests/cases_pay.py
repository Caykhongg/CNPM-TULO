"""PR #68 - FR-27 thanh toán chuyển khoản: cấu hình ngân hàng, phiếu chờ, xác nhận thủ công, đối soát tự động (xAPI giả lập)."""
import json
import re
import threading
from fw import *

ACB = "970416"


class Ctx:
    pass


def pay_setup(mode="MANUAL"):
    """Chủ quán mới + quán đã duyệt + bàn + món 10.000đ + cấu hình ngân hàng qua API thật."""
    c = Ctx()
    c.uid, c.email = mk_user("owner")
    c.sid = mk_shop(c.uid, "APPROVED", "Quán CK " + os.urandom(2).hex())
    c.tb, c.tok = mk_table(c.sid, "1")
    c.d = mk_dish(c.sid, "Món CK", 10000)
    c.acct = "9" + "".join(str(os.urandom(1)[0] % 10) for _ in range(9))
    c.s = login(c.email)
    body = {"bank_bin": ACB, "account_number": c.acct, "account_name": "QUAN QA", "mode": mode}
    if mode == "AUTO":
        c.token = "tok" + os.urandom(6).hex()
        body["credential"] = c.token
    r = call(c.s, "PUT", f"/api/shops/{c.sid}/payment-config", json=body)
    assert r.status_code == 200, f"cấu hình ngân hàng lỗi {r.status_code} {r.text}"
    return c


def bank_write(acct, txs=None, fail=False):
    d = {"__fail__": True} if fail else {"status": "success", "transactions": txs or []}
    json.dump(d, open(os.path.join(BANKDIR, f"{acct}.json"), "w"))


def bank_add(acct, code, amount, tid=None, typ="IN", desc=None):
    p = os.path.join(BANKDIR, f"{acct}.json")
    d = json.load(open(p)) if os.path.exists(p) else {"status": "success", "transactions": []}
    d["transactions"].append({"transactionID": tid or "FT" + os.urandom(5).hex(), "amount": amount, "type": typ,
                              "description": desc or f"Khach chuyen khoan {code}"})
    json.dump(d, open(p, "w"))


def checkout(c, qty=1, s=None, **extra):
    r = place(s, shop=c.sid, table=c.tb, items=[{"dish_id": c.d, "quantity": qty}], payment_method="TRANSFER", **extra)
    assert r.status_code == 201, f"tạo phiếu lỗi {r.status_code} {r.text}"
    return r.json()


def get_pay(pid, tok):
    return call(guest(), "GET", f"/api/payments/{pid}", params={"token": tok})


def check_pay(pid, tok, s=None):
    return call(s or guest(), "POST", f"/api/payments/{pid}/check", json={"token": tok})


def wait_state(pid, tok, want, timeout=20):
    end = time.time() + timeout
    st = None
    while time.time() < end:
        check_pay(pid, tok)
        st = get_pay(pid, tok).json()["state"]
        if st == want:
            return st
        time.sleep(1)
    return st


def confirm(c, pid, tid="FT" + "12345", who=None):
    return call(who or c.s, "POST", f"/api/shops/{c.sid}/payment-checkouts/{pid}/confirm", json={"transaction_id": tid})


def tid():
    return "FT" + os.urandom(6).hex().upper()


# ============================================================ PAYCFG: cấu hình ngân hàng của quán
@case("PAYCFG", "Danh mục ngân hàng", "Danh mục ngân hàng công khai, mỗi ngân hàng có mã BIN, mã và tên",
      "1. GET /api/payment-banks (không đăng nhập)", "-", "HTTP 200; có ACB (BIN 970416); mỗi mục có bin, code, name", kind="API")
def _(t):
    r = call(guest(), "GET", "/api/payment-banks")
    t.code(r, 200, "HTTP")
    banks = r.json()["banks"]
    t.ok(len(banks) >= 40, "số ngân hàng", len(banks))
    t.ok(any(b["bin"] == ACB and b["code"] == "ACB" for b in banks), "có ACB")
    t.ok(all({"bin", "code", "name"} <= set(b) for b in banks), "đủ trường bin/code/name")


@case("PAYCFG", "Cấu hình ngân hàng", "Chủ quán lưu thông tin ngân hàng ở chế độ thủ công",
      "1. Chủ quán PUT /api/shops/{id}/payment-config {bank_bin, account_number, account_name, mode:MANUAL}", "ACB, 1234567890, QUAN QA",
      "HTTP 200, mode=MANUAL, ready=false; thông tin lưu vào quán", prio="Cao", pre="Chủ quán mới có 1 quán đã duyệt")
def _(t):
    c = pay_setup("MANUAL")
    r = call(c.s, "GET", f"/api/shops/{c.sid}/payment-config")
    t.code(r, 200, "HTTP")
    t.eq((r.json()["mode"], r.json()["ready"], r.json()["bank_bin"], r.json()["account_number"]), ("MANUAL", False, ACB, c.acct), "(mode, ready, bin, số TK)")


@case("PAYCFG", "Cấu hình ngân hàng", "Từ chối ngân hàng không có trong danh mục, số tài khoản và tên chủ TK sai",
      "1. bank_bin='123456' (không có)\n2. account_number='123' (ngắn)\n3. account_name='A' (1 ký tự)", "-", "Cả ba HTTP 400, cấu hình không đổi", prio="Cao")
def _(t):
    c = pay_setup()
    base = {"bank_bin": ACB, "account_number": c.acct, "account_name": "QUAN QA", "mode": "MANUAL"}
    for k, v in (("bank_bin", "123456"), ("account_number", "123"), ("account_name", "A")):
        t.code(call(c.s, "PUT", f"/api/shops/{c.sid}/payment-config", json={**base, k: v}), 400, f"{k}={v!r}")
    t.eq(dbone("SELECT bank_account_number FROM shops WHERE id=?", c.sid), c.acct, "số TK trong DB")


@case("PAYCFG", "Cấu hình ngân hàng", "Chỉ chủ quán đúng quán được cấu hình: chủ khác 403, khách 403, chưa đăng nhập 401",
      "1. Chủ B, khách, guest cùng PUT payment-config của quán A", "-", "403; 403; 401", prio="Cao", kind="Bảo mật")
def _(t):
    c = pay_setup()
    b = {"bank_bin": ACB, "account_number": "1234567890", "account_name": "HACK", "mode": "MANUAL"}
    t.code(call(role("ownerB"), "PUT", f"/api/shops/{c.sid}/payment-config", json=b), 403, "chủ quán khác")
    t.code(call(role("cust"), "PUT", f"/api/shops/{c.sid}/payment-config", json=b), 403, "khách")
    t.code(call(guest(), "PUT", f"/api/shops/{c.sid}/payment-config", json=b), 401, "chưa đăng nhập")
    t.eq(dbone("SELECT bank_account_number FROM shops WHERE id=?", c.sid), c.acct, "số TK không bị đổi")


@case("PAYCFG", "Cấu hình ngân hàng", "Bật chế độ tự động mà không nhập token/URL",
      "1. PUT payment-config mode=AUTO, không credential", "-", "HTTP 400 'Nhập token hoặc URL API...'")
def _(t):
    c = pay_setup()
    r = call(c.s, "PUT", f"/api/shops/{c.sid}/payment-config", json={"bank_bin": ACB, "account_number": "5555555555", "account_name": "QUAN QA", "mode": "AUTO"})
    t.code(r, 400, "HTTP")
    t.has(r.json()["error"], "token", "thông báo")


@case("PAYCFG", "Cấu hình ngân hàng", "Chặn URL xAPI không phải https://id.xapi.vn (chống gửi token tới máy chủ lạ - SSRF)",
      "1. credential = 'https://evil.example.com/historyapiacb/abc'\n2. credential = 'http://id.xapi.vn/historyapiacb/abc'\n3. URL có query", "-", "Cả ba HTTP 400, không lưu kết nối", prio="Cao", kind="Bảo mật")
def _(t):
    c = pay_setup()
    for cred in ("https://evil.example.com/historyapiacb/abc", "http://id.xapi.vn/historyapiacb/abc", "https://id.xapi.vn/historyapiacb/abc?x=1"):
        r = call(c.s, "PUT", f"/api/shops/{c.sid}/payment-config", json={"bank_bin": ACB, "account_number": c.acct, "account_name": "QUAN QA", "mode": "AUTO", "credential": cred})
        t.code(r, 400, cred[:40])
    t.eq(dbone("SELECT COUNT(*) FROM payment_connections WHERE shop_id=?", c.sid), 0, "số kết nối đã lưu")


@case("PAYCFG", "Cấu hình ngân hàng", "Bật chế độ tự động hợp lệ: token được mã hóa, không trả lại cho trình duyệt",
      "1. PUT payment-config mode=AUTO + token hợp lệ\n2. GET payment-config\n3. Đọc DB bảng payment_connections", "token 'tok...'",
      "HTTP 200 mode=AUTO ready=true; phản hồi không chứa token; DB lưu credentials_enc dạng mã hóa (không chứa token gốc)", prio="Cao", kind="Bảo mật")
def _(t):
    c = pay_setup("AUTO")
    r = call(c.s, "GET", f"/api/shops/{c.sid}/payment-config")
    t.eq((r.json()["mode"], r.json()["ready"]), ("AUTO", True), "(mode, ready)")
    t.ok(c.token not in r.text, "phản hồi không chứa token")
    enc = dbone("SELECT credentials_enc FROM payment_connections WHERE shop_id=?", c.sid)
    t.ok(enc and c.token not in enc and "id.xapi.vn" not in enc, "token được mã hóa trong DB")


@case("PAYCFG", "Cấu hình ngân hàng", "Bật tự động nhưng xAPI báo lỗi: không ghi đè cấu hình đang chạy",
      "1. Quán đang MANUAL\n2. Giả lập xAPI lỗi\n3. PUT mode=AUTO với token", "-", "HTTP 400; cấu hình vẫn MANUAL", prio="Cao")
def _(t):
    c = pay_setup("MANUAL")
    bank_write(c.acct, fail=True)
    r = call(c.s, "PUT", f"/api/shops/{c.sid}/payment-config", json={"bank_bin": ACB, "account_number": c.acct, "account_name": "QUAN QA", "mode": "AUTO", "credential": "tok" + os.urandom(4).hex()})
    t.code(r, 400, "HTTP")
    t.eq(dbone("SELECT mode FROM shop_payment_settings WHERE shop_id=?", c.sid), "MANUAL", "mode trong DB")


@case("PAYCFG", "Cấu hình ngân hàng", "Nút 'Kiểm tra kết nối': chế độ thủ công 409, chế độ tự động đọc được lịch sử",
      "1. POST payment-config/test khi MANUAL\n2. Đổi sang AUTO rồi test lại", "-", "MANUAL: 409; AUTO: 200, ok=true, transaction_count", prio="Cao")
def _(t):
    m = pay_setup("MANUAL")
    t.code(call(m.s, "POST", f"/api/shops/{m.sid}/payment-config/test"), 409, "thủ công")
    a = pay_setup("AUTO")
    bank_add(a.acct, "QOAAAAAAAAAAAAAAAA", 1000)
    r = call(a.s, "POST", f"/api/shops/{a.sid}/payment-config/test")
    t.code(r, 200, "tự động")
    t.eq(r.json()["transaction_count"], 1, "transaction_count")


@case("PAYCFG", "Cấu hình ngân hàng", "Đổi thông tin ngân hàng qua API quán chung thì quay về chế độ thủ công",
      "1. Quán đang AUTO\n2. PUT /api/shops/{id} đổi bank_account_number", "-", "shop_payment_settings.mode = MANUAL (tránh dùng nhầm kết nối cũ cho tài khoản mới)", kind="Bảo mật")
def _(t):
    c = pay_setup("AUTO")
    r = call(c.s, "PUT", f"/api/shops/{c.sid}", json={"bank_account_number": "8888888888"})
    t.code(r, 200, "HTTP")
    t.eq(dbone("SELECT mode FROM shop_payment_settings WHERE shop_id=?", c.sid), "MANUAL", "mode trong DB")


@case("PAYCFG", "Cấu hình ngân hàng", "Kiểm tra định dạng mã BIN và số tài khoản khi sửa quán qua API chung",
      "1. PUT /api/shops/{id} bank_bin='12AB'\n2. bank_account_number='12 345'", "-", "Cả hai HTTP 400 'Mã BIN ngân hàng gồm 6 số...'")
def _(t):
    c = pay_setup()
    t.code(call(c.s, "PUT", f"/api/shops/{c.sid}", json={"bank_bin": "12AB"}), 400, "bank_bin")
    t.code(call(c.s, "PUT", f"/api/shops/{c.sid}", json={"bank_account_number": "12 345"}), 400, "số tài khoản có dấu cách")


# ============================================================ PAY: tạo phiếu & xác nhận
@case("PAY", "Tạo phiếu chuyển khoản", "Chọn chuyển khoản: tạo phiếu với mã QO..., mã VietQR, hạn 15 phút; chưa có đơn",
      "1. Khách đặt 2 x món 10.000đ, payment_method=TRANSFER", "qty=2", "HTTP 201, kind=PAYMENT_CHECKOUT, state=WAITING, amount=20000, transfer_code dạng QO+16 ký tự hex, qr_url vietqr đúng số tiền và nội dung, hết hạn sau 900 giây, chưa tạo đơn",
      prio="Cao", pre="Quán đã cấu hình ngân hàng (thủ công)")
def _(t):
    c = pay_setup()
    n = dbone("SELECT COUNT(*) FROM orders WHERE shop_id=?", c.sid)
    j = checkout(c, 2)
    t.eq((j["kind"], j["state"], j["amount"]), ("PAYMENT_CHECKOUT", "WAITING", 20000), "(kind, state, amount)")
    t.ok(re.fullmatch(r"QO[0-9A-F]{16}", j["transfer_code"]), "mã chuyển khoản", j["transfer_code"])
    t.has(j["qr_url"], f"{ACB}-{c.acct}", "QR chứa tài khoản nhận")
    t.has(j["qr_url"], "amount=20000", "QR chứa số tiền")
    t.has(j["qr_url"], j["transfer_code"], "QR chứa nội dung chuyển khoản")
    t.eq(j["expires_at"] - j["created_at"], 900, "thời hạn (giây)")
    t.eq(dbone("SELECT COUNT(*) FROM orders WHERE shop_id=?", c.sid), n, "số đơn của quán")


@case("PAY", "Tạo phiếu chuyển khoản", "Số tiền do máy chủ tính, bỏ qua số tiền client gửi (chống sửa giá)",
      "1. POST /api/orders TRANSFER kèm total_amount=1", "total_amount=1", "amount = 10000 (giá thật)", prio="Cao", kind="Bảo mật")
def _(t):
    c = pay_setup()
    j = checkout(c, 1, total_amount=1, amount=1)
    t.eq(j["amount"], 10000, "amount")


@case("PAY", "Tạo phiếu chuyển khoản", "Quán chưa cấu hình ngân hàng thì không cho chọn chuyển khoản",
      "1. Quán không có thông tin ngân hàng\n2. POST /api/orders TRANSFER", "-", "HTTP 409 'Hãy chọn ngân hàng...'; không tạo phiếu hay đơn", prio="Cao")
def _(t):
    sid = mk_shop(S.ownerB, "APPROVED", "Quán chưa có NH")
    tb, _tok = mk_table(sid)
    d = mk_dish(sid)
    r = place(shop=sid, table=tb, items=[{"dish_id": d, "quantity": 1}], payment_method="TRANSFER")
    t.code(r, 409, "HTTP")
    t.eq(dbone("SELECT COUNT(*) FROM payment_checkouts WHERE shop_id=?", sid), 0, "số phiếu")
    t.eq(dbone("SELECT COUNT(*) FROM orders WHERE shop_id=?", sid), 0, "số đơn")


@case("PAY", "Tạo phiếu chuyển khoản", "Đơn 0đ sau giảm giá không cần chuyển khoản: tạo đơn ngay, đã thanh toán",
      "1. Mã giảm 100%\n2. Đặt TRANSFER", "coupon 100%", "HTTP 201 là đơn thường (không phải phiếu), payment_status=PAID, total=0", kind="API")
def _(t):
    c = pay_setup()
    code = "FREE" + os.urandom(2).hex().upper()
    call(c.s, "POST", "/api/coupons", json={"shop_id": c.sid, "code": code, "discount_type": "PERCENT", "discount_value": 100})
    r = place(shop=c.sid, table=c.tb, items=[{"dish_id": c.d, "quantity": 1}], payment_method="TRANSFER", coupon_code=code)
    t.code(r, 201, "HTTP")
    t.ok(r.json().get("kind") != "PAYMENT_CHECKOUT", "không tạo phiếu chờ")
    t.eq((r.json()["total_amount"], r.json()["payment_status"]), (0, "PAID"), "(total, payment_status)")


@case("PAY", "Tạo phiếu chuyển khoản", "Mã giảm giá được giữ chỗ khi tạo phiếu và trả lại khi phiếu hết hạn",
      "1. Mã max_uses=1\n2. Tạo phiếu dùng mã (used_count=1)\n3. Cho phiếu hết hạn rồi tải phiếu", "-", "Sau khi hết hạn: state=EXPIRED, used_count về 0", prio="Cao")
def _(t):
    c = pay_setup()
    code = "HOLD" + os.urandom(2).hex().upper()
    cp = call(c.s, "POST", "/api/coupons", json={"shop_id": c.sid, "code": code, "discount_type": "AMOUNT", "discount_value": 1000, "max_uses": 1}).json()
    j = checkout(c, 1, coupon_code=code)
    t.eq(dbone("SELECT used_count FROM coupons WHERE id=?", cp["id"]), 1, "used_count khi giữ chỗ")
    t.eq(j["amount"], 9000, "amount sau giảm")
    dbx("UPDATE payment_checkouts SET expires_at=1 WHERE id=?", j["id"])
    t.eq(get_pay(j["id"], j["access_token"]).json()["state"], "EXPIRED", "state")
    t.eq(dbone("SELECT used_count FROM coupons WHERE id=?", cp["id"]), 0, "used_count sau hết hạn")


@case("PAY", "Tạo phiếu chuyển khoản", "Gửi lại cùng client_request_id: trả lại đúng phiếu cũ, không tạo phiếu thứ hai",
      "1. POST TRANSFER với client_request_id\n2. Gửi lại y hệt", "-", "Lần 2 HTTP 200 duplicate=true, cùng id phiếu; DB có 1 phiếu", prio="Cao")
def _(t):
    c = pay_setup()
    rid = os.urandom(16).hex()
    a = checkout(c, 1, client_request_id=rid)
    b = place(shop=c.sid, table=c.tb, items=[{"dish_id": c.d, "quantity": 1}], payment_method="TRANSFER", client_request_id=rid)
    t.code(b, 200, "lần 2")
    t.eq((b.json()["duplicate"], b.json()["id"]), (True, a["id"]), "(duplicate, id)")
    t.eq(dbone("SELECT COUNT(*) FROM payment_checkouts WHERE request_id=?", rid), 1, "số phiếu")


@case("PAY", "Xem phiếu", "Khách xem phiếu bằng mã riêng; không có mã hoặc sai mã thì 404",
      "1. GET /api/payments/{id}?token=...\n2. Không token\n3. Token sai", "-", "200; 404; 404", prio="Cao", kind="Bảo mật")
def _(t):
    c = pay_setup()
    j = checkout(c)
    t.code(get_pay(j["id"], j["access_token"]), 200, "đúng token")
    t.code(call(guest(), "GET", f"/api/payments/{j['id']}"), 404, "không token")
    t.code(get_pay(j["id"], "sai"), 404, "sai token")


@case("PAY", "Xem phiếu", "Khách đã đăng nhập xem được phiếu của mình; khách khác không xem được",
      "1. Khách 1 đặt TRANSFER khi đăng nhập\n2. Khách 1 GET phiếu (không token)\n3. Khách 2 GET", "-", "200; 404", kind="Bảo mật")
def _(t):
    c = pay_setup()
    j = checkout(c, s=role("cust"))
    t.code(call(role("cust"), "GET", f"/api/payments/{j['id']}"), 200, "khách chủ phiếu")
    t.code(call(role("cust2"), "GET", f"/api/payments/{j['id']}"), 404, "khách khác")


@case("PAY", "Xem phiếu", "Danh sách phiếu chưa thanh toán của khách đăng nhập (/api/payments/mine)",
      "1. Khách đặt TRANSFER\n2. GET /api/payments/mine\n3. Guest gọi", "-", "Có phiếu vừa tạo (WAITING); guest HTTP 401")
def _(t):
    c = pay_setup()
    uid, e = mk_user("customer")
    s = login(e)
    j = checkout(c, s=s)
    rows = call(s, "GET", "/api/payments/mine").json()
    t.ok(j["id"] in {r["id"] for r in rows}, "có phiếu vừa tạo")
    t.code(call(guest(), "GET", "/api/payments/mine"), 401, "guest")


@case("PAY", "Xác nhận thủ công", "Hàng chờ thanh toán của chủ quán: chỉ quán mình, có nút xác nhận ở chế độ thủ công",
      "1. Tạo phiếu\n2. Chủ quán GET /api/shops/{id}/payment-checkouts\n3. Chủ quán khác và guest gọi", "-", "Chủ quán thấy phiếu với can_confirm=true và tên khách; chủ khác 403; guest 401", prio="Cao")
def _(t):
    c = pay_setup()
    j = checkout(c, customer_name="Khách CK")
    rows = call(c.s, "GET", f"/api/shops/{c.sid}/payment-checkouts").json()
    row = [r for r in rows if r["id"] == j["id"]][0]
    t.eq((row["can_confirm"], row["customer_name"]), (True, "Khách CK"), "(can_confirm, customer_name)")
    t.code(call(role("ownerB"), "GET", f"/api/shops/{c.sid}/payment-checkouts"), 403, "chủ quán khác")
    t.code(call(guest(), "GET", f"/api/shops/{c.sid}/payment-checkouts"), 401, "guest")


@case("PAY", "Xác nhận thủ công", "Chủ quán xác nhận đã nhận tiền: tạo đơn đã thanh toán gửi cho bếp",
      "1. Tạo phiếu\n2. Chủ quán POST confirm kèm mã giao dịch sao kê", "transaction_id='FT...'",
      "Phiếu PAID; đơn mới status=PENDING, payment_status=PAID, payment_method=TRANSFER, payment_source=MANUAL, đúng số tiền; khách xem đơn bằng chính mã cũ; đơn hiện trong danh sách đơn của quán", prio="Cao")
def _(t):
    c = pay_setup()
    j = checkout(c, 2)
    r = confirm(c, j["id"], tid())
    t.code(r, 200, "HTTP")
    t.eq(r.json()["state"], "PAID", "state")
    oid = r.json()["order_id"]
    row = dbq("SELECT status,payment_status,payment_method,payment_source,total_amount FROM orders WHERE id=?", oid)[0]
    t.eq(tuple(row), ("PENDING", "PAID", "TRANSFER", "MANUAL", 20000), "đơn trong DB")
    t.code(call(guest(), "GET", f"/api/orders/{oid}", params={"token": j["access_token"]}), 200, "khách xem đơn bằng mã cũ")
    ids = {o["id"] for o in call(c.s, "GET", "/api/orders?limit=100").json()}
    t.ok(oid in ids, "đơn xuất hiện cho chủ quán")


@case("PAY", "Xác nhận thủ công", "Mã giao dịch sai định dạng bị từ chối",
      "1. transaction_id='ab' (2 ký tự)\n2. transaction_id='có dấu cách'", "-", "Cả hai HTTP 400, phiếu vẫn WAITING", prio="Cao")
def _(t):
    c = pay_setup()
    j = checkout(c)
    t.code(confirm(c, j["id"], "ab"), 400, "2 ký tự")
    t.code(confirm(c, j["id"], "co dau cach"), 400, "có dấu cách")
    t.eq(get_pay(j["id"], j["access_token"]).json()["state"], "WAITING", "state")


@case("PAY", "Xác nhận thủ công", "Xác nhận hai lần cùng một phiếu chỉ tạo một đơn",
      "1. Confirm lần 1\n2. Confirm lần 2 (cùng phiếu)", "-", "Cả hai HTTP 200; DB chỉ có 1 đơn cho phiếu", prio="Cao")
def _(t):
    c = pay_setup()
    j = checkout(c)
    a = confirm(c, j["id"], tid())
    b = confirm(c, j["id"], tid())
    t.code(a, 200, "lần 1")
    t.code(b, 200, "lần 2")
    t.eq(dbone("SELECT COUNT(*) FROM orders WHERE shop_id=?", c.sid), 1, "số đơn")


@case("PAY", "Xác nhận thủ công", "Một mã giao dịch ngân hàng không dùng được cho hai phiếu (chống trùng biên lai)",
      "1. Phiếu 1 xác nhận với mã X\n2. Phiếu 2 xác nhận với mã X", "-", "Phiếu 2 HTTP 409 'Mã giao dịch này đã được dùng'; không có đơn thứ hai", prio="Cao", kind="Bảo mật")
def _(t):
    c = pay_setup()
    j1, j2 = checkout(c), checkout(c)
    x = tid()
    t.code(confirm(c, j1["id"], x), 200, "phiếu 1")
    r = confirm(c, j2["id"], x)
    t.code(r, 409, "phiếu 2")
    t.eq(dbone("SELECT COUNT(*) FROM orders WHERE shop_id=?", c.sid), 1, "số đơn")


@case("PAY", "Xác nhận thủ công", "Phiếu đã hết hạn không xác nhận được và không tự gửi đơn",
      "1. Cho phiếu hết hạn\n2. Chủ quán confirm", "-", "HTTP 409; không có đơn", prio="Cao")
def _(t):
    c = pay_setup()
    j = checkout(c)
    dbx("UPDATE payment_checkouts SET expires_at=1 WHERE id=?", j["id"])
    t.code(confirm(c, j["id"], tid()), 409, "HTTP")
    t.eq(dbone("SELECT COUNT(*) FROM orders WHERE shop_id=?", c.sid), 0, "số đơn")


@case("PAY", "Xác nhận thủ công", "Chủ quán khác, khách, guest không xác nhận được; phiếu của quán khác trả 404",
      "1. Chủ B, khách, guest confirm phiếu quán A\n2. Chủ A confirm phiếu của quán khác", "-", "403; 403; 401; 404", prio="Cao", kind="Bảo mật")
def _(t):
    c, other = pay_setup(), pay_setup()
    j = checkout(c)
    t.code(confirm(c, j["id"], tid(), who=role("ownerB")), 403, "chủ quán khác")
    t.code(confirm(c, j["id"], tid(), who=role("cust")), 403, "khách")
    t.code(confirm(c, j["id"], tid(), who=guest()), 401, "guest")
    jo = checkout(other)
    t.code(call(c.s, "POST", f"/api/shops/{c.sid}/payment-checkouts/{jo['id']}/confirm", json={"transaction_id": tid()}), 404, "phiếu quán khác qua URL quán mình")
    t.eq(dbone("SELECT COUNT(*) FROM orders WHERE shop_id IN (?,?)", c.sid, other.sid), 0, "không có đơn nào được tạo")


@case("PAY", "Xác nhận thủ công", "Khi xác nhận mà quán đã bị khóa: không tạo đơn, chuyển sang 'cần đối soát' (REVIEW)",
      "1. Tạo phiếu\n2. Admin khóa quán\n3. Chủ quán confirm", "-", "Phiếu REVIEW, không có đơn, biên lai có lý do 'Quán đang đóng cửa hoặc ngừng nhận đơn'", prio="Cao")
def _(t):
    c = pay_setup()
    j = checkout(c)
    dbx("UPDATE shops SET status='LOCKED' WHERE id=?", c.sid)
    r = call(c.s, "POST", f"/api/shops/{c.sid}/payment-checkouts/{j['id']}/confirm", json={"transaction_id": tid()})
    t.eq(dbone("SELECT state FROM payment_checkouts WHERE id=?", j["id"]), "REVIEW", "state phiếu")
    t.eq(dbone("SELECT COUNT(*) FROM orders WHERE shop_id=?", c.sid), 0, "số đơn")
    t.has(dbone("SELECT review_reason FROM payment_receipts WHERE checkout_id=?", j["id"]), "ngừng nhận đơn", "lý do")


@case("PAY", "Xác nhận thủ công", "Khi xác nhận mà món đã hết: chuyển sang 'cần đối soát', không tự gửi đơn",
      "1. Tạo phiếu\n2. Đánh dấu món hết\n3. Chủ quán confirm", "-", "Phiếu REVIEW; lý do nhắc món hết; không có đơn", prio="Cao")
def _(t):
    c = pay_setup()
    j = checkout(c)
    dbx("UPDATE dishes SET is_available=0 WHERE id=?", c.d)
    confirm(c, j["id"], tid())
    t.eq(dbone("SELECT state FROM payment_checkouts WHERE id=?", j["id"]), "REVIEW", "state")
    t.has(dbone("SELECT review_reason FROM payment_receipts WHERE checkout_id=?", j["id"]), "hết món", "lý do")
    t.eq(dbone("SELECT COUNT(*) FROM orders WHERE shop_id=?", c.sid), 0, "số đơn")


@case("PAY", "Đối soát", "Chủ quán xem danh sách biên lai cần xử lý và ghi chú đã xử lý",
      "1. Tạo tình huống REVIEW\n2. GET payment-receipts\n3. PUT resolve với ghi chú 4 ký tự rồi 10 ký tự", "note 4 ký tự / 10 ký tự", "Có biên lai; ghi chú ngắn HTTP 400; ghi chú hợp lệ HTTP 200 và lưu resolved_note", prio="Cao")
def _(t):
    c = pay_setup()
    j = checkout(c)
    dbx("UPDATE dishes SET is_available=0 WHERE id=?", c.d)
    confirm(c, j["id"], tid())
    rows = call(c.s, "GET", f"/api/shops/{c.sid}/payment-receipts").json()
    t.eq(len(rows), 1, "số biên lai cần xử lý")
    rid = rows[0]["id"]
    t.code(call(c.s, "PUT", f"/api/shops/{c.sid}/payment-receipts/{rid}/resolve", json={"note": "abcd"}), 400, "ghi chú 4 ký tự")
    t.code(call(c.s, "PUT", f"/api/shops/{c.sid}/payment-receipts/{rid}/resolve", json={"note": "Đã hoàn tiền cho khách"}), 200, "ghi chú hợp lệ")
    t.has(dbone("SELECT resolved_note FROM payment_receipts WHERE id=?", rid), "hoàn tiền", "resolved_note")


@case("PAY", "Đối soát", "Chủ quán khác không xem hay xử lý biên lai của quán không phải của mình",
      "1. Chủ B GET payment-receipts và PUT resolve của quán A", "-", "Cả hai HTTP 403", kind="Bảo mật")
def _(t):
    c = pay_setup()
    t.code(call(role("ownerB"), "GET", f"/api/shops/{c.sid}/payment-receipts"), 403, "GET")
    t.code(call(role("ownerB"), "PUT", f"/api/shops/{c.sid}/payment-receipts/1/resolve", json={"note": "Ghi chú hợp lệ"}), 403, "PUT")


@case("PAY", "Sau thanh toán", "Hủy đơn đã thanh toán chuyển khoản: biên lai được gắn cờ cần hoàn tiền thủ công",
      "1. Xác nhận thanh toán tạo đơn\n2. Chủ quán hủy đơn kèm lý do\n3. Xem payment-receipts", "-", "Biên lai có review_reason 'cần quán liên hệ khách và xử lý hoàn tiền thủ công'", prio="Cao")
def _(t):
    c = pay_setup()
    j = checkout(c)
    oid = confirm(c, j["id"], tid()).json()["order_id"]
    t.code(call(c.s, "PUT", f"/api/orders/{oid}/status", json={"status": "CANCELLED", "reason": "Hết nguyên liệu"}), 200, "hủy đơn")
    rows = call(c.s, "GET", f"/api/shops/{c.sid}/payment-receipts").json()
    t.ok(rows and "hoàn tiền" in rows[0]["review_reason"], "biên lai gắn cờ hoàn tiền", rows[0]["review_reason"] if rows else "")


@case("PAY", "Sau thanh toán", "Không hoàn tác 'đã thu tiền' bằng nút thu tiền thủ công với đơn đã chuyển khoản xác nhận",
      "1. Có đơn đã thanh toán qua phiếu\n2. PUT /api/orders/{id}/payment UNPAID", "-", "HTTP 409 'Đơn chuyển khoản đã được xác nhận...'", prio="Cao", kind="Bảo mật")
def _(t):
    c = pay_setup()
    j = checkout(c)
    oid = confirm(c, j["id"], tid()).json()["order_id"]
    t.code(call(c.s, "PUT", f"/api/orders/{oid}/payment", json={"payment_status": "UNPAID"}), 409, "HTTP")
    t.eq(dbone("SELECT payment_status FROM orders WHERE id=?", oid), "PAID", "payment_status")


@case("PAY", "Xác nhận thủ công", "Hai yêu cầu xác nhận cùng lúc chỉ tạo một đơn",
      "1. Gửi 10 yêu cầu confirm đồng thời cho cùng một phiếu", "10 luồng", "DB có đúng 1 đơn; không có lỗi 5xx", prio="Cao", kind="Hiệu năng")
def _(t):
    c = pay_setup()
    j = checkout(c)
    codes = []
    def go(i):
        codes.append(confirm(c, j["id"], tid()).status_code)
    th = [threading.Thread(target=go, args=(i,)) for i in range(10)]
    [x.start() for x in th]
    [x.join() for x in th]
    t.ok(not [x for x in codes if x >= 500], "không có lỗi 5xx", sorted(set(codes)))
    t.eq(dbone("SELECT COUNT(*) FROM orders WHERE shop_id=?", c.sid), 1, "số đơn")


# ============================================================ PAYAUTO: đối soát tự động (xAPI giả lập)
@case("PAYAUTO", "Đối soát tự động", "Tiền về đúng số tiền và đúng mã QO: phiếu PAID, đơn được tạo tự động (nguồn XAPI)",
      "1. Quán AUTO, tạo phiếu 10.000đ\n2. Ngân hàng giả lập có giao dịch IN 10.000đ kèm mã QO\n3. Khách bấm 'Kiểm tra thanh toán' (POST /check)", "-",
      "Phiếu PAID; đơn PENDING, payment_status=PAID, payment_source=XAPI", prio="Cao", pre="xAPI được giả lập (không có Internet); phần phân tích và đối soát là mã thật")
def _(t):
    c = pay_setup("AUTO")
    j = checkout(c)
    bank_add(c.acct, j["transfer_code"], 10000)
    t.eq(wait_state(j["id"], j["access_token"], "PAID"), "PAID", "state")
    oid = get_pay(j["id"], j["access_token"]).json()["order_id"]
    row = dbq("SELECT status,payment_status,payment_source FROM orders WHERE id=?", oid)[0]
    t.eq(tuple(row), ("PENDING", "PAID", "XAPI"), "đơn")


@case("PAYAUTO", "Đối soát tự động", "Tiền về sai số tiền: không tự gửi đơn, chuyển 'cần đối soát'",
      "1. Phiếu 10.000đ\n2. Ngân hàng có giao dịch IN 9.000đ", "-", "Phiếu REVIEW; không có đơn; biên lai ghi 'Số tiền chuyển không khớp'", prio="Cao")
def _(t):
    c = pay_setup("AUTO")
    j = checkout(c)
    bank_add(c.acct, j["transfer_code"], 9000)
    t.eq(wait_state(j["id"], j["access_token"], "REVIEW"), "REVIEW", "state")
    t.eq(dbone("SELECT COUNT(*) FROM orders WHERE shop_id=?", c.sid), 0, "số đơn")
    t.has(dbone("SELECT review_reason FROM payment_receipts WHERE checkout_id=?", j["id"]), "không khớp", "lý do")


@case("PAYAUTO", "Đối soát tự động", "Giao dịch chiều RA (OUT) không được coi là tiền khách trả",
      "1. Ngân hàng có giao dịch type=OUT đúng mã và số tiền", "-", "Phiếu vẫn WAITING, không có đơn", prio="Cao", kind="Bảo mật")
def _(t):
    c = pay_setup("AUTO")
    j = checkout(c)
    bank_add(c.acct, j["transfer_code"], 10000, typ="OUT")
    check_pay(j["id"], j["access_token"])
    time.sleep(1)
    t.eq(get_pay(j["id"], j["access_token"]).json()["state"], "WAITING", "state")
    t.eq(dbone("SELECT COUNT(*) FROM orders WHERE shop_id=?", c.sid), 0, "số đơn")


@case("PAYAUTO", "Đối soát tự động", "Nội dung chứa hai mã QO khác nhau thì bỏ qua (tránh nhầm phiếu)",
      "1. Giao dịch IN có 2 mã QO trong nội dung", "-", "Phiếu vẫn WAITING", kind="Bảo mật")
def _(t):
    c = pay_setup("AUTO")
    j = checkout(c)
    bank_add(c.acct, j["transfer_code"], 10000, desc=f"{j['transfer_code']} va QO{'A' * 16}")
    check_pay(j["id"], j["access_token"])
    time.sleep(1)
    t.eq(get_pay(j["id"], j["access_token"]).json()["state"], "WAITING", "state")


@case("PAYAUTO", "Đối soát tự động", "Đối soát lặp lại không tạo đơn trùng",
      "1. Tiền về, phiếu PAID\n2. Gọi /check thêm 3 lần", "-", "Vẫn đúng 1 đơn", prio="Cao")
def _(t):
    c = pay_setup("AUTO")
    j = checkout(c)
    bank_add(c.acct, j["transfer_code"], 10000)
    wait_state(j["id"], j["access_token"], "PAID")
    for _i in range(3):
        check_pay(j["id"], j["access_token"])
        time.sleep(0.5)
    t.eq(dbone("SELECT COUNT(*) FROM orders WHERE shop_id=?", c.sid), 1, "số đơn")


@case("PAYAUTO", "Đối soát tự động", "Ngân hàng/xAPI lỗi tạm thời: phiếu giữ nguyên, không lỗi 5xx khác, tự phục hồi khi ngân hàng hoạt động lại",
      "1. Giả lập xAPI lỗi\n2. Khách bấm 'Kiểm tra thanh toán' vài lần\n3. Ngân hàng hoạt động lại, tiền đã về", "-",
      "Khi lỗi: HTTP 200 hoặc 503 (không 500), phiếu vẫn WAITING, không có đơn; sau khi phục hồi phiếu thành PAID", prio="Cao")
def _(t):
    c = pay_setup("AUTO")
    j = checkout(c)
    bank_write(c.acct, fail=True)
    codes = []
    for _i in range(4):
        codes.append(check_pay(j["id"], j["access_token"]).status_code)
        time.sleep(1)
    t.ok(set(codes) <= {200, 503}, "mã HTTP khi ngân hàng lỗi chỉ là 200 hoặc 503", sorted(set(codes)))
    t.eq(get_pay(j["id"], j["access_token"]).json()["state"], "WAITING", "state khi ngân hàng lỗi")
    t.eq(dbone("SELECT COUNT(*) FROM orders WHERE shop_id=?", c.sid), 0, "số đơn khi ngân hàng lỗi")
    bank_write(c.acct, [{"transactionID": tid(), "amount": 10000, "type": "IN", "description": j["transfer_code"]}])
    t.eq(wait_state(j["id"], j["access_token"], "PAID", timeout=25), "PAID", "state sau khi ngân hàng phục hồi")


@case("PAYAUTO", "Đối soát tự động", "Tiền về sau khi phiếu đã hết hạn: không tự gửi đơn, cần đối soát",
      "1. Cho phiếu hết hạn\n2. Tiền về đúng số tiền", "-", "Phiếu REVIEW; không có đơn; biên lai ghi 'hết hạn'", prio="Cao")
def _(t):
    c = pay_setup("AUTO")
    j = checkout(c)
    dbx("UPDATE payment_checkouts SET expires_at=1 WHERE id=?", j["id"])
    get_pay(j["id"], j["access_token"])
    bank_add(c.acct, j["transfer_code"], 10000)
    t.eq(wait_state(j["id"], j["access_token"], "REVIEW"), "REVIEW", "state")
    t.eq(dbone("SELECT COUNT(*) FROM orders WHERE shop_id=?", c.sid), 0, "số đơn")
    t.has(dbone("SELECT review_reason FROM payment_receipts WHERE checkout_id=?", j["id"]), "hết hạn", "lý do")


@case("PAYAUTO", "Đối soát tự động", "Tác vụ nền tự đối soát: phiếu tự thành PAID khi tiền về, không cần khách bấm kiểm tra",
      "1. Tạo phiếu AUTO\n2. Tiền về\n3. Chỉ GET phiếu (không gọi /check) trong tối đa 15 giây", "-", "Phiếu tự chuyển PAID nhờ tác vụ nền (chu kỳ 5 giây)", prio="Cao")
def _(t):
    c = pay_setup("AUTO")
    j = checkout(c)
    bank_add(c.acct, j["transfer_code"], 10000)
    end, st = time.time() + 15, None
    while time.time() < end:
        st = get_pay(j["id"], j["access_token"]).json()["state"]
        if st == "PAID":
            break
        time.sleep(1)
    t.eq(st, "PAID", "state sau tối đa 15 giây")


@case("PAYAUTO", "Đối soát tự động", "Quán AUTO không cho chủ quán xác nhận tay (tránh xung đột với đối soát tự động)",
      "1. Quán AUTO, có phiếu\n2. Chủ quán POST confirm", "-", "HTTP 409 'Phiếu này đang đối soát tự động'", prio="Cao")
def _(t):
    c = pay_setup("AUTO")
    j = checkout(c)
    r = confirm(c, j["id"], tid())
    t.code(r, 409, "HTTP")
    t.has(r.json()["error"], "tự động", "thông báo")


@case("PAYAUTO", "Đối soát tự động", "Giao dịch đúng mã QO nhưng thuộc quán khác không làm đổi phiếu của quán này",
      "1. Hai quán AUTO, mỗi quán 1 phiếu\n2. Chỉ ngân hàng của quán 2 có tiền về cho mã của phiếu 1", "-", "Phiếu quán 1 vẫn WAITING (đối soát theo đúng tài khoản nhận)", kind="Bảo mật")
def _(t):
    a, b = pay_setup("AUTO"), pay_setup("AUTO")
    ja = checkout(a)
    bank_add(b.acct, ja["transfer_code"], 10000)
    checkout(b)
    check_pay(ja["id"], ja["access_token"])
    time.sleep(1)
    t.eq(get_pay(ja["id"], ja["access_token"]).json()["state"], "WAITING", "state")


@case("PAYAUTO", "Đối soát tự động", "API nội bộ đối soát yêu cầu khóa bí mật; không có/sai khóa trả 403",
      "1. POST /api/internal/payments/reconcile không header\n2. Với Authorization: Bearer sai", "-", "Cả hai HTTP 403", prio="Cao", kind="Bảo mật")
def _(t):
    t.code(call(guest(), "POST", "/api/internal/payments/reconcile"), 403, "không khóa")
    t.code(call(guest(), "POST", "/api/internal/payments/reconcile", headers={"Authorization": "Bearer sai"}), 403, "khóa sai")


# ============================================================ PAYUI: giao diện thanh toán chuyển khoản
from cases_s3 import mctx, VIEWPORTS  # noqa: E402

DESK = dict(viewport={"width": 1280, "height": 800})


@case("PAYUI", "Cấu hình ngân hàng (giao diện)", "Chủ quán chọn ngân hàng, nhập số tài khoản và tên rồi lưu ở trang Thông tin quán",
      "1. Mở /merchant/shop.html\n2. Chọn ACB, nhập số tài khoản và tên chủ tài khoản\n3. Bấm 'Lưu ngân hàng'", "ACB, số TK ngẫu nhiên",
      "Hiện 'Chưa dùng xAPI. Quán tự kiểm tra tiền và xác nhận chuyển khoản.'; DB lưu đúng thông tin", prio="Cao", kind="UI", pre="Chủ quán mới có 1 quán đã duyệt")
def _(t):
    uid, email = mk_user("owner")
    sid = mk_shop(uid, "APPROVED", "Quán NH UI")
    acct = "7" + "".join(str(os.urandom(1)[0] % 10) for _ in range(9))
    with mctx(email, DESK) as p:
        p.goto(BASE + "/merchant/shop.html")
        p.wait_for_function("document.querySelectorAll('#bank-bin option').length > 5")
        # chờ trang tải xong cấu hình hiện có (trạng thái ban đầu) rồi mới nhập, tránh bị ghi đè lại giá trị rỗng
        p.wait_for_function("document.getElementById('bank-status').textContent.includes('Chưa dùng xAPI')")
        p.select_option("#bank-bin", ACB)
        p.fill("#bank-number", acct)
        p.fill("#bank-name", "NGUYEN VAN A")
        p.click("#save-bank")
        for _i in range(40):  # chờ yêu cầu lưu hoàn tất
            if dbone("SELECT bank_account_number FROM shops WHERE id=?", sid) == acct:
                break
            p.wait_for_timeout(250)
        t.has(p.inner_text("#bank-status"), "xác nhận chuyển khoản", "trạng thái")
    t.eq(dbone("SELECT bank_account_number FROM shops WHERE id=?", sid), acct, "số TK trong DB")


@case("PAYUI", "Cấu hình ngân hàng (giao diện)", "Ô số tài khoản chặn số quá ngắn và có dấu cách ngay trên trình duyệt",
      "1. Nhập '123' và '12 3456' vào ô số tài khoản", "-", "Ô không hợp lệ (validity=false), form không gửi được", kind="UI")
def _(t):
    uid, email = mk_user("owner")
    mk_shop(uid, "APPROVED", "Quán NH UI 2")
    with mctx(email, DESK) as p:
        p.goto(BASE + "/merchant/shop.html")
        p.wait_for_selector("#bank-number")
        for v in ("123", "12 3456"):
            p.fill("#bank-number", v)
            t.eq(p.evaluate("document.getElementById('bank-number').validity.valid"), False, f"hợp lệ với {v!r}")


def pay_flow_ui(c, p, name):
    p.goto(BASE + f"/customer/restaurant.html?id={c.sid}&table={c.tok}")
    p.wait_for_selector(".item")
    p.locator(f"[data-add='{c.d}']").first.click()
    p.goto(BASE + "/customer/cart.html")
    p.wait_for_selector("[data-pay='TRANSFER']")
    p.click("[data-pay='TRANSFER']")
    p.fill("input[name=name]", name)
    p.wait_for_function("!document.getElementById('order').disabled")
    t_txt = p.inner_text("#order")
    p.click("#order")
    p.wait_for_url("**/pay.html**")
    return t_txt


@case("PAYUI", "Khách thanh toán (giao diện)", "Khách chọn Chuyển khoản trong giỏ: nút đổi thành 'Thanh toán chuyển khoản', sang trang thanh toán có mã QO và số tiền",
      "1. Thêm món 10.000đ\n2. Trong giỏ chọn 'Chuyển khoản / QR'\n3. Bấm 'Thanh toán chuyển khoản'", "tên 'Khách CK UI'",
      "Chuyển sang pay.html; hiện 'Chờ quán xác nhận thanh toán', mã QO..., 10.000đ; DB có phiếu WAITING và chưa có đơn", prio="Cao", kind="UI")
def _(t):
    c = pay_setup()
    nm = "Khách CK UI " + os.urandom(2).hex()
    with mctx(None, DESK) as p:
        btn = pay_flow_ui(c, p, nm)
        t.has(btn, "Thanh toán chuyển khoản", "nhãn nút")
        p.wait_for_selector("#payment-root .card")
        body = p.inner_text("#payment-root").replace("\xa0", " ")
        t.has(body, "Chờ quán xác nhận thanh toán", "trạng thái")
        code = dbone("SELECT transfer_code FROM payment_checkouts WHERE shop_id=?", c.sid)
        t.has(body, code, "mã chuyển khoản")
        t.has(body, "10.000", "số tiền")
    t.eq(dbone("SELECT COUNT(*) FROM orders WHERE shop_id=?", c.sid), 0, "số đơn")


@case("PAYUI", "Khách thanh toán (giao diện)", "Trọn vẹn: khách tạo phiếu, chủ quán xác nhận trên giao diện, khách thấy 'Thanh toán thành công' và đơn xuất hiện ở bếp",
      "1. Khách tạo phiếu bằng giao diện\n2. Chủ quán mở Thông tin quán, thấy phiếu trong 'Chuyển khoản đang chờ xác nhận'\n3. Bấm 'Đã kiểm tra và nhận đủ tiền', nhập mã giao dịch\n4. Trang khách tự cập nhật", "-",
      "Phiếu PAID; trang khách (tự kiểm tra mỗi 5 giây) hiện 'Thanh toán thành công'; DB có đơn PAID/MANUAL", prio="Cao", kind="UI")
def _(t):
    c = pay_setup()
    nm = "Khách CK UI " + os.urandom(2).hex()
    with mctx(None, DESK) as cust, mctx(c.email, DESK) as owner:
        pay_flow_ui(c, cust, nm)
        cust.wait_for_selector("#payment-root .card")
        owner.goto(BASE + "/merchant/shop.html")
        owner.wait_for_selector("#load-bank-queue")
        owner.click("#load-bank-queue")
        owner.wait_for_selector(f"#bank-queue :text('{nm}')")
        owner.once("dialog", lambda d: d.accept(tid()))
        owner.click("[data-confirm-payment]")
        cust.wait_for_function("document.querySelector('#payment-root').innerText.includes('Thanh toán thành công') || document.querySelector('h1').innerText.includes('thành công')", timeout=15000)
        t.ok(True, "trang khách hiện 'Thanh toán thành công'")
    row = dbq("SELECT payment_status, payment_source FROM orders WHERE shop_id=?", c.sid)
    t.eq((len(row), row[0]["payment_status"], row[0]["payment_source"]), (1, "PAID", "MANUAL"), "(số đơn, thanh toán, nguồn)")


@case("PAYUI", "Khách thanh toán (giao diện)", "Phiếu hết hạn hiện 'Phiếu đã hết hạn' và dặn không chuyển tiền nữa",
      "1. Tạo phiếu, cho hết hạn\n2. Khách mở trang thanh toán", "-", "Hiện 'Phiếu đã hết hạn'", kind="UI")
def _(t):
    c = pay_setup()
    j = checkout(c)
    dbx("UPDATE payment_checkouts SET expires_at=1 WHERE id=?", j["id"])
    with mctx(None, DESK) as p:
        p.goto(BASE + f"/customer/pay.html?id={j['id']}#token={j['access_token']}")
        p.wait_for_selector("#payment-root .card")
        t.has(p.inner_text("#payment-root"), "Phiếu đã hết hạn", "trạng thái")


@case("PAYUI", "Khách thanh toán (giao diện)", "Liên kết thanh toán sai định dạng hiện thông báo, không gọi máy chủ",
      "1. Mở /customer/pay.html?id=abc", "id='abc'", "Hiện 'Liên kết thanh toán không hợp lệ.'; nút Kiểm tra bị khóa", kind="UI")
def _(t):
    with mctx(None, DESK) as p:
        p.goto(BASE + "/customer/pay.html?id=abc")
        p.wait_for_selector("#payment-root .empty")
        t.has(p.inner_text("#payment-root"), "không hợp lệ", "thông báo")
        t.eq(p.is_disabled("#check-payment"), True, "nút Kiểm tra bị khóa")
