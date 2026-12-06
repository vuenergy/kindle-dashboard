#!/usr/bin/env python3
"""
Ve anh dashboard cho Kindle Oasis 10 (1264x1680, anh xam).

  Lay du lieu that (GitHub Actions):  APPS_SCRIPT_URL=... READ_TOKEN=... python render.py --out kindle.png
  Ve bang du lieu mau:                python render.py --sample sample.json --out demo.png

Khong bao gio dan token vao file nay: token lay tu bien moi truong (GitHub Secrets).
"""
import argparse
import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

from PIL import Image, ImageDraw, ImageFont

W, H = 1264, 1680          # Kindle Oasis 10th gen, 300 ppi
M = 64                     # le trai/phai
VN = timezone(timedelta(hours=7))   # Viet Nam khong co gio mua he

BLACK, DARK, MID, LIGHT, PALE, WHITE = 0, 51, 119, 187, 221, 255
FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
THU = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"]
THU_NGAN = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]


def font(weight, size):
    return ImageFont.truetype(os.path.join(FONT_DIR, f"BeVietnamPro-{weight}.ttf"), size)


# ---------------------------------------------------------------- du lieu
def load_data(args):
    if args.sample:
        with open(args.sample, encoding="utf-8") as f:
            return json.load(f)
    url, token = os.environ.get("APPS_SCRIPT_URL"), os.environ.get("READ_TOKEN")
    if not url or not token:
        sys.exit("Thieu APPS_SCRIPT_URL hoac READ_TOKEN (dat trong GitHub Secrets).")
    full = url + ("&" if "?" in url else "?") + urllib.parse.urlencode({"token": token})
    with urllib.request.urlopen(full, timeout=60) as r:
        data = json.loads(r.read().decode("utf-8"))
    if not data.get("ok"):
        sys.exit("Apps Script tu choi: " + str(data.get("error")))
    return data


def parse_time(s):
    if not s:
        return None
    try:
        t = datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(VN)
        return (t + timedelta(seconds=30)).replace(second=0, microsecond=0)  # 19:59:59 -> 20:00
    except ValueError:
        return None


