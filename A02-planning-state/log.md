# Log refactor nhiều file, bị tắt ngang giữa chừng rồi làm tiếp

`python chay_thu.py`, chạy lúc 2026-12-28 16:02, model gemini-3.5-flash-lite.

**Mục tiêu:** Bốn file booking.py, report.py, reminder.py và schedule.py đều tự viết lại đoạn đổi giờ "HH:MM" sang số phút. Hãy gom về một hàm to_minutes trong file mới times.py, rồi cho cả bốn file dùng hàm này. Không đổi hành vi, không sửa test.

Script cố ý tắt ngang agent ở bước 1, 2, 3, 4 và chỉ cho bước 5 một lượt để bước này hỏng.

| Kiểm tra | Kết quả |
|---|---|
| Bị tắt ngang 4 lần vẫn làm xong việc | Đạt |
| Bước đã lưu xong không bị làm lại | Đạt |
| Mỗi bước xong báo team đúng một lần | Đạt |
| Bước hỏng thì lập lại kế hoạch và làm được | Đạt |
| Đạt mục tiêu và toàn bộ test đạt | Đạt |
| Kết quả giống hệt code gốc trên 500 bộ lịch ngẫu nhiên | Đạt |
| Phần mô tả trong code gốc còn nguyên, import và dòng trống đúng chỗ | Đạt |
| Gọi lại khi đã xong thì không gọi model | Đạt |

## Kế hoạch lúc bị tắt ngang ở bước 2

