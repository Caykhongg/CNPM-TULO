import http.client
from fw import *

PRE_A = "Đã đăng nhập chủ quán A; quán A đã duyệt"


# ============================================================ CP: Mã giảm giá
def mkcp(who="ownerA", shop=None, **kw):
    body = {"shop_id": shop or S.shopA, "code": "CP" + os.urandom(3).hex().upper(), "discount_type": "PERCENT", "discount_value": 10}
    body.update(kw)
    return call(role(who), "POST", "/api/coupons", json=body), body["code"]


def quote(code, items=None, shop=None):
    return call(guest(), "POST", "/api/orders/quote", json={
        "shop_id": shop or S.shopA, "coupon_code": code,
        "items": items or [{"dish_id": S.dishTea, "quantity": 2, "option_ids": [S.optSmall]}]})   # 2 x 50.000 = 100.000


@case("CP", "Tạo mã", "Chủ quán tạo mã giảm giá theo phần trăm",
      "1. Chủ A POST /api/coupons {discount_type:PERCENT, discount_value:10}", "code ngẫu nhiên, 10%", "HTTP 201, state=ACTIVE, used_count=0", prio="Cao", pre=PRE_A)
def _(t):
    r, _c = mkcp()
    t.code(r, 201, "HTTP")
    t.eq(r.json()["state"], "ACTIVE", "state")
    t.eq(r.json()["used_count"], 0, "used_count")


@case("CP", "Tạo mã", "Mã được chuyển thành chữ HOA khi lưu",
      "1. POST code='abc12'", "code='abc12'", "HTTP 201, code='ABC12'", pre=PRE_A)
def _(t):
    code = "x" + os.urandom(3).hex()
    r, _c = mkcp(code=code)
    t.code(r, 201, "HTTP")
    t.eq(r.json()["code"], code.upper(), "code")


@case("CP", "Tạo mã", "Mã dài 2 ký tự hoặc chứa khoảng trắng/ký tự đặc biệt bị từ chối",
      "1. code='AB'\n2. code='AB CD'\n3. code='AB@CD'", "-", "Cả ba HTTP 400 (3-20 ký tự chữ, số, - hoặc _)", pre=PRE_A)
def _(t):
    for c in ("AB", "AB CD", "AB@CD"):
        t.code(mkcp(code=c)[0], 400, f"code={c!r}")


@case("CP", "Tạo mã", "Mã có độ dài 3 và 20 ký tự hợp lệ (biên), 21 ký tự bị từ chối",
      "1. code 3 ký tự\n2. code 20 ký tự\n3. code 21 ký tự", "-", "201; 201; 400", pre=PRE_A)
def _(t):
    s = os.urandom(2).hex().upper()
    t.code(mkcp(code="A" + s[:2])[0], 201, "3 ký tự")
    t.code(mkcp(code=("B" * 16 + s)[:20])[0], 201, "20 ký tự")
    t.code(mkcp(code="C" * 21)[0], 400, "21 ký tự")


@case("CP", "Tạo mã", "Tạo mã trùng trong cùng quán",
      "1. Tạo mã X\n2. Tạo lại mã X (viết thường)", "-", "Lần 2 HTTP 409 'Quán đã có mã này.'", prio="Cao", pre=PRE_A)
def _(t):
    _r, code = mkcp()
    t.code(mkcp(code=code.lower())[0], 409, "lần 2")


@case("CP", "Tạo mã", "Phần trăm giảm ngoài khoảng 1-100",
      "1. PERCENT 0\n2. PERCENT 101\n3. PERCENT 100", "0 / 101 / 100", "400; 400; 201 (biên trên)", prio="Cao", pre=PRE_A)
def _(t):
    t.code(mkcp(discount_value=0)[0], 400, "0%")
    t.code(mkcp(discount_value=101)[0], 400, "101%")
    t.code(mkcp(discount_value=100)[0], 201, "100%")


@case("CP", "Tạo mã", "Giảm số tiền (AMOUNT): 0 bị từ chối, vượt 10.000.000 bị từ chối",
      "1. AMOUNT 0\n2. AMOUNT 10.000.001\n3. AMOUNT 10.000.000", "-", "400; 400; 201", pre=PRE_A)
def _(t):
    t.code(mkcp(discount_type="AMOUNT", discount_value=0)[0], 400, "0đ")
    t.code(mkcp(discount_type="AMOUNT", discount_value=10_000_001)[0], 400, "10.000.001đ")
    t.code(mkcp(discount_type="AMOUNT", discount_value=10_000_000)[0], 201, "10.000.000đ")


@case("CP", "Tạo mã", "Loại giảm giá không hợp lệ",
      "1. discount_type='FREE'", "FREE", "HTTP 400", pre=PRE_A)
def _(t):
    t.code(mkcp(discount_type="FREE")[0], 400, "HTTP")


@case("CP", "Tạo mã", "Đơn tối thiểu âm và số lượt dùng âm bị từ chối",
      "1. min_order=-1\n2. max_uses=-1", "-", "Cả hai HTTP 400", pre=PRE_A)
def _(t):
    t.code(mkcp(min_order=-1)[0], 400, "min_order=-1")
    t.code(mkcp(max_uses=-1)[0], 400, "max_uses=-1")


@case("CP", "Tạo mã", "Ngày sai định dạng / ngày bắt đầu sau ngày kết thúc",
      "1. start_date='01/12/2026'\n2. start=2026-12-31, end=2026-01-01", "-", "Cả hai HTTP 400", pre=PRE_A)
def _(t):
    t.code(mkcp(start_date="01/12/2026")[0], 400, "định dạng ngày")
    t.code(mkcp(start_date="2026-12-31", end_date="2026-01-01")[0], 400, "start > end")


@case("CP", "Phân quyền mã", "Chủ quán không tạo/sửa/xóa mã của quán khác",
      "1. Chủ B POST coupon shop_id=quán A\n2. Chủ A tạo mã, chủ B PUT và DELETE mã đó", "-", "Cả ba HTTP 403", prio="Cao", kind="Bảo mật")
def _(t):
    t.code(mkcp("ownerB", shop=S.shopA)[0], 403, "tạo vào quán người khác")
    r, _c = mkcp()
    cid = r.json()["id"]
    t.code(call(role("ownerB"), "PUT", f"/api/coupons/{cid}", json={"discount_value": 50}), 403, "sửa")
    t.code(call(role("ownerB"), "DELETE", f"/api/coupons/{cid}"), 403, "xóa")


@case("CP", "Phân quyền mã", "Chưa đăng nhập hoặc là khách không quản lý được mã",
      "1. Guest GET /api/coupons\n2. Khách POST /api/coupons", "-", "401; 403", kind="Bảo mật")
def _(t):
    t.code(call(guest(), "GET", "/api/coupons"), 401, "guest")
    t.code(call(role("cust"), "POST", "/api/coupons", json={"shop_id": S.shopA, "code": "ZZZ", "discount_type": "PERCENT", "discount_value": 5}), 403, "customer")


@case("CP", "Sửa/xóa mã", "Sửa giá trị giảm; mã (code) không đổi được",
      "1. PUT /api/coupons/{id} {discount_value:25, code:'KHAC'}", "-", "HTTP 200, discount_value=25, code giữ nguyên", pre=PRE_A)
def _(t):
    r, code = mkcp()
    r2 = call(role("ownerA"), "PUT", f"/api/coupons/{r.json()['id']}", json={"discount_value": 25, "code": "KHAC"})
    t.code(r2, 200, "HTTP")
    t.eq(r2.json()["discount_value"], 25, "discount_value")
    t.eq(r2.json()["code"], code.upper(), "code")


@case("CP", "Sửa/xóa mã", "Không giảm max_uses xuống thấp hơn số lượt đã dùng",
      "1. Mã max_uses=5, đã dùng 3\n2. PUT max_uses=2", "used_count=3", "HTTP 400 'Mã đã được dùng 3 lần...'", pre=PRE_A)
def _(t):
    r, code = mkcp(max_uses=5)
    dbx("UPDATE coupons SET used_count=3 WHERE id=?", r.json()["id"])
    t.code(call(role("ownerA"), "PUT", f"/api/coupons/{r.json()['id']}", json={"max_uses": 2}), 400, "HTTP")


@case("CP", "Sửa/xóa mã", "Xóa mã: mã không còn dùng được",
      "1. DELETE /api/coupons/{id}\n2. Tính thử đơn với mã đó", "-", "Xóa: 200; quote: HTTP 400 'Mã giảm giá không tồn tại.'", pre=PRE_A)
def _(t):
    r, code = mkcp()
    t.code(call(role("ownerA"), "DELETE", f"/api/coupons/{r.json()['id']}"), 200, "xóa")
    t.code(quote(code), 400, "dùng mã đã xóa")


