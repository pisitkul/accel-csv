<!--
Adapted from psf/black (.github/PULL_REQUEST_TEMPLATE.md), MIT License.
Changes: checklist localized to this project's gates (ruff + pytest + reports).
-->

<!-- ขอบคุณที่ส่ง PR — กรอกให้ครบเพื่อให้ review ได้เร็ว -->

### Description

<!-- สรุปว่าเปลี่ยนอะไร ทำไม (อ้าง issue เช่น Closes #12)
     ถ้ามีทางเลือกที่แลกมาด้วย tradeoff ให้บอกไว้ -->

### Testing

<!-- วิธี verify: คำสั่งที่รัน, ผลที่ได้, edge case ที่ลอง
     ถ้าไม่ได้ทดสอบอะไร ให้เขียนว่าไม่ได้ทดสอบ -->

```
python -m ruff check .
python -m ruff format --check .
python -m pytest -q
```

### Checklist

- [ ] ผมรัน gate ในเครื่องแล้ว (ruff check + format check + pytest) หรืออธิบายว่าทำไมยังไม่ได้
- [ ] มีเทสต์ใหม่/อัปเดตเทสต์เมื่อพฤติกรรมเปลี่ยน
- [ ] อัปเดตเอกสาร (README / tests/fixtures/README.md) เมื่อคำสั่งหรือพฤติกรรมเปลี่ยน
- [ ] ไม่มีไฟล์ PDF, CSV ผลลัพธ์, หรือ secret ถูก commit
- [ ] branch แตกจาก `development` และ PR นี้ตั้ง target เป็น `development`