| Bước | Việc | Trạng thái | Xong khi |
|---|---|---|---|
| 1 | Tạo times.py | `done` | times.py phải có hàm to_minutes |
| 2 | Sửa booking.py | `doing` | booking.py phải dùng tới to_minutes; booking.py không được còn đoạn split( |
| 3 | Sửa report.py | `todo` | report.py phải dùng tới to_minutes; report.py không được còn đoạn split( |
| 4 | Sửa reminder.py | `todo` | reminder.py phải dùng tới to_minutes; reminder.py không được còn đoạn split( |
| 5 | Sửa schedule.py | `todo` | schedule.py phải dùng tới to_minutes; schedule.py không được còn đoạn split( |

Điểm lưu: 1. Đã dùng: 10 lần gọi model, 9858 token. Lập lại kế hoạch: 0 lần.

## Kế hoạch khi xong việc

| Bước | Việc | Trạng thái | Xong khi |
|---|---|---|---|
| 1 | Tạo times.py | `done` | times.py phải có hàm to_minutes |
| 2 | Sửa booking.py | `done` | booking.py phải dùng tới to_minutes; booking.py không được còn đoạn split( |
| 3 | Sửa report.py | `done` | report.py phải dùng tới to_minutes; report.py không được còn đoạn split( |
| 4 | Sửa reminder.py | `done` | reminder.py phải dùng tới to_minutes; reminder.py không được còn đoạn split( |
| 5 | Sửa schedule.py | `failed` | schedule.py phải dùng tới to_minutes; schedule.py không được còn đoạn split( |
| 6 | Sửa schedule.py | `done` | schedule.py phải dùng tới to_minutes; schedule.py không được còn đoạn split( |

Điểm lưu: 5. Đã dùng: 42 lần gọi model, 45385 token. Lập lại kế hoạch: 1 lần.

## Nhật ký

```
15:57:22 Lập kế hoạch, lượt 1: read_file booking.py
15:57:23 Lập kế hoạch, lượt 2: read_file reminder.py
15:57:25 Lập kế hoạch, lượt 3: read_file report.py
15:57:26 Lập kế hoạch, lượt 4: read_file schedule.py
15:57:28 Lập kế hoạch, lượt 5: save_plan
15:57:28 Kế hoạch, bước 1: Tạo times.py
15:57:28 Kế hoạch, bước 2: Sửa booking.py
15:57:28 Kế hoạch, bước 3: Sửa report.py
15:57:28 Kế hoạch, bước 4: Sửa reminder.py
15:57:28 Kế hoạch, bước 5: Sửa schedule.py
15:58:03 Bước 1, lượt 1: create_file times.py
15:58:04 Bước 1, lượt 2: run_tests
15:58:06 Bước 1: XONG, đã lưu điểm 1
15:58:06 BỊ TẮT NGANG ở bước 1, đã lưu bước nhưng chưa báo team
15:58:06 Chạy lại, đọc state.json: đã xong 1/5 bước, làm tiếp từ điểm lưu 1
15:58:06 Bước 1: đã báo team
15:58:07 Bước 2, lượt 1: read_file booking.py
15:58:09 Bước 2, lượt 2: edit_file booking.py
15:58:09 BỊ TẮT NGANG ở bước 2, file đã sửa nhưng bước chưa xong
15:58:09 Chạy lại, đọc state.json: đã xong 1/5 bước, làm tiếp từ điểm lưu 1
15:58:10 Bước 2, lượt 1: read_file booking.py
15:58:12 Bước 2, lượt 2: edit_file booking.py
15:58:14 Bước 2, lượt 3: run_tests
15:58:16 Bước 2, lượt 4: model báo xong nhưng chưa đạt: Cần sửa lại: booking.py dòng 4: phía trên cần đúng 1 dòng trống, đang có 2
15:59:01 Bước 2, lượt 5: read_file booking.py
15:59:02 Bước 2, lượt 6: edit_file booking.py
15:59:05 Bước 2, lượt 7: run_tests
15:59:08 Bước 2: XONG, đã lưu điểm 2
15:59:08 Bước 2: đã báo team
15:59:09 Bước 3, lượt 1: read_file report.py
15:59:11 Bước 3, lượt 2: edit_file report.py
15:59:12 Bước 3, lượt 3: run_tests
15:59:14 Bước 3: XONG, đã lưu điểm 3
15:59:14 BỊ TẮT NGANG ở bước 3, đã báo team nhưng chưa kịp ghi lại là đã báo
15:59:14 Chạy lại, đọc state.json: đã xong 3/5 bước, làm tiếp từ điểm lưu 3
15:59:14 Bước 3: team đã có tin này nên bỏ qua, không bị trùng
15:59:16 Bước 4, lượt 1: read_file reminder.py
15:59:17 Bước 4, lượt 2: edit_file reminder.py
15:59:19 Bước 4, lượt 3: run_tests
16:00:23 BỊ TẮT NGANG ở bước 4, đang ghi state.json
16:00:24 Chạy lại, đọc state.json: đã xong 3/5 bước, làm tiếp từ điểm lưu 3
16:00:57 Bước 4, lượt 1: read_file reminder.py
16:01:30 Bước 4, lượt 2: edit_file reminder.py
16:01:32 Bước 4, lượt 3: run_tests
16:01:33 Bước 4: XONG, đã lưu điểm 4
16:01:34 Bước 4: đã báo team
16:01:35 Bước 5, lượt 1: read_file schedule.py
16:01:35 Bước 5: HỎNG, hết 1 lượt
16:01:35 Lập lại kế hoạch (1/2): bước "Sửa schedule.py" không xong, hết 1 lượt
16:01:36 Lập kế hoạch, lượt 1: read_file schedule.py
16:01:37 Lập kế hoạch, lượt 2: read_file times.py
16:01:39 Lập kế hoạch, lượt 3: save_plan
16:01:39 Kế hoạch, bước 6: Sửa schedule.py
16:01:40 Bước 6, lượt 1: read_file schedule.py
16:02:44 Bước 6, lượt 2: edit_file schedule.py
16:02:46 Bước 6, lượt 3: run_tests
16:02:47 Bước 6, lượt 4: model báo xong nhưng chưa đạt: Cần sửa lại: schedule.py dòng 4: phía trên cần đúng 1 dòng trống, đang có 2
16:02:48 Bước 6, lượt 5: read_file schedule.py
16:02:50 Bước 6, lượt 6: edit_file schedule.py
16:02:51 Bước 6, lượt 7: run_tests
16:02:53 Bước 6: XONG, đã lưu điểm 5
16:02:53 Bước 6: đã báo team
16:02:54 Kết thúc: done, completed: mọi bước xong, đạt mục tiêu và test đạt
16:02:54 Việc đã kết thúc với done, không làm lại
```

## Thông báo đã gửi cho team

```
{"key": "d89eae73:1", "text": "Xong bước 1: Tạo times.py"}
{"key": "d89eae73:2", "text": "Xong bước 2: Sửa booking.py"}
{"key": "d89eae73:3", "text": "Xong bước 3: Sửa report.py"}
{"key": "d89eae73:4", "text": "Xong bước 4: Sửa reminder.py"}
{"key": "d89eae73:6", "text": "Xong bước 6: Sửa schedule.py"}
```

## Code đã đổi

```diff
--- truoc/booking.py
+++ sau/booking.py
@@ -1,13 +1,10 @@
 """Đặt phòng họp: không cho hai lịch trùng giờ trong cùng một phòng."""
 
-
-def _minutes(text):
-    hour, minute = text.split(":")
-    return int(hour) * 60 + int(minute)
+from times import to_minutes
 
 
 def can_book(bookings, new):
-    if _minutes(new["start"]) >= _minutes(new["end"]):
+    if to_minutes(new["start"]) >= to_minutes(new["end"]):
         return False
-    return not any(b["room"] == new["room"] and _minutes(b["start"]) < _minutes(new["end"])
-                   and _minutes(new["start"]) < _minutes(b["end"]) for b in bookings)
+    return not any(b["room"] == new["room"] and to_minutes(b["start"]) < to_minutes(new["end"])
+                   and to_minutes(new["start"]) < to_minutes(b["end"]) for b in bookings)
--- truoc/reminder.py
+++ sau/reminder.py
@@ -1,11 +1,8 @@
 """Nhắc lịch họp sắp bắt đầu."""
 
-
-def to_min(t):
-    parts = t.split(":")
-    return int(parts[0]) * 60 + int(parts[1])
+from times import to_minutes
 
 
 def upcoming(bookings, now, within=15):
     """Các lịch bắt đầu trong vòng within phút tới."""
-    return [b for b in bookings if 0 <= to_min(b["start"]) - to_min(now) <= within]
+    return [b for b in bookings if 0 <= to_minutes(b["start"]) - to_minutes(now) <= within]
--- truoc/report.py
+++ sau/report.py
@@ -1,11 +1,11 @@
 """Báo cáo số phút sử dụng của từng phòng."""
+
+from times import to_minutes
 
 
 def minutes_by_room(bookings):
     total = {}
     for b in bookings:
-        start_hour, start_minute = b["start"].split(":")
-        end_hour, end_minute = b["end"].split(":")
-        used = (int(end_hour) * 60 + int(end_minute)) - (int(start_hour) * 60 + int(start_minute))
+        used = to_minutes(b["end"]) - to_minutes(b["start"])
         total[b["room"]] = total.get(b["room"], 0) + used
     return total
--- truoc/schedule.py
+++ sau/schedule.py
@@ -1,16 +1,15 @@
 """Tìm khoảng trống trong ngày của một phòng."""
+
+from times import to_minutes
 
 
 def free_slots(bookings, room, open_at="08:00", close_at="18:00", at_least=30):
     """Các khoảng trống dài từ at_least phút, dạng (giờ bắt đầu, giờ kết thúc)."""
-    def m(t):
-        return int(t.split(":")[0]) * 60 + int(t.split(":")[1])
-
     slots, last = [], open_at
-    for b in sorted((b for b in bookings if b["room"] == room), key=lambda b: m(b["start"])):
-        if m(b["start"]) - m(last) >= at_least:
+    for b in sorted((b for b in bookings if b["room"] == room), key=lambda b: to_minutes(b["start"])):
+        if to_minutes(b["start"]) - to_minutes(last) >= at_least:
             slots.append((last, b["start"]))
-        last = max(last, b["end"], key=m)
-    if m(close_at) - m(last) >= at_least:
+        last = max(last, b["end"], key=to_minutes)
+    if to_minutes(close_at) - to_minutes(last) >= at_least:
         slots.append((last, close_at))
     return slots
--- truoc/times.py
+++ sau/times.py
@@ -0,0 +1,9 @@
+"""
+Các hàm tiện ích về thời gian.
+"""
+
+
+def to_minutes(time_str):
+    """Đổi chuỗi HH:MM sang tổng số phút."""
+    parts = time_str.split(":")
+    return int(parts[0]) * 60 + int(parts[1])
```