@case("CP", "Sửa/xóa mã", "Chủ quán chỉ thấy mã của quán mình",
      "1. Chủ A GET /api/coupons", "-", "Không có mã nào thuộc quán B", kind="Bảo mật")
def _(t):
    mkcp("ownerB", shop=S.shopB)
    rows = call(role("ownerA"), "GET", "/api/coupons").json()
    t.ok(rows and all(c["shop_id"] != S.shopB for c in rows), "không có mã quán B", len(rows))


@case("CP", "Áp dụng mã", "Mã phần trăm: 10% của 100.000đ = giảm 10.000đ",
      "1. Tạo mã 10%\n2. Tính thử đơn 100.000đ", "10%", "subtotal=100000, discount=10000, total=90000", prio="Cao")
def _(t):
    _r, code = mkcp()
    j = quote(code).json()
    t.eq((j["subtotal"], j["discount"], j["total"]), (100000, 10000, 90000), "(subtotal, discount, total)")


@case("CP", "Áp dụng mã", "Mã giảm số tiền cố định 20.000đ",
      "1. Tạo mã AMOUNT 20000\n2. Tính thử đơn 100.000đ", "20.000đ", "discount=20000, total=80000", prio="Cao")
def _(t):
    _r, code = mkcp(discount_type="AMOUNT", discount_value=20000)
    j = quote(code).json()
    t.eq((j["discount"], j["total"]), (20000, 80000), "(discount, total)")


@case("CP", "Áp dụng mã", "Giảm không vượt quá tạm tính (không âm tiền)",
      "1. Mã AMOUNT 500.000đ\n2. Đơn 30.000đ", "-", "discount=30000, total=0", prio="Cao")
def _(t):
    _r, code = mkcp(discount_type="AMOUNT", discount_value=500000)
    j = quote(code, items=[{"dish_id": S.dishPlain, "quantity": 1}]).json()
    t.eq((j["discount"], j["total"]), (30000, 0), "(discount, total)")


@case("CP", "Áp dụng mã", "Phần trăm làm tròn xuống đến đồng",
      "1. Món 10.001đ, mã 10%", "10.001 x 10%", "discount=1000 (làm tròn xuống), total=9001")
def _(t):
    d = mk_dish(S.shopA, "Món giá lẻ", 10001)
    _r, code = mkcp()
    j = quote(code, items=[{"dish_id": d, "quantity": 1}]).json()
    t.eq((j["discount"], j["total"]), (1000, 9001), "(discount, total)")


@case("CP", "Áp dụng mã", "Mã nhập chữ thường vẫn dùng được",
      "1. Tạo mã; quote với code viết thường", "-", "HTTP 200")
def _(t):
    _r, code = mkcp()
    t.code(quote(code.lower()), 200, "HTTP")


@case("CP", "Áp dụng mã", "Mã không tồn tại",
      "1. quote với mã 'KHONGCO'", "-", "HTTP 400 'Mã giảm giá không tồn tại.'")
def _(t):
    r = quote("KHONGCO")
    t.code(r, 400, "HTTP")
    t.has(r.json()["error"], "không tồn tại", "thông báo")


@case("CP", "Áp dụng mã", "Mã của quán khác không dùng được cho quán này",
      "1. Tạo mã ở quán B\n2. Quote ở quán A với mã đó", "-", "HTTP 400 'không tồn tại'", kind="Bảo mật")
def _(t):
    _r, code = mkcp("ownerB", shop=S.shopB)
    t.code(quote(code), 400, "HTTP")


@case("CP", "Áp dụng mã", "Đơn chưa đạt giá trị tối thiểu",
      "1. Mã min_order=200.000\n2. Quote đơn 100.000đ", "-", "HTTP 400 'Đơn cần từ 200.000đ'", prio="Cao")
def _(t):
    _r, code = mkcp(min_order=200000)
    r = quote(code)
    t.code(r, 400, "HTTP")
    t.has(r.json()["error"], "200.000", "thông báo")


@case("CP", "Áp dụng mã", "Đơn đúng bằng giá trị tối thiểu (biên) được áp dụng",
      "1. Mã min_order=100.000\n2. Quote đơn 100.000đ", "-", "HTTP 200")
def _(t):
    _r, code = mkcp(min_order=100000)
    t.code(quote(code), 200, "HTTP")


@case("CP", "Áp dụng mã", "Mã đã hết hạn (end_date là hôm qua)",
      "1. Mã end_date = hôm qua\n2. Quote", "-", "HTTP 400 'đã hết hạn'", prio="Cao")
def _(t):
    _r, code = mkcp(end_date=(today_vn() - timedelta(days=1)).isoformat())
    r = quote(code)
    t.code(r, 400, "HTTP")
    t.has(r.json()["error"], "hết hạn", "thông báo")


@case("CP", "Áp dụng mã", "Mã dùng được hết ngày end_date (hôm nay)",
      "1. Mã end_date = hôm nay\n2. Quote", "-", "HTTP 200")
def _(t):
    _r, code = mkcp(end_date=today_vn().isoformat())
    t.code(quote(code), 200, "HTTP")


@case("CP", "Áp dụng mã", "Mã chưa tới ngày hiệu lực (start_date là ngày mai)",
      "1. Mã start_date = ngày mai\n2. Quote", "-", "HTTP 400 'có hiệu lực từ ngày'")
def _(t):
    _r, code = mkcp(start_date=(today_vn() + timedelta(days=1)).isoformat())
    r = quote(code)
    t.code(r, 400, "HTTP")
    t.has(r.json()["error"], "có hiệu lực từ", "thông báo")


@case("CP", "Áp dụng mã", "Mã đang tạm tắt (is_active=false)",
      "1. Tạo mã rồi PUT is_active=false\n2. Quote", "-", "HTTP 400 'đang tạm tắt'")
def _(t):
    r, code = mkcp()
    call(role("ownerA"), "PUT", f"/api/coupons/{r.json()['id']}", json={"is_active": False})
    q = quote(code)
    t.code(q, 400, "HTTP")
    t.has(q.json()["error"], "tạm tắt", "thông báo")


@case("CP", "Áp dụng mã", "Đặt đơn có mã: lưu giảm giá, tổng sau giảm, tăng used_count",
      "1. Mã 10% -> đặt đơn 100.000đ", "-", "Đơn 201: discount_amount=10000, total_amount=90000, coupon_code đúng; used_count=1", prio="Cao")
def _(t):
    r, code = mkcp()
    o = place(items=[{"dish_id": S.dishTea, "quantity": 2, "option_ids": [S.optSmall]}], coupon_code=code)
    t.code(o, 201, "HTTP")
    t.eq((o.json()["discount_amount"], o.json()["total_amount"]), (10000, 90000), "(discount, total)")
    t.eq(dbone("SELECT used_count FROM coupons WHERE id=?", r.json()["id"]), 1, "used_count")


@case("CP", "Áp dụng mã", "Giới hạn số lượt dùng: hết lượt thì không dùng tiếp được",
      "1. Mã max_uses=1\n2. Đơn thứ nhất dùng mã\n3. Đơn thứ hai dùng mã", "-", "Đơn 1: 201; đơn 2: HTTP 400 'hết lượt dùng'", prio="Cao")
def _(t):
    _r, code = mkcp(max_uses=1)
    t.code(place(coupon_code=code), 201, "đơn 1")
    r2 = place(coupon_code=code)
    t.code(r2, 400, "đơn 2")
    t.has(r2.json()["error"], "hết lượt", "thông báo")


@case("CP", "Áp dụng mã", "Hủy đơn trả lại lượt dùng mã (khách hủy và chủ quán hủy)",
      "1. Mã max_uses=2, tạo 2 đơn dùng mã\n2. Khách hủy 1 đơn, chủ quán hủy đơn còn lại", "-", "used_count về 0 (không âm)", prio="Cao")
def _(t):
    r, code = mkcp(max_uses=2)
    a = place(coupon_code=code).json()
    b = place(coupon_code=code).json()
    t.eq(dbone("SELECT used_count FROM coupons WHERE id=?", r.json()["id"]), 2, "used_count sau 2 đơn")
    call(guest(), "PUT", f"/api/orders/{a['id']}/cancel", json={"token": a["access_token"]})
    set_status(b["id"], "CANCELLED", reason="Test")
    t.eq(dbone("SELECT used_count FROM coupons WHERE id=?", r.json()["id"]), 0, "used_count sau khi hủy")


# ============================================================ BILL: Tính tiền theo bàn
def bill_shop():
    sid = mk_shop(S.ownerA, "APPROVED", "Quán tính tiền")
    tb, _tok = mk_table(sid, "B1")
    d = mk_dish(sid, "Món bill", 10000)
    return sid, tb, d


