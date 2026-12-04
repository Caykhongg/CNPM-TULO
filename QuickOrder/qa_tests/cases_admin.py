from fw import *

PRE_ADMIN = "Đã đăng nhập admin@qa.vn; có quán Quán chờ duyệt (PENDING) của chủ quán A"


def pending_shop(owner=None, name="Quán chờ"):
    return mk_shop(owner or S.ownerA, "PENDING", name)


# ============================================================ SHOP: tạo quán + duyệt quán
@case("SHOP", "Chủ quán tạo quán", "Chủ quán tạo quán mới -> trạng thái PENDING, thuộc về người tạo",
      "1. Chủ quán A POST /api/shops {name, address, phone, open_time, close_time}", "name='Quán Mới', 08:00-22:00",
      "HTTP 201, status=PENDING, owner_id = id chủ quán A", prio="Cao", pre="Đã đăng nhập chủ quán A")
def _(t):
    r = call(role("ownerA"), "POST", "/api/shops", json={"name": "Quán Mới", "address": "1 Test", "phone": "0900000001",
                                                          "open_time": "08:00", "close_time": "22:00"})
    t.code(r, 201, "HTTP")
    t.eq(r.json()["status"], "PENDING", "status")
    t.eq(r.json()["owner_id"], S.ownerA, "owner_id")


@case("SHOP", "Chủ quán tạo quán", "Chủ quán cố tình tự đặt status=APPROVED và owner_id người khác khi tạo",
      "1. POST /api/shops kèm status=APPROVED, owner_id = chủ B", "status=APPROVED, owner_id=B", "Vẫn PENDING và owner_id = chủ A (BR duyệt quán)",
      prio="Cao", kind="Bảo mật", pre="Đã đăng nhập chủ quán A")
def _(t):
    r = call(role("ownerA"), "POST", "/api/shops", json={"name": "Hack", "address": "x", "phone": "0900000001",
                                                          "status": "APPROVED", "owner_id": S.ownerB})
    t.code(r, 201, "HTTP")
    t.eq(r.json()["status"], "PENDING", "status")
    t.eq(r.json()["owner_id"], S.ownerA, "owner_id")


@case("SHOP", "Chủ quán tạo quán", "Khách (customer) không được tạo quán",
      "1. Khách POST /api/shops", "-", "HTTP 403", kind="Bảo mật", pre="Đã đăng nhập tài khoản khách")
def _(t):
    t.code(call(role("cust"), "POST", "/api/shops", json={"name": "x", "address": "x", "phone": "0900000001"}), 403, "HTTP")


@case("SHOP", "Chủ quán tạo quán", "Chưa đăng nhập không được tạo quán",
      "1. POST /api/shops không cookie", "-", "HTTP 401", kind="Bảo mật")
def _(t):
    t.code(call(guest(), "POST", "/api/shops", json={"name": "x", "address": "x", "phone": "0900000001"}), 401, "HTTP")


@case("SHOP", "Chủ quán tạo quán", "Tạo quán thiếu trường bắt buộc (không có name)",
      "1. POST /api/shops chỉ có address, phone", "thiếu name", "HTTP 4xx (400/409), không lỗi 500, không tạo quán", pre="Đã đăng nhập chủ quán A")
def _(t):
    n = dbone("SELECT COUNT(*) FROM shops")
    r = call(role("ownerA"), "POST", "/api/shops", json={"address": "x", "phone": "0900000001"})
    t.one_of(r.status_code, (400, 409), "HTTP")
    t.eq(dbone("SELECT COUNT(*) FROM shops"), n, "số quán")


@case("SHOP", "Duyệt quán (Admin)", "Admin xem tất cả quán mọi trạng thái",
      "1. Admin GET /api/shops", "có quán APPROVED, PENDING, REJECTED, LOCKED", "Danh sách chứa đủ cả 4 trạng thái", prio="Cao", pre=PRE_ADMIN)
def _(t):
    mk_shop(S.ownerB, "REJECTED", "Bị từ chối")
    mk_shop(S.ownerB, "LOCKED", "Bị khóa")
    st = {s["status"] for s in call(role("admin"), "GET", "/api/shops").json()}
    t.ok({"APPROVED", "PENDING", "REJECTED", "LOCKED"} <= st, "đủ 4 trạng thái", sorted(st))


@case("SHOP", "Duyệt quán (Admin)", "Admin DUYỆT quán chờ duyệt -> APPROVED, khách xem được",
      "1. Admin PUT /api/shops/{id} status=APPROVED\n2. Khách (chưa đăng nhập) GET /api/shops/{id}", "quán PENDING",
      "HTTP 200 status=APPROVED; khách GET quán = 200", prio="Cao", pre=PRE_ADMIN)
