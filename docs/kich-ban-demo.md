# Kịch bản demo Quán Nghe (6 phút)

Tài liệu cho nhóm trình bày đợt chấm tuần 8 (30/11–06/12/2026). Tổng thời lượng dự kiến **6 phút 00 giây**, cho phép dao động trong khoảng 5–7 phút.

Các con số trong ngoặc "khoảng" được đo ngày 18/11/2026 trên một bản seed mới. Ngày demo số có thể lệch một chút, nên **đọc số trên màn hình, đừng học thuộc**.

## 1. Chuẩn bị trước giờ demo

### Làm theo đúng thứ tự vào sáng ngày trình bày

**Bước 1. Khởi động hệ thống.** Bấm đúp `start.bat`. Bốn cửa sổ PostgreSQL, Ollama, Backend, Frontend sẽ mở ra, khoảng 15 giây sau trình duyệt tự mở. Không tắt cửa sổ nào.

**Bước 2. Tạo lại dữ liệu mẫu.** Mở Git Bash tại thư mục repo, chạy hai lệnh sau:

```bash
cd backend
```

```bash
DATABASE_URL=postgresql+psycopg://feedback:feedback@localhost:5432/feedback NLP_MODEL_DIR=../ml/models/absa .venv/Scripts/python seed.py --reset
```

Kết quả đúng có các dòng `Phở Ngon Quận 1: 453 review, 2 mốc`, `Phở Ngon Thủ Đức: 275 review, 1 mốc`, `Phở Ngon Bình Thạnh: 75 review, 0 mốc` và kết thúc bằng `Xong. Đăng nhập ...`.

> **Cảnh báo: phải seed vào sáng ngày trình bày.** Cảnh báo bất thường của Phở Ngon Thủ Đức chỉ đúng trong tối đa 7 ngày sau khi seed, vì các mốc thời gian tính từ lúc chạy lệnh. Ví dụ bản seed ngày 10/11/2026 đến ngày 18/11/2026 đã không còn cảnh báo nào.
>
> **Phải giữ nguyên cả hai biến môi trường trong lệnh.** Thiếu `DATABASE_URL` thì dữ liệu ghi vào `backend/dev.db` và giao diện không đổi. Thiếu `NLP_MODEL_DIR` thì review được phân tích bằng từ điển thay vì PhoBERT.
>
> `--reset` chỉ xóa 3 quán "Phở Ngon" (kèm gợi ý AI của 3 quán đó), không đụng quán khác.

**Bước 3. Đăng nhập bằng địa chỉ mạng LAN.** Chạy `ipconfig` để lấy IPv4 của máy, mở `http://<IP-LAN>:3000` và đăng nhập `demo@example.test` (mật khẩu là `DEMO_PASSWORD` trong file `.env`). Không dùng `localhost`, vì mã QR lấy địa chỉ từ thanh địa chỉ và điện thoại sẽ không mở được. Điện thoại và laptop phải cùng một mạng Wi-Fi.

**Bước 4. Tạo sẵn gợi ý AI.** Sau khi seed, gợi ý cũ đã mất nên phải tạo lại. Ở trang **Tổng quan**:

1. Chọn quán **Phở Ngon Quận 1** ở ô chọn quán trên cùng, bấm khoảng **30 ngày**, bấm **Tạo gợi ý AI**, đợi xong.
2. Chọn quán **Phở Ngon Thủ Đức**, bấm khoảng **7 ngày**, bấm **Tạo gợi ý AI**, đợi xong.
3. Đọc lại nội dung AI viết. Câu nào vô lý thì bấm **Cập nhật gợi ý AI** để tạo lại.

**Bước 5. Lấy sẵn đánh giá Google Maps.** Apify thường mất vài phút nên không chạy trực tiếp trước hội đồng.

1. Chọn quán **Trạm 247 Study Cafe Thủ Đức**, vào **Nhập dữ liệu**.
2. Dán link Google Maps của đúng quán này, chọn **100 đánh giá mới nhất**, bấm **Lấy đánh giá**. Mỗi lần lấy sẽ tính phí vào tài khoản Apify của nhóm.
3. Đợi tới khi hiện "Tìm thấy ... đánh giá có nội dung của ...". **Dừng ở màn hình này, không bấm nút Nhập.** Bấm rồi thì lúc demo không còn gì để bấm.

