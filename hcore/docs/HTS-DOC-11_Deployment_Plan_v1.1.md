# HTS-DOC-11 — خطة نشر H-CORE

| البند | القيمة |
|---|---|
| رقم المخرج | **HTS-DOC-11** |
| العنوان | Cloud Deployment Plan |
| الإصدار | **v1.1** |
| التاريخ | 2026-12-07 |
| حالة الاعتماد | **الخيار معتمد من المؤسس.** التنفيذ على الحسابات لم يُشغَّل من هذا المستودع. |
| يحل محل | v1.0 (كانت مسودة بانتظار القرار) |

## 0. القرار المعتمد

| الطبقة | الاختيار | الخطة الآن | لاحقاً |
|---|---|---|---|
| القاعدة | مشروع Supabase القائم **`hts-portal`** (`olwffvwkpkykkelfntst`، `eu-central-1`، Postgres 17) **داخل مخطط `hcore` فقط** | Free | ترقية **نفس المشروع** إلى Supabase Pro عندما يلزم إيقاف الإسبات أو النسخ المُدار. لا يُفتح مشروع ثانٍ |
| API | Django على Render، خدمة web | Free (تنام بعد نحو 15 دقيقة) | إلغاء الإسبات خدمة مدفوعة |
| الواجهة | Next.js على Vercel، جذر `hcore/frontend` | Hobby | Pro إذا أصبح الاستخدام تجارياً بما يخالف شروط Hobby |

موقع الشركة على GitHub Pages لا يُمس. لا ملف جديد في جذر المستودع، و`render.yaml` يعيش في `hcore/render.yaml`.

ما هو جاهز في القاعدة، ولا يعاد إنشاؤه من التطبيق:

- مخطط `hcore` موجود ومملوك لـ `postgres`.
- دور الدخول `hcore_app`: `NOSUPERUSER`، بلا `CREATEDB` ولا `CREATEROLE`، `NOINHERIT`.
- له `USAGE` و`CREATE` على مخطط `hcore` فقط، وبلا `CREATE` على `public`.
- `search_path` الافتراضي للدور = `hcore`.
- `anon` و`authenticated` لا يصلان إلى `hcore`.

Django يتصل بهذا الدور عبر **Supavisor session pooler** (منفذ `5432`)، لا عبر المنفذ `6543` ولا عبر المضيف المباشر `db.olwffvwkpkykkelfntst.supabase.co` (على الخطة المجانية ذلك المضيف IPv6 فقط، وRender يخرج عبر IPv4).

كلمة مرور الدور يضعها المؤسس في Render باسم `DATABASE_URL`. لا تُطلب هنا ولا تُكتب في Git.

## 1. ما لا يُنفَّذ على hts-portal

- لا `CREATE EXTENSION`. ترحيلات Django الحالية لا تطلب أي امتداد. إن احتاج إصدار لاحق امتداداً (`pgcrypto` أو `pg_trgm` أو غيره) يُشغَّل مرة واحدة بحساب `postgres` ويُذكر في تذكرة النشر. القائمة اليوم: **لا شيء**.
- لا `CREATE SCHEMA` بصلاحية superuser وقت التشغيل. الأمر `ensure_hcore_schema` ينفّذ `CREATE SCHEMA IF NOT EXISTS hcore` ويتجاهل رفض الصلاحية إذا كان المخطط موجوداً. إذا كان المخطط غائباً يتوقف برسالة واضحة ولا ينشئ شيئاً في `public`.
- لا تُطبَّق ملفات `hcore/database/*.sql` ولا ملف shim على هذا المشروع. شكلها يختلف عن جداول Django، وأسماء بعض الجداول تتصادم داخل `hcore`.
- لا `HCORE_DB_ROLE=authenticated`. ذلك الدور لا يرى `hcore`. المتغير يبقى فارغاً.
- لا `pg_dump` بلا `--schema=hcore`. بدون هذا القيد تُسحب جداول بوابة HTS التي في `public`.

