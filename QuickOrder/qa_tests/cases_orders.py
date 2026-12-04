from fw import *

PRE_A = "Đã đăng nhập chủ quán A; quán A đã duyệt, mở cửa 24h"


# ============================================================ MENU: món, nhóm tùy chọn, tùy chọn
def dish_post(who, body):
    return call(role(who), "POST", "/api/dishes", json=body)


def new_dish_body(**over):
    b = {"shop_id": S.shopA, "category_id": S.catGlobal, "name": "Món mới", "price": 25000}
    b.update(over)
    return b


@case("MENU", "Quản lý món", "Chủ quán thêm món hợp lệ",
      "1. Chủ A POST /api/dishes", "name='Bạc xỉu', price=25000", "HTTP 201, is_available=true, is_deleted=false", prio="Cao", pre=PRE_A)
def _(t):
    r = dish_post("ownerA", new_dish_body(name="Bạc xỉu"))
    t.code(r, 201, "HTTP")
    t.eq(r.json()["is_available"], True, "is_available")
    t.eq(r.json()["is_deleted"], False, "is_deleted")


@case("MENU", "Quản lý món", "Giá món bằng 0 bị từ chối",
      "1. POST /api/dishes price=0", "price=0", "HTTP 400 'Giá món phải lớn hơn 0.'", prio="Cao", pre=PRE_A)
def _(t):
    t.code(dish_post("ownerA", new_dish_body(price=0)), 400, "HTTP")


@case("MENU", "Quản lý món", "Giá món âm bị từ chối",
      "1. POST /api/dishes price=-5000", "price=-5000", "HTTP 400", pre=PRE_A)
def _(t):
    t.code(dish_post("ownerA", new_dish_body(price=-5000)), 400, "HTTP")


@case("MENU", "Quản lý món", "Giá món không phải số",
      "1. POST /api/dishes price='abc'", "price='abc'", "HTTP 400", pre=PRE_A)
def _(t):
    t.code(dish_post("ownerA", new_dish_body(price="abc")), 400, "HTTP")


@case("MENU", "Quản lý món", "Giá món = 1 (biên nhỏ nhất hợp lệ)",
      "1. POST /api/dishes price=1", "price=1", "HTTP 201", pre=PRE_A)
def _(t):
    t.code(dish_post("ownerA", new_dish_body(price=1)), 201, "HTTP")


@case("MENU", "Quản lý món", "Tạo món thiếu tên",
      "1. POST /api/dishes không có name", "thiếu name", "HTTP 4xx (400/409), không lỗi 500", pre=PRE_A)
def _(t):
    b = new_dish_body()
    b.pop("name")
    t.one_of(dish_post("ownerA", b).status_code, (400, 409), "HTTP")


@case("MENU", "Quản lý món", "Tạo món không có shop_id",
      "1. POST /api/dishes không shop_id", "thiếu shop_id", "HTTP 400", pre=PRE_A)
def _(t):
    b = new_dish_body()
    b.pop("shop_id")
    t.code(dish_post("ownerA", b), 400, "HTTP")


@case("MENU", "Phân quyền món", "Chủ quán không thêm món vào quán của người khác",
      "1. Chủ A POST /api/dishes shop_id = quán B", "shop_id=B", "HTTP 403", prio="Cao", kind="Bảo mật", pre=PRE_A)
def _(t):
    t.code(dish_post("ownerA", new_dish_body(shop_id=S.shopB)), 403, "HTTP")


@case("MENU", "Phân quyền món", "Chủ quán không sửa món của quán khác",
      "1. Chủ A PUT /api/dishes/{món quán B} price=1", "-", "HTTP 403, giá không đổi", prio="Cao", kind="Bảo mật", pre=PRE_A)
def _(t):
    t.code(call(role("ownerA"), "PUT", f"/api/dishes/{S.dishB}", json={"price": 1}), 403, "HTTP")
    t.eq(dbone("SELECT price FROM dishes WHERE id=?", S.dishB), 40000, "giá món B")


@case("MENU", "Phân quyền món", "Chủ quán không chuyển món sang quán của người khác (đổi shop_id)",
      "1. Chủ A PUT /api/dishes/{món A} shop_id=B", "shop_id=B", "HTTP 403", kind="Bảo mật", pre=PRE_A)
def _(t):
    d = mk_dish(S.shopA, "Món chuyển")
    t.code(call(role("ownerA"), "PUT", f"/api/dishes/{d}", json={"shop_id": S.shopB}), 403, "HTTP")


@case("MENU", "Phân quyền món", "Khách chưa đăng nhập không thêm/sửa/xóa món",
      "1. POST, PUT, DELETE /api/dishes không cookie", "-", "Cả ba HTTP 401", kind="Bảo mật")
def _(t):
    g = guest()
    t.code(call(g, "POST", "/api/dishes", json=new_dish_body()), 401, "POST")
    t.code(call(g, "PUT", f"/api/dishes/{S.dishPlain}", json={"price": 1}), 401, "PUT")
    t.code(call(g, "DELETE", f"/api/dishes/{S.dishPlain}"), 401, "DELETE")


@case("MENU", "Quản lý món", "Cập nhật giá món",
      "1. Chủ A PUT /api/dishes/{id} price=35000", "price=35000", "HTTP 200, price=35000", pre=PRE_A)
def _(t):
    d = mk_dish(S.shopA, "Món đổi giá", 20000)
    r = call(role("ownerA"), "PUT", f"/api/dishes/{d}", json={"price": 35000})
    t.code(r, 200, "HTTP")
    t.eq(r.json()["price"], 35000, "price")


@case("MENU", "Quản lý món", "Cập nhật giá món về 0 bị từ chối",
      "1. PUT /api/dishes/{id} price=0", "price=0", "HTTP 400, giá trong DB không đổi", pre=PRE_A)
def _(t):
    d = mk_dish(S.shopA, "Món giữ giá", 20000)
    t.code(call(role("ownerA"), "PUT", f"/api/dishes/{d}", json={"price": 0}), 400, "HTTP")
    t.eq(dbone("SELECT price FROM dishes WHERE id=?", d), 20000, "price trong DB")


@case("MENU", "Trạng thái món", "Đánh dấu hết món: khách không đặt được (BR món hết)",
      "1. Chủ A PUT is_available=false\n2. Khách POST /api/orders chứa món đó", "-", "Đặt món HTTP 400 'vừa hết'", prio="Cao", pre=PRE_A)
