"""
demo_rami/motor_link.py
-----------------------
نسخة مستقلة (خاصة بالديمو) من طبقة التحكّم بالسيرفوات: نفس بروتوكول ESP32
(`S<id> <angle>` / `A ...` / `PING→PONG`) عبر WiFi أو USB Serial، مع وضع محاكاة
يطبع الأوامر بدل إرسالها — فالعرض لا ينهار إن غاب العتاد.

⚠️ لا يستورد شيئاً من robot/ — نسخ متعمَّد كي يبقى مجلد الديمو معزولاً تماماً.
عملية الرؤية هي المالك الوحيد لهذا الاتصال (رأس + ذراع)؛ عملية الدكتور تطلب
الإيماءات عبر ipc — اتصالان متزامنان بالـESP32 غير مضمونين.
"""
from __future__ import annotations

import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass

from demo_rami import config as cfg


# ─────────────────────────────────────────────────────────────────────────────
# النقل: WiFi أو Serial أو محاكاة
# ─────────────────────────────────────────────────────────────────────────────

class Transport(ABC):
    @abstractmethod
    def send(self, line: str) -> None: ...

    @abstractmethod
    def readline(self) -> str: ...

    def close(self) -> None: ...


class SerialTransport(Transport):
    def __init__(self, port: str, baud: int = 115200, boot_wait: float = 2.0,
                 timeout: float = 1.0) -> None:
        import serial  # pyserial
        self._ser = serial.Serial(port, baud, timeout=timeout)
        time.sleep(boot_wait)
        self._ser.reset_input_buffer()

    def send(self, line: str) -> None:
        self._ser.write((line.rstrip("\n") + "\n").encode("ascii"))

    def readline(self) -> str:
        return self._ser.readline().decode("ascii", errors="ignore").strip()

    def close(self) -> None:
        self._ser.close()


class WifiTransport(Transport):
    def __init__(self, host: str, port: int = cfg.ESP32_TCP_PORT, timeout: float = 2.0) -> None:
        import socket
        self._sock = socket.create_connection((host, port), timeout=timeout)
        self._sock.settimeout(timeout)
        self._buf = b""

    def send(self, line: str) -> None:
        self._sock.sendall((line.rstrip("\n") + "\n").encode("ascii"))

    def readline(self) -> str:
        import socket
        while b"\n" not in self._buf:
            try:
                chunk = self._sock.recv(256)
            except socket.timeout:
                break
            if not chunk:
                break
            self._buf += chunk
        if b"\n" in self._buf:
            raw, self._buf = self._buf.split(b"\n", 1)
        else:
            raw, self._buf = self._buf, b""
        return raw.decode("ascii", errors="ignore").strip()

    def close(self) -> None:
        self._sock.close()


class SimTransport(Transport):
    """محاكاة: يطبع كل أمر. يسمح بتجربة العرض كاملاً بلا روبوت."""

    def __init__(self, quiet: bool = True) -> None:
        self._quiet = quiet
        self._last = ""

    def send(self, line: str) -> None:
        self._last = line
        if not self._quiet:
            print(f"[SIM-MOTOR] {line}")

    def readline(self) -> str:
        return "PONG" if self._last == "PING" else "OK"


# ─────────────────────────────────────────────────────────────────────────────
# التحكّم والمعايرة (نفس قيم robot/servo_config.py)
# ─────────────────────────────────────────────────────────────────────────────

class MotorController:
    NUM_SERVOS = 6

    def __init__(self, transport: Transport) -> None:
        self._t = transport
        self._lock = threading.Lock()   # أمر/ردّ واحد في كل مرة (يسمح بخيط تلويح موازٍ للتتبّع)

    @staticmethod
    def _clamp(angle: int) -> int:
        return max(0, min(180, int(angle)))

    def set(self, servo_id: int, angle: int) -> str:
        with self._lock:
            self._t.send(f"S{servo_id} {self._clamp(angle)}")
            return self._t.readline()

    def send_raw(self, line: str) -> str:
        """أرسل سطر أمر عشوائياً (مثل أوامر الوجه F/B) واقرأ الردّ — تحت نفس القفل،
        فتتداخل أوامر الوجه مع أوامر السيرفو (تتبّع/تلويح) بأمان على اتصال واحد."""
        with self._lock:
            self._t.send(line)
            return self._t.readline()

    def ping(self) -> bool:
        with self._lock:
            self._t.send("PING")
            return self._t.readline() == "PONG"

    def close(self) -> None:
        self._t.close()


