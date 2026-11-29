# Befrienders Personal Analytics V1.2

## GitHub
أنشئ مستودع Private جديد وارفع محتويات هذا المجلد إلى جذر المستودع بما فيها مجلد .streamlit وملف .gitignore. لا ترفع مجلد private المحلي أو ملفات البيانات أو الأسرار.

## Streamlit
اختر المستودع الجديد والفرع main وحدد app.py كملف التشغيل. اختر App URL متاحا. في Google Cloud داخل مشروع Befrienders-Pilot-Cloud افتح Befrienders Pilot Streamlit وأضف عنوان التطبيق الجديد متبوعا بـ /oauth2callback في Authorized redirect URIs دون حذف الرابط القديم.

في Advanced settings ثم Secrets انسخ إعدادات تطبيق Outreach Cloud الحالية (pilot_owner_email وpilot_spreadsheet_id وpilot_service_account وauth). غيّر redirect_uri إلى رابط التطبيق الجديد واستخدم cookie_secret مستقلا وعشوائيا. يمكنك توليده محليا بالأمر python -c "import secrets; print(secrets.token_urlsafe(48))". احتفظ ببنية auth الحالية إن كانت تستخدم إعداد مزود مسمى واضبط st.login وفقا له عند الحاجة؛ القالب المرفق يستخدم مزود Google الافتراضي كما في تطبيق Outreach. لا تنس تحديد Private في إعدادات التطبيق ومشاركة الوصول مع حسابك فقط. اضغط Deploy ثم سجل الدخول واضغط Connect / Refresh.

## التشغيل المحلي
شغل run.bat وانقل credentials.json وtoken.json الحاليين إلى private محليا فقط عند الحاجة. لا تستخدم app.py مباشرة للتشغيل المحلي؛ استخدم local_app.py أو run.bat.

## الاختبارات
محرك V1.1 والتصميم لم يتغيرا. الاتصال السحابي يتطلب اختبار تسجيل الدخول والقراءة بعد النشر. اختيار تبويب المصدر لم يتغير.