def _(t):
    d = mk_dish(S.shopA, "Món sắp hết")
    t.code(call(role("ownerA"), "PUT", f"/api/dishes/{d}", json={"is_available": False}), 200, "đánh dấu hết")
    r = place(items=[{"dish_id": d, "quantity": 1}])
    t.code(r, 400, "đặt món hết")
    t.has(r.json()["error"], "hết", "thông báo")


@case("MENU", "Trạng thái món", "Xóa mềm món (is_deleted): khách không thấy và không đặt được",
      "1. Chủ A PUT is_deleted=true\n2. Khách GET /api/dishes/{id}\n3. Khách đặt món đó", "-", "GET = 404; đặt món HTTP 400 'đã ngừng bán'", prio="Cao", pre=PRE_A)
def _(t):
    d = mk_dish(S.shopA, "Món ngừng bán")
    t.code(call(role("ownerA"), "PUT", f"/api/dishes/{d}", json={"is_deleted": True}), 200, "xóa mềm")
    t.code(call(guest(), "GET", f"/api/dishes/{d}"), 404, "khách xem món")
    r = place(items=[{"dish_id": d, "quantity": 1}])
    t.code(r, 400, "đặt món đã xóa mềm")
    t.has(r.json()["error"], "ngừng bán", "thông báo")


@case("MENU", "Quản lý món", "Xóa cứng món đã có đơn hàng bị chặn (RESTRICT)",
      "1. Đặt đơn có món X\n2. Chủ A DELETE /api/dishes/{X}", "-", "HTTP 409 (món đang được sử dụng)", pre=PRE_A)
def _(t):
    d = mk_dish(S.shopA, "Món có đơn")
    new_order(items=[{"dish_id": d, "quantity": 1}])
    t.code(call(role("ownerA"), "DELETE", f"/api/dishes/{d}"), 409, "HTTP")


@case("MENU", "Quản lý món", "Xóa cứng món chưa có đơn thành công",
      "1. Chủ A DELETE /api/dishes/{id món mới}", "-", "HTTP 204", pre=PRE_A)
def _(t):
    d = mk_dish(S.shopA, "Món xóa")
    t.code(call(role("ownerA"), "DELETE", f"/api/dishes/{d}"), 204, "HTTP")


@case("MENU", "Nhóm tùy chọn", "Chủ quán thêm nhóm tùy chọn và tùy chọn cho món của mình",
      "1. POST /api/optionGroups {dish_id, name, is_required, is_multiple}\n2. POST /api/options {group_id, name, extra_price}", "nhóm 'Đá', tùy chọn 'Ít đá'",
      "Cả hai HTTP 201", prio="Cao", pre=PRE_A)
def _(t):
    d = mk_dish(S.shopA, "Món có nhóm")
    g = call(role("ownerA"), "POST", "/api/optionGroups", json={"dish_id": d, "name": "Đá", "is_required": True, "is_multiple": False})
    t.code(g, 201, "tạo nhóm")
    o = call(role("ownerA"), "POST", "/api/options", json={"group_id": g.json()["id"], "name": "Ít đá", "extra_price": 0})
    t.code(o, 201, "tạo tùy chọn")


@case("MENU", "Nhóm tùy chọn", "Chủ quán không thêm nhóm vào món của quán khác",
      "1. Chủ A POST /api/optionGroups dish_id = món B", "-", "HTTP 403", kind="Bảo mật", pre=PRE_A)
def _(t):
    r = call(role("ownerA"), "POST", "/api/optionGroups", json={"dish_id": S.dishB, "name": "Xâm nhập"})
    t.code(r, 403, "HTTP")


@case("MENU", "Nhóm tùy chọn", "Giá thêm của tùy chọn âm bị từ chối",
      "1. POST /api/options extra_price=-1000", "extra_price=-1000", "HTTP 4xx (400/409), không tạo tùy chọn, không lỗi 500", pre=PRE_A)
def _(t):
    r = call(role("ownerA"), "POST", "/api/options", json={"group_id": S.grpTop, "name": "Âm giá", "extra_price": -1000})
    t.one_of(r.status_code, (400, 409), "HTTP")
    t.eq(dbone("SELECT COUNT(*) FROM options WHERE name='Âm giá'"), 0, "số tùy chọn được tạo")


@case("MENU", "Nhóm tùy chọn", "Khách chỉ thấy nhóm/tùy chọn của món đã duyệt và chưa xóa",
      "1. Khách GET /api/optionGroups và /api/options", "-", "Có nhóm Size/Topping của quán A; không có nhóm của món đã xóa mềm", prio="Thấp")
def _(t):
    d = mk_dish(S.shopA, "Món xóa mềm có nhóm", deleted=1)
    g = dbx("INSERT INTO option_groups(dish_id,name) VALUES (?,?)", d, "Nhóm ẩn")
    ids = {x["id"] for x in call(guest(), "GET", "/api/optionGroups").json()}
    t.ok(S.grpSize in ids, "thấy nhóm Size")
    t.ok(g not in ids, "không thấy nhóm của món đã xóa mềm")


# ============================================================ TBL: bàn & QR
@case("TBL", "Quản lý bàn", "Chủ quán thêm bàn: mã QR do server sinh, bỏ qua qr_token client gửi (NFR-16)",
      "1. Chủ A POST /api/tables {shop_id, table_number, qr_token:'HACK'}", "qr_token='HACK'", "HTTP 201, qr_token khác 'HACK' và dài >= 16 ký tự", prio="Cao", kind="Bảo mật", pre=PRE_A)
def _(t):
    r = call(role("ownerA"), "POST", "/api/tables", json={"shop_id": S.shopA, "table_number": "T" + os.urandom(2).hex(), "qr_token": "HACK"})
    t.code(r, 201, "HTTP")
    t.ne(r.json()["qr_token"], "HACK", "qr_token")
    t.ok(len(r.json()["qr_token"]) >= 16, "độ dài qr_token", len(r.json()["qr_token"]))


@case("TBL", "Quản lý bàn", "Không thêm bàn trùng số trong cùng quán (không phân biệt hoa thường)",
      "1. Thêm bàn 'VIP1'\n2. Thêm bàn 'vip1'", "VIP1 / vip1", "Lần 1: 201; lần 2: 409", prio="Cao", pre=PRE_A)
def _(t):
    t.code(call(role("ownerA"), "POST", "/api/tables", json={"shop_id": S.shopA, "table_number": "VIP1"}), 201, "lần 1")
    t.code(call(role("ownerA"), "POST", "/api/tables", json={"shop_id": S.shopA, "table_number": "vip1"}), 409, "lần 2")


