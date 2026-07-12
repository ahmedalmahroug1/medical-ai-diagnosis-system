/*
 * firmware_esp32_rami.ino
 * -----------------------
 * فيرموير «الدكتور رامي» على ESP32: يقود 6 سيرفوات عبر PCA9685 (I2C) **و** وجهاً
 * من 4 شاشات MAX7219 مقاس 8×8 (متسلسلة) بأوامر نصّية. العقل (بايثون + LLM) على
 * الحاسوب؛ هذا الكود ينفّذ الأوامر فقط.
 *
 * ⚠️ نسخة خاصة بالديمو: توسّع firmware_esp32.ino الأصلي (robot/) بأمرَي الوجه F/B
 * دون المساس به. كل أوامر السيرفو القديمة تعمل كما هي.
 *
 * MAX7219 مقاد **مباشرةً بالبِت** (بلا مكتبة LedControl — فهي AVR فقط ولا تُصرَّف
 * على ESP32 بسبب <avr/pgmspace.h>). بروتوكول MAX7219 بسيط: لكل شريحة إطارٌ 16 بت
 * = عنوان سجلّ (1..8 = الصفوف) + بايت البيانات، وللسلسلة نُطعم كل الشرائح ثم LOAD.
 *
 * يعمل بطريقتين معاً: USB Serial + WiFi (خادم TCP على 8080) — كلاهما handleCommand().
 *
 * التوصيل:
 *   PCA9685 (السيرفوات):  VCC->3V3  GND->GND  SDA->GPIO21  SCL->GPIO22
 *                          السيرفوات على القنوات: 1, 3, 9, 11, 13, 15
 *   MAX7219 (الوجه، 4 لوحات متسلسلة DIN->DOUT):
 *                          VCC->5V   GND->GND(أرضي مشترك)
 *                          DIN->GPIO23   CLK->GPIO18   CS/LOAD->GPIO5
 *   بطارية 5.6V للسيرفوات:  + -> V+   - -> GND (أرضي مشترك مع ESP32)
 *
 * البروتوكول (سطر نصّي ينتهي بـ\n):
 *     S<id> <angle>     مثال: "S0 90"   -> حرّك السيرفو id إلى angle درجة
 *     A a0 a1 ... a5                     -> اضبط السيرفوات الستة دفعةً واحدة
 *     F <64 hex>        32 بايت = 4 أجهزة × 8 صفوف (بترتيب السلسلة device 0..3)،
 *                       كل بايت صفٌّ (bit c = العمود c). بايثون يتكفّل بالهندسة.
 *     B <0..15>         سطوع كل شاشات الوجه (intensity)
 *     PING                               -> يردّ PONG (فحص الاتصال)
 *
 * يتطلّب مكتبة واحدة (Arduino Library Manager): Adafruit PWM Servo Driver Library.
 *
 * ⚠️ ESP32 الكلاسيكي يدعم WiFi 2.4GHz فقط (لا 5GHz).
 */
#include <Wire.h>
#include <WiFi.h>
#include <Adafruit_PWMServoDriver.h>

// ====== عدّل هذين السطرين باسم شبكتك وكلمة مرورها (شبكة 2.4GHz) ======
const char* WIFI_SSID     = "OpenWrt534";
const char* WIFI_PASSWORD = "12345678900";
const uint16_t TCP_PORT    = 8080;
// =====================================================================

// ====== دبابيس شاشات الوجه (MAX7219) — أي GPIO حرّ يصلح ==============
#define FACE_DIN 23
#define FACE_CLK 18
#define FACE_CS   5
#define FACE_DEVICES 4
// =====================================================================

// سجلّات MAX7219
#define MAX_NOOP        0x00
#define MAX_DECODEMODE  0x09
#define MAX_INTENSITY   0x0A
#define MAX_SCANLIMIT   0x0B
#define MAX_SHUTDOWN    0x0C
#define MAX_DISPLAYTEST 0x0F