@case("BILL", "Tính tiền theo bàn", "Liệt kê bàn còn đơn chưa thanh toán kèm tổng cần thu",
      "1. Bàn B1 có 2 đơn chưa thanh toán (10.000đ + 20.000đ)\n2. GET /api/shops/{id}/bills", "-", "1 bàn, 2 đơn, total=30000", prio="Cao", pre=PRE_A)
def _(t):
    sid, tb, d = bill_shop()
    place(shop=sid, table=tb, items=[{"dish_id": d, "quantity": 1}])
    place(shop=sid, table=tb, items=[{"dish_id": d, "quantity": 2}])
    j = call(role("ownerA"), "GET", f"/api/shops/{sid}/bills").json()
    t.eq(len(j), 1, "số bàn")
    t.eq((len(j[0]["orders"]), j[0]["total"]), (2, 30000), "(số đơn, total)")


@case("BILL", "Tính tiền theo bàn", "Đơn đã hủy và đơn đã thanh toán không nằm trong bill",
      "1. 3 đơn: 1 hủy, 1 PAID, 1 chưa trả\n2. GET bills", "-", "Chỉ còn 1 đơn chưa trả trong bill", prio="Cao")
def _(t):
    sid, tb, d = bill_shop()
    a = place(shop=sid, table=tb, items=[{"dish_id": d, "quantity": 1}]).json()["id"]
    b = place(shop=sid, table=tb, items=[{"dish_id": d, "quantity": 1}]).json()["id"]
    c = place(shop=sid, table=tb, items=[{"dish_id": d, "quantity": 1}]).json()["id"]
    set_status(a, "CANCELLED", reason="Test")
    call(role("ownerA"), "PUT", f"/api/orders/{b}/payment", json={"payment_status": "PAID"})
    j = call(role("ownerA"), "GET", f"/api/shops/{sid}/bills").json()
    t.eq([o["id"] for o in j[0]["orders"]], [c], "đơn còn trong bill")


@case("BILL", "Tính tiền theo bàn", "Thu tiền cả bàn: các đơn chuyển PAID, trả về số đơn và tổng tiền",
      "1. POST /api/tables/{id}/settle {}", "2 đơn chưa trả (10.000 + 20.000)", "HTTP 200, settled=2, total=30000; DB không còn đơn UNPAID", prio="Cao")
def _(t):
    sid, tb, d = bill_shop()
    place(shop=sid, table=tb, items=[{"dish_id": d, "quantity": 1}])
    place(shop=sid, table=tb, items=[{"dish_id": d, "quantity": 2}])
    r = call(role("ownerA"), "POST", f"/api/tables/{tb}/settle", json={})
    t.code(r, 200, "HTTP")
    t.eq((r.json()["settled"], r.json()["total"]), (2, 30000), "(settled, total)")
    t.eq(dbone("SELECT COUNT(*) FROM orders WHERE table_id=? AND payment_status='UNPAID'", tb), 0, "đơn UNPAID còn lại")


@case("BILL", "Tính tiền theo bàn", "Thu tiền khi bàn không còn đơn cần thanh toán",
      "1. Settle bàn không có đơn chưa trả", "-", "HTTP 409 'Bàn này không còn đơn cần thanh toán.'")
def _(t):
    sid, tb, d = bill_shop()
    t.code(call(role("ownerA"), "POST", f"/api/tables/{tb}/settle", json={}), 409, "HTTP")


@case("BILL", "Tính tiền theo bàn", "Thu tiền một phần theo order_ids",
      "1. Bàn có 2 đơn\n2. Settle với order_ids=[đơn 1]", "-", "settled=1; đơn 2 vẫn UNPAID")
def _(t):
    sid, tb, d = bill_shop()
    a = place(shop=sid, table=tb, items=[{"dish_id": d, "quantity": 1}]).json()["id"]
    b = place(shop=sid, table=tb, items=[{"dish_id": d, "quantity": 1}]).json()["id"]
    r = call(role("ownerA"), "POST", f"/api/tables/{tb}/settle", json={"order_ids": [a]})
    t.eq(r.json()["settled"], 1, "settled")
    t.eq(dbone("SELECT payment_status FROM orders WHERE id=?", b), "UNPAID", "đơn còn lại")


@case("BILL", "Tính tiền theo bàn", "order_ids không hợp lệ (rỗng, sai kiểu)",
      "1. order_ids=[]\n2. order_ids='abc'", "-", "Cả hai HTTP 400")
def _(t):
    sid, tb, d = bill_shop()
    place(shop=sid, table=tb, items=[{"dish_id": d, "quantity": 1}])
    t.code(call(role("ownerA"), "POST", f"/api/tables/{tb}/settle", json={"order_ids": []}), 400, "rỗng")
    t.code(call(role("ownerA"), "POST", f"/api/tables/{tb}/settle", json={"order_ids": "abc"}), 400, "sai kiểu")


@case("BILL", "Tính tiền theo bàn", "Chủ quán khác / khách không thu tiền và xem bill của quán không phải của mình",
      "1. Chủ B GET bills và settle bàn của A\n2. Khách settle", "-", "403, 403; khách 403", kind="Bảo mật", prio="Cao")
def _(t):
    sid, tb, d = bill_shop()
    place(shop=sid, table=tb, items=[{"dish_id": d, "quantity": 1}])
    t.code(call(role("ownerB"), "GET", f"/api/shops/{sid}/bills"), 403, "chủ B xem bill")
    t.code(call(role("ownerB"), "POST", f"/api/tables/{tb}/settle", json={}), 403, "chủ B settle")
    t.code(call(role("cust"), "POST", f"/api/tables/{tb}/settle", json={}), 403, "khách settle")


# ============================================================ RV: Đánh giá
def done_order(**kw):
    oid, tok, j = new_order(**kw)
    complete_order(oid)
    return oid, tok


@case("RV", "Gửi đánh giá", "Khách đánh giá đơn đã hoàn thành (kèm điểm từng món)",
      "1. Đơn COMPLETED\n2. POST /api/orders/{id}/review {token, rating:5, comment, dishes}", "rating=5, món Cà phê sữa 4 sao", "HTTP 201, ok=true, review_id", prio="Cao")
def _(t):
    oid, tok = done_order()
    r = call(guest(), "POST", f"/api/orders/{oid}/review", json={"token": tok, "rating": 5, "comment": "Ngon", "dishes": [{"dish_id": S.dishPlain, "rating": 4}]})
    t.code(r, 201, "HTTP")
    t.ok(r.json().get("review_id"), "có review_id")


@case("RV", "Gửi đánh giá", "Mỗi đơn chỉ đánh giá một lần (BR-09)",
      "1. Đánh giá đơn\n2. Đánh giá lần nữa", "-", "Lần 2 HTTP 409 'Đơn này đã được đánh giá.'", prio="Cao")
def _(t):
    oid, tok = done_order()
    body = {"token": tok, "rating": 4}
    t.code(call(guest(), "POST", f"/api/orders/{oid}/review", json=body), 201, "lần 1")
    t.code(call(guest(), "POST", f"/api/orders/{oid}/review", json=body), 409, "lần 2")


@case("RV", "Gửi đánh giá", "Không đánh giá được đơn chưa hoàn thành",
      "1. Đơn PENDING\n2. POST review", "-", "HTTP 409 'Chỉ đánh giá được đơn đã hoàn thành.'", prio="Cao")
def _(t):
    oid, tok, _j = new_order()
    t.code(call(guest(), "POST", f"/api/orders/{oid}/review", json={"token": tok, "rating": 5}), 409, "HTTP")


@case("RV", "Gửi đánh giá", "Điểm đánh giá ngoài 1-5 hoặc sai kiểu",
      "1. rating=0, 6, 'abc'\n2. rating=1, 5", "-", "0, 6, 'abc': 400; 1 và 5 hợp lệ (biên)", prio="Cao")
def _(t):
    for bad in (0, 6, "abc"):
        oid, tok = done_order()
        t.code(call(guest(), "POST", f"/api/orders/{oid}/review", json={"token": tok, "rating": bad}), 400, f"rating={bad!r}")
    for good in (1, 5):
        oid, tok = done_order()
        t.code(call(guest(), "POST", f"/api/orders/{oid}/review", json={"token": tok, "rating": good}), 201, f"rating={good}")


@case("RV", "Gửi đánh giá", "Sai token hoặc không có token",
      "1. POST review token sai\n2. Không token", "-", "Cả hai HTTP 404", kind="Bảo mật", prio="Cao")
