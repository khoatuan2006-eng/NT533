# Kết quả quét năng lực

Đích: 172.31.20.204:80, 172.31.30.73:80. 1 tiến trình × 4 kết nối, mỗi bước khởi động 10 s rồi đo 60 s.

Một bước **đạt** khi lỗi ≤ 1%, goodput ≥ 98% tải đặt và P99 < 3000 ms. Bước chỉ **hợp lệ** khi bộ phát tải giữ lịch (không tràn, P99 trễ lịch ≤ 50 ms); bước không hợp lệ phải chạy lại với nhiều tiến trình hơn hoặc máy phát tải mạnh hơn.

| RPS đặt | RPM | Goodput (RPS) | Lỗi (%) | P50 (ms) | P95 (ms) | P99 (ms) | Trễ lịch P99 (ms) | Hợp lệ | Đạt |
|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| 700 | 42,000 | 681 | 2.78 | 63.2 | 682.0 | 702.7 | 1.3 | có | KHÔNG ĐẠT |



## Phân bố theo instance (bước cuối)

- `a`: a-1 26%, a-2 24%, a-3 25%, a-4 25%
- `b`: b-1 26%, b-2 26%, b-3 26%, b-4 23%

Mã lỗi ở bước cuối: `RESOURCE_EXHAUSTED` 1166.