Adafruit_PWMServoDriver pwm = Adafruit_PWMServoDriver(0x40);
WiFiServer server(TCP_PORT);
WiFiClient client;

const int NUM_SERVOS = 6;

// خريطة: السيرفو id في الكود -> القناة الفعلية على PCA9685
const int CH[NUM_SERVOS] = {1, 3, 9, 11, 13, 15};

// معايرة لكل سيرفو (بالميكروثانية). نبدأ بمدى آمن ضيّق ثم نوسّعه تدريجياً.
int usMin[NUM_SERVOS] = {1000, 1000, 1000, 1000, 1000, 1000};
int usMax[NUM_SERVOS] = {2000, 2000, 2000, 2000, 2000, 2000};

void setServo(int id, int angle) {
  if (id < 0 || id >= NUM_SERVOS) return;
  angle = constrain(angle, 0, 180);
  int us = map(angle, 0, 180, usMin[id], usMax[id]);
  pwm.writeMicroseconds(CH[id], us);
}

// ── قيادة MAX7219 بالبِت (SPI يدوي) ─────────────────────────────────────────
// اكتب نفس (reg,val) لكل الشرائح في السلسلة (للتهيئة والسطوع والتفريغ).
void maxAll(byte reg, byte val) {
  digitalWrite(FACE_CS, LOW);
  for (int i = 0; i < FACE_DEVICES; i++) {
    shiftOut(FACE_DIN, FACE_CLK, MSBFIRST, reg);
    shiftOut(FACE_DIN, FACE_CLK, MSBFIRST, val);
  }
  digitalWrite(FACE_CS, HIGH);
}

// اكتب صفّاً واحداً (row 0..7) لكل الشرائح دفعةً واحدة: لكل شريحة عنوانُها + بايتها.
// أبعد شريحة تُطعَم أولاً (البيانات تُزاح خلال السلسلة)، لذا نعدّ تنازلياً.
void maxRowAll(int row, const byte* valPerDevice) {
  digitalWrite(FACE_CS, LOW);
  for (int d = FACE_DEVICES - 1; d >= 0; d--) {
    shiftOut(FACE_DIN, FACE_CLK, MSBFIRST, (byte)(row + 1));   // السجلّات 1..8
    shiftOut(FACE_DIN, FACE_CLK, MSBFIRST, valPerDevice[d]);
  }
  digitalWrite(FACE_CS, HIGH);
}

void faceInit() {
  pinMode(FACE_DIN, OUTPUT);
  pinMode(FACE_CLK, OUTPUT);
  pinMode(FACE_CS, OUTPUT);
  digitalWrite(FACE_CS, HIGH);
  maxAll(MAX_DISPLAYTEST, 0x00);   // إيقاف وضع الاختبار
  maxAll(MAX_DECODEMODE, 0x00);    // بلا فكّ ترميز (مصفوفة خام)
  maxAll(MAX_SCANLIMIT, 0x07);     // إظهار الصفوف الثمانية
  maxAll(MAX_INTENSITY, 0x04);     // سطوع مبدئي منخفض
  maxAll(MAX_SHUTDOWN, 0x01);      // تشغيل عادي (إيقاظ)
  for (int r = 0; r < 8; r++) {    // تفريغ الشاشة
    byte zeros[FACE_DEVICES] = {0};
    maxRowAll(r, zeros);
  }
}

// تحويل محرف hex واحد إلى قيمته (0..15)، أو -1 لغير الصالح.
int hexNib(char ch) {
  if (ch >= '0' && ch <= '9') return ch - '0';
  if (ch >= 'a' && ch <= 'f') return ch - 'a' + 10;
  if (ch >= 'A' && ch <= 'F') return ch - 'A' + 10;
  return -1;
}