## 2. شكل DATABASE_URL

انسخ **المضيف** من Supabase → Connect → **Session pooler**. لا تُركِّب الرقم `aws-0` أو `aws-1` من اسم المنطقة؛ لوحة Supabase هي المصدر. استبدل المستخدم بـ `hcore_app.olwffvwkpkykkelfntst`. اسم القاعدة يبقى `postgres`. المخطط ليس جزءاً من المسار؛ Django يثبّت `search_path=hcore`.

```text
postgresql://hcore_app.olwffvwkpkykkelfntst:PASSWORD@aws-0-eu-central-1.pooler.supabase.com:5432/postgres?sslmode=require
```

`PASSWORD` عنصر نائب. إذا احتوت كلمة المرور على `&` أو `#` أو `?` أو مسافة أو `/` أو `@` أو `:` فُكّها بنسبة مئوية (percent-encode) قبل لصقها. المنفذ `5432` وضع الجلسة. منفذ `6543` وضع المعاملة ولا يُستخدم في هذا النشر.

إذا ظهرت `Tenant or user not found` فالمستخدم ناقص لاحقة المشروع، أو المضيف ليس مضيف الـ pooler.

Django يضيف على أي اتصال PostgreSQL:

- `options=-c search_path=hcore` ثم `SET search_path TO hcore` عند كل اتصال.
- `sslmode=require` في الإنتاج حتى لو حُذف من الرابط.
- `DISABLE_SERVER_SIDE_CURSORS=True` و`prepare_threshold=None` (افتراض Django 5.2). وضع الجلسة يتحمل العبارات المُعدّة؛ التعطيل يبقى حتى لا ينكسر التطبيق إذا أُشير الرابط بالخطأ إلى منفذ المعاملة.
- `DATABASE_CONN_MAX_AGE=0`: كل طلب يستعير جلسة من الـ pooler ثم يتركها. حصة وضع الجلسة على الخطة المجانية صغيرة. لا ترفع القيمة قبل قراءة حجم الـ pool في لوحة Supabase.

قبل أول ترحيل يجب أن يكون مخطط `hcore` فارغاً من الجداول. إذا وُجدت جداول بلا `django_migrations` يتوقف `migrate` ولا يلمسها.

## 3. Render — الإعداد الحرفي

ادمج هذا الفرع في `Root` أولاً. الملف غير موجود على `Root` قبل الدمج.

1. Render Dashboard → **New → Blueprint**.
2. المستودع `HTssd`، الفرع **`Root`**.
3. **Blueprint Path:** `hcore/render.yaml`  
   (الافتراضي `render.yaml` في الجذر. لا تتركه كذلك: لا نضع ملفاً في الجذر حتى لا يختلط بموقع Pages. من الطرفية، إن استُخدمت: `render ea blueprints create --branch Root --path hcore/render.yaml`.)
4. عند الطلب أدخل المتغيرين السريين فقط كما في الجدول. `DJANGO_SECRET_KEY` يولّده Render (`generateValue`) ولا يُلصق يدوياً.

| الحقل في الخدمة | القيمة |
|---|---|
| Name | `hcore-api` |
| Runtime | Python |
| Plan | `free` (0.1 CPU / 512 MB) |
| Region | `frankfurt` (قريب من `eu-central-1`، ولا يُغيَّر بعد الإنشاء) |
| Branch | `Root` |
| Root Directory | `hcore/backend` |
| Build Command | `pip install -r requirements-prod.txt` |
| Start Command | `sh scripts/start_api.sh` |
| Health Check Path | `/api/v1/health/` |
| Auto-Deploy | On commit |

`preDeployCommand` غير موجود في المخطط لأن Render يوفره للخطط **المدفوعة** فقط. `scripts/start_api.sh` على الخطة المجانية، قبل أن يفتح gunicorn المنفذ:

