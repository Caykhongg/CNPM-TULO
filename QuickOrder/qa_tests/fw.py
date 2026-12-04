"""Khung chạy test tự động cho QuickOrder: khởi động server thật, seed dữ liệu, chạy từng test case, ghi Pass/Fail."""
import os, re, sys, time, json, shutil, sqlite3, subprocess, tempfile, traceback
from datetime import datetime, timedelta, timezone

import requests
from werkzeug.security import generate_password_hash

# Thư mục dự án: mặc định là thư mục cha của qa_tests/ (đặt qa_tests/ ngay trong repo, cạnh app.py); có thể đổi bằng biến môi trường QO_ROOT
ROOT = os.environ.get("QO_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(tempfile.gettempdir(), "qa_tests_work")
DB = os.path.join(WORK, "test.db")
UPLOADS = os.path.join(WORK, "uploads")
LOG = os.path.join(WORK, "server.log")
BANKDIR = os.path.join(WORK, "bank")
PORT = 5077
BASE = f"http://127.0.0.1:{PORT}"
PW = "Matkhau@123"
VN = timezone(timedelta(hours=7))

CASES = []          # danh sách test case đã đăng ký
METRICS = []        # số liệu hiệu năng ghi lại khi chạy


class Skip(Exception):
    """Case không chạy được trong môi trường hiện tại (ví dụ cần Internet)."""
PREFIX = {}         # module -> tiền tố mã
_counter = {}


def U(p):
    return BASE + p


def case(module, feature, title, steps, data, expected, pre="Server QuickOrder đang chạy; CSDL test đã seed dữ liệu mẫu",
         prio="Trung bình", kind="API"):
    def deco(fn):
        n = _counter.get(module, 0) + 1
        _counter[module] = n
        CASES.append(dict(id=f"TC-{module}-{n:02d}", module=module, feature=feature, title=title, pre=pre, steps=steps,
                          data=data, expected=expected, prio=prio, kind=kind, fn=fn))
        return fn
    return deco


class T:
    """Ghi nhận kết quả thực tế trong lúc chạy; ném AssertionError nếu sai."""

    def __init__(self):
        self.obs = []
        self.note = ""

    @staticmethod
    def _s(v):
        s = repr(v) if not isinstance(v, str) else v
        return s if len(s) <= 120 else s[:117] + "..."

    def eq(self, actual, expected, label):
        self.obs.append(f"{label} = {self._s(actual)}")
        if actual != expected:
            raise AssertionError(f"{label}: mong đợi {self._s(expected)}, thực tế {self._s(actual)}")

    def ne(self, actual, unexpected, label):
        self.obs.append(f"{label} = {self._s(actual)}")
        if actual == unexpected:
            raise AssertionError(f"{label}: không được bằng {self._s(unexpected)}")

    def one_of(self, actual, options, label):
        self.obs.append(f"{label} = {self._s(actual)}")
        if actual not in options:
            raise AssertionError(f"{label}: mong đợi một trong {list(options)}, thực tế {self._s(actual)}")

    def ok(self, cond, label, actual=None):
        self.obs.append(label + (f" ({self._s(actual)})" if actual is not None else ""))
        if not cond:
            raise AssertionError(f"Không đạt: {label}" + (f" - thực tế {self._s(actual)}" if actual is not None else ""))

    def has(self, text, sub, label):
        self.obs.append(f"{label} chứa \"{sub}\"")
        if sub not in str(text):
            raise AssertionError(f"{label}: mong đợi chứa \"{sub}\", thực tế \"{self._s(text)}\"")

    def code(self, r, code, label="HTTP"):
        self.eq(r.status_code, code, label)


# ---------------------------------------------------------------- CSDL / server
def dbx(sql, *a):
    c = sqlite3.connect(DB, timeout=15)
    c.execute("PRAGMA foreign_keys = ON")
    cur = c.execute(sql, a)
    c.commit()
    lid = cur.lastrowid
    c.close()
    return lid


def dbq(sql, *a):
    c = sqlite3.connect(DB, timeout=15)
    c.row_factory = sqlite3.Row
    rows = c.execute(sql, a).fetchall()
    c.close()
    return rows


def dbone(sql, *a):
    r = dbq(sql, *a)
    return r[0][0] if r else None


_server = None


def start_server():
    global _server
    for _ in range(30):  # bảo đảm cổng đã trống (không còn máy chủ của lần chạy trước)
        try:
            requests.get(BASE + "/", timeout=1)
        except requests.RequestException:
            break
        try:
            subprocess.run(["pkill", "-f", r"app\.app\.run"], capture_output=True)
        except OSError:  # Windows không có pkill
            pass
        time.sleep(0.5)
    shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(WORK)
    os.makedirs(BANKDIR, exist_ok=True)
    env = dict(os.environ, QO_DB=DB, QO_UPLOADS=UPLOADS, SECRET_KEY=os.urandom(24).hex(), MAIL_CONSOLE="1",
               MAIL_API_KEY="", MAIL_FROM="", PYTHONUNBUFFERED="1", QA_BANK_DIR=BANKDIR)
    log = open(LOG, "w", encoding="utf-8")
    # Ngân hàng xAPI được giả lập (không có Internet): mỗi tài khoản đọc giao dịch từ file JSON do test điều khiển.
    # Phần phân tích lịch sử và đối soát (parse_history, incoming, reconcile) vẫn là mã thật của dự án.
    launcher = (
        "import json, os, xapi_client\n"
        "def fake(cfg):\n"
        "    p = os.path.join(os.environ['QA_BANK_DIR'], str(cfg['account_number']) + '.json')\n"
        "    d = json.load(open(p)) if os.path.exists(p) else {'status': 'success', 'transactions': []}\n"
        "    if d.get('__fail__'):\n"
        "        raise xapi_client.PaymentError('Chưa kiểm tra được giao dịch từ xAPI (giả lập lỗi).')\n"
        "    return xapi_client.parse_history(d, cfg)\n"
        "xapi_client.fetch_transactions = fake\n"
        "import app\n"
        f"app.app.run(host='127.0.0.1', port={PORT}, threaded=True)\n")
    _server = subprocess.Popen([sys.executable, "-u", "-c", launcher], cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
    for _ in range(80):
        try:
            if requests.get(BASE + "/", timeout=1).status_code == 200:
                return
        except requests.RequestException:
            time.sleep(0.25)
    raise RuntimeError("Server không khởi động được")


def stop_server():
    if _server:
        _server.terminate()
        try:
            _server.wait(5)
        except Exception:
            _server.kill()


def mail_code(email, after=0):
    """Mã OTP mới nhất gửi tới email (đọc từ log MAIL_CONSOLE của server)."""
    time.sleep(0.15)
    text = open(LOG, encoding="utf-8").read()
    found = re.findall(re.escape(f"gửi tới {email}: ") + r"(\d{6})", text[after:])
    return found[-1] if found else None


def log_size():
    return len(open(LOG, encoding="utf-8").read())


# ---------------------------------------------------------------- dữ liệu mẫu
class S:  # fixture ids
    pass


_n = [0]


def uniq(prefix="u"):
    _n[0] += 1
    return f"{prefix}{_n[0]}_{int(time.time()) % 100000}@qa.vn"


def mk_user(role="customer", email=None, active=1, name=None, phone=None, pw=PW):
    email = email or uniq(role)
    return dbx("INSERT INTO users(full_name,email,phone,password_hash,role,is_active) VALUES (?,?,?,?,?,?)",
               name or role.capitalize(), email, phone, _hash(pw), role, active), email


_h = {}


def _hash(pw):
    if pw not in _h:
        _h[pw] = generate_password_hash(pw)
    return _h[pw]


def mk_shop(owner_id, status="APPROVED", name="Quán QA", open_t="00:00", close_t="24:00"):
    return dbx("INSERT INTO shops(owner_id,name,address,phone,open_time,close_time,status) VALUES (?,?,?,?,?,?,?)",
               owner_id, name, "12 Đường Test", "0900000000", open_t, close_t, status)


def mk_table(shop_id, number="1", token=None):
    token = token or ("qa-" + os.urandom(6).hex())
    return dbx("INSERT INTO shop_tables(shop_id,table_number,qr_token) VALUES (?,?,?)", shop_id, number, token), token


def mk_dish(shop_id, name="Món QA", price=30000, cat=None, avail=1, deleted=0):
    return dbx("INSERT INTO dishes(shop_id,category_id,name,price,is_available,is_deleted) VALUES (?,?,?,?,?,?)",
               shop_id, cat or S.catGlobal, name, price, avail, deleted)


def seed():
    S.adminId, S.adminEmail = mk_user("admin", "admin@qa.vn", name="Admin QA")
    S.ownerA, S.ownerAEmail = mk_user("owner", "ownera@qa.vn", name="Chủ A", phone="0911111111")
    S.ownerB, S.ownerBEmail = mk_user("owner", "ownerb@qa.vn", name="Chủ B", phone="0922222222")
    S.cust, S.custEmail = mk_user("customer", "cust@qa.vn", name="Khách QA", phone="0933333333")
    S.cust2, S.cust2Email = mk_user("customer", "cust2@qa.vn", name="Khách 2", phone="0944444444")
    S.catGlobal = dbone("SELECT id FROM categories WHERE shop_id IS NULL AND name='Cà phê'")
    S.shopA = mk_shop(S.ownerA, "APPROVED", "Quán A")
    dbx("UPDATE shops SET bank_bin=?, bank_account_number=?, bank_account_name=? WHERE id=?", "970416", "12345678", "QUAN A", S.shopA)
    S.shopB = mk_shop(S.ownerB, "APPROVED", "Quán B")
    S.shopPending = mk_shop(S.ownerA, "PENDING", "Quán chờ duyệt")
    S.tableA, S.tokenA = mk_table(S.shopA, "1", "qa-token-a1")
    S.tableB, S.tokenB = mk_table(S.shopB, "1", "qa-token-b1")
    S.catA = dbx("INSERT INTO categories(shop_id,name) VALUES (?,?)", S.shopA, "Món riêng A")
    S.dishPlain = mk_dish(S.shopA, "Cà phê sữa", 30000)
    S.dishTea = mk_dish(S.shopA, "Trà sữa", 50000)
    S.dishSold = mk_dish(S.shopA, "Bánh hết", 20000, avail=0)
    S.dishB = mk_dish(S.shopB, "Phở", 40000)
    S.grpSize = dbx("INSERT INTO option_groups(dish_id,name,is_required,is_multiple) VALUES (?,?,1,0)", S.dishTea, "Size")
    S.optSmall = dbx("INSERT INTO options(group_id,name,extra_price) VALUES (?,?,0)", S.grpSize, "Nhỏ")
    S.optBig = dbx("INSERT INTO options(group_id,name,extra_price) VALUES (?,?,10000)", S.grpSize, "Lớn")
    S.grpTop = dbx("INSERT INTO option_groups(dish_id,name,is_required,is_multiple) VALUES (?,?,0,1)", S.dishTea, "Topping")
    S.optPearl = dbx("INSERT INTO options(group_id,name,extra_price) VALUES (?,?,5000)", S.grpTop, "Trân châu")
    S.optFoam = dbx("INSERT INTO options(group_id,name,extra_price) VALUES (?,?,7000)", S.grpTop, "Kem cheese")


# ---------------------------------------------------------------- client helpers
_sessions = {}


def new_session():
    return requests.Session()


def login(email, pw=PW):
    s = requests.Session()
    r = s.post(U("/api/login"), json={"email": email, "password": pw}, timeout=15)
    assert r.status_code == 200, f"login {email} -> {r.status_code} {r.text}"
    return s


def role(name):
    """Phiên đăng nhập dùng chung (admin, ownerA, ownerB, cust, cust2)."""
    if name not in _sessions:
        email = dict(admin=S.adminEmail, ownerA=S.ownerAEmail, ownerB=S.ownerBEmail, cust=S.custEmail, cust2=S.cust2Email)[name]
        _sessions[name] = login(email)
    return _sessions[name]


def guest():
    return requests.Session()


def call(s, method, path, **kw):
    kw.setdefault("timeout", 20)
    return s.request(method, U(path), **kw)


def place(s=None, items=None, shop=None, table=None, **extra):
    s = s or guest()
    body = {"shop_id": shop or S.shopA, "table_id": table or S.tableA,
            "items": items if items is not None else [{"dish_id": S.dishPlain, "quantity": 1}]}
    body.update(extra)
    return call(s, "POST", "/api/orders", json=body)


def new_order(s=None, **kw):
    r = place(s, **kw)
    assert r.status_code == 201, f"tạo đơn lỗi {r.status_code}: {r.text}"
    j = r.json()
    return j["id"], j["access_token"], j


def set_status(order_id, status, who="ownerA", reason=None):
    body = {"status": status}
    if reason is not None:
        body["reason"] = reason
    return call(role(who), "PUT", f"/api/orders/{order_id}/status", json=body)


def complete_order(order_id):
    assert set_status(order_id, "PREPARING").status_code == 200
    assert set_status(order_id, "COMPLETED").status_code == 200


def today_vn():
    return datetime.now(VN).date()


def hhmm(total):
    total %= 1440
    return f"{total // 60:02d}:{total % 60:02d}"


# ---------------------------------------------------------------- chạy
def run_all(only=None):
    results = []
    for c in CASES:
        if only and not any(c["id"].startswith(o) for o in only.split(",")):
            continue
        t = T()
        t0 = time.time()
        try:
            c["fn"](t)
            status, actual = "Pass", "; ".join(t.obs)
        except Skip as e:
            status, actual = "Chưa chạy", str(e)
        except AssertionError as e:
            status, actual = "Fail", f"{e}  [đã kiểm: {'; '.join(t.obs[:-1])}]" if len(t.obs) > 1 else str(e)
        except Exception as e:  # lỗi ngoài dự kiến cũng tính là Fail
            tb = traceback.format_exc().strip().splitlines()[-1]
            status, actual = "Fail", f"Lỗi khi chạy: {tb}"
        r = {k: v for k, v in c.items() if k != "fn"}
        r.update(status=status, actual=actual, ms=int((time.time() - t0) * 1000), note=t.note, run_at=datetime.now(VN).strftime("%Y-%m-%d %H:%M:%S"))
        results.append(r)
        print(f"{r['id']} {status}", flush=True)
    return results