def _(t):
    sid = pending_shop()
    t.code(call(guest(), "GET", f"/api/shops/{sid}"), 404, "khách xem trước khi duyệt")
    r = call(role("admin"), "PUT", f"/api/shops/{sid}", json={"status": "APPROVED", "status_note": ""})
    t.code(r, 200, "duyệt")
    t.eq(r.json()["status"], "APPROVED", "status")
    t.code(call(guest(), "GET", f"/api/shops/{sid}"), 200, "khách xem sau khi duyệt")


@case("SHOP", "Duyệt quán (Admin)", "Admin TỪ CHỐI quán kèm lý do",
      "1. Admin PUT status=REJECTED, status_note='Thiếu giấy phép'", "note='Thiếu giấy phép'", "HTTP 200, status=REJECTED, status_note lưu đúng; khách vẫn không thấy quán", prio="Cao", pre=PRE_ADMIN)
def _(t):
    sid = pending_shop()
    r = call(role("admin"), "PUT", f"/api/shops/{sid}", json={"status": "REJECTED", "status_note": "Thiếu giấy phép"})
    t.code(r, 200, "HTTP")
    t.eq(r.json()["status"], "REJECTED", "status")
    t.eq(r.json()["status_note"], "Thiếu giấy phép", "status_note")
    t.code(call(guest(), "GET", f"/api/shops/{sid}"), 404, "khách xem")


@case("SHOP", "Duyệt quán (Admin)", "Admin KHÓA quán đang hoạt động: quán biến mất với khách, không đặt món được",
      "1. Admin PUT status=LOCKED\n2. Khách GET quán\n3. Khách POST /api/orders vào quán đó", "quán APPROVED",
      "Khách GET = 404; tạo đơn HTTP 404 'Quán không tồn tại hoặc chưa được duyệt'", prio="Cao", pre=PRE_ADMIN)
def _(t):
    sid = mk_shop(S.ownerA, "APPROVED", "Quán sẽ khóa")
    tb, _tok = mk_table(sid)
    d = mk_dish(sid)
    t.code(call(role("admin"), "PUT", f"/api/shops/{sid}", json={"status": "LOCKED", "status_note": "Vi phạm"}), 200, "khóa")
    t.code(call(guest(), "GET", f"/api/shops/{sid}"), 404, "khách xem quán bị khóa")
    r = place(shop=sid, table=tb, items=[{"dish_id": d, "quantity": 1}])
    t.code(r, 404, "đặt món vào quán bị khóa")


@case("SHOP", "Duyệt quán (Admin)", "Admin MỞ KHÓA quán: quán hoạt động lại, ghi chú được xóa",
      "1. Quán LOCKED\n2. Admin PUT status=APPROVED, status_note=''\n3. Khách đặt món", "quán LOCKED, note='Vi phạm'",
      "HTTP 200 status=APPROVED, note rỗng; đặt món thành công 201", prio="Cao", pre=PRE_ADMIN)
def _(t):
    sid = mk_shop(S.ownerA, "LOCKED", "Quán bị khóa")
    dbx("UPDATE shops SET status_note='Vi phạm' WHERE id=?", sid)
    tb, _tok = mk_table(sid)
    d = mk_dish(sid)
    r = call(role("admin"), "PUT", f"/api/shops/{sid}", json={"status": "APPROVED", "status_note": ""})
    t.code(r, 200, "mở khóa")
    t.eq(r.json()["status_note"], "", "status_note")
    t.code(place(shop=sid, table=tb, items=[{"dish_id": d, "quantity": 1}]), 201, "đặt món sau mở khóa")


@case("SHOP", "Duyệt quán (Admin)", "Admin đặt trạng thái không hợp lệ ('HACKED')",
      "1. Admin PUT /api/shops/{id} status='HACKED'", "status=HACKED", "HTTP 4xx (400/409), trạng thái quán không đổi, không lỗi 500", pre=PRE_ADMIN)
def _(t):
    sid = pending_shop()
    r = call(role("admin"), "PUT", f"/api/shops/{sid}", json={"status": "HACKED"})
    t.one_of(r.status_code, (400, 409), "HTTP")
    t.eq(dbone("SELECT status FROM shops WHERE id=?", sid), "PENDING", "status trong DB")


@case("SHOP", "Duyệt quán (Admin)", "Chủ quán không tự duyệt quán của mình (status bị bỏ qua)",
      "1. Chủ A PUT /api/shops/{id} status=APPROVED trên quán PENDING của mình", "status=APPROVED", "HTTP 200 nhưng status vẫn PENDING", prio="Cao", kind="Bảo mật", pre="Đã đăng nhập chủ quán A")