**Bước 6. Chuẩn bị file dự phòng.** Dùng Notepad hoặc VS Code tạo file `demo-nhap.csv` trên Desktop, lưu dạng UTF-8. Không lưu bằng Excel vì dễ hỏng tiếng Việt.

```csv
content,rating,external_id
"Phở rất ngon, nước dùng đậm đà, nhân viên thân thiện.",5,demo-nhap-1
"Giá hơi cao, chỗ gửi xe xa.",3,demo-nhap-2
"Phục vụ chậm, đợi lâu quá.",2,demo-nhap-3
"Quán sạch sẽ, không gian thoáng mát, giá hợp lý.",5,demo-nhap-4
"Rau không tươi, bàn ghế bẩn.",1,demo-nhap-5
```

**Bước 7. Đưa màn hình về trạng thái xuất phát.**

| Tab | Địa chỉ | Trạng thái cần có |
|---|---|---|
| Tab 1 (chính) | `http://<IP-LAN>:3000/stores` | Đã chọn **Phở Ngon Thủ Đức**, đang ở mục **Mã QR** |
| Tab 2 | `http://<IP-LAN>:3000/gioi-thieu` | Đứng ở đầu trang, chưa cuộn |
| Ngoài trình duyệt | Video dự phòng | Mở sẵn trong trình phát, đang tạm dừng |

Kiểm tra lần cuối:

- [ ] Trang Tổng quan của Thủ Đức có dòng **Bất thường** về Món ăn, khoảng đang chọn là **7 ngày**.
- [ ] Đã mở Tổng quan của Thủ Đức **sau khi seed**. Nếu chưa mở, nhãn "Tiêu cực mới" ở bước 1 sẽ không hiện.
- [ ] Điện thoại quét mã QR mở được form. **Chỉ mở, không gửi.**
- [ ] Cửa sổ trình duyệt rộng từ 1280px trở lên để cột phải của Tổng quan không rớt xuống dưới.
- [ ] Đã sạc đầy điện thoại và laptop, tắt thông báo.

> **Sau buổi tập cuối, chạy lại Bước 2, Bước 4 và Bước 7.** Mỗi lần tập đều thêm góp ý vào dữ liệu. Sau khi seed, trình duyệt có thể quay về quán đầu danh sách nên phải chọn lại Thủ Đức.

## 2. Kịch bản từng bước