// معالج الأوامر — مستقل عن وسيلة النقل (Serial و WiFi يستدعيانه).
String handleCommand(String line) {
  line.trim();
  if (line.length() == 0) return "ERR empty";
  char c = line.charAt(0);

  if (c == 'S') {                       // "S<id> <angle>"
    int sp = line.indexOf(' ');
    if (sp < 0) return "ERR fmt";
    int id  = line.substring(1, sp).toInt();
    int ang = line.substring(sp + 1).toInt();
    setServo(id, ang);
    return "OK S" + String(id) + " " + String(ang);
  }

  if (c == 'A') {                       // "A a0 a1 a2 a3 a4 a5"
    int idx = 1;
    for (int i = 0; i < NUM_SERVOS; i++) {
      while (idx < (int)line.length() && line.charAt(idx) == ' ') idx++;
      int sp = line.indexOf(' ', idx);
      String tok = (sp == -1) ? line.substring(idx) : line.substring(idx, sp);
      if (tok.length()) setServo(i, tok.toInt());
      idx = (sp == -1) ? line.length() : sp + 1;
    }
    return "OK A";
  }

  if (c == 'F') {                       // "F <64 hex>" = 32 بايت = 4 أجهزة × 8 صفوف
    int sp = line.indexOf(' ');
    if (sp < 0) return "ERR F fmt";
    String hex = line.substring(sp + 1);
    hex.trim();
    if (hex.length() < FACE_DEVICES * 8 * 2) return "ERR F len";
    byte buf[FACE_DEVICES * 8];         // [d*8 + r]
    for (int i = 0; i < FACE_DEVICES * 8; i++) {
      int hi = hexNib(hex.charAt(i * 2));
      int lo = hexNib(hex.charAt(i * 2 + 1));
      if (hi < 0 || lo < 0) return "ERR F hex";
      buf[i] = (byte)((hi << 4) | lo);
    }
    for (int r = 0; r < 8; r++) {        // صفّاً صفّاً عبر الأجهزة الأربعة
      byte row[FACE_DEVICES];
      for (int d = 0; d < FACE_DEVICES; d++) row[d] = buf[d * 8 + r];
      maxRowAll(r, row);
    }
    return "OK F";
  }

  if (c == 'B') {                       // "B <0..15>" — سطوع الوجه
    int sp = line.indexOf(' ');
    if (sp < 0) return "ERR B fmt";
    int b = constrain(line.substring(sp + 1).toInt(), 0, 15);
    maxAll(MAX_INTENSITY, (byte)b);
    return "OK B " + String(b);
  }

  if (line == "PING") return "PONG";
  return "ERR " + line;
}

void setup() {
  Serial.begin(115200);
  Wire.begin();                         // ESP32: SDA=21, SCL=22 افتراضياً
  pwm.begin();
  pwm.setOscillatorFrequency(27000000);
  pwm.setPWMFreq(50);                   // السيرفوات التماثلية = 50Hz
  delay(10);
  for (int i = 0; i < NUM_SERVOS; i++) setServo(i, 90);  // توسيط

  faceInit();                           // تهيئة شاشات الوجه (MAX7219) + تفريغ

  // الاتصال بالشبكة
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.print("Connecting to WiFi");
  for (int i = 0; i < 40 && WiFi.status() != WL_CONNECTED; i++) {
    delay(500);
    Serial.print(".");
  }
  Serial.println();
  if (WiFi.status() == WL_CONNECTED) {
    server.begin();
    Serial.print("WiFi OK  IP: ");
    Serial.print(WiFi.localIP());       // <-- استخدم هذا الـIP في بايثون
    Serial.print("  PORT: ");
    Serial.println(TCP_PORT);
  } else {
    Serial.println("WiFi FAILED (USB Serial still works)");
  }
  Serial.println("READY");
}

void loop() {
  // 1) USB Serial
  if (Serial.available()) {
    String line = Serial.readStringUntil('\n');
    Serial.println(handleCommand(line));
  }

  // 2) WiFi TCP (عميل واحد في كل مرة)
  if (!client || !client.connected()) {
    client = server.available();        // اقبل اتصالاً جديداً إن وُجد
  }
  if (client && client.connected() && client.available()) {
    String line = client.readStringUntil('\n');
    if (line.length()) client.println(handleCommand(line));
  }
}