def _(t):
    sid = pending_shop()
    r = call(role("ownerA"), "PUT", f"/api/shops/{sid}", json={"status": "APPROVED", "name": "Tên mới"})
    t.code(r, 200, "HTTP")
    t.eq(r.json()["status"], "PENDING", "status")
    t.eq(r.json()["name"], "Tên mới", "tên vẫn được sửa")


@case("SHOP", "Duyệt quán (Admin)", "Quán bị từ chối: chủ sửa và lưu -> gửi duyệt lại (PENDING, xóa ghi chú) (UC-36)",
      "1. Quán REJECTED có note\n2. Chủ A PUT sửa địa chỉ", "quán REJECTED", "status=PENDING, status_note rỗng", prio="Cao", pre="Quán REJECTED của chủ A")
def _(t):
    sid = mk_shop(S.ownerA, "REJECTED", "Bị từ chối")
    dbx("UPDATE shops SET status_note='Sai địa chỉ' WHERE id=?", sid)
    r = call(role("ownerA"), "PUT", f"/api/shops/{sid}", json={"address": "Địa chỉ đúng"})
    t.code(r, 200, "HTTP")
    t.eq(r.json()["status"], "PENDING", "status")
    t.eq(r.json()["status_note"], "", "status_note")


@case("SHOP", "Phân quyền quán", "Chủ quán không sửa được quán của chủ khác",
      "1. Chủ B PUT /api/shops/{quán của A}", "-", "HTTP 403", prio="Cao", kind="Bảo mật", pre="Đã đăng nhập chủ quán B")
def _(t):
    t.code(call(role("ownerB"), "PUT", f"/api/shops/{S.shopA}", json={"name": "Chiếm quyền"}), 403, "HTTP")
    t.eq(dbone("SELECT name FROM shops WHERE id=?", S.shopA), "Quán A", "tên quán không đổi")


@case("SHOP", "Phân quyền quán", "Chủ quán không xóa được quán; admin xóa được",
      "1. Chủ A DELETE /api/shops/{id}\n2. Admin DELETE cùng quán", "quán trống", "Chủ: 403; Admin: 204 và quán biến mất", prio="Cao", pre=PRE_ADMIN)
def _(t):
    sid = pending_shop()
    t.code(call(role("ownerA"), "DELETE", f"/api/shops/{sid}"), 403, "chủ xóa")
    t.code(call(role("admin"), "DELETE", f"/api/shops/{sid}"), 204, "admin xóa")
    t.eq(dbone("SELECT COUNT(*) FROM shops WHERE id=?", sid), 0, "quán còn trong DB")


@case("SHOP", "Phạm vi hiển thị", "Khách chưa đăng nhập chỉ thấy quán APPROVED",
      "1. GET /api/shops không cookie", "-", "Mọi quán trả về đều APPROVED", prio="Cao", kind="Bảo mật")
def _(t):
    st = {s["status"] for s in call(guest(), "GET", "/api/shops").json()}
    t.eq(st, {"APPROVED"}, "tập trạng thái")


@case("SHOP", "Phạm vi hiển thị", "Chủ quán thấy quán của mình (mọi trạng thái) + quán đã duyệt của người khác",
      "1. Chủ B GET /api/shops", "-", "Có quán PENDING của B (nếu có), KHÔNG có quán PENDING của A", kind="Bảo mật", pre="Đã đăng nhập chủ quán B")
def _(t):
    mine = mk_shop(S.ownerB, "PENDING", "Pending của B")
    rows = call(role("ownerB"), "GET", "/api/shops").json()
    ids = {s["id"] for s in rows}
    t.ok(mine in ids, "thấy quán PENDING của chính mình")
    t.ok(S.shopPending not in ids, "không thấy quán PENDING của chủ A")


@case("SHOP", "Phạm vi hiển thị", "Khách không xem được chi tiết quán PENDING qua id",
      "1. GET /api/shops/{id quán PENDING}", "-", "HTTP 404", kind="Bảo mật")
def _(t):
    t.code(call(guest(), "GET", f"/api/shops/{S.shopPending}"), 404, "HTTP")


@case("SHOP", "Phạm vi hiển thị", "Thực đơn của quán chưa duyệt không hiển thị với khách (BR-06)",
      "1. Tạo món trong quán PENDING\n2. Khách GET /api/dishes?shop_id={id}", "quán PENDING có 1 món", "Danh sách rỗng", prio="Cao", kind="Bảo mật")
