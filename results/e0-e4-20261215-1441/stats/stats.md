# CPU theo container

100% = một vCPU. Service Python gần 100% là đã bão hòa (một tiến trình chỉ dùng hiệu quả một lõi); Envoy bão hòa ở khoảng 200%.

| Node | Container | Trung bình (%) | Cao nhất (%) | Bão hòa? |
|---|---|---:|---:|---|
| node4 | lb-cloud-b-4-1 | 37 | 96 | **có** |
| node3 | lb-cloud-b-3-1 | 35 | 88 |  |
| node2 | lb-cloud-b-2-1 | 34 | 87 |  |
| node1 | lb-cloud-b-1-1 | 32 | 82 |  |
| node4 | lb-cloud-a-4-1 | 8 | 19 |  |
| node3 | lb-cloud-a-3-1 | 8 | 19 |  |
| node2 | lb-cloud-a-2-1 | 8 | 17 |  |
| node1 | lb-cloud-a-1-1 | 7 | 16 |  |
| node2 | lb-cloud-ingress-1 | 5 | 11 |  |
| node1 | lb-cloud-ingress-1 | 5 | 11 |  |
| node4 | grpc-lb-prometheus | 1 | 4 |  |
| node2 | lb-cloud-consul-1 | 2 | 3 |  |
| node4 | grpc-lb-grafana | 0 | 3 |  |
| node3 | lb-cloud-consul-1 | 1 | 2 |  |
| node1 | lb-cloud-consul-1 | 1 | 2 |  |
| node1 | grpc-lb-grafana | 0 | 2 |  |
| node4 | lb-cloud-consul-1 | 1 | 2 |  |
| node1 | node-exporter | 0 | 1 |  |
| node2 | node-exporter | 1 | 1 |  |
| node4 | node-exporter | 0 | 1 |  |
| node3 | node-exporter | 1 | 1 |  |
| node1 | grpc-lb-prometheus | 0 | 1 |  |
| node2 | lb-cloud-controlplane-1 | 1 | 1 |  |
| node1 | lb-cloud-controlplane-1 | 1 | 1 |  |