| # | Thời lượng (mốc cộng dồn) | Thao tác | Câu nói gợi ý | Người xem cần thấy |
|---|---|---|---|---|
| 0. Mở đầu | 0:20 (0:20) | Đứng ở tab 1, trang **Cửa hàng**, mục **Mã QR** của Phở Ngon Thủ Đức. | "Chủ quán nhận góp ý từ nhiều nơi nhưng không có thời gian đọc hết. Quán Nghe đọc từng câu và cho biết khách đang chê gì, chê từ khi nào, nên sửa gì trước." | Mã QR và tên quán. |
| 1. Khách gửi góp ý | 0:45 (1:05) | Điện thoại quét mã QR. Chọn **2 sao**. Nhập: `Phở hơi nhạt, nhân viên thân thiện.` Bấm **Gửi góp ý**. Giơ màn hình điện thoại về phía hội đồng. | "Khách không cần cài ứng dụng. Câu này vừa chê món vừa khen nhân viên, hãy xem hệ thống tách ra thế nào." | Form "Góp ý cho Phở Ngon Thủ Đức", sau đó màn hình "Cảm ơn bạn đã góp ý". |
| 2. Tổng quan và cảnh báo | 0:40 (1:45) | Trên laptop bấm **Tổng quan** ở menu trái, đợi 3 giây rồi nhấn **F5**. Giữ khoảng **7 ngày**. Chỉ vào khối **Cần làm**, sau đó chỉ sang **Gợi ý cải thiện** ở cột phải. Không bấm nút AI. | "Góp ý vừa gửi đã được đánh dấu mới. Quan trọng hơn là dòng Bất thường: tỉ lệ chê món ăn tuần này cao hơn hẳn 8 tuần trước. Chủ quán không phải tự dò số, và AI chạy ngay trên máy gợi ý việc nên làm." | Menu trái có **Tiêu cực mới 1**. Dòng **Bất thường**: Món ăn bị chê khoảng 52% trong 7 ngày qua (14/27), 8 tuần trước chỉ 14%. |
| 3. Biểu đồ 3D và Sankey | 0:50 (2:35) | Bấm khoảng **30 ngày**. Cuộn tới **Vấn đề nằm ở đâu, bắt đầu từ khi nào**, kéo chuột xoay nhẹ, rê lên cột được nêu trong câu "Nặng nhất". Cuộn tiếp tới **Lời chê đi về đâu**, rê lên dải Món ăn. **Không bấm vào cột hoặc dải**, vì sẽ chuyển sang trang khác. | "Trục ngang là tuần, trục sâu là khía cạnh, cột càng cao càng đỏ thì càng bị chê nhiều. Vấn đề nằm ở món ăn và mới bắt đầu gần đây, trùng lúc quán đổi nhà cung cấp thịt bò. Hình tiếp theo cho biết lời chê đến từ đâu, thuộc khía cạnh nào và quán đã xử lý chưa." | Câu "Nặng nhất: **Món ăn** tuần ..., chê khoảng 67%". Sankey ba cột nguồn, khía cạnh, trạng thái, với câu "Còn khoảng 19/44 lượt chê chưa xử lý, tồn nhiều nhất ở **Món ăn**". |
| 4. Lời trích in đậm | 0:20 (2:55) | Cuộn lên một khối tới **Khách khen, chê từng khía cạnh ra sao**. Chỉ vào danh sách lời trích dưới biểu đồ. | "Đây chính là câu vừa gửi. Hệ thống chỉ in đậm vế chê món ăn, còn vế khen nhân viên để nhạt, nên chủ quán đọc là thấy ngay vấn đề." | Dòng **Món ăn**: "**Phở hơi nhạt**, nhân viên thân thiện." |
| 5. Mốc cải thiện | 0:40 (3:35) | Ở ô chọn quán trên cùng, chọn **Phở Ngon Quận 1**. Cuộn tới **Việc quán đã thay đổi**. Chỉ mốc "Thêm 1 nhân viên ca trưa (11h–13h)", rồi chỉ mốc "Giảm 5.000đ tô đặc biệt". | "Quán ghi lại việc đã thay đổi, hệ thống so 4 tuần trước và 4 tuần sau. Thêm người ca trưa thì tỉ lệ chê phục vụ giảm rõ. Mốc giảm giá mới 10 ngày nên hệ thống chưa kết luận. Đây chỉ là so sánh trước sau, chưa chứng minh được nguyên nhân." | Mốc thêm người: khoảng 42,6% → 13,2% (23/54 → 7/53 lượt nhắc), **Tỉ lệ chê giảm rõ**. Mốc giảm giá: "mới qua 10 ngày", "Kết luận sau 18 ngày nữa". |
| 6. So sánh chi nhánh | 0:35 (4:10) | Bấm **So sánh** ở menu trái. Chỉ thanh đỏ ở **Quán nào bị chê nhiều nhất**. Cuộn tới **Mỗi quán mạnh, yếu ở đâu**, chỉ hình của Phở Ngon Bình Thạnh. | "Người quản lý nhiều quán thấy ngay Thủ Đức cần chú ý. Thanh đỏ nghĩa là cả khoảng tin cậy 95% nằm trên mức chung. Bình Thạnh ít review nên trục thiếu dữ liệu chỉ hiện dấu gạch, hệ thống không kết luận khi chưa đủ lượt nhắc." | Thủ Đức cao nhất, khoảng 28%, thanh màu đỏ. Hình Bình Thạnh có dấu **–** ở Không gian và Vị trí. |
| 7. Nhập từ Google Maps | 0:35 (4:45) | Bấm **Nhập dữ liệu**. Ở ô chọn quán trên cùng, chọn **Trạm 247 Study Cafe Thủ Đức**. Chỉ tên địa điểm trên màn hình, bấm **Nhập ... đánh giá**. | "Chủ quán chỉ cần dán link Google Maps. Bước lấy dữ liệu mất vài phút nên nhóm đã chạy trước. Hệ thống bắt kiểm tra đúng quán rồi mới nhập, đánh giá đã có sẽ tự bỏ qua và không lấy tên người viết." | Trước khi bấm: "Tìm thấy ... đánh giá có nội dung của ...". Sau khi bấm: "Đã nhập ... đánh giá, bỏ qua ... đánh giá đã có." |
| 8. PhoBERT và câu ngoài lề | 1:00 (5:45) | Chuyển sang tab 2. Cuộn xuống quá nửa màn hình cho thanh mục lục hiện ở đáy, bấm **PhoBERT**, để sơ đồ chạy hết. Bấm **Thử**, bấm câu mẫu **Phở ngon nhưng phục vụ chậm**. Sau đó nhập `Hôm nay trời đẹp quá`, bấm **Phân tích**. | "PhoBERT đọc cả câu một lần, rồi 6 đầu phân loại trả lời cho 6 khía cạnh. Cùng một câu có thể khen món và chê phục vụ. Còn câu không liên quan tới quán thì bộ lọc chủ đề không gán khía cạnh nào." | Sơ đồ 4 chặng. Câu mẫu ra **Món ăn: tích cực**, **Phục vụ: tiêu cực**. Câu ngoài lề hiện khung vàng "Câu này có vẻ không nói về quán ăn...". |
| 9. Kết | 0:15 (6:00) | Giữ nguyên màn hình kết quả. | "Tóm lại, Quán Nghe biến góp ý rời rạc thành việc cần làm cụ thể. Model còn hạn chế, nhóm đã đo và ghi rõ trong báo cáo. Xin mời thầy cô đặt câu hỏi." | Kết thúc đúng 6 phút. |

