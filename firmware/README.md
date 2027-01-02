# أكواد EcoPulse

أكواد الـ ESP32 كلها Arduino C++ بملفات `.ino`، وكود الـ Raspberry Pi بايثون. متجربتش على قطع حقيقية لسه.

| الملف | يترفع على | بيعمل إيه |
|---|---|---|
| `ecopulse_test/ecopulse_test.ino` | ESP32 الأساسي | فحص كل قطعة لوحدها. **ارفعه الأول** |
| `ecopulse_provision/ecopulse_provision.ino` | ESP32 الأساسي | بيسجل المفتاح السري لكود النقط، مرة واحدة |
| `ecopulse_main/ecopulse_main.ino` | ESP32 الأساسي | تشغيل الماكينة كاملة |
| `ecopulse_camera/ecopulse_camera.ino` | ESP32-S3-CAM | بيصور ويبعت الصورة للـ Pi على الـ USB. ومن غير Pi بيرد على الـ ESP32 الأساسي بنفسه. وفيه صفحة تجميع الصور |
| `ecopulse_pi/ecopulse_pi.py` | Raspberry Pi 5 (**لسه مش مؤكد**) | ياخد الصورة، يحدد النوع، ويرد على الـ ESP32 الأساسي |

## تجهيز Arduino IDE
1. من Boards Manager ركّب **esp32 by Espressif Systems** (الأكواد اتعملها compile على نسخة 3.3.5).
2. من Library Manager ركّب **LiquidCrystal I2C** (للكود الأساسي بس).
3. البورد: `ESP32 Dev Module` للأساسي. وللكاميرا `ESP32S3 Dev Module` مع PSRAM = `OPI PSRAM` لو الموديول N8R8 أو N16R8 (مكتوب على الغطا المعدن)، و**Partition Scheme = `Huge APP (3MB No OTA/1MB SPIFFS)`** لأن الموديل مش هيدخل في الافتراضي، و**USB CDC On Boot = `Enabled`**: من غيرها الـ Pi مش هياخد صور.
4. الـ Serial Monitor على 115200.

لو بتستخدم `arduino-cli`، إعدادات الكاميرا دي كلها مكتوبة في `ecopulse_camera/sketch.yaml`:

```bash
arduino-cli core install esp32:esp32@3.3.5
```

```bash
arduino-cli compile firmware/ecopulse_camera
```

**متوصلش الـ USB مع سلك الـ 5V في نفس الوقت.**

## الـ Raspberry Pi 5
الـ Pi 5 لسه مش مؤكد. لو مش موجود سيب الجزء ده، ووصّل الكاميرا على رجل 5 و15 زي الرسمة.

**التوصيل:** كابل USB من المنفذ الأصلي في بورد الكاميرا للـ Pi، ورجل 5 لطرف 10 ورجل 15 لطرف 8، وكل سلك عليه 1k. متوصلش USB بين الـ Pi والـ ESP32 الأساسي.

1. زود السطر ده في آخر `/boot/firmware/config.txt`:

```
dtparam=uart0=on
```

2. من `sudo raspi-config` افتح Interface Options وبعدها Serial Port: الـ login shell لأ، والـ serial hardware أيوه. وبعدها اعمل reboot.
3. ركّب المكتبة:

```bash
sudo apt install python3-serial
```

4. جرب الكود من فولدر `firmware/ecopulse_pi`. لازم يكتب `Camera: ok`:

```bash
python3 ecopulse_pi.py
```

5. لما يشتغل، خليه يقوم لوحده مع الجهاز:

```bash
sudo install -D -m 644 ecopulse_pi.py /opt/ecopulse/ecopulse_pi.py
```

```bash
sudo install -m 644 ecopulse_pi.service /etc/systemd/system/
```

```bash
sudo systemctl enable --now ecopulse_pi
```

الافتراضات: المنفذ `/dev/ttyAMA0`، والسرعة 115200، والكاميرا على الـ USB الأصلي. التصميم مش محدد الطريقة ولا السرعة.
`test_ecopulse_pi.py` بيفحص الرسايل بكاميرا وهمية من غير أي قطع.