@case("TBL", "Quản lý bàn", "Hai quán khác nhau được dùng cùng số bàn",
      "1. Quán A đã có bàn '1'; Quán B đã có bàn '1'", "-", "Cả hai tồn tại (không xung đột giữa các quán)", prio="Thấp")
def _(t):
    t.eq(dbone("SELECT COUNT(*) FROM shop_tables WHERE table_number='1' AND shop_id IN (?,?)", S.shopA, S.shopB), 2, "số bàn '1'")


@case("TBL", "Quản lý bàn", "Chủ quán không thêm bàn vào quán của người khác",
      "1. Chủ A POST /api/tables shop_id = quán B", "-", "HTTP 403", kind="Bảo mật", pre=PRE_A)
def _(t):
    t.code(call(role("ownerA"), "POST", "/api/tables", json={"shop_id": S.shopB, "table_number": "X9"}), 403, "HTTP")


@case("TBL", "Quản lý bàn", "Danh sách bàn yêu cầu đăng nhập; chủ quán chỉ thấy bàn của mình",
      "1. Khách GET /api/tables\n2. Chủ A GET /api/tables", "-", "Khách: 401; Chủ A: chỉ bàn thuộc quán của A", prio="Cao", kind="Bảo mật")
def _(t):
    t.code(call(guest(), "GET", "/api/tables"), 401, "khách chưa đăng nhập")
    rows = call(role("ownerA"), "GET", "/api/tables").json()
    t.ok(rows and S.tableB not in {r["id"] for r in rows}, "không thấy bàn quán B", len(rows))


@case("TBL", "Quản lý bàn", "Chủ quán không xem chi tiết bàn của quán khác",
      "1. Chủ A GET /api/tables/{bàn quán B}", "-", "HTTP 403", kind="Bảo mật")
def _(t):
    t.code(call(role("ownerA"), "GET", f"/api/tables/{S.tableB}"), 403, "HTTP")


@case("TBL", "Quét mã QR", "Tra cứu QR hợp lệ trả bàn và thông tin quán (UC-05)",
      "1. GET /api/qr/qa-token-a1", "token=qa-token-a1", "HTTP 200: table.id, table_number='1', shop.id = quán A, shop.status=APPROVED", prio="Cao")
def _(t):
    r = call(guest(), "GET", f"/api/qr/{S.tokenA}")
    t.code(r, 200, "HTTP")
    t.eq(r.json()["table"]["id"], S.tableA, "table.id")
    t.eq(r.json()["shop"]["id"], S.shopA, "shop.id")


@case("TBL", "Quét mã QR", "Mã QR không tồn tại",
      "1. GET /api/qr/khong-co-token", "-", "HTTP 404", prio="Cao")
def _(t):
    t.code(call(guest(), "GET", "/api/qr/khong-co-token"), 404, "HTTP")


@case("TBL", "Quét mã QR", "Tạo lại mã QR (BR-07): mã cũ vô hiệu ngay",
      "1. Chủ A PUT /api/tables/{id} {regenerate:true}\n2. GET /api/qr/{mã cũ}\n3. GET /api/qr/{mã mới}", "-",
      "Mã mới khác mã cũ; mã cũ 404; mã mới 200", prio="Cao", pre=PRE_A)
def _(t):
    tb, old = mk_table(S.shopA, "RG" + os.urandom(2).hex())
    r = call(role("ownerA"), "PUT", f"/api/tables/{tb}", json={"regenerate": True})
    t.code(r, 200, "PUT regenerate")
    new = r.json()["qr_token"]
    t.ne(new, old, "qr_token mới")
    t.code(call(guest(), "GET", f"/api/qr/{old}"), 404, "mã cũ")
    t.code(call(guest(), "GET", f"/api/qr/{new}"), 200, "mã mới")


@case("TBL", "Quét mã QR", "Sửa bàn không kèm regenerate thì mã QR giữ nguyên dù client gửi qr_token",
      "1. PUT /api/tables/{id} {table_number:'Mới', qr_token:'HACK'}", "qr_token='HACK'", "qr_token trong DB không đổi", kind="Bảo mật", pre=PRE_A)
def _(t):
    tb, old = mk_table(S.shopA, "KP" + os.urandom(2).hex())
    r = call(role("ownerA"), "PUT", f"/api/tables/{tb}", json={"table_number": "KP2" + os.urandom(2).hex(), "qr_token": "HACK"})
    t.code(r, 200, "HTTP")
    t.eq(r.json()["qr_token"], old, "qr_token")


@case("TBL", "Quét mã QR", "Đặt món bằng mã QR cũ (đã đổi) bị từ chối (BR-07)",
      "1. Tạo lại mã QR\n2. POST /api/orders kèm qr_token cũ", "-", "HTTP 409 'Mã QR của bàn đã được đổi'", prio="Cao")
def _(t):
    tb, old = mk_table(S.shopA, "OLD" + os.urandom(2).hex())
    call(role("ownerA"), "PUT", f"/api/tables/{tb}", json={"regenerate": True})
    r = place(table=tb, qr_token=old)
    t.code(r, 409, "HTTP")
    t.has(r.json()["error"], "QR", "thông báo")


@case("TBL", "Quản lý bàn", "Tra cứu bàn công khai theo qr_token: /api/tables?qr_token=...",
      "1. GET /api/tables?qr_token=qa-token-a1 không đăng nhập", "-", "HTTP 200, trả đúng 1 bàn khớp mã", prio="Thấp")
def _(t):
    r = call(guest(), "GET", f"/api/tables?qr_token={S.tokenA}")
    t.code(r, 200, "HTTP")
    t.eq([x["id"] for x in r.json()], [S.tableA], "danh sách bàn")


# ============================================================ ORD: đơn hàng
def opt_items(qty=1, opts=None, dish=None):
    return [{"dish_id": dish or S.dishTea, "quantity": qty, "option_ids": opts if opts is not None else [S.optBig]}]


@case("ORD", "Tạo đơn", "Khách (chưa đăng nhập) đặt món hợp lệ",
      "1. Quét QR (bàn 1) -> POST /api/orders {shop_id, table_id, items}", "1 x Cà phê sữa (30.000đ), thanh toán mặc định",
      "HTTP 201; status=PENDING, payment_method=CASH, payment_status=UNPAID, total=30000; có access_token; không lộ access_hash/user_id", prio="Cao")
