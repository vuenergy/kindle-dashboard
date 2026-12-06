# Kindle dashboard

Vẽ ảnh dashboard (mức dùng Claude, lịch hôm nay, việc cần làm) cho Kindle Oasis 10 (1264×1680, ảnh xám).

- `render.py` – vẽ ảnh bằng Python + Pillow. Dữ liệu lấy từ Google Apps Script.
- `sample.json` – dữ liệu mẫu: `python render.py --sample sample.json --out demo.png`
- `.github/workflows/render.yml` – chạy theo lịch, đăng ảnh lên GitHub Pages.
- `fonts/` – font Be Vietnam Pro (giấy phép SIL OFL, xem `fonts/OFL.txt`).

Link Apps Script, token và đường dẫn ảnh nằm trong **GitHub Secrets**, không bao giờ nằm trong code.
