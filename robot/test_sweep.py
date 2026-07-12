"""
robot/test_sweep.py
-------------------
يختبر السيرفوات الستة واحداً تلو الآخر لمعرفة أيها لا يستجيب.
راقب أي رقم يتحرّك وأيها لا.

تشغيل:  python robot/test_sweep.py 192.168.10.202
"""
import sys
import time

sys.path.insert(0, ".")
from robot import MotorController, WifiTransport

ip = sys.argv[1] if len(sys.argv) > 1 else "192.168.10.202"
mc = MotorController(WifiTransport(ip))
print("PING ->", "PONG OK" if mc.ping() else "لا ردّ")

for sid in range(6):
    print(f"\n=== السيرفو {sid} (القناة {[1,3,9,11,13,15][sid]}) ===")
    for ang in (60, 120, 90):
        print(f"  S{sid} {ang} ->", mc.set(sid, ang))
        time.sleep(0.8)

mc.close()
print("\nتم. أخبرني أي أرقام تحرّكت وأيها لا.")
