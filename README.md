# Pvz-Fusion-Arabic-Lite

مشروع تعريب عربي مستقل وخفيف للعبة **Plants vs. Zombies: Fusion (v4.2)** على نظام **Android (APK)** (مع الحفاظ على توافق سكريبتات البناء لنسخة **PC**)، مبني فوق محرك الترقيع والبناء من `Tproplay/Pvz-Fusion-Translation-Lite` وأدوات الخطوط والمعالجة العربية من `axxx503/Arabic-localization-game`.

---

## المزايا التقنية
- **بيانات عربية منطقية نظيفة (`localization/ar/`)**: تُحفظ النصوص العربية في ملفات JSON مقروءة بشكل طبيعي دون تقطيع أو عكس حروف، مع اعتماد آلية Fallback التلقائي إلى `localization/en/` للنصوص غير المترجمة بعد.
- **معالجة عربية وقت البناء (`scripts/lib/rtl_shaping.py`)**: تشكيل الحروف العربية (Presentation Forms-B + Lam-Alef)، معالجة الأسطر المتعددة قبل عكس الاتجاه (لمنع انقلاب أسطر الموسوعة من الأسفل للأعلى)، وحماية وسوم TextMeshPro (`<color>`, `<size>`, `<b>`, `<align>`) والمتغيرات (`{0}`, `%s`, `%d`) والأرقام والنسب (`+25%`, `15~17s`).
- **دمج الخط العربي (`localization/ar/Fonts/Arabic.ttf`)**: دمج خط عربي مرخص بـ SIL OFL 1.1 داخل `English.ttf` مع ربط جميع أشكال الحروف المنفصلة `U+FE80..U+FEF1` وفحصها عبر `freetype-py`.
- **فحص جودة آلي (`scripts/qa_check_ar.py`)**: يتحقق من سلامة JSON، تطابق الوسوم والمتغيرات، منع `{0}` في Regex، وحماية التعدادات الحساسة (`shooting_group_names.json`).
- **بناء وتوقيع آلي عبر GitHub Actions**: يخرج حزمة موقّعة باسم ثابت `PvZ-Fusion-Arabic-Android.apk` في **GitHub Releases** لدعم التحديث المباشر عبر **Obtainium**.

---

## البناء والتشغيل (Linux)

```bash
# 1. فحص الجودة لملفات التعريب العربية
python3 scripts/qa_check_ar.py

# 2. تشغيل الاختبارات الوحدوية
python3 -m unittest discover -s tests -v

# 3. بناء APK عربي من الـ APK الصيني الرسمي
python3 scripts/build_android.py --locale ar --base-apk build/pvzrh4.2.apk
```

---

## حقوق النشر والاعتماد (Credits & Attribution)
- **Tproplay** — [Pvz-Fusion-Translation-Lite](https://github.com/Tproplay/Pvz-Fusion-Translation-Lite) (**MIT License**): الأساس التقني، محرك ترقيع `global-metadata.dat` و`data.unity3d`، هيكلة `localization/` متعددة اللغات، وأساس التشكيل العربي بلغة Python.
- **V7dt / axxx503** — [Arabic-localization-game](https://github.com/axxx503/Arabic-localization-game) ([bio.site/V7dt1](https://bio.site/V7dt1)): **استخدام غير تجاري مع ذكر الاسم** — مهارة التعريب، بروتوكول Zero-Waste، أداة دمج الخطوط والتحقق عبر FreeType (`arabic_font_merger.py`)، ومنهجية تقسيم الأسطر المتعددة قبل BiDi.
- **LanPiaoPiaoFly وفريق PvZ Fusion**: مطورو اللعبة الأصلية.
- **Teyliu / PVZF-Translation**: قاعدة البيانات الإنجليزية المصدرية (CC BY-NC 4.0).

راجع [THIRD_PARTY.md](THIRD_PARTY.md) للتفاصيل الكاملة.