1. `collectstatic`
2. `ensure_hcore_schema`
3. `migrate --noinput`
4. `check_hcore_schema` (يفشل إذا كانت جداول Django خارج `hcore` أو إذا كان الدور يستطيع الإنشاء في `public`؛ لا يفشل لأن `public` فيه جداول البوابة)
5. `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 1 --threads 2 --timeout 120`

عامل واحد لأن ذاكرة الخطة المجانية 512 MB. الخدمة تنام بعد الخمول، وأول طلب بعدها بطيء. القرص وقت التشغيل زائل: ملف رُفع و`STORAGE_PROVIDER=local` يختفي عند النوم أو إعادة النشر أو إعادة التشغيل. `collectstatic` جزء من البناء ويبقى مع الإصدار.

### متغيرات Render

| المتغير | مطلوب | القيمة |
|---|---|---|
| `PYTHON_VERSION` | نعم، في المخطط | `3.12.8` |
| `APP_ENV` | نعم | `production` |
| `DJANGO_SETTINGS_MODULE` | نعم | `config.settings.prod` |
| `DEBUG` | نعم | `0` |
| `DJANGO_SECRET_KEY` | نعم | يولّده Render. لا تكتبه في Git |
| `DATABASE_URL` | نعم، تُلصق في اللوحة | الشكل في القسم 2. `sync: false` |
| `DATABASE_SSLMODE` | نعم | `require` |
| `DATABASE_CONN_MAX_AGE` | نعم | `0` |
| `HCORE_DB_SCHEMA` | نعم | `hcore` (أي قيمة أخرى تمنع الإقلاع) |
| `AUTH_PROVIDER` | نعم | `local` |
| `HCORE_DB_ROLE` | نعم | فارغ |
| `STORAGE_PROVIDER` | نعم | `local` حتى يُنشأ دلو الملفات، ثم `supabase` |
| `CORS_ALLOWED_ORIGINS` | نعم | `https://<اسم-تطبيق-vercel>.vercel.app` بلا شرطة مائلة في الآخر |
| `CSRF_TRUSTED_ORIGINS` | نعم | نفس أصل الواجهة. أصل `https://<الخدمة>.onrender.com` يُضاف وحده من `RENDER_EXTERNAL_HOSTNAME` |
| `ALLOWED_HOSTS` | لا، إلا لنطاق API خاص | أسماء مضيفين بلا مخطط. مضيف `onrender.com` يُضاف وحده |
| `PORT` | لا تضبطه | Render يضبطه |

متغيرات الدلو، عند تبديل التخزين (القسم 6)، تُضاف في اللوحة ولا تُوضع في Git:

`SUPABASE_S3_ENDPOINT`, `SUPABASE_S3_REGION`, `SUPABASE_S3_ACCESS_KEY_ID`, `SUPABASE_S3_SECRET_ACCESS_KEY`, `SUPABASE_S3_BUCKET`

أنشئ مشروع Vercel أولاً حتى تعرف أصل الواجهة، ثم الصقه في `CORS_ALLOWED_ORIGINS` و`CSRF_TRUSTED_ORIGINS` قبل أول نشر ناجح للـ API. بعد أن يظهر عنوان Render، أعد بناء الواجهة (القسم 4).

التحقق: `GET https://<المضيف-الفعلي>.onrender.com/api/v1/health/` يعيد `{"status":"ok","service":"H-CORE API",...}`. لا تفترض أن الاسم يبقى `hcore-api.onrender.com` إذا كان محجوزاً؛ انسخ المضيف من اللوحة.

## 4. Vercel — الإعداد الحرفي

| الحقل | القيمة |
|---|---|
| Framework Preset | Next.js |
| Root Directory | `hcore/frontend` |
| Node.js Version | 22.x (من `hcore/frontend/.node-version` و`engines`) |
| Install Command | الافتراضي `npm ci` (يوجد `package-lock.json`) |
| Build Command | `npm run build` |
| Output | افتراضي Next.js. ليس تصديراً ثابتاً |
| Production Branch | `Root` |

