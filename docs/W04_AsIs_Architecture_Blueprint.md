# As-Is Architecture Blueprint: ColdStore-v1

**รายวิชา:** ENGSE209 · **รหัสกิจกรรม:** LAB-ENGSE209-W04 · **กลุ่ม:** FreshCold-Team07 · **สาขา:** `docs/w04-asis-blueprint`
**ไฟล์ที่วิเคราะห์:** `coldstore_legacy.py` (331 บรรทัด, 8 ฟังก์ชัน, tag `v1.0.0-baseline`)

**ผลสรุป:** ColdStore-v1 เป็นสคริปต์เดี่ยวที่ไม่มีชั้นสถาปัตยกรรม ฟังก์ชัน 7 จาก 8 ตัวเข้าถึง `global_inventory` ตรง ๆ และมีจุดเรียก `save_data_to_disk()` 7 จุดใน 5 ฟังก์ชัน จุดเสี่ยงที่ต้องแก้ก่อนคือการตัดสต็อกที่ไม่มี lock และการเขียนไฟล์ที่ไม่ atomic

## 1. ผลจาก Static Analysis

ได้จากการรัน `python docs/analyze_legacy.py` (ผลเต็มอยู่ใน `docs/static_analysis_summary.txt`)

| ฟังก์ชัน | บรรทัด | LOC | ตัวแปร global ที่ใช้ในโค้ด | จุดตัดสินใจ |
| --- | --- | ---: | --- | ---: |
| `init_system_data()` | 24–84 | 61 | `global_inventory` | 0 |
| `load_data_from_disk()` | 87–104 | 18 | `global_inventory`, `DATA_FILE_PATH` | 2 |
| `save_data_to_disk()` | 106–114 | 9 | `global_inventory`, `DATA_FILE_PATH` | 1 |
| `process_inbound()` | 117–178 | 62 | `global_inventory` | 6 |
| `process_outbound_order()` | 180–214 | 35 | `global_inventory` | 4 |
| `simulate_sensor_telemetry()` | 217–271 | 55 | `global_inventory`, `global_sensors` | 7 |
| `view_inventory_status()` | 274–291 | 18 | `global_inventory` | 2 |
| `main_menu()` | 294–328 | 35 | `DATA_FILE_PATH`, `global_current_user` | 7 |

- `global_system_logs` (บรรทัด 18) และ `global_is_locked` (บรรทัด 20) ไม่มีฟังก์ชันใดใช้เลย ชื่อหลังทำให้เข้าใจผิดว่าระบบมี lock
- `init_system_data()` ประกาศ `global global_sensors` แต่ไม่ได้ใช้ตัวแปรนี้ในฟังก์ชัน

## 2. As-Is Call Graph

ตัวเลขบนเส้นคือบรรทัดที่เรียก เส้นทึบหนาคือการเรียก `save_data_to_disk()`

```mermaid
flowchart LR
    START(["__main__ (330)"]) -->|331| MM["main_menu()<br/>294-328"]
    MM -->|295| LOAD["load_data_from_disk()<br/>87-104"]
    MM -->|"เมนู 1: 313"| VIEW["view_inventory_status()<br/>274-291"]
    MM -->|"เมนู 2: 315"| IN["process_inbound()<br/>117-178"]
    MM -->|"เมนู 3: 317"| OUT["process_outbound_order()<br/>180-214"]
    MM -->|"เมนู 4: 319"| SENS["simulate_sensor_telemetry()<br/>217-271"]
    MM ==>|"เมนู 5: 321, เมนู 6: 325"| SAVE["save_data_to_disk()<br/>106-114"]
    LOAD -->|"101, 103"| INIT["init_system_data()<br/>24-84"]
    LOAD ==>|104| SAVE
    IN ==>|"134, 172"| SAVE
    OUT ==>|208| SAVE
    SENS ==>|270| SAVE
    SAVE -.->|"open w: 110"| FILE[("coldstore_data.json")]
    LOAD -.->|"open r: 92"| FILE
    classDef hot fill:#fde2dd,stroke:#c0392b,color:#111
    class SAVE,OUT hot
```

`save_data_to_disk()` มี fan-in สูงที่สุดในระบบ (7 จุดจาก 5 ฟังก์ชัน) การเปลี่ยนวิธีเก็บข้อมูลจึงกระทบทุกเมนูที่แก้ข้อมูล

