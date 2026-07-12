"""
robot/test_move.py
------------------
اختبار سريع للتحكّم اللاسلكي بالسيرفوات عبر WiFi.
الحاسوب يجب أن يكون على نفس شبكة الـESP32.

تشغيل:
    python robot/test_move.py 192.168.10.202
"""
import sys
import time

sys.path.insert(0, ".")
from robot import MotorController, WifiTransport

ip = sys.argv[1] if len(sys.argv) > 1 else "192.168.10.202"
print(f"الاتصال بـ {ip}:8080 ...")

mc = MotorController(WifiTransport(ip))
print("PING ->", "PONG OK" if mc.ping() else "لا ردّ")

# تحريك السيرفو الأول (id 0 -> القناة 1) بين زاويتين، بمدى آمن
for ang in (60, 120, 90):
    print("S0", ang, "->", mc.set(0, ang))
    time.sleep(0.7)

mc.close()
print("تم.")