def _(t):
    r = place()
    t.code(r, 201, "HTTP")
    j = r.json()
    t.eq(j["status"], "PENDING", "status")
    t.eq(j["payment_method"], "CASH", "payment_method")
    t.eq(j["payment_status"], "UNPAID", "payment_status")
    t.eq(j["total_amount"], 30000, "total_amount")
    t.ok(j.get("access_token"), "có access_token")
    t.ok("access_hash" not in j and "user_id" not in j, "không lộ access_hash/user_id")


@case("ORD", "Tạo đơn", "Tính giá đúng khi có tùy chọn: (giá món + phụ thu tùy chọn) x số lượng",
      "1. Đặt 2 x Trà sữa (50.000) + Size Lớn (+10.000) + Trân châu (+5.000)", "qty=2", "unit_price=65000, total_amount=130000", prio="Cao")
def _(t):
    r = place(items=opt_items(2, [S.optBig, S.optPearl]))
    t.code(r, 201, "HTTP")
    t.eq(r.json()["items"][0]["unit_price"], 65000, "unit_price")
    t.eq(r.json()["total_amount"], 130000, "total_amount")


@case("ORD", "Tạo đơn", "Server tự tính tiền, bỏ qua giá/tổng tiền do client gửi",
      "1. POST /api/orders kèm total_amount=1 và unit_price=1", "total_amount=1", "total_amount vẫn = giá thật 30000", kind="Bảo mật", prio="Cao")
def _(t):
    r = place(items=[{"dish_id": S.dishPlain, "quantity": 1, "unit_price": 1, "price": 1}], total_amount=1)
    t.code(r, 201, "HTTP")
    t.eq(r.json()["total_amount"], 30000, "total_amount")


@case("ORD", "Tạo đơn", "Không có table_id -> yêu cầu quét QR",
      "1. POST /api/orders không table_id", "-", "HTTP 400 'Hãy quét mã QR trên bàn để đặt món.'", prio="Cao")
def _(t):
    r = call(guest(), "POST", "/api/orders", json={"shop_id": S.shopA, "items": [{"dish_id": S.dishPlain, "quantity": 1}]})
    t.code(r, 400, "HTTP")
    t.has(r.json()["error"], "QR", "thông báo")


@case("ORD", "Tạo đơn", "Bàn không thuộc quán",
      "1. POST /api/orders shop=A, table=bàn của quán B", "-", "HTTP 400 'Bàn không thuộc quán này.'", prio="Cao")
def _(t):
    t.code(place(table=S.tableB), 400, "HTTP")


@case("ORD", "Tạo đơn", "Đơn không có món (items rỗng) / items không phải mảng",
      "1. items=[]\n2. items='abc'", "-", "Cả hai HTTP 400")
def _(t):
    t.code(place(items=[]), 400, "items rỗng")
    t.code(place(items="abc"), 400, "items không phải mảng")


@case("ORD", "Tạo đơn", "Tối đa 50 dòng món/đơn (biên 50 và 51)",
      "1. Đặt 50 dòng\n2. Đặt 51 dòng", "50 / 51 dòng", "50 dòng: 201; 51 dòng: 400")
def _(t):
    line = {"dish_id": S.dishPlain, "quantity": 1}
    t.code(place(items=[dict(line) for _ in range(50)]), 201, "50 dòng")
    t.code(place(items=[dict(line) for _ in range(51)]), 400, "51 dòng")


@case("ORD", "Tạo đơn", "Số lượng 0 bị từ chối (BR-14: 1..99)",
      "1. quantity=0", "quantity=0", "HTTP 400", prio="Cao")
def _(t):
    t.code(place(items=[{"dish_id": S.dishPlain, "quantity": 0}]), 400, "HTTP")


@case("ORD", "Tạo đơn", "Số lượng 99 hợp lệ (biên trên), 100 bị từ chối",
      "1. quantity=99\n2. quantity=100", "99 / 100", "99: 201 (total=2.970.000); 100: 400", prio="Cao")
def _(t):
    r = place(items=[{"dish_id": S.dishPlain, "quantity": 99}])
    t.code(r, 201, "qty=99")
    t.eq(r.json()["total_amount"], 99 * 30000, "total")
    t.code(place(items=[{"dish_id": S.dishPlain, "quantity": 100}]), 400, "qty=100")


@case("ORD", "Tạo đơn", "Số lượng sai kiểu: số âm, chữ, số thực, boolean",
      "1. Gửi quantity = -1, 'abc', 1.5, true", "-", "Tất cả HTTP 400")
def _(t):
    for q in (-1, "abc", 1.5, True):
        t.code(place(items=[{"dish_id": S.dishPlain, "quantity": q}]), 400, f"quantity={q!r}")


@case("ORD", "Tạo đơn", "Món thuộc quán khác",
      "1. Đặt món của quán B vào đơn quán A", "dish_id = món B", "HTTP 400 'không còn trong thực đơn'", kind="Bảo mật")
def _(t):
    t.code(place(items=[{"dish_id": S.dishB, "quantity": 1}]), 400, "HTTP")


@case("ORD", "Tạo đơn", "Món hết (is_available=false) không đặt được",
      "1. Đặt món 'Bánh hết'", "-", "HTTP 400, thông báo 'vừa hết'", prio="Cao")
def _(t):
    r = place(items=[{"dish_id": S.dishSold, "quantity": 1}])
    t.code(r, 400, "HTTP")
    t.has(r.json()["error"], "hết", "thông báo")


@case("ORD", "Tạo đơn", "Món có nhóm bắt buộc nhưng khách chưa chọn",
      "1. Đặt Trà sữa không chọn Size (nhóm bắt buộc)", "option_ids=[]", "HTTP 400 'vui lòng chọn nhóm \"Size\"'", prio="Cao")
def _(t):
    r = place(items=[{"dish_id": S.dishTea, "quantity": 1}])
    t.code(r, 400, "HTTP")
    t.has(r.json()["error"], "Size", "thông báo")


@case("ORD", "Tạo đơn", "Nhóm chọn một nhưng khách chọn 2 tùy chọn",
      "1. Đặt Trà sữa với Size Nhỏ + Size Lớn", "option_ids=[Nhỏ, Lớn]", "HTTP 400 'chỉ được chọn một'", prio="Cao")
def _(t):
    r = place(items=opt_items(1, [S.optSmall, S.optBig]))
    t.code(r, 400, "HTTP")
    t.has(r.json()["error"], "chỉ được chọn một", "thông báo")


