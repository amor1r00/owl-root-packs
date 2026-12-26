# OWL ROOT packs and extensions

What the OWL ROOT team has reviewed for the application's store: content packs (tools, recipes, themes, output parsers and moving backdrops) and extensions with code. The application reads them from here (Extensions > Store). Extensions with code need OWL ROOT 0.1.0-beta.64 or later, and moving backdrops need 0.1.0-beta.78 or later.

- `store.json`: the signed list the application reads.
- `packs/<id>/<version>.owlpack`: content packs. They hold data only.
- `extensions/<id>/<version>.owlx`: extensions with code, built by the team from the public source and commit in `review.json`.
- `publishers/`: who may publish under each name.
- `team/`: verified publishers, and extensions the team stopped.

A published version never changes; a change is a new version. The application accepts only a list signed with the team's key, and only files whose hash is in that list. A file from anywhere else can still be installed by hand and is marked as not reviewed.

**Publish your own:** [PUBLISHING.md](PUBLISHING.md)

Application: [night-root-releases](https://github.com/amor1r00/night-root-releases)

---

# حزم OWL ROOT وإضافاته

ما راجعه فريق OWL ROOT لمتجر التطبيق: حزم محتوى (أدوات ووصفات ومظاهر ومحللات مخرجات وخلفيات متحركة) وإضافات شيفرة. يقرؤها التطبيق من هنا (الإضافات > المتجر). تحتاج إضافات الشيفرة إصدار OWL ROOT رقم 0.1.0-beta.64 أو أحدث، وتحتاج الخلفيات المتحركة الإصدار 0.1.0-beta.78 أو أحدث.

- `store.json`: القائمة الموقّعة التي يقرؤها التطبيق.
- `packs/<id>/<version>.owlpack`: حزم المحتوى، وهي بيانات فقط.
- `extensions/<id>/<version>.owlx`: إضافات الشيفرة، يبنيها الفريق من المصدر العام والالتزام المذكورين في `review.json`.
- `publishers/`: من يحق له النشر بكل اسم.
- `team/`: الناشرون الموثّقون، والإضافات التي أوقفها الفريق.

الإصدار المنشور لا يتغير، وأي تغيير إصدار جديد. لا يقبل التطبيق إلا قائمة موقّعة بمفتاح الفريق، وملفات بصماتها في تلك القائمة. الملف من أي مكان آخر يمكن تثبيته يدوياً، ويظهر أنه غير مراجع.

**انشر إضافتك:** [PUBLISHING.md](PUBLISHING.md)

التطبيق: [night-root-releases](https://github.com/amor1r00/night-root-releases)