def _(t):
    d = mk_dish(S.shopPending, "Món ẩn")
    rows = call(guest(), "GET", f"/api/dishes?shop_id={S.shopPending}").json()
    t.eq(rows, [], "danh sách món")
    t.code(call(guest(), "GET", f"/api/dishes/{d}"), 404, "chi tiết món")


@case("SHOP", "Phạm vi hiển thị", "Lọc quán theo owner_id chỉ trả quán của người đó (dùng cho myShop)",
      "1. Chủ A GET /api/shops?owner_id={A}", "-", "Mọi quán trả về có owner_id = A", pre="Đã đăng nhập chủ quán A")
def _(t):
    rows = call(role("ownerA"), "GET", f"/api/shops?owner_id={S.ownerA}").json()
    t.ok(rows and all(r["owner_id"] == S.ownerA for r in rows), "tất cả thuộc A", len(rows))


# ============================================================ AU: Admin quản lý người dùng
def _admin_get(path, who="admin"):
    return call(role(who), "GET", path)


@case("AU", "Phân quyền", "Chặn truy cập API quản trị: chưa đăng nhập 401, chủ quán 403, khách 403",
      "1. Gọi GET /api/admin/users, GET /api/admin/statistics, PUT /api/admin/users/{id}/status với 3 loại người dùng", "guest / owner / customer",
      "Guest -> 401; owner và customer -> 403 cho cả 3 endpoint", prio="Cao", kind="Bảo mật")
def _(t):
    paths = [("GET", "/api/admin/users", None), ("GET", "/api/admin/statistics", None),
             ("PUT", f"/api/admin/users/{S.cust}/status", {"is_active": False})]
    for who, code in (("guest", 401), ("ownerA", 403), ("cust", 403)):
        s = guest() if who == "guest" else role(who)
        for m, p, b in paths:
            t.eq(call(s, m, p, json=b).status_code, code, f"{who} {m} {p.split('/api/')[1][:22]}")


@case("AU", "Danh sách & tìm kiếm", "Admin xem danh sách người dùng (có phân trang, không lộ password_hash)",
      "1. Admin GET /api/admin/users", "-", "HTTP 200; có items, total, limit=20, offset=0; không có password_hash", prio="Cao")
def _(t):
    r = _admin_get("/api/admin/users")
    t.code(r, 200, "HTTP")
    j = r.json()
    t.ok({"items", "total", "limit", "offset"} <= set(j), "đủ trường phân trang")
    t.eq(j["limit"], 20, "limit mặc định")
    t.ok(all("password_hash" not in u for u in j["items"]), "không lộ password_hash")


@case("AU", "Danh sách & tìm kiếm", "Tìm kiếm theo email",
      "1. Admin GET /api/admin/users?q=cust2@qa", "q=cust2@qa", "Kết quả chỉ gồm người dùng có email chứa từ khóa")
def _(t):
    j = _admin_get("/api/admin/users?q=cust2@qa").json()
    t.ok(j["total"] >= 1 and all("cust2@qa" in u["email"] for u in j["items"]), "mọi kết quả khớp", j["total"])


@case("AU", "Danh sách & tìm kiếm", "Tìm kiếm theo họ tên",
      "1. Admin GET /api/admin/users?q=Khách 2", "q='Khách 2'", "Có tài khoản 'Khách 2'")
def _(t):
    j = _admin_get("/api/admin/users", ).json()
    r = call(role("admin"), "GET", "/api/admin/users", params={"q": "Khách 2"}).json()
    t.ok(any(u["full_name"] == "Khách 2" for u in r["items"]), "tìm thấy 'Khách 2'", r["total"])


@case("AU", "Danh sách & tìm kiếm", "Tìm kiếm theo số điện thoại",
      "1. Admin GET /api/admin/users?q=0944444444", "q=0944444444", "Trả đúng 1 tài khoản có SĐT đó")
def _(t):
    r = _admin_get("/api/admin/users?q=0944444444").json()
    t.ok(r["total"] >= 1 and all(u["phone"] == "0944444444" for u in r["items"]), "kết quả khớp SĐT", r["total"])


@case("AU", "Danh sách & tìm kiếm", "Lọc theo vai trò",
      "1. Admin GET /api/admin/users?role=admin", "role=admin", "Chỉ trả tài khoản có role=admin")
def _(t):
    r = _admin_get("/api/admin/users?role=admin").json()
    t.ok(r["items"] and all(u["role"] == "admin" for u in r["items"]), "chỉ role admin", r["total"])


@case("AU", "Danh sách & tìm kiếm", "Lọc theo trạng thái bị khóa",
      "1. Tạo user bị khóa\n2. GET /api/admin/users?is_active=0", "is_active=0", "Chỉ trả tài khoản bị khóa, gồm user vừa tạo")
