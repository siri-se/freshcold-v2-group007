"""ทดลอง 2 ผู้ใช้เบิก SAL-NOR-004 คนละ 80 kg จากสต็อก 100 kg (LAB-ENGSE209-W04)

วิธีรัน:  python docs/race_demo.py
ทำงานในโฟลเดอร์ชั่วคราว ไม่แตะ coldstore_data.json ของจริง
"""

import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent / "coldstore_legacy.py"
DATA = Path("coldstore_data.json")
SKU = "SAL-NOR-004"


def load_module():
    """โหลดโค้ดเดิมเป็นโมดูลโดยไม่เปิดเมนู"""
    spec = importlib.util.spec_from_file_location("coldstore_legacy", SOURCE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.init_system_data()
    module.global_inventory[SKU]["quantity"] = 100
    return module


def two_threads():
    """กรณี A: 2 thread ใช้ global_inventory ก้อนเดียวกัน"""
    module = load_module()
    local = threading.local()
    module.input = lambda prompt="": local.answers.pop(0)

    def user():
        local.answers = [SKU, "80"]
        module.process_outbound_order()

    log = io.StringIO()
    with contextlib.redirect_stdout(log):
        threads = [threading.Thread(target=user) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
    return module.global_inventory[SKU]["quantity"], log.getvalue().count("[SUCCESS]")


def two_processes():
    """กรณี B: เปิดโปรแกรม 2 หน้าต่าง ใช้ไฟล์ JSON เดียวกัน"""
    DATA.write_text(json.dumps(load_module().global_inventory), encoding="utf-8")
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    users = [
        subprocess.Popen([sys.executable, str(SOURCE)], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, text=True, encoding="utf-8", env=env)
        for _ in range(2)
    ]
    time.sleep(1)  # รอให้ทั้งคู่โหลดไฟล์เสร็จก่อนสั่งเบิก
    for user in users:
        user.stdin.write(f"3\n{SKU}\n80\n6\n")
        user.stdin.flush()
    success = sum(user.communicate()[0].count("[SUCCESS]") for user in users)
    return json.loads(DATA.read_text(encoding="utf-8"))[SKU]["quantity"], success


def main():
    """รันทั้ง 2 กรณีแล้วพิมพ์ผล"""
    home = os.getcwd()
    with tempfile.TemporaryDirectory() as folder:
        os.chdir(folder)
        try:
            left, success = two_threads()
            print(f"A) 2 threads   : success={success}, dispatched={success * 80} kg, left={left} kg")
            left, success = two_processes()
            print(f"B) 2 processes : success={success}, dispatched={success * 80} kg, left={left} kg")
        finally:
            os.chdir(home)


if __name__ == "__main__":
    main()
