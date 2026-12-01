# بوابة شركة HTS

موقع ثابت بالعربية لشركة HTS: الدعم التقني وأنظمة التشغيل (لينكس، ويندوز، أودو، الشبكات)، ومتابعة المشاريع الإنسانية والمنظمات الدولية، مع دخول عبر Supabase وتخزين الملفات في الحاوية `hts-files`.

الملفات الأساسية: `index.html` و`styles.css` و`app.js` و`config.js`. لا توجد خطوة بناء.

## نشر GitHub Pages

1. ادفع الفرع `main` إلى GitHub.
2. من المستودع افتح **Settings → Pages**.
3. في **Build and deployment** اختر **Deploy from a branch**.
4. اختر الفرع `main` والمجلد **`/ (root)`** ثم احفظ.
5. الملف `CNAME` يحتوي أصلًا على:

```
htssd.dpdns.org
```

6. لدى مزود النطاق `dpdns.org` أنشئ سجل **CNAME** للاسم `htssd` يشير إلى `ftoohhaja35-arch.github.io`.
7. بعد انتشار DNS، فعّل **Enforce HTTPS** من صفحة Pages.

## ربط Supabase

1. أنشئ مشروعًا في [Supabase](https://supabase.com/dashboard).
2. من **Project Settings → API** انسخ:
   - عنوان المشروع (**Project URL**)
   - المفتاح القابل للنشر (**Publishable key**، أو مفتاح `anon` القديم إن كان المشروع ما زال يعرضه)
3. افتح `config.js` وضع القيمتين مكان النص الفارغ:

```js
export const SUPABASE_URL = "https://YOUR_PROJECT_REF.supabase.co";
export const SUPABASE_PUBLISHABLE_KEY = "YOUR_PUBLISHABLE_KEY";
```

لا تضع مفتاح `service_role` ولا مفتاحًا يبدأ بـ `sb_secret`. الصفحة عامة، والمفتاح السري يمنح صلاحية كاملة.

4. من **SQL Editor** نفّذ محتوى `supabase/schema.sql` كاملًا. ينشئ الملف:
   - `support_tickets` لتذاكر الدعم
   - `humanitarian_projects` للمشاريع والمنظمات
   - `documents_meta` لبيانات الملفات
   - حاوية التخزين الخاصة `hts-files` وسياساتها

   كل جدول عليه RLS. المستخدم المسجّل يرى صفوفه فقط ويعدّلها، لأن السياسة تشترط `(select auth.uid()) = owner_id`.

5. من **Authentication → Providers** تأكد أن البريد وكلمة المرور مفعّلان. أنشئ حساب الموظفين من **Authentication → Users** أو من زر «إنشاء حساب» في الموقع.
6. بعد إنشاء الحسابات اللازمة، عطّل التسجيل العام إن كانت البوابة داخلية: **Authentication → Sign In / Providers → Email → Allow new users to sign up**.
7. أعد نشر الموقع بعد حفظ `config.js`. إذا بقيت القيم فارغة أو نصًا بديلًا، تظهر لافتة إعداد ويبقى الشكل يعمل ببيانات معاينة محلية لا تُحفظ.

عند أول زيارة بعد الربط، سجّل الدخول من زر **دخول**. تأكيد البريد — إن كان مفعّلًا — يفتح الموقع من جديد بعد النقر على الرابط.