## 3. As-Is Module Diagram

ระบบจริงไม่มี class เลย แผนภาพนี้จึงใช้กล่องเดียวแทนโมดูลทั้งไฟล์ และทุกสมาชิกเป็น public เพราะโค้ดส่วนใดก็แก้ได้

```mermaid
classDiagram
    direction LR
    class coldstore_legacy {
        <<module>>
        +dict global_inventory
        +list global_sensors
        +list global_system_logs
        +str global_current_user
        +bool global_is_locked
        +str DATA_FILE_PATH
        +init_system_data() None
        +load_data_from_disk() None
        +save_data_to_disk() None
        +process_inbound() None
        +process_outbound_order() None
        +simulate_sensor_telemetry() None
        +view_inventory_status() None
        +main_menu() None
    }
    class coldstore_data_json {
        <<file>>
        +dict inventory_by_sku
    }
    class python_stdlib {
        <<library>>
        sys
        os
        json
        time
        datetime
        random
    }
    coldstore_legacy --> coldstore_data_json : อ่าน 92, เขียน 110
    coldstore_legacy ..> python_stdlib : import 8-13
```

ทุกฟังก์ชันไม่รับพารามิเตอร์และไม่มีคำสั่ง `return` ค่า ข้อมูลจึงส่งผ่านตัวแปร global ทั้งหมด ทำให้เขียน unit test แยกฟังก์ชันไม่ได้

## 4. As-Is Data Model

สกัดจาก dictionary บรรทัด 28–83 และ 157–170 (InventoryItem) กับ 244–250 (SensorReading)

```mermaid
erDiagram
    INVENTORY_ITEM }o..o{ SENSOR_READING : "zone_id (257)"
    INVENTORY_ITEM {
        str sku PK "key ของ dict"
        str name
        str category "VACCINE MEDICINE FOOD"
        int quantity "รับค่าติดลบได้"
        str unit
        float price_per_unit
        str zone_id "ไม่ตรวจค่า"
        float temp_min
        float temp_max
        str mfg_date "YYYY-MM-DD ไม่ตรวจ"
        str base_expiry_date "YYYY-MM-DD ไม่ตรวจ"
        str current_expiry_date "ไม่เคยคำนวณใหม่"
        int degradation_penalty_hours
    }
    SENSOR_READING {
        str reading_id "สุ่ม อาจซ้ำ"
        str zone_id
        float temperature
        float humidity
        str timestamp "YYYY-MM-DD HH:MM:SS"
    }
```

- เส้นประคือความสัมพันธ์ที่เกิดจากการเทียบ `zone_id` ในลูป ไม่มี foreign key หรือตาราง zone จริง
- `SENSOR_READING` อยู่ในหน่วยความจำเท่านั้น ไม่ถูกบันทึกลงไฟล์ จึงตรวจสอบย้อนหลังไม่ได้
- `reading_id` สุ่มจาก 1000–9999 จึงมีโอกาสซ้ำ
- วันที่ทุกฟิลด์เป็น `str` ระบบจึงคำนวณหรือเทียบวันหมดอายุไม่ได้

## 5. As-Is Sequence Diagram: process_outbound_order()

ตัวอย่างผู้ใช้ 2 คนเบิก `SAL-NOR-004` คนละ 80 kg จากสต็อก 100 kg โดยใช้ `global_inventory` ก้อนเดียวกัน

```mermaid
sequenceDiagram
    actor A as ผู้ใช้ A
    actor B as ผู้ใช้ B
    participant P as process_outbound_order()
    participant G as global_inventory
    participant F as coldstore_data.json
    A->>P: SKU, จำนวน 80 (185, 197)
    P->>G: A อ่าน quantity (203)
    G-->>P: 100
    Note over P: 100 >= 80 ผ่าน
    rect rgb(253, 226, 221)
        Note over P,G: RACE WINDOW<br/>time.sleep(0.5) บรรทัด 205<br/>ไม่มี lock
        B->>P: SKU, จำนวน 80 (185, 197)
        P->>G: B อ่าน quantity (203)
        G-->>P: 100 (ค่าเก่า)
        Note over P: 100 >= 80 ผ่านซ้ำ
    end
    P->>G: A หัก 80 (206) เหลือ 20
    P->>F: save_data_to_disk() (208)
    P-->>A: SUCCESS (209)
    P->>G: B หัก 80 (206) เหลือ -60
    P->>F: save_data_to_disk() (208)
    P-->>B: SUCCESS (209)
```

