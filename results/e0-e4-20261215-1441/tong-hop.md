# E0–E4 · 15/12/2026

cpu-workload · 65f4cdba3c7b9312eb6826fdf5b90f5eb80732a7 · 280/280 test · 4 × c7i-flex.large · bộ phát trên node4.

NanoCpus b-2 trước và sau heal: 500000000 → 2000000000.

## E0

600 RPC nhẹ mỗi cấu hình · trung vị B 2,5395 ms với n=30000 và 4,725 ms với n=65000. Chọn 65000.

Bậc đạt cao nhất 600 RPS. Bậc 700 RPS có 1166 RESOURCE_EXHAUSTED. Hệ số 600 × 0,8 / 400 = 1,2. Suy luận từ CPU: B bão hòa trước.

[Markdown](E0/report.md) · [JSON](E0/report.json)

| RPS đặt | RPM | Goodput (RPS) | Lỗi (%) | P50 (ms) | P95 (ms) | P99 (ms) | Trễ lịch P99 (ms) | Hợp lệ | Đạt |
|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| 100 | 6,000 | 100 | 0.00 | 13.5 | 15.5 | 19.6 | 1.1 | có | đạt |
| 200 | 12,000 | 200 | 0.00 | 13.4 | 16.1 | 22.8 | 1.1 | có | đạt |
| 300 | 18,000 | 300 | 0.00 | 13.9 | 18.9 | 28.0 | 1.1 | có | đạt |
| 400 | 24,000 | 400 | 0.00 | 15.7 | 22.8 | 35.4 | 1.2 | có | đạt |
| 500 | 30,000 | 500 | 0.00 | 15.9 | 27.3 | 47.5 | 1.3 | có | đạt |
| 600 | 36,000 | 600 | 0.00 | 17.4 | 45.6 | 67.0 | 1.3 | có | đạt |

[Markdown](E0-high/report.md) · [JSON](E0-high/report.json)

| RPS đặt | RPM | Goodput (RPS) | Lỗi (%) | P50 (ms) | P95 (ms) | P99 (ms) | Trễ lịch P99 (ms) | Hợp lệ | Đạt |
|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| 700 | 42,000 | 681 | 2.78 | 63.2 | 682.0 | 702.7 | 1.3 | có | KHÔNG ĐẠT |

CPU trung bình (% một lõi), 60 giây trước thời điểm ghi step trên node4, xấp xỉ cửa sổ đo.

| Node | Container | 600 RPS | 700 RPS |
|---|---|---:|---:|
| node1 | grpc-lb-grafana | 0.06 | 0.08 |
| node1 | grpc-lb-prometheus | 0.29 | 0.32 |
| node1 | lb-cloud-a-1-1 | 14.73 | 18.04 |
| node1 | lb-cloud-b-1-1 | 75.74 | 90.58 |
| node1 | lb-cloud-consul-1 | 1.19 | 1.13 |
| node1 | lb-cloud-controlplane-1 | 0.62 | 0.57 |
| node1 | lb-cloud-ingress-1 | 9.80 | 11.81 |
| node1 | node-exporter | 0.60 | 0.27 |
| node2 | lb-cloud-a-2-1 | 16.76 | 20.82 |
| node2 | lb-cloud-b-2-1 | 83.88 | 106.31 |
| node2 | lb-cloud-consul-1 | 2.11 | 2.14 |
| node2 | lb-cloud-controlplane-1 | 0.64 | 0.71 |
| node2 | lb-cloud-ingress-1 | 10.73 | 13.25 |
| node2 | node-exporter | 0.05 | 0.00 |
| node3 | lb-cloud-a-3-1 | 17.15 | 19.36 |
| node3 | lb-cloud-b-3-1 | 84.10 | 95.97 |
| node3 | lb-cloud-consul-1 | 1.29 | 1.09 |
| node3 | node-exporter | 1.15 | 0.00 |
| node4 | grpc-lb-grafana | 0.20 | 0.09 |
| node4 | grpc-lb-prometheus | 0.84 | 0.96 |
| node4 | lb-cloud-a-4-1 | 17.27 | 20.59 |
| node4 | lb-cloud-b-4-1 | 91.98 | 104.34 |
| node4 | lb-cloud-consul-1 | 0.59 | 0.63 |
| node4 | node-exporter | 0.60 | 0.91 |