@case("ORD", "Tạo đơn", "Nhóm chọn nhiều cho phép nhiều tùy chọn",
      "1. Đặt Trà sữa Size Nhỏ + Trân châu + Kem cheese", "-", "HTTP 201, unit_price = 50.000 + 0 + 5.000 + 7.000 = 62.000")
def _(t):
    r = place(items=opt_items(1, [S.optSmall, S.optPearl, S.optFoam]))
    t.code(r, 201, "HTTP")
    t.eq(r.json()["items"][0]["unit_price"], 62000, "unit_price")


@case("ORD", "Tạo đơn", "Tùy chọn không thuộc món",
      "1. Đặt Cà phê sữa kèm option_id của Trà sữa", "option_ids=[Lớn]", "HTTP 400 'Tùy chọn không thuộc món'", kind="Bảo mật")
def _(t):
    t.code(place(items=[{"dish_id": S.dishPlain, "quantity": 1, "option_ids": [S.optBig]}]), 400, "HTTP")


@case("ORD", "Tạo đơn", "Tùy chọn gửi trùng id chỉ tính một lần",
      "1. Đặt Trà sữa với option_ids=[Lớn, Lớn]", "-", "HTTP 201, unit_price=60000 (không cộng đôi)")
def _(t):
    r = place(items=opt_items(1, [S.optBig, S.optBig]))
    t.code(r, 201, "HTTP")
    t.eq(r.json()["items"][0]["unit_price"], 60000, "unit_price")


@case("ORD", "Tạo đơn", "Quán chưa được duyệt không nhận đơn",
      "1. POST /api/orders vào quán PENDING", "-", "HTTP 404 'Quán không tồn tại hoặc chưa được duyệt.'", prio="Cao", kind="Bảo mật")
def _(t):
    tb, _tok = mk_table(S.shopPending, "P" + os.urandom(2).hex())
    d = mk_dish(S.shopPending)
    t.code(place(shop=S.shopPending, table=tb, items=[{"dish_id": d, "quantity": 1}]), 404, "HTTP")


@case("ORD", "Tạo đơn", "Quán ngoài giờ mở cửa không nhận đơn (giờ Việt Nam)",
      "1. Quán có giờ mở 2 tiếng sau hiện tại, 1 tiếng\n2. POST /api/orders", "open_time = bây giờ + 2h", "HTTP 409 'Quán tạm ngưng nhận món.'", prio="Cao")
def _(t):
    now = datetime.now(VN)
    m = now.hour * 60 + now.minute
    sid = mk_shop(S.ownerA, "APPROVED", "Quán đóng cửa", hhmm(m + 120), hhmm(m + 180))
    tb, _tok = mk_table(sid)
    d = mk_dish(sid)
    r = place(shop=sid, table=tb, items=[{"dish_id": d, "quantity": 1}])
    t.code(r, 409, "HTTP")
    t.has(r.json()["error"], "tạm ngưng", "thông báo")


@case("ORD", "Tạo đơn", "Quán mở cửa qua nửa đêm (22:00 -> 06:00) vẫn nhận đơn trong khung giờ",
      "1. Đặt giờ mở = (giờ hiện tại - 1h), đóng = (giờ hiện tại + 1h) có thể vắt qua 0h", "khung giờ chứa hiện tại", "HTTP 201")
def _(t):
    now = datetime.now(VN)
    m = now.hour * 60 + now.minute
    sid = mk_shop(S.ownerA, "APPROVED", "Quán qua đêm", hhmm(m - 60), hhmm(m + 60))
    tb, _tok = mk_table(sid)
    d = mk_dish(sid)
    t.code(place(shop=sid, table=tb, items=[{"dish_id": d, "quantity": 1}]), 201, "HTTP")


@case("ORD", "Tạo đơn", "Chọn chuyển khoản (TRANSFER): tạo phiếu chờ thanh toán, CHƯA tạo đơn cho quán (PR #68, FR-27)",
      "1. Quán A đã cấu hình ngân hàng\n2. POST /api/orders payment_method='transfer' (chữ thường)", "transfer", "HTTP 201, kind=PAYMENT_CHECKOUT, state=WAITING, amount=30000; số đơn trong DB không đổi (đơn chỉ tạo sau khi tiền về)", prio="Cao")
def _(t):
    n = dbone("SELECT COUNT(*) FROM orders")
    r = place(payment_method="transfer")
    t.code(r, 201, "HTTP")
    t.eq(r.json()["kind"], "PAYMENT_CHECKOUT", "kind")
    t.eq((r.json()["state"], r.json()["amount"]), ("WAITING", 30000), "(state, amount)")
    t.eq(dbone("SELECT COUNT(*) FROM orders"), n, "số đơn trong DB")
    t.note = "Cập nhật theo PR #68: trước đó chuyển khoản tạo đơn ngay."


@case("ORD", "Tạo đơn", "Phương thức thanh toán không hợp lệ",
      "1. payment_method='CARD'", "CARD", "HTTP 400")
def _(t):
    t.code(place(payment_method="CARD"), 400, "HTTP")


@case("ORD", "Tạo đơn", "Tên khách mặc định 'Khách tại bàn'; tên > 100 ký tự và ghi chú > 500 ký tự bị từ chối",
      "1. Không gửi customer_name\n2. customer_name 101 ký tự\n3. note 501 ký tự", "-", "Mặc định 'Khách tại bàn'; 101 ký tự: 400; note 501: 400")
def _(t):
    t.eq(place().json()["customer_name"], "Khách tại bàn", "tên mặc định")
    t.code(place(customer_name="a" * 101), 400, "tên 101 ký tự")
    t.code(place(note="b" * 501), 400, "ghi chú 501 ký tự")


@case("ORD", "Tạo đơn", "Ghi chú món > 200 ký tự bị từ chối",
      "1. items[0].note = 201 ký tự", "-", "HTTP 400")
def _(t):
    t.code(place(items=[{"dish_id": S.dishPlain, "quantity": 1, "note": "n" * 201}]), 400, "HTTP")


@case("ORD", "Chống gửi trùng", "Gửi lại cùng client_request_id không tạo đơn thứ hai (NFR-31)",
      "1. POST /api/orders với client_request_id\n2. Gửi lại y hệt", "request_id 32 ký tự",
      "Lần 1: 201; lần 2: 200, duplicate=true, cùng id đơn và cùng access_token; DB chỉ có 1 đơn", prio="Cao")