def _(t):
    uid, _e = mk_user("customer", active=0)
    r = _admin_get("/api/admin/users?is_active=0&limit=100").json()
    t.ok(all(u["is_active"] is False or u["is_active"] == 0 for u in r["items"]), "tất cả bị khóa", r["total"])
    t.ok(uid in {u["id"] for u in r["items"]}, "có tài khoản vừa khóa")


@case("AU", "Danh sách & tìm kiếm", "Giá trị role không hợp lệ",
      "1. GET /api/admin/users?role=superuser", "role=superuser", "HTTP 400")
def _(t):
    t.code(_admin_get("/api/admin/users?role=superuser"), 400, "HTTP")


@case("AU", "Danh sách & tìm kiếm", "Giá trị is_active không hợp lệ",
      "1. GET /api/admin/users?is_active=abc", "is_active=abc", "HTTP 400")
def _(t):
    t.code(_admin_get("/api/admin/users?is_active=abc"), 400, "HTTP")


@case("AU", "Danh sách & tìm kiếm", "limit ngoài khoảng 1-100 (0 và 101)",
      "1. GET ?limit=0\n2. GET ?limit=101\n3. GET ?limit=100", "limit=0, 101, 100", "0 -> 400; 101 -> 400; 100 -> 200 (biên)")
def _(t):
    t.code(_admin_get("/api/admin/users?limit=0"), 400, "limit=0")
    t.code(_admin_get("/api/admin/users?limit=101"), 400, "limit=101")
    t.code(_admin_get("/api/admin/users?limit=100"), 200, "limit=100")


@case("AU", "Danh sách & tìm kiếm", "offset âm hoặc không phải số",
      "1. GET ?offset=-1\n2. GET ?offset=abc", "offset=-1; abc", "Cả hai HTTP 400")
def _(t):
    t.code(_admin_get("/api/admin/users?offset=-1"), 400, "offset=-1")
    t.code(_admin_get("/api/admin/users?offset=abc"), 400, "offset=abc")


@case("AU", "Danh sách & tìm kiếm", "Phân trang: limit=2 offset=2 trả đúng trang kế",
      "1. GET ?limit=2&offset=0\n2. GET ?limit=2&offset=2", "limit=2", "Hai trang không trùng id; total giống nhau")
def _(t):
    a = _admin_get("/api/admin/users?limit=2&offset=0").json()
    b = _admin_get("/api/admin/users?limit=2&offset=2").json()
    t.eq(a["total"], b["total"], "total")
    t.ok(not ({u["id"] for u in a["items"]} & {u["id"] for u in b["items"]}), "không trùng id giữa 2 trang")


@case("AU", "Danh sách & tìm kiếm", "Từ khóa dài hơn 100 ký tự",
      "1. GET ?q=<101 ký tự>", "q = 101 ký tự", "HTTP 400")
def _(t):
    t.code(_admin_get("/api/admin/users?q=" + "a" * 101), 400, "HTTP")


@case("AU", "Danh sách & tìm kiếm", "Ký tự % và _ trong từ khóa được coi là ký tự thường (không phải wildcard)",
      "1. Tạo user tên '100% Fan' và 'Abc'\n2. Tìm q=%", "q=%", "Chỉ trả người có dấu % trong tên/email/SĐT; 'Abc' không xuất hiện", kind="Bảo mật")
def _(t):
    a, _e = mk_user("customer", name="100% Fan")
    b, _e2 = mk_user("customer", name="Abc Plain")
    ids = {u["id"] for u in call(role("admin"), "GET", "/api/admin/users", params={"q": "%", "limit": 100}).json()["items"]}
    t.ok(a in ids, "có người chứa %")
    t.ok(b not in ids, "không khớp wildcard")


@case("AU", "Khóa/mở khóa tài khoản", "Admin khóa rồi mở khóa tài khoản người dùng",
      "1. Admin PUT /api/admin/users/{id}/status is_active=false\n2. Người dùng đăng nhập\n3. Mở khóa\n4. Đăng nhập lại", "khách mới",
      "Khóa: HTTP 200, is_active=false, đăng nhập 403; mở khóa: đăng nhập 200", prio="Cao")
def _(t):
    uid, e = mk_user("customer")
    r = call(role("admin"), "PUT", f"/api/admin/users/{uid}/status", json={"is_active": False})
    t.code(r, 200, "khóa")
    t.eq(bool(r.json()["is_active"]), False, "is_active")
    t.code(call(guest(), "POST", "/api/login", json={"email": e, "password": PW}), 403, "đăng nhập khi bị khóa")
    t.code(call(role("admin"), "PUT", f"/api/admin/users/{uid}/status", json={"is_active": True}), 200, "mở khóa")
    t.code(call(guest(), "POST", "/api/login", json={"email": e, "password": PW}), 200, "đăng nhập sau mở khóa")