## E1–E4 · 75 hợp lệ, 69 đạt

Trung vị 3 lần. Độ trễ và phần b-2 tính trên RPC thành công. E1 sleep 200/400/800 RPS, slow-b2 +50 ms. E2–E4 CPU 120/240/480 RPS. E3 b-2 0,5 vCPU. E4 10% nặng. Mỗi đoạn 60 giây, settle 90 giây.

### E1

[Markdown](E1/report.md) · [JSON](E1/report.json)

| Kịch bản | Phương án | Hợp lệ | Đạt | Lỗi % | P50 ms | P95 ms | P99 ms | b-2 % |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| even | xds | 3/3 | 3/3 | 0.000 | 13.348 | 14.415 | 15.003 | 25.000 |
| even | static | 3/3 | 3/3 | 0.000 | 13.413 | 14.488 | 15.070 | 25.000 |
| even | static-lr | 3/3 | 3/3 | 0.000 | 13.385 | 14.480 | 15.086 | 25.000 |
| even | xds-beta | 3/3 | 3/3 | 0.000 | 13.307 | 14.402 | 15.038 | 24.860 |
| even | xds-rl | 3/3 | 3/3 | 0.000 | 13.305 | 14.404 | 15.028 | 24.695 |
| slow-b2 | xds | 3/3 | 3/3 | 0.000 | 13.670 | 63.912 | 64.520 | 25.000 |
| slow-b2 | static | 3/3 | 3/3 | 0.000 | 13.625 | 63.856 | 64.431 | 25.000 |
| slow-b2 | static-lr | 3/3 | 3/3 | 0.000 | 13.437 | 63.430 | 64.222 | 12.058 |
| slow-b2 | xds-beta | 3/3 | 3/3 | 0.000 | 13.344 | 62.456 | 63.732 | 5.088 |
| slow-b2 | xds-rl | 3/3 | 3/3 | 0.000 | 13.351 | 62.243 | 63.729 | 5.023 |

### E2

[Markdown](E2/report.md) · [JSON](E2/report.json)

| Kịch bản | Phương án | Hợp lệ | Đạt | Lỗi % | P50 ms | P95 ms | P99 ms | b-2 % |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| even | xds | 3/3 | 3/3 | 0.000 | 14.235 | 19.053 | 20.886 | 25.000 |
| even | static | 3/3 | 3/3 | 0.000 | 15.420 | 23.848 | 25.891 | 25.000 |
| even | static-lr | 3/3 | 3/3 | 0.000 | 13.597 | 19.935 | 22.101 | 25.000 |
| even | xds-beta | 3/3 | 3/3 | 0.000 | 13.549 | 22.172 | 29.672 | 23.524 |
| even | xds-rl | 3/3 | 3/3 | 0.000 | 13.559 | 23.465 | 33.051 | 21.589 |

### E3

[Markdown](E3/report.md) · [JSON](E3/report.json)

| Kịch bản | Phương án | Hợp lệ | Đạt | Lỗi % | P50 ms | P95 ms | P99 ms | b-2 % | P95 cao ms | b-2 cao % |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| cpu-b2 | xds | 3/3 | 0/3 | 3.589 | 13.535 | 1125.502 | 1168.864 | 22.208 | 1143.283 | 19.973 |
| cpu-b2 | static | 3/3 | 0/3 | 3.411 | 14.334 | 1109.612 | 1155.521 | 22.352 | 1119.285 | 20.239 |
| cpu-b2 | static-lr | 3/3 | 3/3 | 0.000 | 14.138 | 27.340 | 60.536 | 21.764 | 49.233 | 19.337 |
| cpu-b2 | xds-beta | 3/3 | 3/3 | 0.454 | 13.790 | 522.415 | 1089.834 | 18.919 | 1003.773 | 17.133 |
| cpu-b2 | xds-rl | 3/3 | 3/3 | 0.206 | 13.749 | 68.980 | 1006.634 | 17.819 | 509.519 | 17.238 |

### E4

[Markdown](E4/report.md) · [JSON](E4/report.json)