**Nếu trễ giờ:** ở bước 3 bỏ thao tác xoay biểu đồ (tiết kiệm 15 giây), ở bước 6 chỉ nói về thanh đỏ (tiết kiệm 15 giây), ở bước 8 bỏ câu mẫu và đi thẳng tới câu ngoài lề (tiết kiệm 15 giây).

**Lưu ý ở trang So sánh:** tài khoản demo còn quán thứ tư là Trạm 247 Study Cafe Thủ Đức, nên trang có thể hiện thêm quán này và "Mức chung" tính cả quán này. Nếu được hỏi, trả lời đây là quán dùng để thử nhập đánh giá từ Google Maps ở bước 7.

**Nếu hội đồng hỏi vì sao ở 30 ngày dòng tiêu đề lại nói Không gian bị chê nhiều nhất:** tiêu đề cộng dồn cả khoảng đang chọn, nên đợt tăng 5 ngày gần đây bị pha loãng. Đó là lý do hệ thống có cảnh báo riêng cho 7 ngày.

## 3. Thử bộ lọc chủ đề

Thử ở mục **Thử với câu của bạn** trên trang `/gioi-thieu`. Mục này chạy đúng model đang dùng và không lưu câu. **Không gõ câu ngoài lề vào form QR**, vì form QR lưu thật vào dữ liệu của quán.

Các kết quả dưới đây đã chạy thử trên model hiện tại ngày 18/11/2026.

| Câu nhập | Kết quả mong đợi | Dùng khi demo |
|---|---|---|
| `Hôm nay trời đẹp quá` | Cả câu: Tích cực. Không có khía cạnh nào. Hiện khung vàng "Câu này có vẻ không nói về quán ăn, nên hệ thống không gán khía cạnh nào. Cảm xúc cả câu ở trên chỉ để tham khảo." | Có, câu chính |
| `Điện thoại này pin yếu quá` | Cả câu: Trung lập. Không có khía cạnh nào. Hiện khung vàng. | Có, nếu được yêu cầu thử thêm |
| `Phim này hay tuyệt vời` | Cả câu: Tích cực. Không có khía cạnh nào. Hiện khung vàng. | Có, nếu được yêu cầu thử thêm |
| `Phở ngon nhưng phục vụ chậm` | Cả câu: Trung lập. Món ăn: tích cực. Phục vụ: tiêu cực. | Có, để đối chiếu |
| `Giá điện thoại này đắt quá` | **Lọt bộ lọc:** Giá cả: tiêu cực, vì câu có từ "giá" và "đắt". | Không chủ động thử. Nếu hội đồng gõ, thừa nhận đây là hạn chế đã biết |

