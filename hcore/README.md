# H-CORE Core Platform

منصة **H-CORE** من **HTS – Humanitarian Tech Solutions**، ومعها وحدة **H-Manage** (المشاريع والأنشطة والمستفيدون والموظفون والموازنة والمصروفات والتقارير).

المجلد مستقل عن بوابة الشركة `htssd.dpdns.org`. لا تغيّر الملفات خارج `hcore/`.

الحالة: **مسودة بانتظار اعتماد المؤسس – Pending Founder Approval** (2026-12-07).

- `docs/HTS-DOC-07_Core_Platform_v1.0.md` المنصة الأساسية
- `docs/HTS-DOC-08_H-Manage_v1.0.md` وحدة التشغيل
- `docs/HTS-DOC-09_Security_Review_v1.0.md` المراجعة الأمنية (نجاح الاختبارات لا يعني حصانة كاملة)
- `docs/HTS-DOC-10_QA_Report_v1.0.md` تقرير الجودة
- `docs/HTS-DOC-11_Deployment_Plan_v1.1.md` خطة النشر المعتمدة: مخطط `hcore` على مشروع `hts-portal`، وAPI على Render، والواجهة على Vercel
- `docs/HTS-DOC-12_Pilot_Program_v1.0.md` تجربة مؤسسة واحدة لمدة 3 أشهر
- `docs/INDEX.md` فهرس DOC-07 حتى DOC-16

## ماذا يعمل على اللابتوب

- واجهة عربية (من اليمين) وإنجليزية (من اليسار)، تعمل على عرض الهاتف واللابتوب، وقابلة للتثبيت كتطبيق (PWA).
- تسجيل الدخول بالبريد وكلمة المرور (محلي). لا تسجيل ذاتي.
- إنشاء مؤسسة من مسؤول منصة HTS، مع 7 أدوار واشتراك Pilot لمدة 90 يوماً.
- دعوة عضو (الرابط يُنسخ يدوياً؛ لا يوجد خادم بريد).
- عزل المؤسسات في واجهة البرمجة: مؤسسة لا تقرأ ولا تكتب بيانات مؤسسة أخرى.
- سجل تدقيق يُضاف فقط ولا يُعدَّل من واجهة البرمجة.
- ملفات حتى 10MB بأنواع محددة، والمسار يبدأ بمعرّف المؤسسة.
- إشعارات داخل التطبيق، ولوحة H-Manage: مشاريع، أنشطة، مستفيدون، موظفون وفرق، موازنة ومصروفات، وثائق، PDF وExcel.
- مؤسسة التجربة: `python manage.py onboard_pilot` بعد `bootstrap_admin`.

الدخول الافتراضي `AUTH_PROVIDER=local`. تبديل Supabase Auth مذكور في الإعدادات وينتظر القرار P-02.

## التشغيل على اللابتوب

المطلوب: Python 3.12 و Node.js 22. لا حاجة لخادم مدفوع.

### 1. الخادم (Django)

```bash
cd hcore/backend
python -m venv .venv
```

ويندوز (PowerShell):

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
python manage.py migrate
```

لينكس / ماك:

```bash
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
```

أنشئ مسؤول المنصة. لا تضع كلمة المرور في Git:

```bash
# Windows PowerShell
$env:BOOTSTRAP_ADMIN_EMAIL="you@example.com"
$env:BOOTSTRAP_ADMIN_PASSWORD="a-long-password-1"
$env:BOOTSTRAP_ADMIN_NAME="HTS Platform Admin"
python manage.py bootstrap_admin
python manage.py runserver
```

```bash
# Linux / macOS
export BOOTSTRAP_ADMIN_EMAIL="you@example.com"
export BOOTSTRAP_ADMIN_PASSWORD="a-long-password-1"
export BOOTSTRAP_ADMIN_NAME="HTS Platform Admin"
python manage.py bootstrap_admin
python manage.py runserver
```

الفحص: افتح http://127.0.0.1:8000/api/v1/health/ ويجب أن ترى `"status": "ok"`. التوثيق: http://127.0.0.1:8000/api/v1/docs/

### 2. الواجهة (Next.js)

في طرفية ثانية:

```bash
cd hcore/frontend
npm install
cp .env.example .env.local
npm run dev
```

ويندوز: `copy .env.example .env.local`

افتح http://127.0.0.1:3000/ar (العربية) أو http://127.0.0.1:3000/en (الإنجليزية). سجّل الدخول بحساب مسؤول المنصة، ثم أنشئ مؤسسة من «مؤسسات HTS» وانسخ رابط دعوة المالك.

## الاختبارات

اختبارات المنصة (المصادقة، الصلاحيات، العزل، التدقيق):

```bash
cd hcore/backend
source .venv/bin/activate   # أو .\.venv\Scripts\Activate.ps1
pytest -q
```

النتيجة على SQLite: **34 passed**. نفس المجموعة على PostgreSQL 17 داخل مخطط `hcore` بدور غير superuser: `sh hcore/deploy/verify_schema_local.sh` (يحتاج Docker). لا تشغّلها على Supabase.

اختبارات عزل قاعدة البيانات المعتمدة (52 اختباراً) تحتاج PostgreSQL محلي فارغ. لا تشغّلها على Supabase:

```bash
createdb hcore_sql_test
DATABASE_URL="postgresql://localhost/hcore_sql_test" bash hcore/scripts/run_sql_isolation_tests.sh
```

النتيجة عند إعادة التشغيل هنا: **52 passed, 0 failed** على PostgreSQL 16.15. التفاصيل في `database/README.md`.

بناء الواجهة:

```bash
cd hcore/frontend
npm run build
```

## ملاحظات قصيرة

- قاعدة اللابتوب تبقى SQLite. على Supabase، Django يهاجر جداوله داخل مخطط `hcore` فقط عبر الدور `hcore_app`. لا تُشغَّل ملفات `database/*.sql` على مشروع `hts-portal`. `HCORE_DB_ROLE` يبقى فارغاً.
- لا تضع مفاتيح أو كلمات مرور في الملفات المرفوعة إلى Git. القوالب فقط في `.env.example`.
- نشر GitHub Pages من فرع `Root` سيعرض ملفات `hcore/` كملفات مصدر على النطاق العام. لا أسرار داخلها. فصل المستودع (P-05) هو المعالجة المقترحة.
