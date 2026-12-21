<div dir="rtl" align="right">

# 🤖 بله بات ۳.۰ (Bale Bot 3.0)

<p align="center">
  <img src="https://img.shields.io/badge/Version-3.0-blue?style=for-the-badge" alt="Version 3.0" />
  <img src="https://img.shields.io/badge/Status-Stable-success?style=for-the-badge" alt="Stable" />
  <img src="https://img.shields.io/badge/Platform-GitHub_Actions-orange?style=for-the-badge&logo=githubactions" alt="GitHub Actions" />
  <img src="https://img.shields.io/badge/API-Bale_Bot_API-green?style=for-the-badge" alt="Bale Bot API" />
</p>

> بله بات ۳.۰ یک موتور ابری GitHub Actions برای دانلود فایل، دریافت استریم و تصویربرداری از صفحات وب است. عملیات ارسال فقط از وب‌سرویس رسمی بله مطابق مستندات `https://docs.bale.ai/` انجام می‌شود.

## ویژگی‌های نسخه ۳.۰

- تفکیک هوشمند لینک‌ها: `yt-dlp` فقط برای HLS/DASH و میزبان‌های ویدیویی شناخته‌شده استفاده می‌شود؛ APK، ZIP، EXE و فایل‌های دیگر مستقیماً یا با موتور گوگل کروم دانلود می‌شوند.
- دانلود واقعی با Playwright و Chrome در شرایط 403، کوکی، ریدایرکت و صفحات محافظت‌شده، همراه با `expect_download` و مدیریت سشن/کوکی.
- هدرهای Chromium واقعی شامل Referer، Sec-CH-UA، Accept-Language و سکشن‌های Fetch در درخواست‌های مستقیم.
- ارتقای ضدتشخیص Playwright و پایداری رندر در صفحات سنگین و SPA، با عبور هوشمند از چالش Turnstile/Cloudflare.
- انتظار کامل رندر، حذف اسکلتون‌ها، تثبیت تصاویر و جلوگیری از خروجی سفید در اسکرین‌شات.
- تشخیص و گزارش روشن اختلال‌های سرورهای بله: HTTP 5xx، Timeout، Connection Reset و خطای شبکه.
- اجرای حداکثر تا سقف مجاز GitHub Actions: `timeout-minutes: 300` و watchdog داخلی امن ۱۷۸۸۰ ثانیه.
- پاک‌سازی تضمینی فایل‌ها و حافظه کاری پیش از پایان اجرا و نگهداری گزارش خطا در آرتیفکت Actions.

## دستورات اصلی

- تصویربرداری: `بک-آپ-(لینک)`
- ترکیب تصاویر تمام دامنه: `بک-آپ-(لینک(کل))`
- دانلود فایل یا استریم: `بک-آپ-دانلود-(لینک)`
- دانلود به کانال: `بک-آپ-دانلود-(لینک)-(کانال)`
- تغییر پسوند پارت‌ها: `بک-آپ-دانلود-(لینک)-(txt)`
- دریافت شناسه چت: `شناسه-چت-بله`
- دریافت شناسه کانال: `شناسه-کانال-بله`
- تست پایداری بله: `5-تست`

مشاهده جزئیات راه‌اندازی و تنظیمات در [GUIDE.md](./GUIDE.md).

</div>