@case("AU", "Khóa/mở khóa tài khoản", "Admin không thể tự khóa tài khoản đang đăng nhập",
      "1. Admin PUT status của chính mình is_active=false", "uid = id admin", "HTTP 409 'Không thể tự khóa tài khoản đang đăng nhập.'", prio="Cao")
def _(t):
    r = call(role("admin"), "PUT", f"/api/admin/users/{S.adminId}/status", json={"is_active": False})
    t.code(r, 409, "HTTP")


@case("AU", "Khóa/mở khóa tài khoản", "Body có trường thừa ngoài is_active (chống mass-assignment)",
      "1. PUT status với {is_active:true, role:'admin'}", "-", "HTTP 400, role không đổi", kind="Bảo mật")
def _(t):
    uid, _e = mk_user("customer")
    r = call(role("admin"), "PUT", f"/api/admin/users/{uid}/status", json={"is_active": True, "role": "admin"})
    t.code(r, 400, "HTTP")
    t.eq(dbone("SELECT role FROM users WHERE id=?", uid), "customer", "role trong DB")


@case("AU", "Khóa/mở khóa tài khoản", "is_active không phải boolean/0/1 ('yes', 2)",
      "1. PUT với is_active='yes' và is_active=2", "is_active='yes'; 2", "Cả hai HTTP 400")
def _(t):
    uid, _e = mk_user("customer")
    t.code(call(role("admin"), "PUT", f"/api/admin/users/{uid}/status", json={"is_active": "yes"}), 400, "'yes'")
    t.code(call(role("admin"), "PUT", f"/api/admin/users/{uid}/status", json={"is_active": 2}), 400, "2")


@case("AU", "Khóa/mở khóa tài khoản", "Khóa người dùng không tồn tại",
      "1. PUT /api/admin/users/999999/status", "uid=999999", "HTTP 404")
def _(t):
    t.code(call(role("admin"), "PUT", "/api/admin/users/999999/status", json={"is_active": False}), 404, "HTTP")


# ============================================================ AS: Thống kê
@case("AS", "Thống kê toàn hệ thống", "Thống kê trả đủ 4 chỉ số và khớp CSDL",
      "1. Admin GET /api/admin/statistics\n2. So sánh với COUNT trong DB", "-", "shops, users, orders, revenue đúng bằng số liệu thật trong DB", prio="Cao")
def _(t):
    j = call(role("admin"), "GET", "/api/admin/statistics").json()
    t.eq(j["shops"], dbone("SELECT COUNT(*) FROM shops"), "shops")
    t.eq(j["users"], dbone("SELECT COUNT(*) FROM users"), "users")
    t.eq(j["orders"], dbone("SELECT COUNT(*) FROM orders"), "orders")
    t.eq(j["revenue"], dbone("SELECT COALESCE(SUM(total_amount),0) FROM orders WHERE status='COMPLETED'"), "revenue")


@case("AS", "Thống kê toàn hệ thống", "Doanh thu chỉ tính đơn COMPLETED (không tính chờ/đã hủy)",
      "1. Tạo 1 đơn hoàn thành (30.000đ), 1 đơn hủy, 1 đơn chờ\n2. So sánh revenue trước/sau", "3 đơn x 30.000đ", "Revenue tăng đúng 30.000, orders tăng 3", prio="Cao")
def _(t):
    a = call(role("admin"), "GET", "/api/admin/statistics").json()
    o1, _k, _j = new_order()
    complete_order(o1)
    o2, _k, _j = new_order()
    set_status(o2, "CANCELLED", reason="Test")
    new_order()
    b = call(role("admin"), "GET", "/api/admin/statistics").json()
    t.eq(b["revenue"] - a["revenue"], 30000, "revenue tăng")
    t.eq(b["orders"] - a["orders"], 3, "orders tăng")


# ============================================================ CAT: Danh mục món
def cat_post(who, body):
    return call(role(who), "POST", "/api/categories", json=body)


@case("CAT", "Danh mục chung (Admin)", "Hệ thống có sẵn 5 danh mục chung mặc định",
      "1. GET /api/categories?global=1", "-", "Có: Cà phê, Trà, Trà sữa, Đồ ăn, Nước giải khát", prio="Thấp")
def _(t):
    names = {c["name"] for c in call(guest(), "GET", "/api/categories?global=1").json()}
    t.ok({"Cà phê", "Trà", "Trà sữa", "Đồ ăn", "Nước giải khát"} <= names, "đủ 5 danh mục mặc định", sorted(names))