def remaining(target, now):
    if not target:
        return ""
    mins = int((target - now).total_seconds() // 60)
    if mins <= 0:
        return "sắp đặt lại"
    d, h, m = mins // 1440, (mins % 1440) // 60, mins % 60
    if d:
        return f"còn {d} ngày {h} giờ"
    if h:
        return f"còn {h} giờ {m:02d} phút"
    return f"còn {m} phút"


def pct(v):
    try:
        return max(0.0, min(100.0, float(v)))
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- ve
class Canvas:
    def __init__(self):
        self.img = Image.new("L", (W, H), WHITE)
        self.d = ImageDraw.Draw(self.img)

    def text(self, xy, s, f, fill=BLACK, anchor="la"):
        self.d.text(xy, s, font=f, fill=fill, anchor=anchor)

    def width(self, s, f):
        return self.d.textlength(s, font=f)

    def fit(self, s, f, maxw):
        if self.width(s, f) <= maxw:
            return s
        while s and self.width(s + "…", f) > maxw:
            s = s[:-1]
        return s.rstrip() + "…"

    def hline(self, y, w=3, fill=BLACK):
        self.d.rectangle([M, y, W - M, y + w - 1], fill=fill)

    def label(self, x, y, s, size=40):
        """Tieu de muc: chu dam, gian chu."""
        f = font("ExtraBold", size)
        for ch in s:
            self.text((x, y), ch, f)
            x += self.width(ch, f) + size * 0.12
        return x

    def bar(self, x0, y0, x1, y1, value, border=4):
        self.d.rectangle([x0, y0, x1, y1], fill=WHITE, outline=BLACK, width=border)
        if value:
            inner = x0 + border + 4
            fill_to = inner + (x1 - border - 4 - inner) * value / 100
            if fill_to > inner:
                self.d.rectangle([inner, y0 + border + 4, fill_to, y1 - border - 4], fill=BLACK)

    def pill(self, x_right, y_mid, s, size=30, inverted=True):
        f = font("Bold", size)
        w = self.width(s, f) + 28
        box = [x_right - w, y_mid - size * 0.75, x_right, y_mid + size * 0.75]
        if inverted:
            self.d.rounded_rectangle(box, radius=10, fill=BLACK)
            self.text((x_right - w / 2, y_mid), s, f, WHITE, "mm")
        else:
            self.d.rounded_rectangle(box, radius=10, outline=BLACK, width=3)
            self.text((x_right - w / 2, y_mid), s, f, BLACK, "mm")
        return w


def cap(f):
    """Chieu cao chu so (tu duong chan chu len dinh)."""
    return -f.getbbox("0", anchor="ls")[1]


def big_number(c, x, baseline, num, size):
    """So % to: so + dau % nho canh dinh so. Tra ve toa do x ket thuc."""
    fb, fp = font("Black", size), font("Black", int(size * 0.45))
    c.text((x, baseline), num, fb, BLACK, "ls")
    x2 = x + c.width(num, fb) + size * 0.03
    c.text((x2, baseline - cap(fb) + cap(fp)), "%", fp, BLACK, "ls")
    return x2 + c.width("%", fp)


def draw_header(c, now, data):
    c.text((M, 40), f"{THU[now.weekday()]}, {now:%d/%m/%Y}", font("SemiBold", 40))
    c.text((W - M, 44), f"Cập nhật {now:%H:%M}", font("Regular", 34), DARK, "ra")
    c.hline(106)


def draw_week(c, claude, now, y=130):
    c.label(M, y, "TUẦN NÀY", 42)
    week = (claude or {}).get("week") or {}
    p = pct(week.get("percent"))
    reset = parse_time(week.get("resets_at"))

    size = 240
    baseline = y + 74 + cap(font("Black", size))
    big_number(c, M - 6, baseline, f"{round(p)}" if p is not None else "--", size)

    # Cot thong tin ben phai
    rx = W - M
    elapsed = None
    if reset:
        start = reset - timedelta(days=7)
        elapsed = max(0.0, min(100.0, (now - start).total_seconds() / (7 * 86400) * 100))
        c.text((rx, y + 62), "Đặt lại", font("Regular", 34), DARK, "ra")
        c.text((rx, y + 100), f"{THU_NGAN[reset.weekday()]} {reset:%d/%m} · {reset:%H:%M}",
               font("Bold", 50), BLACK, "ra")
        c.text((rx, y + 162), remaining(reset, now), font("Medium", 40), BLACK, "ra")
    if p is not None and elapsed is not None:
        diff, py_ = p - elapsed, y + 244
        if diff > 5:
            c.pill(rx, py_, f"Nhanh hơn nhịp {round(diff)}%", 32, True)
        elif diff < -5:
            c.pill(rx, py_, f"Còn dư {round(-diff)}% so với nhịp", 32, False)
        else:
            c.pill(rx, py_, "Đúng nhịp", 32, False)

    # Thanh day + vach "da troi X% thoi gian"
    by0 = baseline + 40
    by1 = by0 + 70
    c.bar(M, by0, W - M, by1, p or 0, border=5)
    if elapsed is not None:
        mx = M + (W - 2 * M) * elapsed / 100
        c.d.rectangle([mx - 7, by0 - 22, mx + 7, by1 + 22], fill=WHITE)
        c.d.rectangle([mx - 3, by0 - 22, mx + 3, by1 + 22], fill=BLACK)
        c.d.polygon([(mx, by1 + 24), (mx - 15, by1 + 46), (mx + 15, by1 + 46)], fill=BLACK)
        s = f"đã trôi {round(elapsed)}% thời gian"
        f = font("SemiBold", 32)
        tw = c.width(s, f)
        tx = min(max(mx - tw / 2, M), W - M - tw)
        c.text((tx, by1 + 50), s, f)
    return by1 + 104


def draw_small_limit(c, x0, x1, y, title, item, now, empty_text):
    c.label(x0, y, title, 34)
    p = pct((item or {}).get("percent")) if item else None
    reset = parse_time((item or {}).get("resets_at")) if item else None
    size = 104
    baseline = y + 60 + cap(font("Black", size))
    if p is None:
        c.text((x0, baseline), "—", font("Black", size), LIGHT, "ls")
        c.text((x0, baseline + 70), empty_text, font("Regular", 30), DARK)
        return
    big_number(c, x0 - 4, baseline, f"{round(p)}", size)
    c.bar(x0, baseline + 26, x1, baseline + 60, p, border=4)
    if reset:
        same_day = reset.date() == now.date()
        when = f"{reset:%H:%M}" if same_day else f"{THU_NGAN[reset.weekday()]} {reset:%H:%M}"
        s = f"Đặt lại {when} · {remaining(reset, now)}"
    else:
        s = "Chưa bắt đầu phiên" if p == 0 else ""
    f = font("Regular", 30)
    c.text((x0, baseline + 72), c.fit(s, f, x1 - x0), f, DARK)


def draw_limits_row(c, claude, now, y):
    c.hline(y)
    y += 26
    mid = W // 2
    draw_small_limit(c, M, mid - 36, y, "PHIÊN 5 GIỜ", (claude or {}).get("session"), now, "Chưa có số liệu")
    c.d.rectangle([mid - 1, y, mid + 1, y + 240], fill=LIGHT)
    draw_small_limit(c, mid + 36, W - M, y, "FABLE", (claude or {}).get("fable"), now, "Không có giới hạn riêng")
    return y + 256


ROW = 62          # chieu cao 1 dong lich / viec
SECTION_HEAD = 84  # duong ke + tieu de muc
TOMORROW_LINE = 50
MORE = 46          # dong "+ N ... nua"


def draw_section_head(c, y, title, count):
    c.hline(y)
    y += 22
    x = c.label(M, y, title, 36)
    if count:
        c.text((x + 10, y + 1), f"({count})", font("Regular", 34), DARK)
    return y + SECTION_HEAD - 22


def draw_calendar(c, cal, y, max_rows):
    today = (cal or {}).get("today") or []
    y = draw_section_head(c, y, "LỊCH HÔM NAY", len(today))
    fT, fB = font("Regular", 42), font("SemiBold", 42)
    if not today:
        c.text((M, y), "Không có lịch", fT, MID)
        y += ROW
    shown = today if len(today) <= max_rows else today[:max_rows - 1]
    for ev in shown:
        t = "Cả ngày" if ev.get("all_day") else ev.get("start", "")
        c.text((M, y), t, fB)
        c.text((M + 180, y), c.fit(ev.get("title", ""), fT, W - 2 * M - 180), fT)
        y += ROW
    if len(today) > len(shown):
        c.text((M + 180, y), f"+ {len(today) - len(shown)} sự kiện nữa", font("Regular", 32), DARK)
        y += MORE
    tomorrow = (cal or {}).get("tomorrow") or []
    if tomorrow:
        first = tomorrow[0]
        t = "cả ngày" if first.get("all_day") else first.get("start", "")
        s = f"Ngày mai: {len(tomorrow)} sự kiện · đầu tiên {t} {first.get('title', '')}"
        f = font("Regular", 32)
        c.text((M, y + 2), c.fit(s, f, W - 2 * M), f, DARK)
        y += TOMORROW_LINE
    return y + 12


def draw_tasks(c, tasks, y, bottom):
    tasks = tasks or []
    y = draw_section_head(c, y, "VIỆC CẦN LÀM", len(tasks))
    f = font("Regular", 42)
    row = ROW
    if not tasks:
        c.text((M, y), "Không còn việc nào", f, MID)
        return
    fit_all = int((bottom - y) // row)
    shown = tasks if len(tasks) <= fit_all else tasks[:max(1, int((bottom - y - MORE) // row))]
    for t in shown:
        c.d.rectangle([M, y + 8, M + 36, y + 44], outline=BLACK, width=4)
        right = W - M
        if t.get("overdue"):
            right -= c.pill(W - M, y + 27, "Quá hạn", 28, True) + 16
        elif t.get("due_today"):
            right -= c.pill(W - M, y + 27, "Hôm nay", 28, False) + 16
        elif t.get("due"):
            try:
                dd = datetime.strptime(t["due"], "%Y-%m-%d")
                s = f"{dd:%d/%m}"
                fd = font("Medium", 32)
                c.text((W - M, y + 27), s, fd, DARK, "rm")
                right -= c.width(s, fd) + 20
            except ValueError:
                pass
        c.text((M + 62, y), c.fit(t.get("title", ""), f, right - M - 62), f)
        y += row
    if len(tasks) > len(shown):
        c.text((M + 62, y), f"+ {len(tasks) - len(shown)} việc nữa", font("Regular", 32), DARK)


def draw_footer(c, data):
    claude = data.get("claude")
    y = H - 62
    if claude is None or claude.get("stale"):
        age = (claude or {}).get("age_minutes")
        if age is None:
            s = "Chưa nhận được số liệu Claude từ máy tính"
        else:
            hrs = age / 60
            s = f"Số liệu Claude cũ {age} phút" if age < 120 else f"Số liệu Claude cũ {hrs:.0f} giờ"
            s += " · máy tính đang tắt?"
        f = font("Bold", 32)
        w = c.width(s, f) + 40
        c.d.rounded_rectangle([M, y - 30, M + w, y + 30], radius=12, fill=BLACK)
        c.text((M + 20, y), s, f, WHITE, "lm")
    elif data.get("errors"):
        c.text((M, y), c.fit("Lỗi: " + "; ".join(data["errors"]), font("Regular", 28), W - 2 * M - 300),
               font("Regular", 28), DARK, "lm")
    # Goc phai duoi de trong: Kindle tu ve canh bao pin vao day


def render(data, now):
    c = Canvas()
    claude = data.get("claude")
    draw_header(c, now, data)
    y = draw_week(c, claude, now)
    y = draw_limits_row(c, claude, now, y)
    bottom = H - 84
    cal = data.get("calendar") or {}
    n_today = len(cal.get("today") or [])
    n_tasks = len(data.get("tasks") or [])
    # Chia cho cho lich va viec theo so dong con trong
    space = bottom - y - 2 * SECTION_HEAD - 12 - (TOMORROW_LINE if cal.get("tomorrow") else 0)
    total = max(2, int(space // ROW))
    if max(1, n_today) + max(1, n_tasks) <= total:
        cal_rows = max(1, n_today)                       # du cho cho tat ca
    else:                                                # chia doi, ben nao it thi nhuong
        cal_rows = max(1, min(n_today, max(2, total // 2)))
        if n_tasks < total - cal_rows:
            cal_rows = max(1, min(n_today, total - max(1, n_tasks)))
    y = draw_calendar(c, cal, y, cal_rows)
    draw_tasks(c, data.get("tasks"), y, bottom)
    draw_footer(c, data)
    return c.img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", help="file JSON mau thay cho Apps Script")
    ap.add_argument("--out", default="kindle.png")
    ap.add_argument("--now", help="gia lap thoi diem, vd 2026-12-07T09:30:00+07:00")
    ap.add_argument("--rotate", type=int, default=0, help="xoay anh neu Kindle can (90/180/270)")
    ap.add_argument("--extra-rotations", action="store_true",
                    help="luu them ban xoay 90 va 270 (ten-90.png, ten-270.png) cho Kindle ve man hinh ngang")
    args = ap.parse_args()

    data = load_data(args)
    now = datetime.fromisoformat(args.now).astimezone(VN) if args.now else datetime.now(VN)
    img = render(data, now)
    if args.rotate:
        img = img.rotate(args.rotate, expand=True)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    img.save(args.out, optimize=True)
    print("Da ve", args.out, img.size)
    if args.extra_rotations:
        base, ext = os.path.splitext(args.out)
        for deg in (90, 270):
            img.rotate(deg, expand=True).save(f"{base}-{deg}{ext}", optimize=True)
        print("Da ve them ban xoay 90/270")


if __name__ == "__main__":
    main()