def _(t):
    oid, tok = done_order()
    t.code(call(guest(), "POST", f"/api/orders/{oid}/review", json={"token": "sai", "rating": 5}), 404, "token sai")
    t.code(call(guest(), "POST", f"/api/orders/{oid}/review", json={"rating": 5}), 404, "không token")


@case("RV", "Gửi đánh giá", "Nhận xét dài 501 ký tự bị từ chối (biên 500 hợp lệ)",
      "1. comment 500 ký tự\n2. comment 501 ký tự (đơn khác)", "-", "201; 400")
def _(t):
    a, ta = done_order()
    t.code(call(guest(), "POST", f"/api/orders/{a}/review", json={"token": ta, "rating": 5, "comment": "c" * 500}), 201, "500 ký tự")
    b, tb_ = done_order()
    t.code(call(guest(), "POST", f"/api/orders/{b}/review", json={"token": tb_, "rating": 5, "comment": "c" * 501}), 400, "501 ký tự")


@case("RV", "Gửi đánh giá", "Đánh giá món không có trong đơn",
      "1. dishes=[{dish_id: món không thuộc đơn, rating:5}]", "-", "HTTP 400 'Đánh giá món không hợp lệ.'", kind="Bảo mật")
def _(t):
    oid, tok = done_order()
    r = call(guest(), "POST", f"/api/orders/{oid}/review", json={"token": tok, "rating": 5, "dishes": [{"dish_id": S.dishTea, "rating": 5}]})
    t.code(r, 400, "HTTP")


@case("RV", "Xem đánh giá (chủ quán)", "Chủ quán xem điểm trung bình, phân bố sao, danh sách đánh giá của quán mình",
      "1. Quán có 2 đánh giá (5 sao và 3 sao)\n2. Chủ GET /api/reviews?shop_id=...", "5 và 3 sao", "count=2, average=4.0, distribution[5]=1, distribution[3]=1", prio="Cao")
def _(t):
    sid = mk_shop(S.ownerA, "APPROVED", "Quán review")
    tb, _tok = mk_table(sid)
    d = mk_dish(sid)
    for star in (5, 3):
        oid, tok, _j = new_order(shop=sid, table=tb, items=[{"dish_id": d, "quantity": 1}])
        complete_order(oid)
        call(guest(), "POST", f"/api/orders/{oid}/review", json={"token": tok, "rating": star})
    j = call(role("ownerA"), "GET", f"/api/reviews?shop_id={sid}").json()
    t.eq(j["count"], 2, "count")
    t.eq(j["average"], 4.0, "average")
    t.eq((j["distribution"]["5"], j["distribution"]["3"]), (1, 1), "(5 sao, 3 sao)")


@case("RV", "Xem đánh giá (chủ quán)", "Lọc đánh giá theo số sao",
      "1. GET /api/reviews?shop_id=...&rating=5", "-", "Chỉ các đánh giá 5 sao")
def _(t):
    oid, tok = done_order()
    call(guest(), "POST", f"/api/orders/{oid}/review", json={"token": tok, "rating": 5})
    rows = call(role("ownerA"), "GET", f"/api/reviews?shop_id={S.shopA}&rating=5").json()["reviews"]
    t.ok(rows and all(r["rating"] == 5 for r in rows), "tất cả 5 sao", len(rows))


@case("RV", "Xem đánh giá (chủ quán)", "Chủ quán khác không xem được đánh giá; khách/guest bị chặn",
      "1. Chủ B GET reviews?shop_id=A\n2. Khách\n3. Guest", "-", "403; 403; 401", kind="Bảo mật", prio="Cao")
def _(t):
    t.code(call(role("ownerB"), "GET", f"/api/reviews?shop_id={S.shopA}"), 403, "chủ B")
    t.code(call(role("cust"), "GET", "/api/reviews"), 403, "khách")
    t.code(call(guest(), "GET", "/api/reviews"), 401, "guest")


# ============================================================ HIS: Lịch sử đơn của khách, đặt lại, gợi ý
def fresh_customer():
    uid, e = mk_user("customer")
    return uid, login(e)


@case("HIS", "Lịch sử đơn", "Khách xem lịch sử đơn của mình, mới nhất trước",
      "1. Khách đặt 2 đơn khi đã đăng nhập\n2. GET /api/my/orders", "-", "HTTP 200, 2 đơn, đơn mới đứng trước", prio="Cao")
def _(t):
    uid, s = fresh_customer()
    a, _tk, _j = new_order(s)
    b, _tk, _j = new_order(s)
    j = call(s, "GET", "/api/my/orders").json()
    t.eq([o["id"] for o in j["orders"]], [b, a], "thứ tự đơn")


@case("HIS", "Lịch sử đơn", "Lịch sử yêu cầu đăng nhập vai trò khách",
      "1. Guest GET /api/my/orders\n2. Chủ quán GET /api/my/orders", "-", "401; 403", kind="Bảo mật")
def _(t):
    t.code(call(guest(), "GET", "/api/my/orders"), 401, "guest")
    t.code(call(role("ownerA"), "GET", "/api/my/orders"), 403, "chủ quán")


@case("HIS", "Lịch sử đơn", "Phân trang lịch sử: limit=2 trả next_before, trang sau không trùng",
      "1. Khách có 3 đơn\n2. GET ?limit=2\n3. GET ?limit=2&before={next_before}", "-", "Trang 1: 2 đơn + next_before; trang 2: 1 đơn, next_before=null")
def _(t):
    uid, s = fresh_customer()
    for _ in range(3):
        new_order(s)
    p1 = call(s, "GET", "/api/my/orders?limit=2").json()
    t.eq(len(p1["orders"]), 2, "số đơn trang 1")
    t.ok(p1["next_before"], "có next_before")
    p2 = call(s, "GET", f"/api/my/orders?limit=2&before={p1['next_before']}").json()
    t.eq(len(p2["orders"]), 1, "số đơn trang 2")
    t.eq(p2["next_before"], None, "next_before trang 2")


@case("HIS", "Lịch sử đơn", "Tham số limit / status không hợp lệ",
      "1. limit=0\n2. limit=101\n3. status=XYZ", "-", "Cả ba HTTP 400")
def _(t):
    s = role("cust")
    t.code(call(s, "GET", "/api/my/orders?limit=0"), 400, "limit=0")
    t.code(call(s, "GET", "/api/my/orders?limit=101"), 400, "limit=101")
    t.code(call(s, "GET", "/api/my/orders?status=XYZ"), 400, "status=XYZ")


@case("HIS", "Lịch sử đơn", "Lưu đơn ẩn danh vào lịch sử bằng mã riêng (claim)",
      "1. Khách vãng lai đặt đơn\n2. Khách đăng nhập POST /api/my/orders/{id}/claim {token}", "-", "HTTP 200; đơn xuất hiện trong lịch sử", prio="Cao")
def _(t):
    uid, s = fresh_customer()
    oid, tok, _j = new_order()
    t.code(call(s, "POST", f"/api/my/orders/{oid}/claim", json={"token": tok}), 200, "claim")
    ids = {o["id"] for o in call(s, "GET", "/api/my/orders").json()["orders"]}
    t.ok(oid in ids, "đơn có trong lịch sử")


@case("HIS", "Lịch sử đơn", "Claim với token sai; không chiếm được đơn của khách khác",
      "1. Claim token sai\n2. Khách B claim đơn đã thuộc khách A (token đúng)", "-", "Cả hai HTTP 404", kind="Bảo mật", prio="Cao")
def _(t):
    uid, s = fresh_customer()
    oid, tok, _j = new_order()
    t.code(call(s, "POST", f"/api/my/orders/{oid}/claim", json={"token": "sai"}), 404, "token sai")
    oid2, tok2, _j = new_order(role("cust"))
    t.code(call(s, "POST", f"/api/my/orders/{oid2}/claim", json={"token": tok2}), 404, "chiếm đơn của khách khác")


@case("HIS", "Đặt lại món", "Đặt lại: dựng giỏ từ đơn cũ với giá HIỆN TẠI (BR-04 chỉ áp cho đơn đã đặt)",
      "1. Khách đặt món giá 20.000\n2. Chủ quán đổi giá 25.000\n3. POST /api/my/orders/{id}/reorder", "20.000 -> 25.000",
      "items[0].unit_price=25000, old_unit_price=20000, price_changed=true", prio="Cao")
def _(t):
    uid, s = fresh_customer()
    d = mk_dish(S.shopA, "Món reorder", 20000)
    oid, _tk, _j = new_order(s, items=[{"dish_id": d, "quantity": 1}])
    dbx("UPDATE dishes SET price=25000 WHERE id=?", d)
    j = call(s, "POST", f"/api/my/orders/{oid}/reorder").json()
    it = j["items"][0]
    t.eq((it["unit_price"], it["old_unit_price"], it["price_changed"]), (25000, 20000, True), "(unit_price, old, changed)")