@case("CAT", "Danh mục chung (Admin)", "Admin thêm danh mục chung",
      "1. Admin POST /api/categories {name}", "name='Món chính'", "HTTP 201, shop_id=null", prio="Cao", pre=PRE_ADMIN)
def _(t):
    r = cat_post("admin", {"name": "Món chính " + uniq("")[:6]})
    t.code(r, 201, "HTTP")
    t.eq(r.json()["shop_id"], None, "shop_id")


@case("CAT", "Danh mục chung (Admin)", "Thêm danh mục trùng tên (không phân biệt hoa thường)",
      "1. POST name='cà phê' (đã có 'Cà phê')", "name='cà phê'", "HTTP 409", prio="Cao")
def _(t):
    t.code(cat_post("admin", {"name": "cà phê"}), 409, "HTTP")


@case("CAT", "Danh mục chung (Admin)", "Tên danh mục rỗng / toàn khoảng trắng",
      "1. POST name='   '", "name='   '", "HTTP 400 'Tên danh mục phải có từ 1 đến 100 ký tự.'")
def _(t):
    t.code(cat_post("admin", {"name": "   "}), 400, "HTTP")


@case("CAT", "Danh mục chung (Admin)", "Tên danh mục dài 100 ký tự (biên) và 101 ký tự",
      "1. POST name 100 ký tự\n2. POST name 101 ký tự", "100 và 101 ký tự", "100 ký tự: HTTP 201; 101 ký tự: HTTP 400")
def _(t):
    t.code(cat_post("admin", {"name": "x" * 100}), 201, "100 ký tự")
    t.code(cat_post("admin", {"name": "y" * 101}), 400, "101 ký tự")


@case("CAT", "Danh mục chung (Admin)", "Tên danh mục được cắt khoảng trắng đầu/cuối",
      "1. POST name='  Bánh ngọt  '", "name='  Bánh ngọt  '", "HTTP 201, tên lưu đã cắt khoảng trắng đầu/cuối")
def _(t):
    nm = "Bánh " + os.urandom(3).hex()
    r = cat_post("admin", {"name": f"  {nm}  "})
    t.code(r, 201, "HTTP")
    t.eq(r.json()["name"], nm, "name sau khi trim")


@case("CAT", "Danh mục chung (Admin)", "Admin đổi tên danh mục",
      "1. Tạo danh mục\n2. PUT /api/categories/{id} name mới", "-", "HTTP 200, tên mới được lưu")
def _(t):
    c = cat_post("admin", {"name": "Cũ " + os.urandom(3).hex()}).json()["id"]
    r = call(role("admin"), "PUT", f"/api/categories/{c}", json={"name": "Mới " + os.urandom(3).hex()})
    t.code(r, 200, "HTTP")
    t.has(r.json()["name"], "Mới", "tên")


@case("CAT", "Danh mục chung (Admin)", "Xóa danh mục chưa dùng thành công; danh mục đang có món bị chặn (409)",
      "1. Xóa danh mục trống\n2. Xóa danh mục 'Cà phê' đang có món", "-", "Danh mục trống: 204; danh mục đang dùng: 409", prio="Cao")
def _(t):
    c = cat_post("admin", {"name": "Tạm " + os.urandom(3).hex()}).json()["id"]
    t.code(call(role("admin"), "DELETE", f"/api/categories/{c}"), 204, "xóa danh mục trống")
    t.code(call(role("admin"), "DELETE", f"/api/categories/{S.catGlobal}"), 409, "xóa danh mục đang có món")


@case("CAT", "Danh mục chung (Admin)", "Cờ in_use báo danh mục đang có món sử dụng",
      "1. GET /api/categories?global=1", "-", "'Cà phê' có in_use=true; danh mục mới tạo in_use=false")
def _(t):
    c = cat_post("admin", {"name": "Rảnh " + os.urandom(3).hex()}).json()["id"]
    rows = {r["id"]: r for r in call(guest(), "GET", "/api/categories?global=1").json()}
    t.eq(rows[S.catGlobal]["in_use"], True, "Cà phê in_use")
    t.eq(rows[c]["in_use"], False, "danh mục mới in_use")


@case("CAT", "Danh mục riêng của quán", "Chủ quán tạo danh mục riêng cho quán của mình",
      "1. Chủ A POST /api/categories {name, shop_id=quán A}", "name='Combo'", "HTTP 201, shop_id = quán A", prio="Cao", pre="Đã đăng nhập chủ quán A")
def _(t):
    r = cat_post("ownerA", {"name": "Combo " + os.urandom(3).hex(), "shop_id": S.shopA})
    t.code(r, 201, "HTTP")
    t.eq(r.json()["shop_id"], S.shopA, "shop_id")


