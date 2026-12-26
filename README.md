# GraveKey for Linux

สคริปต์ Python ไฟล์เดียว สำหรับใช้ปุ่ม Grave (`` ` ``) สลับภาษาแป้นพิมพ์บน Linux
เช่น อังกฤษ ↔ ไทย รองรับทั้ง X11 และ Wayland

## สคริปต์ทำอะไร

สคริปต์เพิ่มตัวเลือก XKB ชื่อ `grp:grave_switch` ให้กับระบบ เมื่อเปิดใช้ตัวเลือกนี้

- กด `` ` `` เพื่อสลับไปภาษาถัดไป
- กด Shift + `` ` `` ยังพิมพ์ตัวอักษรเดิมได้ (`~` ในภาษาอังกฤษ, `%` ในภาษาไทย)

| โหมด | สิ่งที่สคริปต์แก้ไข | ต้องใช้ `sudo` |
|---|---|---|
| X11 | เพิ่มไฟล์ `symbols/linux_grave_key` และเพิ่มบรรทัดของตัวเลือกในไฟล์ `rules` ของ `/usr/share/X11/xkb` โดยสำรองไฟล์เดิมเป็น `.grave-bak` | ใช่ (สคริปต์เรียกให้เอง) |
| Wayland | สร้างไฟล์เฉพาะผู้ใช้ใน `~/.config/xkb` และ `~/.config/environment.d` | ไม่ |

## ความต้องการ

- Python 3.6 ขึ้นไป
- X11: มีแพ็กเกจ `xkeyboard-config` (บน Ubuntu และ Mint ชื่อ `xkb-data`) และมีสิทธิ์ `sudo`
- Wayland: libxkbcommon 0.10.0 ขึ้นไป

## วิธีใช้

```bash
git clone https://github.com/joei007/GraveKey_for_Linux.git
cd GraveKey_for_Linux
python3 grave_key.py
```

เมื่อรันโดยไม่ใส่ตัวเลือก จะมีเมนูให้เลือก

```text
Grave key (`) layout switcher

  1. Auto
  2. X11
  3. Wayland
  4. Uninstall
  0. Exit

Select [0-4]:
```

- **Auto** ตรวจหาเองว่าเป็น X11 หรือ Wayland แล้วติดตั้ง
- **X11** ติดตั้งทั้งระบบ
- **Wayland** ติดตั้งเฉพาะผู้ใช้ปัจจุบัน
- **Uninstall** ตรวจว่าติดตั้งแบบไหนไว้ แล้วถอนออก

หรือสั่งตรงโดยไม่ผ่านเมนู

```bash
python3 grave_key.py --auto
python3 grave_key.py --x11
python3 grave_key.py --wayland
python3 grave_key.py --uninstall
```

## หลังติดตั้ง

1. ออกจากระบบแล้วเข้าใหม่ โดยสคริปต์จะถามว่าต้องการ logout เลยหรือไม่
   ตอบ `y` เพื่อ logout ทันที (บันทึกงานให้เรียบร้อยก่อน)
2. เปิดใช้ตัวเลือก `grp:grave_switch` ในการตั้งค่าแป้นพิมพ์
   (Switching to another layout > Grave key)

บน X11 ลองใช้ได้ทันทีในเซสชันปัจจุบันด้วยคำสั่งนี้

```bash
setxkbmap -layout us,th -option grp:grave_switch
```

## ข้อควรทราบ

- โหมด X11: เมื่อแพ็กเกจ `xkb-data` อัปเดต ไฟล์ที่แก้ไว้อาจถูกเขียนทับ ให้รันสคริปต์อีกครั้ง
- โหมด Wayland: ถ้ามีไฟล์ใน `~/.config/xkb` อยู่แล้ว (เช่น จาก `script.sh` ของต้นทาง)
  สคริปต์จะหยุดและแจ้งชื่อไฟล์ที่ต้องย้ายออกก่อน

## การทดสอบ

ทดสอบบน Ubuntu 24.04 ด้วย X server จำลอง (Xvfb) และ `xkbcli`
ยังไม่ได้ทดสอบบน desktop จริง

## เครดิต

ดัดแปลงจาก [tackleza/linux-grave-key](https://github.com/tackleza/linux-grave-key)
ซึ่งเป็นต้นทางของแนวคิดและตัวเลือก `grp:grave_switch`

สิ่งที่เปลี่ยนจากต้นทาง

- รวมเป็นสคริปต์ Python ไฟล์เดียว แทน `script.sh` และไฟล์ XKB ที่มาคู่กัน
- เพิ่มเฉพาะบรรทัดที่จำเป็นลงในไฟล์ของระบบ แทนการคัดลอกไฟล์ `rules` ทับทั้งชุด
- เพิ่มเมนูเลือกการทำงาน และการถอนการติดตั้ง

## สัญญาอนุญาต

Apache License 2.0 เช่นเดียวกับต้นทาง ดูรายละเอียดในไฟล์ [LICENSE](LICENSE)