متغير البيئة، على Production (وPreview إذا أردت معاينة السحب):

| المتغير | القيمة |
|---|---|
| `NEXT_PUBLIC_API_URL` | `https://<مضيف-Render>` بلا شرطة مائلة في الآخر |

Next يدمج `NEXT_PUBLIC_*` وقت البناء. بعد تغيير المتغير أعد النشر. لا تضع مفتاح `service_role` ولا سر S3 في Vercel. `NEXT_PUBLIC_AUTH_PROVIDER` يبقى `local` أو غير مضبوط.

التحقق: `https://<التطبيق>.vercel.app/ar/login` و`/en/login` يظهر فيهما H-CORE، وبعد ضبط عنوان الـ API تظهر حالة الخادم «الخادم يعمل» / server up.

## 5. أول مسؤول منصة HTS

لا كلمة مرور في المستودع. الأمر الموجود: `python manage.py bootstrap_admin`. يقرأ البيئة فقط، ويرفض كلمة أقصر من 10 محارف بلا حرف ورقم.

على Render → الخدمة → **Shell**، لمرة واحدة:

```sh
export BOOTSTRAP_ADMIN_EMAIL="you@example.com"
export BOOTSTRAP_ADMIN_PASSWORD="a-long-password-1"
export BOOTSTRAP_ADMIN_NAME="HTS Platform Admin"
python manage.py bootstrap_admin
unset BOOTSTRAP_ADMIN_PASSWORD
```

ثم احذف `BOOTSTRAP_ADMIN_PASSWORD` من Environment إذا أضفته هناك. إعادة تشغيل الأمر تغيّر كلمة المرور نفسها. البريد مثال؛ استخدم بريد المؤسس.

## 6. الملفات على القرص الزائل وعلى Supabase Storage

`STORAGE_PROVIDER=local` يخزّن تحت `MEDIA_ROOT` على قرص Render الزائل. بعد النوم أو إعادة النشر الملفات غير موجودة والسجلات في القاعدة تبقى. لا ترفع ملفات مؤسسة حقيقية قبل التبديل.

التبديل، بلا تغيير كود:

1. في Supabase → Storage أنشئ دلواً **خاصاً** اسمه `hcore-files`. التطبيق لا ينشئ الدلو ولا يستعرض الدلاء الأخرى.
2. في Storage → S3 أنشئ مفتاح وصول (Access key). المفتاح يصل إلى **كل** الدلاء في المشروع ويتجاوز RLS. يوضع في Render فقط.
3. اضبط:

```text
STORAGE_PROVIDER=supabase
SUPABASE_S3_ENDPOINT=https://olwffvwkpkykkelfntst.storage.supabase.co/storage/v1/s3
SUPABASE_S3_REGION=eu-central-1
SUPABASE_S3_ACCESS_KEY_ID=<من اللوحة>
SUPABASE_S3_SECRET_ACCESS_KEY=<من اللوحة>
SUPABASE_S3_BUCKET=hcore-files
```

انسخ نقطة النهاية والمنطقة من صفحة S3 إذا اختلفتا عما هو مكتوب. المنطقة المتوقعة لمشروع `eu-central-1` هي `eu-central-1`. المسار داخل الدلو يبقى `<tenant_id>/<category>/<uuid>.<ext>`.

`boto3` مثبت مع متطلبات الإنتاج. أعد نشر الخدمة بعد حفظ المتغيرات.

## 7. اختبار الدخان بعد النشر

من لابتوب، بلا أسرار:

```sh
sh hcore/deploy/smoke_test.sh https://<render-host> https://<vercel-host>
```

يفحص: صحة الـ API، صفحتي الدخول العربية والإنجليزية وفيهما H-CORE، رفض المجهول (401)، رفض رمز مزور، رفض دخول خاطئ، وترويسة `X-Tenant-ID` بلا رمز لا تعيد بيانات. الخطة المجانية قد تحتاج 30 ثانية في أول طلب بعد النوم.