| Kịch bản | Phương án | Hợp lệ | Đạt | Lỗi % | P50 ms | P95 ms | P99 ms | b-2 % |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| even | xds | 3/3 | 3/3 | 0.000 | 15.074 | 65.694 | 105.327 | 25.000 |
| even | static | 3/3 | 3/3 | 0.000 | 15.777 | 64.224 | 103.461 | 25.000 |
| even | static-lr | 3/3 | 3/3 | 0.000 | 14.953 | 52.348 | 67.693 | 25.169 |
| even | xds-beta | 3/3 | 3/3 | 0.248 | 18.084 | 136.549 | 645.357 | 25.802 |
| even | xds-rl | 3/3 | 3/3 | 0.149 | 18.246 | 310.650 | 591.331 | 25.810 |

## Lượt có lỗi

| Bài | Trace | Lỗi % | Lỗi đoạn cao % | Mã | Đạt |
|---|---|---:|---:|---|---|
| E3 | cpu-b2-static-profile-step-upx1.2-r1.json | 3.351 | 5.865 | {'OK': 48711, 'RESOURCE_EXHAUSTED': 1689} | False |
| E3 | cpu-b2-static-profile-step-upx1.2-r2.json | 3.611 | 6.319 | {'OK': 48580, 'RESOURCE_EXHAUSTED': 1820} | False |
| E3 | cpu-b2-static-profile-step-upx1.2-r3.json | 3.411 | 5.969 | {'OK': 48681, 'RESOURCE_EXHAUSTED': 1719} | False |
| E3 | cpu-b2-xds-beta-profile-step-upx1.2-r1.json | 0.369 | 0.646 | {'OK': 50214, 'RESOURCE_EXHAUSTED': 186} | True |
| E3 | cpu-b2-xds-beta-profile-step-upx1.2-r2.json | 0.454 | 0.795 | {'OK': 50171, 'RESOURCE_EXHAUSTED': 229} | True |
| E3 | cpu-b2-xds-beta-profile-step-upx1.2-r3.json | 0.649 | 1.135 | {'OK': 50073, 'RESOURCE_EXHAUSTED': 327} | True |
| E3 | cpu-b2-xds-profile-step-upx1.2-r1.json | 3.718 | 6.507 | {'OK': 48526, 'RESOURCE_EXHAUSTED': 1874} | False |
| E3 | cpu-b2-xds-profile-step-upx1.2-r2.json | 3.589 | 6.281 | {'OK': 48591, 'RESOURCE_EXHAUSTED': 1809} | False |
| E3 | cpu-b2-xds-profile-step-upx1.2-r3.json | 3.413 | 5.972 | {'OK': 48680, 'RESOURCE_EXHAUSTED': 1720} | False |
| E3 | cpu-b2-xds-rl-profile-step-upx1.2-r1.json | 0.206 | 0.361 | {'OK': 50296, 'RESOURCE_EXHAUSTED': 104} | True |
| E3 | cpu-b2-xds-rl-profile-step-upx1.2-r2.json | 0.155 | 0.271 | {'OK': 50322, 'RESOURCE_EXHAUSTED': 78} | True |
| E3 | cpu-b2-xds-rl-profile-step-upx1.2-r3.json | 0.288 | 0.503 | {'OK': 50255, 'RESOURCE_EXHAUSTED': 145} | True |
| E4 | even-xds-beta-profile-step-upx1.2-r2.json | 0.835 | 1.462 | {'OK': 49979, 'RESOURCE_EXHAUSTED': 421} | True |
| E4 | even-xds-beta-profile-step-upx1.2-r3.json | 0.248 | 0.434 | {'OK': 50275, 'RESOURCE_EXHAUSTED': 125} | True |
| E4 | even-xds-rl-profile-step-upx1.2-r1.json | 0.817 | 1.431 | {'OK': 49988, 'RESOURCE_EXHAUSTED': 412} | True |
| E4 | even-xds-rl-profile-step-upx1.2-r2.json | 0.149 | 0.260 | {'OK': 50325, 'RESOURCE_EXHAUSTED': 75} | True |

Thời gian từ phép đo nhẹ E0 đến hết E1, 14:44:47–21:04:04 UTC+7, 6 giờ 19 phút 17 giây. Từ render CPU 14:42:30 đến hết E1, 6 giờ 21 phút 34 giây.