## الترتيب
1. ارفع كود الكاميرا، وابعت `i`: لازم تطلع `Camera: ok` و`PSRAM: ok`. لو طلع `NO RECOGNITION` السبب مكتوب جنبه. لو لأ، قارن أرجل الكاميرا في أول الملف بخريطة البورد بتاعك (الأرجل الحالية افتراض).
2. ارفع كود الفحص والمواتير مفصولة عن الـ 12V. جرب `w` للسويتشات والأبواب الأربعة وحساسات المعدن التلاتة، `u` للمسافات، `l` للإضاءة، `c` للكاميرا.
3. بعد مراجعة الكهربائي للتوصيل، وصّل الـ 12V وجرب `1` و`2` و`3` و`4`: حركة قصيرة وبطيئة، بتقف لو باب اتفتح. `1` لازم يفتح البوابة و`3` لازم يميّل القلاب شمال. لو العكس، بدّل `DIR_OPEN` و`DIR_CLOSE` أو `DIR_LEFT` و`DIR_RIGHT` في الكود الأساسي.
4. ارفع الكود الأساسي. الأوامر: `s` الحالة، `r` بعد العطل، `z` تصفير العدادات (رقم جلسة النقط مبيتصفرش)، `k` كود تجريبي.

## كود النقط
بعد كل قطعة مقبولة الشاشة بتعرض كود من 10 أرقام للجلسة كلها، والطالب يكتبه في الموقع. التفاصيل في [`docs/points-code-spec.md`](../docs/points-code-spec.md).

**تسجيل المفتاح، مرة واحدة لكل بورد:**
1. اعمل مفتاح على الكمبيوتر:

```bash
python3 tools/points_code.py newkey
```

2. ارفع `ecopulse_provision`، واختار New Line في الـ Serial Monitor، وابعت `machine 1` وبعدها `key` والمفتاح.
3. ابعت `show`: الـ `key check` لازم يطابق اللي طلع على الكمبيوتر.
4. سجل نفس المفتاح في أسرار السيرفر. **متحطهوش في ملف ولا شات.**
5. ارفع `ecopulse_main`. وسيب `Erase All Flash Before Sketch Upload` على `Disabled`، لأن المسح بيشيل المفتاح ورقم الجلسة.

من غير مفتاح الشاشة بتكتب `TEST`، والكود ده السيرفر بيرفضه.
**للمقارنة مع بايثون:** ابعت `k 1 42 3 2` للماكينة (سطر كامل، أو استنى 3 ثواني)، وشغّل `python3 tools/points_code.py code 1 42 3 2`. الاتنين بمفتاح التجربة المعلن، علشان محدش يطلع أكواد حقيقية من كابل الـ USB.

## التعرف على البلاستيك والمعدن
**من غير Pi:** كود الكاميرا فيه أول موديل، متدرب على صور من الإنترنت ومتجربش في الكشك. الأرقام والحدود في [`ml/v1/README.md`](../ml/v1/README.md). أي قطعة مش متأكد منها بترجع.
**مع Pi:** مفيش موديل لسه، فالرد دايمًا `NONE` والماكينة بترجّع كل قطعة.

- **لتجربة الميكانيكا:** مع Pi شغّل `python3 ecopulse_pi.py --test plastic` (أو `metal`). ومن غير Pi ابعت للكاميرا `p` (كله بلاستيك) أو `m` (كله معدن) من الـ USB. ده رد تجريبي وبيتلغي مع إعادة التشغيل. `a` بيرجّع الرد الحقيقي.
- **لتجميع الصور:** ادخل على شبكة `EcoPulse-Camera` (كلمة السر بتتعمل لكل بورد وبتظهر مع الأمر `i`)، وافتح http://192.168.4.1. صوّر من جوه الماكينة والإضاءة شغالة (الأمر `l` من كود الفحص).
- موديل جديد للكاميرا بيتعمل بـ `ml/export.py`، وهو بينسخ `ecopulse_model.h` لفولدر الكاميرا. ومع Pi الموديل مكانه `classify()` في `ecopulse_pi.py`.

## عند التعديل
`sim/wokwi/sketch.ino` نسخة من `ecopulse_main.ino`. عدّل الأساسي وانسخه هناك.