عزل مؤسستين بحساب حقيقي اختياري. الثلاثة معاً أو لا شيء:

```sh
export SMOKE_ACCESS_TOKEN="<access من تسجيل دخول>"
export SMOKE_TENANT_A="<uuid مؤسسة يملكها الحساب>"
export SMOKE_TENANT_B="<uuid مؤسسة أخرى>"
sh hcore/deploy/smoke_test.sh https://<render-host> https://<vercel-host>
```

العزل الكامل هو مجموعة الاختبارات (34) وليس هذا السكربت.

## 8. خطوات التنفيذ بالترتيب

1. ادمج طلب السحب في `Root`. تأكد أن موقع Pages ما زال يفتح الصفحة التعريفية لا تطبيق H-CORE.
2. Vercel: استورد المستودع، Root Directory = `hcore/frontend`، الفرع `Root`. يمكن تأجيل `NEXT_PUBLIC_API_URL` حتى الخطوة 4، ثم إعادة البناء.
3. Render: Blueprint من `hcore/render.yaml` على الفرع `Root`. الصق `DATABASE_URL` (القسم 2). الصق أصلي CORS وCSRF لعنوان Vercel.
4. انتظر حتى ينجح النشر. افتح `/api/v1/health/`. انسخ المضيف الفعلي إلى `NEXT_PUBLIC_API_URL` في Vercel وأعد النشر.
5. Shell على Render: `bootstrap_admin` ثم امسح كلمة المرور من البيئة.
6. شغّل `smoke_test.sh`. سجّل الدخول من `/ar/login` وأنشئ مؤسسة Pilot واحدة من «مؤسسات HTS».
7. نسخة احتياطية أولى، مخطط `hcore` فقط:

```sh
pg_dump "$DATABASE_URL" --schema=hcore --format=custom --no-owner --file=hcore-backup.dump
```

لا تستعد هذا الملف فوق قاعدة فيها `public` إلا في قاعدة فارغة للتجربة. الاستعادة العمياء قد تمس البوابة.

## 9. الرجوع والترقية إلى Pro

- رجوع التطبيق: أعد نشر الإصدار السابق من Git على Render وVercel. لا تحذف القاعدة.
- ترحيل فاشل: الخدمة لا تفتح المنفذ إذا فشل `migrate`، فيبقى الإصدار السابق. أصلح الترحيل قبل إعادة المحاولة. لا يوجد PITR على الخطة المجانية.
- Supabase Free يوقف المشروع بعد خمول طويل. الترقية إلى **Pro على نفس المشروع `hts-portal`** تبقي مخطط `hcore` والدور `hcore_app` كما هما، وتضيف النسخ اليومي وإيقاف الإسبات. لا تنقل الجداول إلى مشروع جديد من أجل Pro.
- Render بلا إسبات، ونطاق مستقل عن `htssd.dpdns.org`، وVercel Pro للاستخدام التجاري: قرارات لاحقة. لا تُستبدل سجل CNAME الحالي لموقع الشركة.

## 10. ماذا فُحص محلياً قبل هذا الإصدار

سكربت `hcore/deploy/verify_schema_local.sh` يشغّل حاوية `postgres:17` بدور يماثل `hcore_app`، ويثبت أن `ensure_hcore_schema` يفشل إذا المخطط غير موجود، وأن الاختبارات تُرحَّل داخل `hcore`، وأن `public` لا يكسب إلا جدول الطعم الذي وُضع قبل الترحيل، وأنه لا يُنشأ امتداد، وأن الدور لا يستطيع `CREATE TABLE` في `public`. النتائج الرقمية في وصف طلب السحب بعد تشغيل المجموعة.

مجموعة SQLite تبقى المسار الافتراضي لـ `pytest` ولا تتصل بـ Supabase. `HCORE_TEST_DATABASE_URL` يرفض أي مضيف غير `localhost` / `127.0.0.1`.