@case("HIS", "Đặt lại món", "Đặt lại: món đã hết bị bỏ qua kèm lý do",
      "1. Khách đặt món X\n2. Đánh dấu món X hết\n3. Reorder", "-", "items rỗng; skipped có món X, reason 'Món đã hết.'")
def _(t):
    uid, s = fresh_customer()
    d = mk_dish(S.shopA, "Món sẽ hết", 20000)
    oid, _tk, _j = new_order(s, items=[{"dish_id": d, "quantity": 1}])
    dbx("UPDATE dishes SET is_available=0 WHERE id=?", d)
    j = call(s, "POST", f"/api/my/orders/{oid}/reorder").json()
    t.eq(j["items"], [], "items")
    t.eq(j["skipped"][0]["reason"], "Món đã hết.", "lý do")


@case("HIS", "Đặt lại món", "Đặt lại khi quán đã bị khóa",
      "1. Admin khóa quán\n2. Reorder đơn cũ", "-", "HTTP 409 'Quán tạm ngưng nhận món.'")
def _(t):
    uid, s = fresh_customer()
    sid = mk_shop(S.ownerA, "APPROVED", "Quán sắp khóa")
    tb, _tok = mk_table(sid)
    d = mk_dish(sid)
    oid, _tk, _j = new_order(s, shop=sid, table=tb, items=[{"dish_id": d, "quantity": 1}])
    dbx("UPDATE shops SET status='LOCKED' WHERE id=?", sid)
    t.code(call(s, "POST", f"/api/my/orders/{oid}/reorder"), 409, "HTTP")


@case("HIS", "Đặt lại món", "Không đặt lại được đơn của người khác",
      "1. Khách 2 reorder đơn của khách 1", "-", "HTTP 404", kind="Bảo mật")
def _(t):
    oid, _tk, _j = new_order(role("cust"))
    t.code(call(role("cust2"), "POST", f"/api/my/orders/{oid}/reorder"), 404, "HTTP")


@case("HIS", "Gợi ý món", "Món bán chạy tính theo đơn HOÀN THÀNH; khách vãng lai nhận 'mine' rỗng",
      "1. Quán mới, 1 đơn hoàn thành 3 món X + 1 đơn chờ 5 món Y\n2. GET /api/shops/{id}/suggestions", "-", "popular chỉ có X; mine=[]")
def _(t):
    sid = mk_shop(S.ownerA, "APPROVED", "Quán gợi ý")
    tb, _tok = mk_table(sid)
    x, y = mk_dish(sid, "Món X"), mk_dish(sid, "Món Y")
    oid, _tk, _j = new_order(shop=sid, table=tb, items=[{"dish_id": x, "quantity": 3}])
    complete_order(oid)
    new_order(shop=sid, table=tb, items=[{"dish_id": y, "quantity": 5}])
    j = call(guest(), "GET", f"/api/shops/{sid}/suggestions").json()
    t.eq([p["dish_id"] for p in j["popular"]], [x], "popular")
    t.eq(j["mine"], [], "mine")


@case("HIS", "Gợi ý món", "'Bạn hay gọi': món khách đã gọi từ 2 đơn trở lên",
      "1. Khách đặt món X ở 2 đơn, món Y ở 1 đơn\n2. GET suggestions", "-", "mine chỉ có X")
def _(t):
    uid, s = fresh_customer()
    sid = mk_shop(S.ownerA, "APPROVED", "Quán gợi ý 2")
    tb, _tok = mk_table(sid)
    x, y = mk_dish(sid, "Món X"), mk_dish(sid, "Món Y")
    new_order(s, shop=sid, table=tb, items=[{"dish_id": x, "quantity": 1}])
    new_order(s, shop=sid, table=tb, items=[{"dish_id": x, "quantity": 1}, {"dish_id": y, "quantity": 1}])
    j = call(s, "GET", f"/api/shops/{sid}/suggestions").json()
    t.eq([m["dish_id"] for m in j["mine"]], [x], "mine")


@case("HIS", "Gợi ý món", "Gợi ý cho quán chưa duyệt/không tồn tại",
      "1. GET suggestions của quán PENDING", "-", "HTTP 404", kind="Bảo mật")
def _(t):
    t.code(call(guest(), "GET", f"/api/shops/{S.shopPending}/suggestions"), 404, "HTTP")


# ============================================================ CPL: Khiếu nại
def cplain(oid, tok=None, content="Món lên chậm và thiếu đá", s=None):
    return call(s or guest(), "POST", f"/api/orders/{oid}/complaints", json={"content": content, "token": tok or ""})


def prepared_order(s=None):
    oid, tok, _j = new_order(s)
    set_status(oid, "PREPARING")
    return oid, tok


@case("CPL", "Gửi khiếu nại", "Khách gửi khiếu nại bằng mã riêng của đơn đã được quán xử lý",
      "1. Đơn PREPARING\n2. POST /api/orders/{id}/complaints {content, token}", "content 24 ký tự", "HTTP 201, status=OPEN", prio="Cao")
def _(t):
    oid, tok = prepared_order()
    r = cplain(oid, tok)
    t.code(r, 201, "HTTP")
    t.eq(r.json()["status"], "OPEN", "status")


@case("CPL", "Gửi khiếu nại", "Không khiếu nại đơn đang chờ xác nhận (PENDING)",
      "1. Đơn PENDING\n2. POST complaint", "-", "HTTP 409 'Đơn đang chờ quán xác nhận...'", prio="Cao")
def _(t):
    oid, tok, _j = new_order()
    t.code(cplain(oid, tok), 409, "HTTP")


@case("CPL", "Gửi khiếu nại", "Nội dung khiếu nại 9 ký tự bị từ chối; 10 và 500 ký tự hợp lệ; 501 bị từ chối",
      "1. 9 ký tự\n2. 10 ký tự\n3. 500 ký tự\n4. 501 ký tự", "-", "400; 201; 201; 400", prio="Cao")
def _(t):
    oid, tok = prepared_order()
    t.code(cplain(oid, tok, "a" * 9), 400, "9 ký tự")
    t.code(cplain(oid, tok, "a" * 10), 201, "10 ký tự")
    oid2, tok2 = prepared_order()
    t.code(cplain(oid2, tok2, "b" * 500), 201, "500 ký tự")
    t.code(cplain(oid2, tok2, "b" * 501), 400, "501 ký tự")


@case("CPL", "Gửi khiếu nại", "Đơn đang có khiếu nại chưa xử lý xong thì không gửi thêm",
      "1. Gửi khiếu nại 1\n2. Gửi khiếu nại 2 khi chưa đóng", "-", "Lần 2 HTTP 409")
def _(t):
    oid, tok = prepared_order()
    cplain(oid, tok)
    t.code(cplain(oid, tok), 409, "HTTP")


@case("CPL", "Gửi khiếu nại", "Không token / sai token không khiếu nại được",
      "1. POST complaint không token", "-", "HTTP 404", kind="Bảo mật", prio="Cao")
def _(t):
    oid, tok = prepared_order()
    t.code(cplain(oid, ""), 404, "không token")
    t.code(cplain(oid, "sai"), 404, "sai token")


@case("CPL", "Xử lý khiếu nại (chủ quán)", "Chủ quán phản hồi khiếu nại -> REPLIED; khách thấy phản hồi",
      "1. Chủ A PUT /api/merchant/complaints/{id}/reply {owner_reply}\n2. Khách GET /api/orders/{id}/complaints?token", "-", "reply HTTP 200 status=REPLIED; khách thấy owner_reply", prio="Cao")
def _(t):
    oid, tok = prepared_order()
    cid = cplain(oid, tok).json()["id"]
    r = call(role("ownerA"), "PUT", f"/api/merchant/complaints/{cid}/reply", json={"owner_reply": "Xin lỗi, quán sẽ rút kinh nghiệm"})
    t.code(r, 200, "reply")
    t.eq(r.json()["status"], "REPLIED", "status")
    rows = call(guest(), "GET", f"/api/orders/{oid}/complaints", params={"token": tok}).json()
    t.eq(rows[0]["owner_reply"], "Xin lỗi, quán sẽ rút kinh nghiệm", "owner_reply khách thấy")


@case("CPL", "Xử lý khiếu nại (chủ quán)", "Phản hồi rỗng hoặc dài hơn 2000 ký tự bị từ chối",
      "1. owner_reply=' '\n2. owner_reply 2001 ký tự", "-", "Cả hai HTTP 400")