@dataclass
class ServoCal:
    name: str
    min_angle: int = 0
    max_angle: int = 180
    home: int = 90
    invert: bool = False

    def clamp(self, angle: float) -> int:
        return int(max(self.min_angle, min(self.max_angle, round(angle))))

    def to_physical(self, logical: float) -> int:
        a = self.clamp(logical)
        if self.invert:
            a = self.min_angle + self.max_angle - a
        return int(max(0, min(180, a)))


SERVOS: dict[int, ServoCal] = {
    0: ServoCal("pan"),
    1: ServoCal("servo1"),
    2: ServoCal("servo2"),
    3: ServoCal("servo3"),
    4: ServoCal("arm_wave"),
    5: ServoCal("tilt", min_angle=30, max_angle=110, home=70),
}


class CalibratedMotor:
    def __init__(self, motor: MotorController) -> None:
        self._mc = motor

    def cal(self, sid: int) -> ServoCal:
        return SERVOS[sid]

    def move(self, sid: int, logical_angle: float) -> None:
        self._mc.set(sid, SERVOS[sid].to_physical(logical_angle))

    def raw(self, line: str) -> str:
        """تمرير مباشر لأمر نصّي (تستعمله طبقة الوجه: F <hex> / B <brightness>)."""
        return self._mc.send_raw(line)

    def home_one(self, sid: int) -> None:
        c = SERVOS[sid]
        self._mc.set(sid, c.to_physical(c.home))

    def home(self) -> None:
        for sid in range(MotorController.NUM_SERVOS):
            self.home_one(sid)

    def ping(self) -> bool:
        return self._mc.ping()

    def close(self) -> None:
        self._mc.close()


# ─────────────────────────────────────────────────────────────────────────────
# بناء الاتصال + إيماءة التلويح
# ─────────────────────────────────────────────────────────────────────────────

def connect_motor(ip: str | None = None, serial_port: str | None = None,
                  sim: bool = False) -> CalibratedMotor:
    """اتّصل بالـESP32 (Serial إن حُدّد، وإلا WiFi). أي فشل → محاكاة، لا انهيار."""
    if not sim:
        try:
            if serial_port:
                print(f"[motor] الاتصال عبر Serial بـ {serial_port} ...")
                motor = CalibratedMotor(MotorController(SerialTransport(serial_port)))
            else:
                host = ip or cfg.ESP32_IP
                print(f"[motor] الاتصال عبر WiFi بـ {host}:{cfg.ESP32_TCP_PORT} ...")
                motor = CalibratedMotor(MotorController(WifiTransport(host)))
            print("[motor] PING ->", "PONG ✓" if motor.ping() else "لا ردّ (سنكمل)")
            return motor
        except Exception as exc:  # noqa: BLE001 - العرض يكمل بلا عتاد
            print(f"[motor] تعذّر الاتصال ({exc}) — وضع المحاكاة.")
    else:
        print("[motor] وضع المحاكاة (بلا عتاد).")
    return CalibratedMotor(MotorController(SimTransport()))


def wave_arm(motor: CalibratedMotor) -> None:
    """تلويح السلام: الذراع (سيرفو 4) من 0 إلى 120، ثلاث مرات، ثم عودة للراحة."""
    try:
        motor.move(cfg.ARM_SERVO, cfg.WAVE_FROM)
        time.sleep(cfg.WAVE_PAUSE_S)
        for _ in range(cfg.WAVE_TIMES):
            motor.move(cfg.ARM_SERVO, cfg.WAVE_TO)
            time.sleep(cfg.WAVE_PAUSE_S)
            motor.move(cfg.ARM_SERVO, cfg.WAVE_FROM)
            time.sleep(cfg.WAVE_PAUSE_S)
        motor.home_one(cfg.ARM_SERVO)
    except Exception as exc:  # noqa: BLE001 - إيماءة فاشلة لا توقف العرض
        print(f"[motor] فشل التلويح: {exc}")