Khi hội đồng tự gõ, model có thể đọc sai. Bốn câu sau đã biết là sai: `Thịt bò dai`, `Nhà vệ sinh dơ` và `Trà đá có mùi lạ` bị đọc thành khen, `Nước dùng nguội` bị đọc thành trung lập ở khía cạnh Món ăn. Xem câu hỏi 4 ở phần 5 để trả lời.

## 4. Phương án dự phòng

| Sự cố | Dấu hiệu | Cách xử lý | Câu nói gợi ý |
|---|---|---|---|
| Mất mạng hoặc Apify lỗi | Bấm nhập báo lỗi, hoặc không có màn hình "Tìm thấy ..." | Ở trang **Nhập dữ liệu**, chọn quán **Phở Ngon Bình Thạnh**. Tại mục **Import từ file**, chọn `demo-nhap.csv`, bấm **Tải lên và phân tích**. Kết quả: "Đã nhập 5 đánh giá, bỏ qua 0 dòng trùng hoặc trống." | "Dịch vụ lấy dữ liệu cần mạng, nên hệ thống có thêm đường nhập bằng file CSV hoặc Excel." |
| Ollama chậm hoặc không chạy | Nút AI quay lâu hoặc báo lỗi | Không bấm **Cập nhật gợi ý AI**. Gợi ý đã tạo ở Bước 4 được lưu trong cơ sở dữ liệu nên vẫn hiện khi Ollama tắt. | "Đây là gợi ý hệ thống đã tạo và lưu lại, nên mở trang không phải chờ AI chạy lại." |
| Điện thoại không mở được form | Quét mã không vào được trang | Bấm **Form góp ý của khách** ở thanh trên cùng của laptop, gửi cùng nội dung trên tab vừa mở. | "Mã QR chỉ là đường dẫn tới form này, em thao tác trực tiếp trên máy." |
| Báo "Gửi quá nhiều, thử lại sau 1 phút" | Đã gửi quá 5 góp ý trong 1 phút từ một địa chỉ | Bỏ qua việc gửi, chuyển sang bước 2. | "Hệ thống đang chặn gửi dồn dập để chống spam." |
| Không thấy dòng **Bất thường** | Khối **Cần làm** không có dòng này | Trước giờ demo: chạy lại Bước 2 đến Bước 7. Đang demo: mở video dự phòng. | |
| Biểu đồ 3D không hiện | Máy chiếu hoặc trình duyệt không có WebGL | Bấm **2D** ở góc biểu đồ. Hệ thống cũng tự chuyển nếu không có WebGL. | "Bản 2D cho cùng số liệu và dễ đọc từng ô hơn." |
| Máy lỗi, treo hoặc không lên hình | Không thao tác tiếp được | Mở **video dự phòng** trên máy dự phòng hoặc USB, thuyết minh theo cột "Câu nói gợi ý". | "Máy đang gặp sự cố, nhóm xin trình bày qua video quay lại đúng luồng này." |

> **Việc nhóm phải tự làm:** repo chưa có video dự phòng. Hãy quay màn hình một buổi tập trọn vẹn theo phần 2, lưu một bản trên USB và một bản trên máy thứ hai.

## 5. Câu hỏi phản biện thường gặp

Số liệu lấy từ `ml/reports/results.md`, `topic_results.md`, `anomaly_results.md` và `spam_results.md`.

**1. F1-macro 0,63 có thấp không?**
Chưa cao. PhoBERT đạt 0,6263 trên 500 review test VLSP 2018, có bộ lọc chủ đề là 0,6315, cao hơn từ điển (0,4525) và TF-IDF + Logistic Regression (0,5110). Phát hiện khía cạnh khá tốt, F1 0,9060, độ chính xác cảm xúc 0,8534. Yếu nhất là Đồ uống (0,4559) và Món ăn (0,5251).