def _(t):
    oid, tok = prepared_order()
    cid = cplain(oid, tok).json()["id"]
    t.code(call(role("ownerA"), "PUT", f"/api/merchant/complaints/{cid}/reply", json={"owner_reply": " "}), 400, "rỗng")
    t.code(call(role("ownerA"), "PUT", f"/api/merchant/complaints/{cid}/reply", json={"owner_reply": "x" * 2001}), 400, "2001 ký tự")


@case("CPL", "Xử lý khiếu nại (chủ quán)", "Phải phản hồi trước khi đóng khiếu nại",
      "1. Đóng khiếu nại còn OPEN\n2. Phản hồi rồi đóng", "-", "Lần 1: HTTP 409; sau phản hồi: 200 CLOSED", prio="Cao")
def _(t):
    oid, tok = prepared_order()
    cid = cplain(oid, tok).json()["id"]
    t.code(call(role("ownerA"), "PUT", f"/api/merchant/complaints/{cid}/close", json={}), 409, "đóng khi chưa phản hồi")
    call(role("ownerA"), "PUT", f"/api/merchant/complaints/{cid}/reply", json={"owner_reply": "Đã xử lý"})
    r = call(role("ownerA"), "PUT", f"/api/merchant/complaints/{cid}/close", json={})
    t.code(r, 200, "đóng sau phản hồi")
    t.eq(r.json()["status"], "CLOSED", "status")


@case("CPL", "Xử lý khiếu nại (chủ quán)", "Khiếu nại đã đóng không sửa phản hồi được, nhưng khách gửi được khiếu nại mới",
      "1. Phản hồi + đóng\n2. Reply lần nữa\n3. Khách gửi khiếu nại mới", "-", "Reply: 409; khiếu nại mới: 201")
def _(t):
    oid, tok = prepared_order()
    cid = cplain(oid, tok).json()["id"]
    call(role("ownerA"), "PUT", f"/api/merchant/complaints/{cid}/reply", json={"owner_reply": "OK"})
    call(role("ownerA"), "PUT", f"/api/merchant/complaints/{cid}/close", json={})
    t.code(call(role("ownerA"), "PUT", f"/api/merchant/complaints/{cid}/reply", json={"owner_reply": "Sửa"}), 409, "sửa sau khi đóng")
    t.code(cplain(oid, tok, "Vẫn còn vấn đề khác nữa"), 201, "khiếu nại mới")


@case("CPL", "Xử lý khiếu nại (chủ quán)", "Mỗi đơn tối đa 5 khiếu nại",
      "1. Gửi - phản hồi - đóng 5 lần\n2. Gửi lần thứ 6", "-", "5 lần đầu 201; lần 6 HTTP 409 'tối đa 5 khiếu nại'")
def _(t):
    oid, tok = prepared_order()
    for i in range(5):
        r = cplain(oid, tok, f"Khiếu nại số {i + 1} về đơn hàng")
        assert r.status_code == 201, f"lần {i + 1} -> {r.status_code}"
        cid = r.json()["id"]
        call(role("ownerA"), "PUT", f"/api/merchant/complaints/{cid}/reply", json={"owner_reply": "OK"})
        call(role("ownerA"), "PUT", f"/api/merchant/complaints/{cid}/close", json={})
    r6 = cplain(oid, tok, "Khiếu nại thứ sáu của đơn")
    t.code(r6, 409, "lần 6")
    t.has(r6.json()["error"], "tối đa", "thông báo")


@case("CPL", "Xử lý khiếu nại (chủ quán)", "Chủ quán khác không phản hồi/đóng khiếu nại của quán không phải của mình",
      "1. Chủ B reply và close khiếu nại quán A", "-", "Cả hai HTTP 404", kind="Bảo mật", prio="Cao")
def _(t):
    oid, tok = prepared_order()
    cid = cplain(oid, tok).json()["id"]
    t.code(call(role("ownerB"), "PUT", f"/api/merchant/complaints/{cid}/reply", json={"owner_reply": "Hack"}), 404, "reply")
    t.code(call(role("ownerB"), "PUT", f"/api/merchant/complaints/{cid}/close", json={}), 404, "close")


@case("CPL", "Xử lý khiếu nại (chủ quán)", "Danh sách khiếu nại của chủ quán: chỉ quán mình, lọc status, tham số sai bị từ chối",
      "1. GET /api/merchant/complaints\n2. ?status=OPEN\n3. ?status=XYZ\n4. ?shop_id=quán B\n5. Khách gọi", "-",
      "200 (chỉ quán A); lọc OPEN đúng; XYZ: 400; shop_id B: 403; khách: 403", prio="Cao")
def _(t):
    oid, tok = prepared_order()
    cplain(oid, tok)
    j = call(role("ownerA"), "GET", "/api/merchant/complaints?limit=100").json()
    t.ok(all(c["shop_id"] != S.shopB for c in j["items"]), "chỉ quán A", j["total"])
    o = call(role("ownerA"), "GET", "/api/merchant/complaints?status=OPEN&limit=100").json()
    t.ok(o["items"] and all(c["status"] == "OPEN" for c in o["items"]), "lọc OPEN", o["total"])
    t.code(call(role("ownerA"), "GET", "/api/merchant/complaints?status=XYZ"), 400, "status=XYZ")
    t.code(call(role("ownerA"), "GET", f"/api/merchant/complaints?shop_id={S.shopB}"), 403, "shop_id quán B")
    t.code(call(role("cust"), "GET", "/api/merchant/complaints"), 403, "khách")


@case("CPL", "Khiếu nại của khách", "Khách đăng nhập xem khiếu nại của mình; khiếu nại ẩn danh chuyển theo tài khoản khi claim đơn",
      "1. Khách vãng lai khiếu nại đơn\n2. Khách đăng nhập claim đơn\n3. GET /api/my/complaints", "-", "Khiếu nại xuất hiện trong /api/my/complaints")
def _(t):
    uid, s = fresh_customer()
    oid, tok = prepared_order()
    cplain(oid, tok)
    call(s, "POST", f"/api/my/orders/{oid}/claim", json={"token": tok})
    rows = call(s, "GET", "/api/my/complaints").json()
    t.ok(oid in {c["order_id"] for c in rows}, "khiếu nại theo tài khoản", len(rows))


# ============================================================ REV: Doanh thu
def rev_shop():
    sid = mk_shop(S.ownerA, "APPROVED", "Quán doanh thu")
    tb, _tok = mk_table(sid)
    d = mk_dish(sid, "Món DT", 10000)
    return sid, tb, d


def rev_orders(sid, tb, d):
    ids = {}
    for key, qty in (("c1", 1), ("c2", 2), ("x", 1), ("p", 1)):
        ids[key] = new_order(shop=sid, table=tb, items=[{"dish_id": d, "quantity": qty}])[0]
    complete_order(ids["c1"])
    complete_order(ids["c2"])
    set_status(ids["x"], "CANCELLED", reason="Test")
    return ids


@case("REV", "Thống kê doanh thu", "Doanh thu hôm nay chỉ tính đơn hoàn thành",
      "1. Quán có 2 đơn COMPLETED (10.000 + 20.000), 1 hủy, 1 chờ\n2. GET /api/revenue?shop_id&range=today", "-",
      "orders=4, completed=2, cancelled=1, revenue=30000, average=15000", prio="Cao")
def _(t):
    sid, tb, d = rev_shop()
    rev_orders(sid, tb, d)
    j = call(role("ownerA"), "GET", f"/api/revenue?shop_id={sid}&range=today").json()
    s = j["summary"]
    t.eq((s["orders"], s["completed"], s["cancelled"], s["revenue"], s["average"]), (4, 2, 1, 30000, 15000), "(orders, completed, cancelled, revenue, average)")


@case("REV", "Thống kê doanh thu", "Số đơn đang chờ / đang làm không phụ thuộc khoảng ngày",
      "1. Quán có 1 PENDING, 1 PREPARING\n2. GET revenue range=today", "-", "now.pending=1, now.working=1")
def _(t):
    sid, tb, d = rev_shop()
    new_order(shop=sid, table=tb, items=[{"dish_id": d, "quantity": 1}])
    o2, _tk, _j = new_order(shop=sid, table=tb, items=[{"dish_id": d, "quantity": 1}])
    set_status(o2, "PREPARING")
    j = call(role("ownerA"), "GET", f"/api/revenue?shop_id={sid}&range=today").json()
    t.eq((j["now"]["pending"], j["now"]["working"]), (1, 1), "(pending, working)")


@case("REV", "Thống kê doanh thu", "Món bán chạy xếp theo số lượng (chỉ đơn hoàn thành)",
      "1. 2 đơn hoàn thành tổng 3 phần món DT\n2. Xem dishes", "-", "dishes[0] = Món DT, quantity=3, revenue=30000")