def _(t):
    rid = os.urandom(16).hex()
    a = place(client_request_id=rid)
    b = place(client_request_id=rid)
    t.code(a, 201, "lần 1")
    t.code(b, 200, "lần 2")
    t.eq(b.json()["id"], a.json()["id"], "cùng id đơn")
    t.eq(b.json()["access_token"], a.json()["access_token"], "cùng access_token")
    t.eq(dbone("SELECT COUNT(*) FROM orders WHERE request_id=?", rid), 1, "số đơn trong DB")


@case("ORD", "Chống gửi trùng", "client_request_id sai định dạng",
      "1. client_request_id='ngan'", "quá ngắn (< 16 ký tự)", "HTTP 400")
def _(t):
    t.code(place(client_request_id="ngan"), 400, "HTTP")


@case("ORD", "Chống gửi trùng", "client_request_id đã dùng cho quán khác",
      "1. Đặt đơn ở quán A với id X\n2. Đặt đơn ở quán B với cùng id X", "-", "Lần 2: HTTP 409", kind="Bảo mật")
def _(t):
    rid = os.urandom(16).hex()
    place(client_request_id=rid)
    t.code(place(shop=S.shopB, table=S.tableB, items=[{"dish_id": S.dishB, "quantity": 1}], client_request_id=rid), 409, "HTTP")


@case("ORD", "Tạo đơn", "Đặt món với qr_token đúng của bàn",
      "1. POST /api/orders kèm qr_token='qa-token-a1'", "-", "HTTP 201")
def _(t):
    t.code(place(qr_token=S.tokenA), 201, "HTTP")


@case("ORD", "Tạo đơn", "Giá đơn đã đặt không đổi khi quán sửa giá món sau đó (BR-04)",
      "1. Đặt 1 món giá 20.000\n2. Chủ quán sửa giá món thành 99.000\n3. Xem lại đơn", "20.000 -> 99.000", "Đơn vẫn hiển thị unit_price=20000, total=20000", prio="Cao")
def _(t):
    d = mk_dish(S.shopA, "Món đổi giá sau", 20000)
    oid, tok, _j = new_order(items=[{"dish_id": d, "quantity": 1}])
    call(role("ownerA"), "PUT", f"/api/dishes/{d}", json={"price": 99000})
    j = call(guest(), "GET", f"/api/orders/{oid}", params={"token": tok}).json()
    t.eq(j["items"][0]["unit_price"], 20000, "unit_price")
    t.eq(j["total_amount"], 20000, "total_amount")


@case("ORD", "Tạo đơn", "Khách đã đăng nhập đặt món: đơn vào lịch sử (FR-21)",
      "1. Khách đăng nhập POST /api/orders\n2. GET /api/my/orders", "-", "in_my_history=true, đơn xuất hiện trong lịch sử", prio="Cao")
def _(t):
    s = role("cust")
    r = place(s)
    t.code(r, 201, "HTTP")
    t.eq(r.json()["in_my_history"], True, "in_my_history")
    ids = {o["id"] for o in call(s, "GET", "/api/my/orders").json()["orders"]}
    t.ok(r.json()["id"] in ids, "đơn có trong lịch sử")


@case("ORD", "Tạo đơn", "Tính thử tiền (quote) không tạo đơn trong CSDL",
      "1. POST /api/orders/quote\n2. Đếm đơn trước/sau", "2 x Cà phê sữa", "HTTP 200: subtotal=60000, discount=0, total=60000; số đơn không đổi")
def _(t):
    n = dbone("SELECT COUNT(*) FROM orders")
    r = call(guest(), "POST", "/api/orders/quote", json={"shop_id": S.shopA, "items": [{"dish_id": S.dishPlain, "quantity": 2}]})
    t.code(r, 200, "HTTP")
    t.eq(r.json()["total"], 60000, "total")
    t.eq(dbone("SELECT COUNT(*) FROM orders"), n, "số đơn")


# ---- truy cập đơn
@case("ORD", "Xem đơn", "Khách xem đơn bằng mã riêng (token)",
      "1. GET /api/orders/{id}?token={access_token}", "-", "HTTP 200, không lộ access_hash, can_save_to_history=true", prio="Cao")
def _(t):
    oid, tok, _j = new_order()
    r = call(guest(), "GET", f"/api/orders/{oid}", params={"token": tok})
    t.code(r, 200, "HTTP")
    t.ok("access_hash" not in r.json(), "không lộ access_hash")
    t.eq(r.json()["can_save_to_history"], True, "can_save_to_history")


@case("ORD", "Xem đơn", "Xem đơn không có token hoặc sai token",
      "1. GET /api/orders/{id}\n2. GET ...?token=sai", "-", "Cả hai HTTP 404 (không tiết lộ đơn có tồn tại)", prio="Cao", kind="Bảo mật")
def _(t):
    oid, tok, _j = new_order()
    t.code(call(guest(), "GET", f"/api/orders/{oid}"), 404, "không token")
    t.code(call(guest(), "GET", f"/api/orders/{oid}", params={"token": "sai"}), 404, "sai token")


@case("ORD", "Xem đơn", "Chủ quán xem đơn của quán mình; chủ quán khác không xem được",
      "1. Chủ A GET đơn quán A\n2. Chủ B GET cùng đơn", "-", "Chủ A: 200; Chủ B: 404", prio="Cao", kind="Bảo mật")
def _(t):
    oid, tok, _j = new_order()
    t.code(call(role("ownerA"), "GET", f"/api/orders/{oid}"), 200, "chủ A")
    t.code(call(role("ownerB"), "GET", f"/api/orders/{oid}"), 404, "chủ B")


@case("ORD", "Xem đơn", "Khách khác (đã đăng nhập) không xem được đơn của khách khác",
      "1. Khách 1 đặt đơn khi đã đăng nhập\n2. Khách 2 GET /api/orders/{id}", "-", "HTTP 404; GET /api/my/orders/{id} cũng 404", kind="Bảo mật")
def _(t):
    oid, tok, _j = new_order(role("cust"))
    t.code(call(role("cust2"), "GET", f"/api/orders/{oid}"), 404, "GET /api/orders")
    t.code(call(role("cust2"), "GET", f"/api/my/orders/{oid}"), 404, "GET /api/my/orders")


@case("ORD", "Danh sách đơn (chủ quán)", "Chủ quán chỉ thấy đơn của quán mình",
      "1. Chủ A GET /api/orders", "-", "Mọi đơn thuộc quán của A; không có đơn quán B", prio="Cao", kind="Bảo mật")
