# Publishing an extension

You keep your source in your own public repository. You send its address and one commit. The team reads that commit, builds the file users install, signs it, and lists it. You never send a built file.

Moving backdrops are simpler: they hold no code, so you send the file itself. See [Publishing a moving backdrop](#publishing-a-moving-backdrop).

## Before you ask

- The source is public on GitHub, GitLab or Codeberg, and has a `LICENSE`.
- `./owl-ext check` and `./owl-ext test` pass, and every command and parser has a case in `tests`.
- There is no compiled file in it. A C++ extension has a `Makefile` that builds `bin/...` with Kali's own `g++`, without network. Put libraries in as source.
- It asks only for the permissions it uses, and its description says plainly what it does, in Arabic and English.

## Asking

Open a request here with two files:

`publishers/<you>.json`, the first time only. `github` lists the accounts that may publish under this name. `url` is optional.

```json
{ "name": "Acme", "github": ["acme-dev"], "url": "https://acme.example" }
```

`extensions/<you>.<name>/submission.json`. The folder is the id in your `owl.json`. Add `"folder"` when the extension is not at the top of your repository.

```json
{ "source": "https://github.com/acme/port-notes", "commit": "0123456789abcdef0123456789abcdef01234567" }
```

An update is the same: a new commit in `submission.json`, and a higher version in `owl.json`.

A check runs on the request and says what to fix. You can run it yourself in Kali: `python3 tools/owl-store.py check <you>.<name>`.

## Publishing a moving backdrop

A backdrop is only points, colors and movements, and the application draws it. Make it in the application (Extensions, the menu with three dots, Make a moving backdrop), or with `tools/owl_backdrop.py`. The guide is `tools/backdrops.en.md`.

1. Check it: `python3 owl_backdrop.py check my.owlpack`. Look at it in the application, also while it stands still.
2. Open a request here that adds one file: `packs/<you>.<name>/<version>.owlpack`. The name and the version are those inside the file. The first time, add `publishers/<you>.json` as above.
3. A check runs and says what to fix. Then a person of the team opens it in the application, and the team signs the list.

Send only your own work, or work whose license lets you publish it. Shots of films, faces of real people, and logos and characters of others are not accepted. A published version never changes: an update is a new file with a higher version.

## What happens next

1. A person from the team reads the source, not only the report.
2. The team builds the file from your commit in a box without network, and signs the list.
3. It appears in the application. A new extension starts as `early` or `beta`.
4. Users who turned on automatic updates get a new version three days after it is published, and never by themselves when it asks for a new permission.

## What is refused

- Code whose purpose is hidden: obfuscated, encoded, or built at run time.
- Anything that tries to leave the box, or to mislead the user.
- Attacks by themselves: an extension reads, explains and suggests. The user decides and runs.
- Names that belong to somebody else, or read like theirs.
- Copies of another extension without a real difference.

## A verified publisher

The mark means the team made sure the name is yours. Put this file on the site in your `url`, then say so in the request:

`https://<your site>/.well-known/owl-root.json`

```json
{ "publisher": "acme" }
```

## When something is wrong

- Report an extension with an issue. For a vulnerability, write only that you found one, and the team will contact you.
- A version with a mistake is **withdrawn**: users are warned, and it is not offered.
- A harmful extension is **blocked**: it stops on every device where it is installed, and the reason is shown.
- If you disagree with a decision, open an issue. The reason is always given.

---

# نشر إضافة

يبقى مصدرك في مستودعك العام. ترسل عنوانه ورقم التزام واحد. يقرأ الفريق ذلك الالتزام، ويبني منه الملف الذي يثبّته المستخدمون، ويوقّعه، ويضيفه إلى القائمة. لا ترسل ملفاً مبنياً أبداً.

الخلفيات المتحركة أسهل: لا شيفرة فيها، فترسل الملف نفسه. انظر «نشر خلفية متحركة» أدناه.

## قبل الطلب

- المصدر عام على GitHub أو GitLab أو Codeberg، وفيه ملف `LICENSE`.
- ينجح الأمران `./owl-ext check` و`./owl-ext test`، ولكل أمر ومحلل حالة في `tests`.
- لا يحتوي ملفاً مُصرَّفاً. إضافة C++ فيها `Makefile` يبني `bin/...` بمُصرّف كالي نفسه `g++` دون شبكة. ضع المكتبات بمصدرها.
- تطلب الصلاحيات التي تستعملها فقط، ووصفها يقول بوضوح ما تفعله، بالعربية والإنجليزية.

## الطلب

افتح طلباً هنا بملفين:

الملف `publishers/<you>.json` في المرة الأولى فقط. في `github` الحسابات التي يحق لها النشر بهذا الاسم. الحقل `url` اختياري.

```json
{ "name": "Acme", "github": ["acme-dev"], "url": "https://acme.example" }
```

الملف `extensions/<you>.<name>/submission.json`. اسم المجلد هو `id` في ملف `owl.json`. أضف `"folder"` إذا لم تكن الإضافة في أعلى مستودعك.

```json
{ "source": "https://github.com/acme/port-notes", "commit": "0123456789abcdef0123456789abcdef01234567" }
```

التحديث كذلك: رقم التزام جديد في `submission.json`، ورقم إصدار أعلى في `owl.json`.

يعمل فحص على الطلب ويذكر ما يلزم إصلاحه. تستطيع تشغيله بنفسك في كالي: `python3 tools/owl-store.py check <you>.<name>`.

## نشر خلفية متحركة

الخلفية نقاط وألوان وحركات فقط، ويرسمها التطبيق. اصنعها داخل التطبيق (قسم الإضافات، ثم قائمة النقاط الثلاث، ثم «اصنع خلفية متحركة»)، أو بالملف `tools/owl_backdrop.py`. الدليل في `tools/backdrops.ar.md`.

1. افحصها: `python3 owl_backdrop.py check my.owlpack`. وانظر إليها في التطبيق، وهي ساكنة أيضاً.
2. افتح طلباً هنا يضيف ملفاً واحداً: `packs/<you>.<name>/<version>.owlpack`. الاسم والإصدار هما المكتوبان داخل الملف. وأضف في المرة الأولى `publishers/<you>.json` كما سبق.
3. يعمل فحص ويذكر ما يلزم إصلاحه. ثم يفتحها شخص من الفريق في التطبيق، ويوقّع الفريق القائمة.

أرسل عملك أنت، أو عملاً تسمح رخصته بنشره. لا تُقبل لقطات الأفلام ولا وجوه أشخاص حقيقيين ولا شعارات الآخرين وشخصياتهم. والإصدار المنشور لا يتغير: التحديث ملف جديد برقم أعلى.

## ما يحدث بعد ذلك

1. يقرأ شخص من الفريق المصدر نفسه، لا التقرير وحده.
2. يبني الفريق الملف من التزامك في صندوق بلا شبكة، ثم يوقّع القائمة.
3. تظهر الإضافة في التطبيق. تبدأ الإضافة الجديدة بدرجة `early` أو `beta`.
4. من فعّل التحديث التلقائي يصله الإصدار الجديد بعد ثلاثة أيام من نشره، ولا يصله تلقائياً أبداً إن طلب صلاحية جديدة.

## ما يُرفض

- شيفرة يُخفى غرضها: مموّهة، أو مرمّزة، أو تُبنى أثناء التشغيل.
- ما يحاول الخروج من الصندوق، أو تضليل المستخدم.
- الهجوم من تلقاء نفسه: الإضافة تقرأ وتشرح وتقترح، والمستخدم يقرر ويشغّل.
- أسماء تخص غيرك، أو تُقرأ كأنها أسماؤهم.
- نسخ من إضافة أخرى بلا فرق حقيقي.

## الناشر الموثّق

تعني العلامة أن الفريق تأكد من أن الاسم لك. ضع هذا الملف في الموقع المذكور في `url`، ثم اذكر ذلك في الطلب:

`https://<your site>/.well-known/owl-root.json`

```json
{ "publisher": "acme" }
```

## عند وجود مشكلة

- أبلغ عن الإضافة بفتح issue. إن كانت ثغرة، فاكتب أنك وجدت ثغرة فقط، وسيتواصل الفريق معك.
- الإصدار الذي فيه خطأ **يُسحب**: يُنبَّه المستخدمون، ولا يُعرض بعدها.
- الإضافة الضارة **تُحظر**: تتوقف على كل جهاز مثبتة عليه، ويُعرض السبب.
- إن لم توافق على قرار فافتح issue. يُذكر السبب دائماً.