def _(t):
    sid, tb, d = rev_shop()
    rev_orders(sid, tb, d)
    j = call(role("ownerA"), "GET", f"/api/revenue?shop_id={sid}&range=today").json()
    t.eq((j["dishes"][0]["name"], j["dishes"][0]["quantity"], j["dishes"][0]["revenue"]), ("Món DT", 3, 30000), "(tên, SL, doanh thu)")


@case("REV", "Thống kê doanh thu", "Chuỗi theo ngày điền đủ các ngày kể cả ngày không có đơn (range=7d)",
      "1. GET revenue range=7d", "-", "series có đúng 7 phần tử, group=day")
def _(t):
    sid, tb, d = rev_shop()
    j = call(role("ownerA"), "GET", f"/api/revenue?shop_id={sid}&range=7d").json()
    t.eq(len(j["series"]), 7, "số điểm trong series")


@case("REV", "Thống kê doanh thu", "Đơn cũ 40 ngày không tính vào 7d/30d nhưng tính khi chọn from-to bao phủ",
      "1. Đơn COMPLETED created_at = 40 ngày trước\n2. revenue 30d\n3. revenue from/to bao phủ", "-", "30d: revenue=0; from/to: revenue=10000", prio="Cao")
def _(t):
    sid, tb, d = rev_shop()
    oid = new_order(shop=sid, table=tb, items=[{"dish_id": d, "quantity": 1}])[0]
    complete_order(oid)
    old = (datetime.now(timezone.utc) - timedelta(days=40)).strftime("%Y-%m-%d %H:%M:%S")
    dbx("UPDATE orders SET created_at=? WHERE id=?", old, oid)
    r30 = call(role("ownerA"), "GET", f"/api/revenue?shop_id={sid}&range=30d").json()
    t.eq(r30["summary"]["revenue"], 0, "revenue 30d")
    a = (today_vn() - timedelta(days=45)).isoformat()
    b = today_vn().isoformat()
    rr = call(role("ownerA"), "GET", f"/api/revenue?shop_id={sid}&from={a}&to={b}").json()
    t.eq(rr["summary"]["revenue"], 10000, "revenue from/to")


@case("REV", "Thống kê doanh thu", "Nhóm theo tháng (group=month)",
      "1. GET revenue range=month&group=month", "-", "HTTP 200, key dạng YYYY-MM, group=month")
def _(t):
    sid, tb, d = rev_shop()
    j = call(role("ownerA"), "GET", f"/api/revenue?shop_id={sid}&range=month&group=month").json()
    t.ok(re.fullmatch(r"\d{4}-\d{2}", j["series"][0]["key"]), "key dạng YYYY-MM", j["series"][0]["key"])
    t.eq(j["group"], "month", "group")


@case("REV", "Thống kê doanh thu", "Tham số không hợp lệ: range, group, from/to đảo ngược, thiếu to, vượt 366 ngày, thiếu shop_id",
      "1. range=year\n2. group=week\n3. from>to\n4. chỉ có from\n5. khoảng 367 ngày\n6. không shop_id", "-", "Tất cả HTTP 400", prio="Cao")
def _(t):
    sid, tb, d = rev_shop()
    base = f"/api/revenue?shop_id={sid}"
    t.code(call(role("ownerA"), "GET", base + "&range=year"), 400, "range=year")
    t.code(call(role("ownerA"), "GET", base + "&group=week"), 400, "group=week")
    t.code(call(role("ownerA"), "GET", base + "&from=2026-05-02&to=2026-05-01"), 400, "from > to")
    t.code(call(role("ownerA"), "GET", base + "&from=2026-05-01"), 400, "chỉ có from")
    t.code(call(role("ownerA"), "GET", base + "&from=2025-01-01&to=2026-01-02"), 400, "367 ngày")
    t.code(call(role("ownerA"), "GET", "/api/revenue?range=today"), 400, "thiếu shop_id")


@case("REV", "Thống kê doanh thu", "Khoảng đúng 366 ngày hợp lệ (biên)",
      "1. from=2025-01-01&to=2026-01-01 (366 ngày)", "-", "HTTP 200")
def _(t):
    sid, tb, d = rev_shop()
    t.code(call(role("ownerA"), "GET", f"/api/revenue?shop_id={sid}&from=2025-01-01&to=2026-01-01"), 200, "HTTP")


@case("REV", "Thống kê doanh thu", "Phân quyền: chủ quán khác 403, quán không tồn tại 404, khách 403, guest 401, admin xem được",
      "1. Chủ B xem quán A\n2. shop_id=999999\n3. Khách\n4. Guest\n5. Admin", "-", "403; 404; 403; 401; 200", prio="Cao", kind="Bảo mật")
def _(t):
    t.code(call(role("ownerB"), "GET", f"/api/revenue?shop_id={S.shopA}&range=today"), 403, "chủ B")
    t.code(call(role("ownerA"), "GET", "/api/revenue?shop_id=999999&range=today"), 404, "quán không tồn tại")
    t.code(call(role("cust"), "GET", f"/api/revenue?shop_id={S.shopA}"), 403, "khách")
    t.code(call(guest(), "GET", f"/api/revenue?shop_id={S.shopA}"), 401, "guest")
    t.code(call(role("admin"), "GET", f"/api/revenue?shop_id={S.shopA}&range=today"), 200, "admin")


# ============================================================ QR: ảnh QR thanh toán
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
WEBP = b"RIFF\x00\x00\x00\x00WEBP" + b"\x00" * 64


def upload(who, sid, data, name="qr.png", ctype="image/png"):
    return call(role(who), "POST", f"/api/shops/{sid}/qr", files={"file": (name, data, ctype)})


@case("QR", "Ảnh QR thanh toán", "Chủ quán tải ảnh PNG hợp lệ; ảnh được phục vụ kèm nosniff",
      "1. POST /api/shops/{id}/qr (file PNG)\n2. GET đường dẫn ảnh", "PNG 72 byte", "HTTP 200, payment_qr_image=/uploads/<32 hex>.png; GET ảnh 200 với X-Content-Type-Options=nosniff", prio="Cao", pre=PRE_A)
def _(t):
    sid = mk_shop(S.ownerA, "APPROVED", "Quán QR")
    r = upload("ownerA", sid, PNG)
    t.code(r, 200, "upload")
    path = r.json()["payment_qr_image"]
    t.ok(re.fullmatch(r"/uploads/[0-9a-f]{32}\.png", path), "tên file ngẫu nhiên", path)
    g = call(guest(), "GET", path)
    t.code(g, 200, "GET ảnh")
    t.eq(g.headers.get("X-Content-Type-Options"), "nosniff", "X-Content-Type-Options")


@case("QR", "Ảnh QR thanh toán", "Chấp nhận JPG và WEBP",
      "1. Tải JPG\n2. Tải WEBP", "-", "Cả hai HTTP 200, đuôi .jpg và .webp", pre=PRE_A)
def _(t):
    sid = mk_shop(S.ownerA, "APPROVED", "Quán QR2")
    t.has(upload("ownerA", sid, JPG, "a.jpg", "image/jpeg").json()["payment_qr_image"], ".jpg", "JPG")
    t.has(upload("ownerA", sid, WEBP, "a.webp", "image/webp").json()["payment_qr_image"], ".webp", "WEBP")


@case("QR", "Ảnh QR thanh toán", "Từ chối file giả ảnh (nội dung không phải ảnh dù đuôi .png)",
      "1. Tải file text đặt tên qr.png, Content-Type image/png", "-", "HTTP 400 'Chỉ nhận ảnh PNG, JPG hoặc WEBP.'", prio="Cao", kind="Bảo mật", pre=PRE_A)
def _(t):
    sid = mk_shop(S.ownerA, "APPROVED", "Quán QR3")
    t.code(upload("ownerA", sid, b"<script>alert(1)</script>"), 400, "HTTP")


@case("QR", "Ảnh QR thanh toán", "Ảnh > 1 MB bị từ chối",
      "1. Tải PNG 1.000.001 byte", "-", "HTTP 400 'Ảnh tối đa 1 MB.'", pre=PRE_A)
def _(t):
    sid = mk_shop(S.ownerA, "APPROVED", "Quán QR4")
    t.code(upload("ownerA", sid, PNG + b"\x00" * (1_000_001 - len(PNG))), 400, "HTTP")


@case("QR", "Ảnh QR thanh toán", "Không chọn file",
      "1. POST /qr không có file", "-", "HTTP 400 'Chưa chọn ảnh.'", pre=PRE_A)
def _(t):
    sid = mk_shop(S.ownerA, "APPROVED", "Quán QR5")
    t.code(call(role("ownerA"), "POST", f"/api/shops/{sid}/qr", data={"x": "1"}), 400, "HTTP")