**ผลทดลองจาก `docs/race_demo.py`**

| กรณี | เบิกสำเร็จ | จ่ายออกรวม | สต็อกที่ระบบเหลือ | ชนิดปัญหา |
| --- | ---: | ---: | ---: | --- |
| A: 2 thread ใช้หน่วยความจำเดียวกัน | 2 ครั้ง | 160 kg | −60 kg | Race Condition (check-then-act) |
| B: เปิดโปรแกรม 2 หน้าต่าง ใช้ไฟล์เดียวกัน | 2 ครั้ง | 160 kg | 20 kg | Lost Update (เขียนทับกัน) |

กรณี B อันตรายกว่าในการใช้งานจริง เพราะยอด 20 kg ดูปกติจนไม่มีใครสงสัย และ `threading.Lock` แก้ได้เฉพาะกรณี A ถ้า v2 ต้องรองรับหลายหน้าต่าง ต้องล็อกไฟล์และอ่านยอดล่าสุดก่อนหักด้วย

## 6. Identified Architectural Hotspots

| อันดับ | Hotspot | บรรทัด | ระดับ | เหตุผลทางเทคนิค | แนวทางใน v2 |
| ---: | --- | --- | --- | --- | --- |
| 1 | ตัดสต็อกโดยไม่มี lock | 203–208 | **High** | ตรวจยอดกับหักยอดแยกจากกัน มีช่องว่าง 0.5 วินาที ทดลองแล้วจ่ายเกินสต็อกได้ทั้ง 2 กรณี | รวมตรวจ หัก และบันทึกไว้ใน critical section เดียว |
| 2 | บันทึกไฟล์ไม่ atomic และกลบ error | 97–101, 106–114 | **High** | `open("w")` ล้างไฟล์ก่อนเขียน ถ้าล้มกลางทางข้อมูลหายทั้งก้อน และไฟล์เสียจะถูกแทนด้วยข้อมูลจำลอง | Repository เขียนไฟล์ชั่วคราวแล้ว `os.replace()` และส่ง error กลับ |
| 3 | Global state ร่วมกันทั้งระบบ | 16–21 และ `global` 7 จุด | **High** | 7 ฟังก์ชันพึ่งข้อมูลก้อนเดียว ไม่มีพารามิเตอร์หรือค่าคืน จึงทดสอบแยกส่วนไม่ได้ | ส่งข้อมูลผ่าน Service และ Repository |
| 4 | กฎอายุวัคซีนฝังในลูปเซนเซอร์ | 256–266 | **High** | บวก 24 ชม. ทุกครั้งที่อ่านค่าเกิน ไม่ดูระยะเวลา และไม่ปรับ `current_expiry_date` จึงอาจจ่ายวัคซีนเสื่อมสภาพ | แยกเป็น Shelf-Life Engine (CR-01) |
| 5 | รับข้อมูลเข้าโดยไม่ตรวจ | 131–133, 139–154 | **Medium** | รับจำนวนติดลบ โซนที่ไม่รู้จัก และวันที่ผิดรูปแบบ แต่แก้เฉพาะจุดได้ | ตรวจใน Domain Model |
| 6 | ช่วงอุณหภูมิซ้ำ 2 ที่ | 35–36, 49–50, 63–64, 77–78 กับ 146–151 | **Medium** | โซน FREEZER-Z1 มีทั้ง −22 และ −25 °C เป็นค่าต่ำสุด แก้ที่เดียวแล้วอีกที่ไม่ตรงกัน | ย้ายเป็นตารางตั้งค่าต่อโซน |

**ลำดับที่เสนอ:** เขียน characterization test ก่อน แล้วแก้ข้อ 5 และ 6 พร้อมสร้าง Domain Model ต่อด้วยข้อ 2, 1 และ 3 ส่วนข้อ 4 ทำใน CR-01 หลังแยกชั้นเสร็จ