@case("CAT", "Danh mục riêng của quán", "Chủ quán không tạo được danh mục chung (không có shop_id)",
      "1. Chủ A POST /api/categories không shop_id", "-", "HTTP 403", kind="Bảo mật", pre="Đã đăng nhập chủ quán A")
def _(t):
    t.code(cat_post("ownerA", {"name": "Chung giả"}), 403, "HTTP")


@case("CAT", "Danh mục riêng của quán", "Chủ quán tạo danh mục trùng tên danh mục chung",
      "1. Chủ A POST name='Trà' shop_id=A", "name='Trà'", "HTTP 409 'Tên này đã có trong danh mục chung.'", pre="Đã đăng nhập chủ quán A")
def _(t):
    t.code(cat_post("ownerA", {"name": "Trà", "shop_id": S.shopA}), 409, "HTTP")


@case("CAT", "Danh mục riêng của quán", "Chủ quán tạo danh mục cho quán của người khác",
      "1. Chủ A POST shop_id = quán B", "-", "HTTP 403", kind="Bảo mật", prio="Cao", pre="Đã đăng nhập chủ quán A")
def _(t):
    t.code(cat_post("ownerA", {"name": "Xâm nhập", "shop_id": S.shopB}), 403, "HTTP")


@case("CAT", "Danh mục riêng của quán", "Chủ quán không đổi tên danh mục",
      "1. Chủ A PUT /api/categories/{id danh mục riêng}", "-", "HTTP 403", kind="Bảo mật", pre="Đã đăng nhập chủ quán A")
def _(t):
    t.code(call(role("ownerA"), "PUT", f"/api/categories/{S.catA}", json={"name": "Đổi tên"}), 403, "HTTP")


@case("CAT", "Danh mục riêng của quán", "Chủ quán xóa danh mục riêng của mình; không xóa được danh mục chung hay của người khác",
      "1. Chủ A xóa danh mục riêng\n2. Xóa danh mục chung\n3. Xóa danh mục của quán B", "-", "204; 403; 403", prio="Cao", pre="Đã đăng nhập chủ quán A")
def _(t):
    mine = cat_post("ownerA", {"name": "Xóa tôi " + os.urandom(3).hex(), "shop_id": S.shopA}).json()["id"]
    other = dbx("INSERT INTO categories(shop_id,name) VALUES (?,?)", S.shopB, "Của B " + os.urandom(3).hex())
    t.code(call(role("ownerA"), "DELETE", f"/api/categories/{mine}"), 204, "xóa danh mục riêng")
    t.code(call(role("ownerA"), "DELETE", f"/api/categories/{S.catGlobal}"), 403, "xóa danh mục chung")
    t.code(call(role("ownerA"), "DELETE", f"/api/categories/{other}"), 403, "xóa danh mục quán B")


@case("CAT", "Hiển thị danh mục", "Danh sách theo shop_id gồm danh mục chung + riêng của quán đó, không có của quán khác",
      "1. GET /api/categories?shop_id={quán A}", "-", "Có danh mục chung và 'Món riêng A'; không có danh mục của quán B")
def _(t):
    other = dbx("INSERT INTO categories(shop_id,name) VALUES (?,?)", S.shopB, "Riêng B " + os.urandom(3).hex())
    ids = {c["id"] for c in call(guest(), "GET", f"/api/categories?shop_id={S.shopA}").json()}
    t.ok(S.catGlobal in ids and S.catA in ids, "có chung + riêng A")
    t.ok(other not in ids, "không có danh mục quán B")


@case("CAT", "Hiển thị danh mục", "Món chỉ được dùng danh mục chung hoặc danh mục của chính quán",
      "1. Chủ A POST /api/dishes với category_id là danh mục riêng của quán B", "category_id = danh mục quán B", "HTTP 400", kind="Bảo mật", prio="Cao", pre="Đã đăng nhập chủ quán A")
def _(t):
    other = dbx("INSERT INTO categories(shop_id,name) VALUES (?,?)", S.shopB, "Riêng B " + os.urandom(3).hex())
    r = call(role("ownerA"), "POST", "/api/dishes", json={"shop_id": S.shopA, "category_id": other, "name": "Món sai", "price": 10000})
    t.code(r, 400, "HTTP")


@case("CAT", "Phân quyền", "Chưa đăng nhập không thêm được danh mục",
      "1. POST /api/categories không cookie", "-", "HTTP 401", kind="Bảo mật")
def _(t):
    t.code(call(guest(), "POST", "/api/categories", json={"name": "X"}), 401, "HTTP")