@case("QR", "Ảnh QR thanh toán", "Chủ quán khác / chưa đăng nhập không tải ảnh cho quán không phải của mình",
      "1. Chủ B upload cho quán A\n2. Guest upload", "-", "403; 401", kind="Bảo mật", prio="Cao")
def _(t):
    t.code(upload("ownerB", S.shopA, PNG), 403, "chủ B")
    t.code(call(guest(), "POST", f"/api/shops/{S.shopA}/qr", files={"file": ("q.png", PNG, "image/png")}), 401, "guest")


@case("QR", "Ảnh QR thanh toán", "Tải ảnh mới thì ảnh cũ bị xóa khỏi máy chủ",
      "1. Tải ảnh 1\n2. Tải ảnh 2\n3. GET đường dẫn ảnh 1", "-", "Ảnh 1 -> 404; ảnh 2 -> 200")
def _(t):
    sid = mk_shop(S.ownerA, "APPROVED", "Quán QR6")
    p1 = upload("ownerA", sid, PNG).json()["payment_qr_image"]
    p2 = upload("ownerA", sid, JPG, "b.jpg", "image/jpeg").json()["payment_qr_image"]
    t.code(call(guest(), "GET", p1), 404, "ảnh cũ")
    t.code(call(guest(), "GET", p2), 200, "ảnh mới")


@case("QR", "Ảnh QR thanh toán", "Không truy cập được file ngoài thư mục uploads qua /uploads/",
      "1. GET /uploads/abc.png\n2. GET /uploads/..%2fapp.py", "-", "Cả hai HTTP 404", kind="Bảo mật", prio="Cao")
def _(t):
    t.code(call(guest(), "GET", "/uploads/abc.png"), 404, "tên không hợp lệ")
    t.code(call(guest(), "GET", "/uploads/..%2fapp.py"), 404, "path traversal")


# ============================================================ SEC: tĩnh & bảo mật chung
@case("SEC", "Trang tĩnh", "Các trang chính phục vụ được (HTTP 200)",
      "1. GET /, /index.html, /customer/home.html, /merchant/login.html, /admin/shops.html, /css/style.css, /js/app.js", "-", "Tất cả HTTP 200", prio="Cao", kind="Giao diện")
def _(t):
    for p in ("/", "/index.html", "/customer/home.html", "/merchant/login.html", "/admin/shops.html", "/admin/dashboard.html", "/css/style.css", "/js/app.js"):
        t.code(call(guest(), "GET", p), 200, p)


@case("SEC", "Trang tĩnh", "Không lộ mã nguồn, CSDL, cấu hình qua web",
      "1. GET /app.py, /schema.sql, /seed_data.py, /mailer.py, /.env.example, /requirements.txt, /database.db, /tests/test_admin.py", "-", "Tất cả HTTP 404", prio="Cao", kind="Bảo mật")
def _(t):
    for p in ("/app.py", "/schema.sql", "/seed_data.py", "/mailer.py", "/.env.example", "/requirements.txt", "/database.db", "/tests/test_admin.py", "/admin_api.py"):
        t.code(call(guest(), "GET", p), 404, p)


@case("SEC", "Trang tĩnh", "Chặn path traversal (../ và %2e%2e) ra khỏi thư mục công khai",
      "1. Gửi request thô GET /css/../app.py\n2. GET /css/%2e%2e/app.py", "-", "Không trả mã nguồn app.py (404 hoặc nội dung khác)", prio="Cao", kind="Bảo mật")
def _(t):
    for raw in ("/css/../app.py", "/css/%2e%2e/app.py", "/js/../../etc/passwd"):
        c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=10)
        c.request("GET", raw)
        resp = c.getresponse()
        body = resp.read().decode("utf-8", "replace")
        t.ok("app = Flask" not in body and "root:" not in body, f"{raw} không lộ file (HTTP {resp.status})")


@case("SEC", "API chung", "Không đọc/liệt kê bảng users qua API chung",
      "1. GET /api/users\n2. GET /api/users/1", "-", "Cả hai HTTP 405", prio="Cao", kind="Bảo mật")
def _(t):
    t.code(call(role("admin"), "GET", "/api/users"), 405, "/api/users")
    t.code(call(role("admin"), "GET", "/api/users/1"), 405, "/api/users/1")


@case("SEC", "API chung", "Bảng không tồn tại trả 404 dạng JSON",
      "1. GET /api/khongco", "-", "HTTP 404, body JSON có trường error", kind="Bảo mật")
def _(t):
    r = call(guest(), "GET", "/api/khongco")
    t.code(r, 404, "HTTP")
    t.ok("error" in r.json(), "có trường error")


@case("SEC", "API chung", "Lọc theo cột không tồn tại / password_hash bị từ chối",
      "1. GET /api/shops?password_hash=x\n2. GET /api/shops?khongco=1", "-", "Cả hai HTTP 400", kind="Bảo mật", prio="Cao")
def _(t):
    t.code(call(guest(), "GET", "/api/shops?password_hash=x"), 400, "password_hash")
    t.code(call(guest(), "GET", "/api/shops?khongco=1"), 400, "cột lạ")


@case("SEC", "API chung", "SQL injection qua giá trị lọc không có tác dụng",
      "1. GET /api/shops?name=x' OR '1'='1\n2. GET /api/shops?id;DROP TABLE shops=1", "-", "1: HTTP 200 và danh sách rỗng; 2: HTTP 400; bảng shops còn nguyên", prio="Cao", kind="Bảo mật")
def _(t):
    r = call(guest(), "GET", "/api/shops", params={"name": "x' OR '1'='1"})
    t.code(r, 200, "giá trị injection")
    t.eq(r.json(), [], "kết quả")
    t.code(call(guest(), "GET", "/api/shops", params={"id;DROP TABLE shops": "1"}), 400, "tên cột injection")
    t.ok(dbone("SELECT COUNT(*) FROM shops") > 0, "bảng shops còn dữ liệu")


@case("SEC", "API chung", "JSON sai cú pháp / sai Content-Type",
      "1. POST /api/login body '{bad' (JSON)\n2. POST với text/plain", "-", "400 và 415, không lỗi 500", kind="Bảo mật")
def _(t):
    t.code(call(guest(), "POST", "/api/login", data="{bad", headers={"Content-Type": "application/json"}), 400, "JSON sai")
    t.code(call(guest(), "POST", "/api/login", data='{"a":1}', headers={"Content-Type": "text/plain"}), 415, "text/plain")


@case("SEC", "API chung", "Giới hạn kích thước body 2 MB",
      "1. POST /api/login với body 3 MB", "-", "HTTP 413", kind="Bảo mật")
def _(t):
    r = call(guest(), "POST", "/api/login", json={"email": "a@b.vn", "password": "x" * 3_000_000})
    t.code(r, 413, "HTTP")


@case("SEC", "API chung", "Phương thức không hỗ trợ trả 405 dạng JSON",
      "1. DELETE /api/me", "-", "HTTP 405, body JSON")
def _(t):
    r = call(role("cust"), "DELETE", "/api/me")
    t.code(r, 405, "HTTP")
    t.ok("error" in r.json(), "body JSON có error")


@case("SEC", "API chung", "Không bật CORS cho domain lạ",
      "1. GET /api/shops với Origin: https://evil.example", "-", "Phản hồi không có Access-Control-Allow-Origin", kind="Bảo mật")
def _(t):
    r = call(guest(), "GET", "/api/shops", headers={"Origin": "https://evil.example"})
    t.ok("Access-Control-Allow-Origin" not in r.headers, "không có header CORS")


@case("SEC", "API chung", "Không lộ password_hash ở bất kỳ phản hồi nào (me, shops, admin users)",
      "1. Gọi /api/me, /api/shops, /api/admin/users và tìm 'password_hash'", "-", "Không phản hồi nào chứa 'password_hash'", prio="Cao", kind="Bảo mật")
def _(t):
    for who, p in (("cust", "/api/me"), ("admin", "/api/shops"), ("admin", "/api/admin/users?limit=100")):
        t.ok("password_hash" not in call(role(who), "GET", p).text, f"{p} không lộ password_hash")


@case("SEC", "API chung", "Không lộ access_hash của đơn cho chủ quán và danh sách đơn",
      "1. Chủ A GET /api/orders và chi tiết đơn", "-", "Không có access_hash và user_id trong phản hồi", prio="Cao", kind="Bảo mật")
def _(t):
    oid, _tk, _j = new_order()
    txt = call(role("ownerA"), "GET", "/api/orders?limit=5").text + call(role("ownerA"), "GET", f"/api/orders/{oid}").text
    t.ok("access_hash" not in txt and "user_id" not in txt, "không lộ access_hash/user_id")