def _(t):
    ob, _tk, _j = new_order(shop=S.shopB, table=S.tableB, items=[{"dish_id": S.dishB, "quantity": 1}])
    new_order()
    rows = call(role("ownerA"), "GET", "/api/orders?limit=200").json()
    t.ok(rows and ob not in {r["id"] for r in rows}, "không có đơn quán B", len(rows))


@case("ORD", "Danh sách đơn (chủ quán)", "Khách / chưa đăng nhập không xem được danh sách đơn quán",
      "1. Guest GET /api/orders\n2. Khách GET /api/orders", "-", "401 và 403", kind="Bảo mật")
def _(t):
    t.code(call(guest(), "GET", "/api/orders"), 401, "guest")
    t.code(call(role("cust"), "GET", "/api/orders"), 403, "customer")


@case("ORD", "Danh sách đơn (chủ quán)", "Lọc theo trạng thái; trạng thái không hợp lệ bị từ chối",
      "1. GET /api/orders?status=PENDING\n2. GET ?status=XYZ", "-", "Lọc: toàn bộ PENDING; XYZ: 400")
def _(t):
    new_order()
    rows = call(role("ownerA"), "GET", "/api/orders?status=PENDING").json()
    t.ok(rows and all(r["status"] == "PENDING" for r in rows), "tất cả PENDING", len(rows))
    t.code(call(role("ownerA"), "GET", "/api/orders?status=XYZ"), 400, "status=XYZ")


@case("ORD", "Danh sách đơn (chủ quán)", "Tham số limit: 0 và 201 bị từ chối, 200 hợp lệ",
      "1. limit=0\n2. limit=201\n3. limit=200", "-", "400; 400; 200")
def _(t):
    t.code(call(role("ownerA"), "GET", "/api/orders?limit=0"), 400, "limit=0")
    t.code(call(role("ownerA"), "GET", "/api/orders?limit=201"), 400, "limit=201")
    t.code(call(role("ownerA"), "GET", "/api/orders?limit=200"), 200, "limit=200")


@case("ORD", "Danh sách đơn (chủ quán)", "Phân trang theo before (id) trả đơn cũ hơn",
      "1. GET /api/orders?before={id mới nhất}", "-", "Mọi đơn trả về có id < before")
def _(t):
    oid, _tk, _j = new_order()
    rows = call(role("ownerA"), "GET", f"/api/orders?before={oid}").json()
    t.ok(all(r["id"] < oid for r in rows), "mọi id < before", len(rows))


@case("ORD", "Danh sách đơn (chủ quán)", "Lọc theo khoảng ngày; khoảng sai định dạng/đảo ngược bị từ chối",
      "1. from=hôm nay&to=hôm nay\n2. from=2026-13-40\n3. from > to", "-", "Hôm nay: có đơn mới; sai ngày: 400; đảo ngược: 400")
def _(t):
    oid, _tk, _j = new_order()
    d = today_vn().isoformat()
    rows = call(role("ownerA"), "GET", f"/api/orders?from={d}&to={d}&limit=200").json()
    t.ok(oid in {r["id"] for r in rows}, "có đơn vừa tạo trong hôm nay")
    t.code(call(role("ownerA"), "GET", "/api/orders?from=2026-13-40&to=2026-13-41"), 400, "ngày sai")
    t.code(call(role("ownerA"), "GET", "/api/orders?from=2026-12-31&to=2026-01-01"), 400, "from > to")


# ---- trạng thái đơn
@case("ORD", "Cập nhật trạng thái", "Luồng chuẩn: PENDING -> PREPARING -> COMPLETED",
      "1. Chủ A PUT /status PREPARING\n2. PUT COMPLETED", "-", "Cả hai HTTP 200, trạng thái cuối COMPLETED", prio="Cao", pre=PRE_A)
def _(t):
    oid, _tk, _j = new_order()
    r1 = set_status(oid, "PREPARING")
    t.code(r1, 200, "PREPARING")
    r2 = set_status(oid, "COMPLETED")
    t.code(r2, 200, "COMPLETED")
    t.eq(r2.json()["status"], "COMPLETED", "status")


@case("ORD", "Cập nhật trạng thái", "Không nhảy cóc PENDING -> COMPLETED",
      "1. PUT /status COMPLETED trên đơn PENDING", "-", "HTTP 409 'Không thể chuyển đơn sang trạng thái này.'", prio="Cao")
def _(t):
    oid, _tk, _j = new_order()
    t.code(set_status(oid, "COMPLETED"), 409, "HTTP")


@case("ORD", "Cập nhật trạng thái", "Không chuyển mới sang CONFIRMED (SRS v1.1)",
      "1. PUT /status CONFIRMED trên đơn PENDING", "-", "HTTP 409")
def _(t):
    oid, _tk, _j = new_order()
    t.code(set_status(oid, "CONFIRMED"), 409, "HTTP")


@case("ORD", "Cập nhật trạng thái", "Hủy đơn bắt buộc có lý do",
      "1. PUT /status CANCELLED không reason\n2. PUT CANCELLED reason='Hết nguyên liệu'", "-", "Lần 1: 400; lần 2: 200, cancel_reason lưu đúng", prio="Cao")
def _(t):
    oid, _tk, _j = new_order()
    t.code(set_status(oid, "CANCELLED"), 400, "không lý do")
    r = set_status(oid, "CANCELLED", reason="Hết nguyên liệu")
    t.code(r, 200, "có lý do")
    t.eq(r.json()["cancel_reason"], "Hết nguyên liệu", "cancel_reason")


@case("ORD", "Cập nhật trạng thái", "Lý do hủy tối đa 200 ký tự",
      "1. PUT CANCELLED reason 201 ký tự", "-", "HTTP 400")
def _(t):
    oid, _tk, _j = new_order()
    t.code(set_status(oid, "CANCELLED", reason="x" * 201), 400, "HTTP")


@case("ORD", "Cập nhật trạng thái", "Đơn đã hoàn thành/đã hủy không sửa được nữa",
      "1. Hoàn thành đơn rồi PUT CANCELLED\n2. Hủy đơn rồi PUT PREPARING", "-", "Cả hai HTTP 409 'Không thể sửa đơn đã kết thúc.'", prio="Cao")
