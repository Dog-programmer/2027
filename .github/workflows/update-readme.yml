name: 📝 بروزرسانی خودکار README

on:
  workflow_dispatch:
  push:
    paths:
      - ".github/workflows/update-readme.yml"

permissions:
  contents: write

jobs:
  update-readme:
    name: "✨ ساخت و ذخیره README.md"
    runs-on: ubuntu-latest

    steps:
      - name: 📥 دریافت مخزن
        uses: actions/checkout@v4

      - name: 📝 تولید فایل README.md فارسی و فشرده
        run: |
          python3 - << 'PYREADME'
          readme_content = r"""# 🚀 سامانه جامع اسکنر هوشمند (DNS و CDN)

          > ⚡ **اجرای سریع:** وارد تب **Issues** مخزن شوید و یکی از دستورات زیر را کامنت کنید تا اسکن خودکار آغاز شود.

          ---

          ### 📋 دستورات آماده (کپی با یک کلیک)

          * **۱. اسکن کامل رندوم ۴ ساعته DNS (از فایل `1234.txt`):**
          ```text
          اسکن-DNS
          ```

          * **۲. اسکن دستی ۲ ساعته DNS (با رنج‌های دلخواه):**
          ```text
          اسکن-DNS
          185.143.232.0/22
          94.101.182.0/27
          ```

          * **۳. اسکن ۲ ساعته آی‌پی تمیز CDN (الزاماً چسبیده و بدون فاصله):**
          ```text
          اسکن-CDN
          دامنه:chatgpt.com
          پورت:443
          مسیر:/
          185.143.232.0/22
          94.101.182.0/27
          ```

          ---

          <details>
          <summary><b>⚠️ قوانین نگارش دستور CDN (حتماً بخوانید)</b></summary>

          <br>

          * **فرمت چسبیده و بدون فاصله:** بعد از `:` به هیچ عنوان فاصله نگذارید (وجود هرگونه فاصله باعث **خطا و توقف اسکن** می‌شود).
            * ✅ **صحیح:** `دامنه:chatgpt.com` | `پورت:443` | `مسیر:/`
            * ❌ **غلط (خطا می‌دهد):** `دامنه: chatgpt.com` | `پورت:443 ` | `مسیر: /`
          * **کلیدهای معادل:** برای دامنه می‌توانید از `دامنه:`، `ادرس:`، `آدرس:`، `sni:`، `host:` یا `domain:` و برای پورت/مسیر از `پورت:`/`port:` و `مسیر:`/`path:` استفاده کنید.
          * **اعداد فارسی و رنج‌ها:** اعداد فارسی بدون فاصله (مثل `پورت:۴۴۳`) پشتیبانی می‌شوند و رنج‌ها در فرمت CIDR (`185.143.232.0/22`) یا بازه‌ای (`1.1.1.1-1.1.1.10`) قابل ثبت هستند.

          </details>

          ---

          <details>
          <summary><b>⚙️ مشخصات فنی موتورها (WhiteDNS / CottenDNS و SNI واقعی)</b></summary>

          <br>

          | ویژگی | موتور DNS تونل‌پذیر (TCP/53) | موتور آی‌پی تمیز CDN |
          | :--- | :--- | :--- |
          | **سرعت و موازی‌سازی** | **۲۰ رنج همزمان** (۳۲۰ کلاینت) | ۲۵ کلاینت همزمان |
          | **فیلتر و اعتبارسنجی** | تست `RA=1`، `EDNS0`، سلامت `A`، عبور `TXT` و ضدجعل `NXDOMAIN` | تایید گواهی معتبر TLS منطبق با `SNI` + دریافت واقعی HTTP وب |
          | **سازگاری** | آماده اتصال در **WhiteDNS-Android** و **CottenDNS** | عبور واقعی ترافیک به مقصد پشت CDN (حذف خطاهای ۴۰۰/۴۲۱/۵xx) |
          | **قانون ۲۰ ثانیه** | فعال برای رنج‌های بالای ۵۱۲ آی‌پی (پرش خودکار در صورت عدم پاسخ) | غیرفعال (بررسی کامل کل رنج) |
          | **سقف زمان اجرا** | رندوم: **۲۳۵ دقیقه** (۵ دقیقه قبل از ۴ ساعت) / دستی: **۱۱۵ دقیقه** | **۱۱۵ دقیقه** (۵ دقیقه قبل از پایان ۲ ساعت) |

          </details>

          ---

          <details>
          <summary><b>📁 پوشه‌های خروجی و گزارش پایانی</b></summary>

          <br>

          * 📂 **رزالورهای تونل TCP/53:** `پوشه دی ان اس/`
          * 📂 **آی‌پی‌های تمیز CDN:** `پوشه آی پی تمیز سی دی ان/`
          * 🔗 پس از پایان اسکن (یا در صورت وجود خطای نگارشی)، نتیجه به همراه **لینک مستقیم کلیک‌خور فایل** زیر همان کامنت Issue ارسال می‌شود.

          </details>
          """

          lines = [line[10:] if line.startswith(" " * 10) else line for line in readme_content.splitlines()]
          with open("README.md", "w", encoding="utf-8") as f:
              f.write("\n".join(lines).strip() + "\n")
          print("✅ فایل README.md با موفقیت تولید شد.")
          PYREADME

      - name: 💾 ذخیره و پوش README.md در مخزن
        run: |
          git config --global core.quotepath false
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"

          git add README.md

          if git diff --cached --quiet; then
            echo "ℹ️ فایل README.md بدون تغییر بود."
          else
            BRANCH="${{ github.event.repository.default_branch }}"
            [ -z "$BRANCH" ] && BRANCH="main"
            git commit -m "📝 بروزرسانی خودکار README.md [skip ci]"
            git pull --rebase origin "$BRANCH" || true
            git push
            echo "✅ README.md با موفقیت در مخزن ذخیره شد."
          fi