**2. Đã đo trên review thật của quán chưa?**
Chưa có điểm F1 trên review thật. Số F1 hiện có chỉ từ VLSP 2018. Nhóm đã tách tập câu ngắn và tập review thật để tự gán nhãn, nhưng chưa có báo cáo kết quả, nên chưa thể khẳng định độ chính xác khi dùng thực tế.

**3. Dữ liệu trong demo là thật hay giả?**
Ba quán "Phở Ngon" là dữ liệu mô phỏng do `seed.py` tạo để dựng tình huống. Các câu được ghép từ những mẫu model đã đọc đúng, nên demo **không phản ánh độ chính xác thực tế**. Muốn đánh giá model thì xem số trên tập test.

**4. Model đọc sai những gì?**
Một số câu chê ngắn bị đọc sai. Ví dụ "Thịt bò dai", "Nhà vệ sinh dơ" bị đọc thành khen. Người dùng có thể sửa nhãn tay trên web, nhãn sửa được lưu để nhóm xem model hay sai ở đâu, nhưng hệ thống chưa tự huấn luyện lại.

**5. Bộ lọc chủ đề có chắc chắn không?**
Không. Trên 30 câu ngoài lề viết tay, số câu bị gán sai giảm từ 24 xuống 0. Nhưng câu ngoài lề trùng từ vẫn lọt, như "Giá điện thoại này đắt quá". Ở chiều ngược lại, 11/52 câu trong tập review thật bị coi nhầm là không nói về quán. Bộ lọc chỉ dựa trên danh sách từ.

**6. Cảnh báo bất thường có báo nhầm không?**
Có. Hệ thống báo khi tỉ lệ chê tăng từ 15 điểm trở lên, z từ 2,5 trở lên và kéo dài 2 ngày liền. Mô phỏng quán có 20 lượt nhắc mỗi tuần cho khoảng 6,2 đợt báo nhầm mỗi năm. Nếu tỉ lệ chê tăng 20 điểm, hệ thống bắt được 26,8% trong 7 ngày và 53,3% trong 14 ngày. Quán chỉ có 5 lượt mỗi tuần thì chỉ bắt được 5,8% trong 7 ngày. Đây là số mô phỏng, chưa đo trên quán thật.

**7. "Tỉ lệ chê giảm rõ" có chứng minh việc thêm nhân viên hiệu quả không?**
Không. Hệ thống chỉ so 4 tuần trước và 4 tuần sau mốc, kết luận khi đủ 28 ngày và chênh lệch có ý nghĩa thống kê ở mức 95%. Mùa vụ hay lượng khách cũng làm tỉ lệ thay đổi, nên giao diện chỉ nói tỉ lệ đổi thế nào, không nói nguyên nhân.

**8. Phát hiện spam tốt tới đâu?**
Luật trùng lặp đạt Precision 0,93, Recall 0,70, F1 0,80. Luật nội dung vô nghĩa đạt 0,89, 0,71 và 0,79. Hệ thống bỏ sót spam đảo vế câu, bỏ dấu hoặc viết lại ý, và bỏ sót chuỗi như `asdfghjkl`. Tập đo viết tay còn nhỏ. Vì vậy hệ thống chỉ gắn cờ, người quản lý quyết định có ẩn hay không.

**9. Gợi ý của AI có đáng tin không?**
Chỉ nên xem là gợi ý. Số lượt chê lấy từ dữ liệu thật, còn lời văn do Qwen2.5 3B viết nên có thể chưa chính xác. Nhóm chưa có phép đo chất lượng cho phần này, vì vậy chủ quán cần đọc lại trước khi làm theo.

**10. Lấy đánh giá Google Maps có hợp lệ và có lộ thông tin không?**
Tính năng này chỉ dùng cho mục đích học tập, muốn dùng thật phải kiểm tra điều khoản của Google. Link quán được gửi tới Apify là dịch vụ bên ngoài. Hệ thống chỉ lấy nội dung, số sao và ngày đăng, không lấy tên người viết. Phần gợi ý AI chạy trên máy nên nội dung review không gửi ra ngoài ở bước đó.