def _(t):
    a, _tk, _j = new_order()
    complete_order(a)
    t.code(set_status(a, "CANCELLED", reason="Muộn"), 409, "COMPLETED -> CANCELLED")
    b, _tk, _j = new_order()
    set_status(b, "CANCELLED", reason="Test")
    t.code(set_status(b, "PREPARING"), 409, "CANCELLED -> PREPARING")


@case("ORD", "Cập nhật trạng thái", "Trạng thái không hợp lệ ('DONE')",
      "1. PUT /status DONE", "-", "HTTP 400")
def _(t):
    oid, _tk, _j = new_order()
    t.code(set_status(oid, "DONE"), 400, "HTTP")


@case("ORD", "Cập nhật trạng thái", "Chủ quán khác không đổi được trạng thái đơn",
      "1. Chủ B PUT /status đơn của quán A", "-", "HTTP 403, trạng thái không đổi", prio="Cao", kind="Bảo mật")
def _(t):
    oid, _tk, _j = new_order()
    t.code(set_status(oid, "PREPARING", who="ownerB"), 403, "HTTP")
    t.eq(dbone("SELECT status FROM orders WHERE id=?", oid), "PENDING", "status DB")


@case("ORD", "Cập nhật trạng thái", "Chưa đăng nhập / khách không đổi được trạng thái; đơn không tồn tại",
      "1. Guest PUT /status\n2. Khách PUT /status\n3. Chủ A PUT đơn 999999", "-", "401; 403; 404", kind="Bảo mật")
def _(t):
    oid, _tk, _j = new_order()
    t.code(call(guest(), "PUT", f"/api/orders/{oid}/status", json={"status": "PREPARING"}), 401, "guest")
    t.code(call(role("cust"), "PUT", f"/api/orders/{oid}/status", json={"status": "PREPARING"}), 403, "customer")
    t.code(set_status(999999, "PREPARING"), 404, "đơn không tồn tại")


@case("ORD", "Cập nhật trạng thái", "Admin cũng cập nhật được trạng thái đơn",
      "1. Admin PUT /status PREPARING", "-", "HTTP 200")
def _(t):
    oid, _tk, _j = new_order()
    t.code(set_status(oid, "PREPARING", who="admin"), 200, "HTTP")


# ---- khách hủy đơn
@case("ORD", "Khách hủy đơn", "Khách hủy đơn đang chờ xác nhận bằng mã riêng",
      "1. PUT /api/orders/{id}/cancel {token}", "đơn PENDING", "HTTP 200, status=CANCELLED, cancel_reason='Khách hủy đơn'", prio="Cao")
def _(t):
    oid, tok, _j = new_order()
    r = call(guest(), "PUT", f"/api/orders/{oid}/cancel", json={"token": tok})
    t.code(r, 200, "HTTP")
    t.eq(r.json()["status"], "CANCELLED", "status")
    t.eq(r.json()["cancel_reason"], "Khách hủy đơn", "cancel_reason")


@case("ORD", "Khách hủy đơn", "Khách không hủy được đơn quán đã bắt đầu làm",
      "1. Chủ quán chuyển đơn sang PREPARING\n2. Khách PUT /cancel", "-", "HTTP 409 'Chỉ có thể hủy đơn đang chờ xác nhận.'", prio="Cao")
def _(t):
    oid, tok, _j = new_order()
    set_status(oid, "PREPARING")
    t.code(call(guest(), "PUT", f"/api/orders/{oid}/cancel", json={"token": tok}), 409, "HTTP")


@case("ORD", "Khách hủy đơn", "Hủy đơn với token sai hoặc không có token",
      "1. PUT /cancel token sai\n2. PUT /cancel không token", "-", "Cả hai HTTP 404, đơn không bị hủy", kind="Bảo mật", prio="Cao")
def _(t):
    oid, tok, _j = new_order()
    t.code(call(guest(), "PUT", f"/api/orders/{oid}/cancel", json={"token": "sai"}), 404, "token sai")
    t.code(call(guest(), "PUT", f"/api/orders/{oid}/cancel", json={}), 404, "không token")
    t.eq(dbone("SELECT status FROM orders WHERE id=?", oid), "PENDING", "status DB")


@case("ORD", "Khách hủy đơn", "Khách đã đăng nhập hủy được đơn của mình không cần token",
      "1. Khách đặt đơn khi đăng nhập\n2. PUT /cancel {} (không token)", "-", "HTTP 200 CANCELLED")
def _(t):
    oid, _tk, _j = new_order(role("cust"))
    t.code(call(role("cust"), "PUT", f"/api/orders/{oid}/cancel", json={}), 200, "HTTP")


# ---- thanh toán
@case("ORD", "Thanh toán", "Chủ quán ghi nhận đã thu tiền rồi hoàn tác",
      "1. PUT /payment PAID\n2. PUT /payment UNPAID", "-", "PAID rồi UNPAID, đều HTTP 200", prio="Cao")
def _(t):
    oid, _tk, _j = new_order()
    r = call(role("ownerA"), "PUT", f"/api/orders/{oid}/payment", json={"payment_status": "PAID"})
    t.code(r, 200, "PAID")
    t.eq(r.json()["payment_status"], "PAID", "payment_status")
    r = call(role("ownerA"), "PUT", f"/api/orders/{oid}/payment", json={"payment_status": "UNPAID"})
    t.eq(r.json()["payment_status"], "UNPAID", "sau hoàn tác")


@case("ORD", "Thanh toán", "payment_status không hợp lệ; đơn đã hủy không ghi nhận thanh toán",
      "1. PUT payment_status='MAYBE'\n2. Hủy đơn rồi PUT PAID", "-", "400; 409", prio="Cao")
def _(t):
    oid, _tk, _j = new_order()
    t.code(call(role("ownerA"), "PUT", f"/api/orders/{oid}/payment", json={"payment_status": "MAYBE"}), 400, "MAYBE")
    set_status(oid, "CANCELLED", reason="Test")
    t.code(call(role("ownerA"), "PUT", f"/api/orders/{oid}/payment", json={"payment_status": "PAID"}), 409, "đơn đã hủy")


@case("ORD", "Thanh toán", "Chủ quán khác không ghi nhận thanh toán đơn không phải của mình",
      "1. Chủ B PUT /payment đơn quán A", "-", "HTTP 403", kind="Bảo mật")
def _(t):
    oid, _tk, _j = new_order()
    t.code(call(role("ownerB"), "PUT", f"/api/orders/{oid}/payment", json={"payment_status": "PAID"}), 403, "HTTP")
