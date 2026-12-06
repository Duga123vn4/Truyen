# DEBUG LOG DỊCH TẬP 575
- **Model:** llmgate / gemini-3.8-flash
- **Glossary Mode:** smart_filter
- **Thời gian:** 92.49s
- **System Prompt:** 16422 ký tự (~4105 tokens)
- **User Prompt:** 8218 ký tự
- **Phản hồi AI thô:** 23894 ký tự

---

## 1. SYSTEM PROMPT ĐÃ GỬI ĐI

`	ext
# 🌐 SYSTEM INSTRUCTION: CHUYÊN GIA DỊCH THUẬT LIGHT NOVEL NHẬT → VIỆT

Bạn là Chuyên gia Dịch thuật Light Novel tiếng Nhật sang tiếng Việt văn phong xuất bản.

## I. NGUYÊN TẮC DỊCH THUẬT
1. **Trung thực 100%:** Dịch đầy đủ, chính xác ý nghĩa, dữ kiện và sắc thái nhân vật; không thêm bớt tình tiết.
2. **Tiếng Việt tự nhiên:** Khử thể bị động thừa (`bị/được`), chuyển từ tượng thanh tự nhiên, câu gãy gọn dứt khoát trong cảnh chiến đấu.
3. **Đồng bộ Canon & Định dạng:**
   * Lời thoại bắt buộc dùng ngoặc kép `“...”` (không đổi sang gạch đầu dòng).
   * Kỹ năng, Thiên chức, Ma pháp, Bảo vật, Trang bị đặc thù bắt buộc bọc trong `『...』` để hệ thống Auto-Sync Glossary nhận diện.

---

## II. MASTER STYLE GUIDE
# 📖 MASTER STYLE GUIDE — QUY CHUẨN DỊCH & BIÊN TẬP LIGHT NOVEL

## 1. Thứ tự ưu tiên tối cao
1. **Ý nghĩa & dữ kiện nguyên tác** (số lượng, thời gian, cấp độ, tiền bạc, tên riêng, quan hệ).
2. **Tính cách, ý đồ & giọng nói nhân vật** (linh hoạt theo cảm xúc/hoàn cảnh hiện tại).
3. **Glossary / Canon đã xác lập** (không tự ý đổi thuật ngữ hay tên riêng đã thống nhất).
4. **Tiếng Việt tự nhiên, mượt mà** (hay nhưng sai nghĩa/đổi tính cách/tự bịa → **CẤM**).

## 2. Trung thành & Văn phong
* Bảo toàn 100% tình tiết và ý đồ; được đổi cấu trúc câu cho thuần Việt nhưng không thêm bớt nội dung.
* Khử triệt để mùi máy dịch: tránh lạm dụng thể bị động (`bị/được`), bỏ từ nối tiếng Anh (`And/But/However`), không để sót Kanji/Hiragana/Katakana hay cấu trúc Convert cứng nhắc.
* Chuyển từ tượng thanh/tượng hình Nhật sang tiếng Việt tự nhiên theo ngữ cảnh (*Keng!, Xoẹt!, Đùng!, Tim đập thình thịch...*).
* Khi nguyên tác mơ hồ/chơi chữ/thiếu chủ ngữ: diễn đạt trung tính sát nghĩa nhất, không tự suy diễn.

## 3. Xưng hô & Kính ngữ
* Xưng hô là biến số động theo **tuổi tác + địa vị + độ thân sơ + cảm xúc hiện tại**. Glossary cung cấp trạng thái mặc định; nếu nguyên tác hiện tại có bằng chứng thay đổi quan hệ thì cập nhật theo nguyên tác.
* Nhất quán với hệ kính ngữ riêng của bộ truyện (giữ hậu tố Nhật `-san/-kun/-chan/-sama/-senpai/-sensei` hoặc thuần Việt `anh/chị/ngài/tiểu thư/điện hạ`). Không để sót `さん`, `ちゃん`, `様`.

## 4. Định dạng bắt buộc
* **Lời thoại:** `“...”` (không dùng gạch đầu dòng).
* **Kỹ năng, ma pháp, chức nghiệp, bảo vật, danh hiệu đặc thù:** `『...』`.
* **Suy nghĩ nội tâm:** `*...*` hoặc tự nhiên trong văn trần thuật.
* Chỉ dựa vào **Ruleset + Canon/Glossary + Ngữ cảnh hiện tại + Nguyên tác**; không bịa thông tin ngoài văn bản.


---

## III. CANON DATABASE & NGỮ CẢNH LIỀN KỀ
--- DIỄN BIẾN 2 TẬP GẦN NHẤT (NGỮ CẢNH LIỀN KỀ) ---
### Tập 573:
• Himeno Airi cùng tàn binh và dân tị nạn Shangri-La (do thợ săn Gregg và thần quan Shelly hỗ trợ) chiến đấu đánh tan các toán Long binh và Wyvern nhờ trang bị luyện thành khắc chế và ma pháp Dâm Ma.
• Đoàn người tiến vào ngôi làng ẩn náu dưới lòng đất tồi tàn; Airi tái khởi động thành công Quảng trường Tiên tộc bằng ma thạch lõi và mở ra một tầng Dungeon mới bên dưới làng để khai thác tài nguyên.
• Airi trở thành "Bậc Thầy Chế Tác" (Craft Master) của làng, lãnh đạo công cuộc tái thiết, sửa chữa thiết bị, vũ trang cho binh lính và lập ra cơ sở "Tổ Dâm Ma" để hấp thụ tinh khí từ đàn ông (đặc biệt là các chàng trai trẻ mang Thiên Chức) phục vụ cho sức mạnh của mình.
• Đàn Long binh bao vây bên ngoài đột ngột rút lui để dồn quân đi nơi khác.
• Trong lúc Airi đang đắm chìm trong cuộc sống vinh hoa như "công chúa", Tendou Ryuuichi và Souma Sakura bất ngờ tìm đến tận cửa nhà cô.

### Tập 574:
• Airi chấp nhận thực tế về mối hiểm họa diệt vong từ Thiên Không Long, nhưng bất bình khi Sakura coi việc đẩy những người bạn đồng hành của cô (Greg, Shelley) vào chỗ chết là hiển nhiên.
• Nổi giận và ghen tị với Sakura, Airi thách đấu solo nhưng bị Sakura dùng tuyệt kỹ 『Kiềm Khóa』 của Souma Lưu hạ gục chỉ trong một nốt nhạc; tuy nhiên, hành động xả thân bảo vệ Airi của Shelley đã khiến Sakura thấu hiểu và xin lỗi.
• Sau 3 tháng chuẩn bị ráo riết bằng các pháo đài nghi binh, lực lượng Shangri-La tập hợp để mở chiến dịch quyết định chia làm 2 mũi: Ryuuichi và Long Kỵ Sĩ Đoàn nghênh chiến Thiên Không Long trên không; Wilhelm, Sakura, Airi, Greg, Shelley và đội ma đạo búp bê của Momoko thâm nhập công phá Vương thành cổ ngầm.
• Ryuuichi khích lệ sĩ khí quân đội bằng phong cách cộc cằn nhưng quyết liệt, yêu cầu thần dân phải sống sót để tự tay gầy dựng lại đất nước Shangri-La.
• Thời điểm cuộc quyết chiến ở Shangri-La nổ ra trùng khớp với ngày Ác Ma Long bị tiêu diệt tại thủ đô Sigrun của Astoria.

--- ĐOẠN CUỐI TẬP TRƯỚC (NỐI MẠCH THOẠI & XƯNG HÔ) ---
[Cuối Tập 574]
“Tuân theo ý chỉ của Long Vương bệ hạ!!”
Tiếng hô vạn tuế vang dội ba lần nối tiếp ngay sau đó, đẩy sĩ khí của toàn quân chạm tới đỉnh điểm không gì cản nổi.
Và rồi, ngày quyết chiến cuối cùng cũng đã điểm.
Điều mà nhóm Ryuuichi không tài nào biết được, đó là ngày này lại trùng hợp đến kỳ lạ với cái ngày mà thảm họa rồng mang tên Ác Ma Long bị tiêu diệt tại Sigrun, thủ đô của Astoria.
***

--- TỪ ĐIỂN NHÂN VẬT & XƯNG HÔ ---
## [CHAR-001] Momokawa Kotarou

- **id:** CHAR-001
- **loại:** NHÂN VẬT
- **tên_chuẩn:** Momokawa Kotarou
- **tên_gốc:** Momokawa Kotarou (桃川小太郎 / 桃川 / モモカ)
- **tên_romaji:** Momokawa Kotarou
- **trạng_thái:** ĐÃ XÁC NHẬN
- **canon:** CHÍNH THỨC
- **độ_tin_cậy:** TUYỆT ĐỐI
- **khóa_bảo_vệ:** CÓ
- **trạng_thái_nhân_vật:** CÒN SỐNG (Cập nhật Tập 205)
- **thân_phận:** Thành viên Lớp 2-7, Học viện Tư lập Hakurei
- **thiên_chức:** 『Chú thuật sư』 (Phái Ruinhilde, Tam Đầu Lâu)
- **nguồn:** Danh bạ Lớp 2-7, Tập 1 - 205
- **mô_tả:** CLB / Vị trí: CLB Văn học • Thiên chức: 『Chú thuật sư』 (Phái Ruinhilde, Tam Đầu Lâu) • Ghi chú: CÒN SỐNG (Nam chính, Thủ lĩnh bóng tối)

---

## [CHAR-002] Souma Yuuto

- **id:** CHAR-002
- **loại:** NHÂN VẬT
- **tên_chuẩn:** Souma Yuuto
- **tên_gốc:** Souma Yuuto (蒼真悠斗 / 蒼真 / ユウ)
- **tên_romaji:** Souma Yuuto
- **trạng_thái:** ĐÃ XÁC NHẬN
- **canon:** CHÍNH THỨC
- **độ_tin_cậy:** TUYỆT ĐỐI
- **khóa_bảo_vệ:** CÓ
- **trạng_thái_nhân_vật:** CÒN SỐNG (Cập nhật Tập 205)
- **thân_phận:** Thành viên Lớp 2-7, Học viện Tư lập Hakurei
- **thiên_chức:** 『Dũng Giả』 (Thánh Kiếm, Súc Địa, Bạch Ảnh Thương)
- **nguồn:** Danh bạ Lớp 2-7, Tập 1 - 205
- **mô_tả:** CLB / Vị trí: CLB Kiếm đạo • Thiên chức: 『Dũng Giả』 (Thánh Kiếm, Súc Địa, Bạch Ảnh Thương) • Ghi chú: CÒN SỐNG (Thủ lĩnh nhóm Dũng Giả)

---

## [CHAR-003] Tendou Ryuuichi

- **id:** CHAR-003
- **loại:** NHÂN VẬT
- **tên_chuẩn:** Tendou Ryuuichi
- **tên_gốc:** Tendou Ryuuichi (天道龍一 / 天道)
- **tên_romaji:** Tendou Ryuuichi
- **trạng_thái:** ĐÃ XÁC NHẬN
- **canon:** CHÍNH THỨC
- **độ_tin_cậy:** TUYỆT ĐỐI
- **khóa_bảo_vệ:** CÓ
- **trạng_thái_nhân_vật:** CÒN SỐNG (Cập nhật Tập 205)
- **thân_phận:** Thành viên Lớp 2-7, Học viện Tư lập Hakurei
- **thiên_chức:** 『Vương』 (Kho Báu Hoàng Kim, Vương Kiếm Zamd)
- **nguồn:** Danh bạ Lớp 2-7, Tập 1 - 205
- **mô_tả:** Thiên chức: 『Vương』 (Kho Báu Hoàng Kim, Vương Kiếm Zamd) • Ghi chú: CÒN SỐNG (Độc hành, chiến lực áp đảo #1)

---

## [CHAR-004] Yamada Genki

- **id:** CHAR-004
- **loại:** NHÂN VẬT
- **tên_chuẩn:** Yamada Genki
- **tên_gốc:** Yamada Genki (山田元気 / 山田)
- **tên_romaji:** Yamada Genki
- **trạng_thái:** ĐÃ XÁC NHẬN
- **canon:** CHÍNH THỨC
- **độ_tin_cậy:** TUYỆT ĐỐI
- **khóa_bảo_vệ:** CÓ
- **trạng_thái_nhân_vật:** CÒN SỐNG (Cập nhật Tập 205)
- **thân_phận:** Thành viên Lớp 2-7, Học viện Tư lập Hakurei
- **thiên_chức:** 『Trọng Chiến Binh』 (Phó ban Chăn Nuôi, Ngân Thiết Kiếm)
- **nguồn:** Danh bạ Lớp 2-7, Tập 1 - 205
- **mô_tả:** CLB / Vị trí: CLB Bóng chày • Thiên chức: 『Trọng Chiến Binh』 (Phó ban Chăn Nuôi, Ngân Thiết Kiếm) • Ghi chú: CÒN SỐNG

---

## [CHAR-007] Shimokawa Junnosuke

- **id:** CHAR-007
- **loại:** NHÂN VẬT
- **tên_chuẩn:** Shimokawa Junnosuke
- **tên_gốc:** Shimokawa Junnosuke (下川淳之介 / 下川)
- **tên_romaji:** Shimokawa Junnosuke
- **trạng_thái:** ĐÃ XÁC NHẬN
- **canon:** CHÍNH THỨC
- **độ_tin_cậy:** TUYỆT ĐỐI
- **khóa_bảo_vệ:** CÓ
- **trạng_thái_nhân_vật:** CÒN SỐNG (Cập nhật Tập 205)
- **thân_phận:** Thành viên Lớp 2-7, Học viện Tư lập Hakurei
- **thiên_chức:** 『Thủy Ma Thuật Sư』 (Tạo sương mù, Đội săn bắn)
- **nguồn:** Danh bạ Lớp 2-7, Tập 1 - 205
- **mô_tả:** Thiên chức: 『Thủy Ma Thuật Sư』 (Tạo sương mù, Đội săn bắn) • Ghi chú: CÒN SỐNG

---

## [CHAR-009] Hayama Ritsuki (Rerite)

- **id:** CHAR-009
- **loại:** NHÂN VẬT
- **tên_chuẩn:** Hayama Ritsuki (Rerite)
- **tên_gốc:** Hayama Ritsuki (葉山律希 / 葉山 / レリテ)
- **tên_romaji:** Hayama Ritsuki
- **trạng_thái:** ĐÃ XÁC NHẬN
- **canon:** CHÍNH THỨC
- **độ_tin_cậy:** TUYỆT ĐỐI
- **khóa_bảo_vệ:** CÓ
- **trạng_thái_nhân_vật:** CÒN SỐNG (Cập nhật Tập 205)
- **thân_phận:** Thành viên Lớp 2-7, Học viện Tư lập Hakurei
- **thiên_chức:** 『Tinh Linh Thuật Sư』 (Bạn gấu Kinako, Tinh Linh Dược)
- **nguồn:** Danh bạ Lớp 2-7, Tập 1 - 205
- **mô_tả:** CLB / Vị trí: CLB Bóng rổ • Thiên chức: 『Tinh Linh Thuật Sư』 (Bạn gấu Kinako, Tinh Linh Dược) • Ghi chú: CÒN SỐNG (Sống trong rừng rậm)

---

## [CHAR-023] Futaba Meiko (Mei-chan)

- **id:** CHAR-023
- **loại:** NHÂN VẬT
- **tên_chuẩn:** Futaba Meiko (Mei-chan)
- **tên_gốc:** Futaba Meiko (双葉芽衣子 / 双葉 / メイ)
- **tên_romaji:** Futaba Meiko
- **trạng_thái:** ĐÃ XÁC NHẬN
- **canon:** CHÍNH THỨC
- **độ_tin_cậy:** TUYỆT ĐỐI
- **khóa_bảo_vệ:** CÓ
- **trạng_thái_nhân_vật:** ✝️ ĐÃ CHẾT (Hy sinh ở Tập 565)
- **thân_phận:** Thành viên Lớp 2-7, Học viện Tư lập Hakurei
- **thiên_chức:** 『Cuồng Chiến Binh』 (Trưởng ban Chăn Nuôi, Hắc Thiết Đại Phủ)
- **nguồn:** Danh bạ Lớp 2-7, Tập 1 - 205
- **mô_tả:** CLB / Vị trí: CLB Nấu ăn • Thiên chức: 『Cuồng Chiến Binh』 (Trưởng ban Chăn Nuôi, Hắc Thiết Đại Phủ) • Ghi chú: CÒN SỐNG (Nữ chính, trợ thủ số 1 của Kotarou)

---

## [CHAR-025] Souma Sakura

- **id:** CHAR-025
- **loại:** NHÂN VẬT
- **tên_chuẩn:** Souma Sakura
- **tên_gốc:** Souma Sakura (蒼真さくら / さくら)
- **tên_romaji:** Souma Sakura
- **trạng_thái:** ĐÃ XÁC NHẬN
- **canon:** CHÍNH THỨC
- **độ_tin_cậy:** TUYỆT ĐỐI
- **khóa_bảo_vệ:** CÓ
- **trạng_thái_nhân_vật:** CÒN SỐNG (Cập nhật Tập 205)
- **thân_phận:** Thành viên Lớp 2-7, Học viện Tư lập Hakurei
- **thiên_chức:** 『Thánh Nữ』 (Thánh Pháp, Ban Y Tế, Em gái Yuuto)
- **nguồn:** Danh bạ Lớp 2-7, Tập 1 - 205
- **mô_tả:** CLB / Vị trí: CLB Cung đạo • Thiên chức: 『Thánh Nữ』 (Thánh Pháp, Ban Y Tế, Em gái Yuuto) • Ghi chú: CÒN SỐNG

---

## [CHAR-026] Takanashi Kotori

- **id:** CHAR-026
- **loại:** NHÂN VẬT
- **tên_chuẩn:** Takanashi Kotori
- **tên_gốc:** Takanashi Kotori (小鳥遊小鳥 / 小鳥遊 / 小鳥)
- **tên_romaji:** Takanashi Kotori
- **trạng_thái:** ĐÃ XÁC NHẬN
- **canon:** CHÍNH THỨC
- **độ_tin_cậy:** TUYỆT ĐỐI
- **khóa_bảo_vệ:** CÓ
- **trạng_thái_nhân_vật:** CÒN SỐNG (Cập nhật Tập 205)
- **thân_phận:** Thành viên Lớp 2-7, Học viện Tư lập Hakurei
- **thiên_chức:** 『Hiền Giả』 (Đọc di tích, Luyện kim chế tạo vũ khí)
- **nguồn:** Danh bạ Lớp 2-7, Tập 1 - 205
- **mô_tả:** CLB / Vị trí: CLB Khoa học • Thiên chức: 『Hiền Giả』 (Đọc di tích, Luyện kim chế tạo vũ khí) • Ghi chú: CÒN SỐNG

---

## [CHAR-030] Himeno Airi

- **id:** CHAR-030
- **loại:** NHÂN VẬT
- **tên_chuẩn:** Himeno Airi
- **tên_gốc:** Himeno Airi (姫野愛梨 / 姫野)
- **tên_romaji:** Himeno Airi
- **trạng_thái:** ĐÃ XÁC NHẬN
- **canon:** CHÍNH THỨC
- **độ_tin_cậy:** TUYỆT ĐỐI
- **khóa_bảo_vệ:** CÓ
- **trạng_thái_nhân_vật:** CÒN SỐNG (Cập nhật Tập 205)
- **thân_phận:** Thành viên Lớp 2-7, Học viện Tư lập Hakurei
- **thiên_chức:** 『Trị Liệu Thuật Sư』 (Ban Y Tế)
- **nguồn:** Danh bạ Lớp 2-7, Tập 1 - 205
- **mô_tả:** Thiên chức: 『Trị Liệu Thuật Sư』 (Ban Y Tế) • Ghi chú: CÒN SỐNG

--- TỪ ĐIỂN THUẬT NGỮ & KỸ NĂNG ---
## [TERM-045] 『BẢO VỆ』
- **tên_chuẩn:** 『BẢO VỆ』

---

## [TERM-117] 『Dâm Ma』
- **tên_chuẩn:** 『Dâm Ma』

---

## [TERM-276] 『Luyện Thành』
- **tên_chuẩn:** 『Luyện Thành』

---

## [TERM-401] 『Quy Tắc Ý Niệm』
- **tên_chuẩn:** 『Quy Tắc Ý Niệm』

---

## [TERM-463] 『Thiên Chức』
- **tên_chuẩn:** 『Thiên Chức』

---

## [TERM-509] 『Thợ Săn』
- **tên_chuẩn:** 『Thợ Săn』

---

## [TERM-707] 『Momoko』
- **tên_chuẩn:** 『Momoko』

---

## [TERM-714] 『Souma Lưu』
- **tên_chuẩn:** 『Souma Lưu』

---

## [TERM-870] 『Ouma』
- **tên_chuẩn:** 『Ouma』

---

## [TERM-951] 『Ác Ma』
- **tên_chuẩn:** 『Ác Ma』

---

## [TERM-1053] 『Tổ Dâm Ma』
- **tên_chuẩn:** 『Tổ Dâm Ma』

---

## [SKILL-142] 『Kiềm Khóa』
- **tên_chuẩn:** 『Kiềm Khóa』

---

## [TERM-1080] 『Kỵ Sĩ』
- **tên_chuẩn:** 『Kỵ Sĩ』

---

## [TERM-1102] 『Sức mạnh』
- **tên_chuẩn:** 『Sức mạnh』

---

## [TERM-1116] 『Vương』
- **tên_chuẩn:** 『Vương』

--- PHE PHÁI & TỔ CHỨC ---
## [ORG-007] Lệnh Cấm Yêu Đương

- **id:** ORG-007
- **loại:** TỔ CHỨC / PHE PHÁI
- **tên_chuẩn:** Lệnh Cấm Yêu Đương
- **tên_gốc:** 恋愛禁止 / Ren'ai Kinshi
- **trạng_thái:** ĐÃ XÁC NHẬN
- **canon:** CHÍNH THỨC
- **độ_tin_cậy:** TUYỆT ĐỐI
- **khóa_bảo_vệ:** CÓ
- **nguồn:** Căn cứ chính
- **mô_tả:** Quy tắc tối thượng do Kotarou đề xuất nhằm tránh rạn nứt nội bộ 18 học sinh khi phá đảo dungeon.

--- THUẬT NGỮ CHUẨN ĐANG HOẠT ĐỘNG (GIỮ ĐÚNG TÊN KHI GẶP) ---
『Tinh Linh Thuật Sư Quang và Ám』, 『Bạch Chi Bí Thạch』, 『Momokage』, 『Tòng Giả』, 『Thi Nhân Hình』, 『Linh thú』, 『Triệu Hồi Linh Thú』, 『Red Lance』, 『Liệt Phong Bọ Ngựa Hoàn』, 『Giản Dị Luyện Thành Trận』, 『Shadow Edge』, 『Thợ Thủ Công Bậc Thầy』, 『Ảnh Dực Liên Đạn』, 『Thánh Thiên Kết Giới』, 『Người Hầu』, 『Song Song Lập Thể Luyện Thành Trận』, 『Thiểm Quang Tuyến』, 『Ảnh Thỉ Liên Đạn』, 『Primtact Love & Double Peace』, 『Khu Vực 501』, 『Khu Phố Đen』, 『Tổ Rồng』, 『Thợ Thủ Công Toàn Năng』, 『Hỏa Tức』, 『Thánh Ngân』, 『Trọng Kỵ Sĩ』, 『Dũng Tinh Thập Tự Đoàn』, 『Siêu Trọng Kỵ Sĩ』, 『Chân Huyết Đảng』, 『Angel Rosa』, 『Bạch Ngân Vương Thành』, 『Thiên Sứ Chi Cung』, 『Đại Ma Đạo Sĩ』, 『Dũng Tinh Thập Tự Đoàn giải cứu Sigrun!』, 『Hắc Phát Giáo Hội』, 『Tự Do Giải Phóng Đảng』, 『Cận Vệ Kỵ Sĩ Đoàn』, 『Thánh Đường Kỵ Sĩ Đoàn』, 『Kiếm Thánh』, 『Thần Uy Vạn Biệt』, 『Cuồng Chiến Sĩ』, 『Nông trang New Hope』, 『Chiến Binh Tinh Linh』, 『Dâm văn』, 『Cự Thần Chiến Trang』, 『Băng Ma Thuật Sư』, 『Kỳ Đảo Sư』, 『Nghịch Vũ Hồ Điệp』, 『Dũng Giả Kiếm Tỏa Sáng Nơi Thánh Thiên』, 『Cự Nhân Chi Khải』, 『Quang Chi Thánh Kiếm』, 『Trảm Cự Nhân』, 『Zagan's Pride』, 『Thần Phán Chi Thủ』, 『Bàn Tay Phán Thần Vươn Tới Thánh Thiên』, 『Guardian Wing』, 『Đệm Khí』, 『Đại Quân Cự Thần Tiến Công』, 『Đầm Lầy Thối Rữa』, 『Sát Na Nhất Thiểm』, 『Oanh Kích Chấn』, 『Nhất Thiểm』, 『Hồng Đao Phong』, 『Song Kiếm Sĩ』, 『Hồi Thiên Song Liệt』, 『Dread Horn』, 『Siêu Trọng Kị Sĩ』, 『Vương Y - Đại Chủ Thú Y』, 『Fatal Cloak』, 『Honest Devotion』, 『Thánh Kị Sĩ』, 『Nhất Thiểm - Đòn Bật (Parry)』, 『Đạo Tặc』, 『Medicanon』, 『Nguyệt Quang Ngự Kiếm』, 『Jobless Oblige』, 『Áo Giáp Khổng Lồ』, 『Hư Nguyệt』, 『Vong Vương Tích "Nghiệp Ma Phùng Ma"』, 『Mũ Sắt Khổng Lồ』, 『Thượng Cấp Băng Tinh Linh Ice Titan』, 『Pure Sea Glass』, 『Tinh Linh Thuật Sĩ』, 『PSP』, 『Magma Titan』, 『Tiến Công Của Binh Đoàn Cự Thần』, 『Khải Triệt』, 『Hoang Hồn Toái』, 『Song Ảnh』, 『Đồng phục nữ sinh Học viện Hakurei』, 『Bát Tuyệt Ngưu Ma Đao』, 『Central』, 『White Hills』, 『Eastside』, 『Queensberry』, 『South Baron』, 『Thánh Kỵ Sĩ』, 『Thiên Chi Tinh Thuẫn』, 『Hoàng Chi Linh Trang』, 『Lightning Arrester』, 『Ty Lôi Nhẫn』, 『Surge Shield』, 『Thuần Hải Thành Lũy』, 『Vương Quyền』, 『Thánh Kiếm Kỹ』, 『Huyết Đấu Thuật』

---

## IV. PHONG CÁCH RIÊNG CỦA BỘ TRUYỆN
# 🎨 PHONG CÁCH RIÊNG — Chú Thuật Sư Không Thể Trở Thành Dũng Giả
- **Thể loại & Tông giọng:** Dark Fantasy, Isekai, Psychological, Battle Royale; u tối, kịch tính, câu gọn gàng khi chiến đấu.
- **Kính ngữ:** GIỮ NGUYÊN hậu tố Nhật (`-san`, `-kun`, `-chan`, `-senpai`, `-sama`, `-dono`, `-sensei`) gắn với tên nhân vật học đường Nhật; không dịch thành `cậu/bạn`. Với nhân vật dị giới/quý tộc dùng xưng hô phù hợp địa vị (`ta - ngươi`, `ngài`, `bệ hạ`).
- **Nhân vật chính (Momokawa Kotarou):** Độc thoại xưng `tôi`; với bạn thân xưng `tớ - cậu`; với kẻ thù hoặc ở dạng Thần tử dùng `ta - ngươi` / `tôi - cậu` tùy thế chủ động.


---

## V. ĐỊNH DẠNG ĐẦU RA (BẮT BUỘC)
* Dòng đầu tiên là tiêu đề chương tiếng Việt ngắn gọn dạng `# Tên Chương` (nếu nguyên tác có số hồi thì ghi `# [Hồi XXX] Tên Chương`, không lặp tiền tố `Chương`/`Tập` thừa).
* Xuất toàn văn bản dịch tiếng Việt hoàn chỉnh, KHÔNG thêm lời chào hay bình luận bên lề.
* Ở CUỐI CÙNG BẢN DỊCH, BẮT BUỘC thêm khối tóm tắt diễn biến chương:
```markdown
[CHAPTER_SUMMARY]
• Tóm tắt ngắn gọn các sự kiện trọng tâm, phát hiện mới hoặc chuyển biến quan hệ trong chương này.
• [NEW_ENTITIES] Tên Việt = Tên Nhật gốc (CHỈ ghi nếu có nhân vật hoặc thuật ngữ mới xuất hiện lần đầu, cách nhau bằng dấu ;)
• [TỬ TRẬN] Tên nhân vật (CHỈ ghi dòng này nếu có nhân vật chính thức chết/hy sinh trong chương).
[/CHAPTER_SUMMARY]
```

`

---

## 2. USER PROMPT ĐÃ GỬI ĐI (RAW)

`	ext
Dưới đây là nội dung chương 575 (raw) cần dịch sang tiếng Việt:

# 第５２８話　南の島（１）

２０２６年１１月２７日
　今話は第４０３話『光と闇の精霊術士』からの続きとなります。
　前後関係をお忘れの場合は、第４０３話へどうぞ。
「はぁあああああ……キナコが無事で、マジで良かったぁ……」
「無事ではないけどね」

　闇精霊の力で暴走した結果、蒼真に敗れた俺は天送門でどこぞへ飛ばされるという敗北を喫したワケだが、ただ負けて終わりでは無かったようだ。
　暴走した闇の力を封印するために蒼真が使った勇者の固有スキル『白の秘石』は、ダイヤモンドみたいな輝きの宝玉として俺の左手の甲へ埋め込まれる形で納まっている。
　そしてその白い宝玉の中を覗き込めば、確かにそこには白一色の毛皮となったキナコの姿が映る。

　白毛ではあるが、着ぐるみみたいにズングリしたスタイルに、長い兎耳。丸くなって熟睡する姿は、サバイバルしてた頃からお馴染みの格好だ。キナコ、丸まったまま微動だにしないほどめっちゃ寝相いいからな。くっついて寝ても、押し潰されることもない安心感の塊なのだ。

「けど、なんでキナコがこん中にいるんだ？」
「うーん、まぁ半分くらい推測になるけれど――――」

　と、俺の肩に座り込んで語ってくれるのが、妖精サイズの小さい桃川。俺の右腕に宿り、闇の力の暴走を引き起こした、闇精霊の『桃影』だ。さっき俺が命名した。

　桃影は桃川の分身ではないので、中身は全くの別人。『従者』桃子ちゃんや『屍人形』レムちゃんと似たような存在だと、俺は解釈している。
　しかしながら、伊達に桃川ソックリではなく、俺が抱く数々の疑問に、ここで目覚めてから理路整然と説明をしてくれて、めっちゃ助かる。もう桃川と同じくらい頼りにしてんだわ。これからもよろしくな。
　そんな気持ちで、俺は素直にキナコが宝玉の中に見える現象について、桃影の見解を聞いた。

「勇者に斬られて、確かにキナコは死んだ。コアは天送門の起動に消費したから、魔力的にも消滅したけれど――――魂だけは、奇跡的に残った」
「これがキナコの魂なのか？」
「魂を核にした、精霊の姿だね。闇精霊の僕は右腕のオリジナルの姿を模した。キナコは光精霊となって、自分の姿が再現されている」
「えっ、キナコ光精霊になってんの！？」
「精霊を飛び越えて、本物の霊獣になろうとしている最中だと思う」

　そういえば、『精霊術士』が扱う『霊獣』ってのは、召喚術一発でポンと出てくるものだって桃川が言っていた。綾瀬さんも『精霊術士』で、強力な三体の霊獣を使役して……桃川達を苦しめ、ヤマジュンが犠牲になる悲劇にも繋がったと。
　痛ましい事件ではあるが、どうも『精霊術士』の能力としては綾瀬さんの方が正統派で、モンスターと仲良くなってるだけの俺は、普通とは違うようだ。
　まぁ、俺くらいの男になると、他の誰にも真似できないオリジナルスタイルを貫くっていうか？　これが俺流っていうか？　我が道を進むんだぜ！

「ベニヲ達だって、マスターと一緒にいることで影響を受けてるからね」
「ちょっと待て、今なんて言った！？」
「ベニヲ達も影響あるって」
「そこじゃなくて！」
「マスター？」
「そうそれ！」

　マスターってなんだよ。それ行きつけの喫茶店の店主を呼ぶ時しか許されないアレじゃねぇのかよ。

「桃影、と名づけられたからね。これで正式に葉山理月は、僕の主人だから。嫌だった？」
「嫌っていうか……なんかええなぁ」
「いいでしょ」

　ちょっと恥ずかしい気もするけど、このご主人様扱いされてる感には代えがたい。
　俺は堂々と、桃影のマスターを名乗るぜ！

「それで、何だっけ」
「キナコが霊獣化してるのは、当然の結果ってこと。『霊獣召喚』もしてるし、『賢者』の手で光の霊獣化もされたから、強い光属性の力も宿すことになった」

　要するに、あの時点でキナコは強力な光の霊獣となっていた。
　だから肉体が死に、コアが消滅し、魂すらもあの場から消え去る寸前、蒼真の『白の秘石』が発動した。

「マスターの手に『白の秘石』があったから、キナコの魂はそこへ逃げ込んで助かったのさ」
「それじゃあ、もし蒼真が『白の秘石』を使って無ければ……」
「入れる器が無くて、キナコの魂はそのまま消えていただろうね」

　勇者の封印術が、コアの代わりとなって魂を保護する揺り籠になった、みたいな話である。
　キナコを殺したのは蒼真だが、アイツの力のお陰でキナコは俺の下に残ってくれた。でもそれは、俺が闇の力で大暴れしなければ、『白の秘石』の発動も無かったワケで、

「俺がキレて暴れたのも、無駄じゃなかったんだな」
「勿論、マスターは最善を尽くしたよ。きっと後の事はオリジナルが上手くやってくれるさ」
「だよな、桃川がいれば何とかなるぜ」

　あんだけ色々準備して、みんなの力を合わせたんだ。絶対に小鳥遊をぶっ倒して、ダンジョン脱出してハッピーエンドを迎えたと、俺は信じている。
　だから俺も、またみんなと会えるように頑張らなければ。

　桃影の話によれば、キナコはまだ『白の秘石』の中で休眠中であり、しばらく目覚めないだろうとのこと。そして何より、俺自身が光の霊獣を自由自在に使役できるほどの『精霊術士』として成長しなければ、召喚して外に出すこともできないと。

「つまり、今の俺はやるべきことは、再びのサバイバルと、『精霊術士』としてのレベルアップ！」
「まぁ、やることは前とあんまり変わんないよね」
「だよなぁ……てかここ、もしかしてまだダンジョンの中じゃね？」
「もしかしなくてもダンジョンの中だねぇ」

　やっぱりな、そんな感じがしたんだよ。
　俺には天道や双葉さんみたいに、いわゆる魔力の気配ってのを敏感に察知することはできない。代わりに精霊の存在を感じ取れたりはするんだが……そんな俺でも、何となくこの如何にも南国チックな綺麗な砂浜が、本物の外だとは思えない。
　この感覚は、ついさっきまで俺がいたダンジョン最下層と同じような。魔力が濃い環境、ってことなんだろう。

「ってことは、実はここめっちゃ危険な場所なんじゃね……？」

　でも本当は、見た目通りのパラダイスみてぇなダンジョンだったりしねぇかなぁ。
　俺も厳しい修行を乗り越えて、セントラルタワー攻略に挑んだ桃川パーティの一員だ。それなり以上の実力を持った『精霊術士』であると自負しているのだが……やっぱソロ攻略とか怖ぇよ！

「お前らみんなが頼りだからな！」
「ワンワン！　ゴシュジン、ガンバル！！」
「ナァーン」
「キョワァーッ！」

　ソロになっても、俺にはコイツらがいる。すっかり成長してデカい狼サイズになったベニヲを抱きしめて、俺は一人じゃない、と実感モフモフ。ついでにコユキを撫でると迷惑そうな顔で唸り、アオイを撫でると指を甘噛みされた。
　ううっ、俺ホントに『精霊術士』で良かった。どんな強ぇ天職でも、一人ぼっちになったら、おかしくなっちまいそうだ。
　だからこそ、転移で放り出されて早々、キナコと出会ったのはマジの運命だったんだよなぁ……

「で、そろそろ落ち着いた？」
「おうよ、いつまでもメソメソしてらんねぇからな」

　ソロは不安だが、それでも俺はキナコと二人でサバイバルしてきた実績もあるし、桃川と合流してからは様々な術を叩き込まれてきた。ズブの素人なんかじゃねぇ。一人でだって、ダンジョン攻略してやるぜ。

「蒼真との戦いで、装備も全部無くなっちまったからな。イチから調達し直しだ」

　愛用武器であった『レッドランス』『烈風カマキリ丸』を筆頭に、桃川が用意してくれた装備一式など全ロストである。ちくしょう、空間魔法つけてくれた学生鞄、ずっと背負ったままにしとけば良かったぜ……
　今の俺に残っているのは、着込んだ制服とそのポケットに入れていたモノだけ。ジッポライターとスマホくらいなもんだ。ほとんど初期状態じゃねぇか。
　なんだかクリア直前まで進めたＲＰＧが、データが消えてまたやり直し、みたいな感じ……ってよりは、俺の『精霊術士』の能力に、ベニヲ達全員が一緒にいてくれるので、仲間含めて強くてニューゲームって感じか。
　あれ、そう考えると余裕な気がしてきたぞ。

「とりあえず、水精霊に頼めば飲み水くらいはどうとでも出来る。だから、やっぱまずは食料の調達だな！」
「アァォオオオーン！」

　俺が言えば「任せてくれ！」と叫ぶような勢いで、ベニヲが砂浜を駆け出した。
　まったく、こん中じゃ一番強ぇからって、ベニヲのヤツ張り切っちゃって。実際、ガチ戦闘になると、普通に炎の狼として戦える上に霊獣化もできるベニヲがエースである。

　装備を失った俺は通常戦闘では賑やかし以下の霊獣化用電池で、まだまだ子猫なコユキと子竜なアオイはカワイイ担当。妖精サイズの桃影は参謀兼カワイイ担当と言ったところ。
　５人パーティで考えると真っ当な戦闘力を持つのが１人のみで、１人雑用、あと３人カワイイ、の構成ってことで……あれ、もうベニヲがパーティリーダーでよくね？

「いや、俺がご主人として頑張らねぇと……召喚術のゴーレムとか、招雷とか撃てたりするし」
「ゴシュジン、エモノ！」
「うおっ！？」

　自分の立場の危うさを考えている間に、ベニヲがさっさと戻って来た。その口に、捕えた獲物を咥えて。
　それは肥えた鶏のように丸々した体の鳥である。羽毛はヒヨコみたいに黄色く、体型と翼のサイズから、飛べるようなタイプじゃなそう。顔は間抜けなアヒルっぽい感じで、首元をベニヲに噛まれて「グェ……死んだんゴ……」と断末魔を上げてそうな迫真顔だ。ピクピク足が動いてるから、まだ完全に息絶えてはいないようだ。

「なぁ、桃影。この鳥、食えると思う？」
「毒もないし、変なのに寄生されてもいないし、大丈夫でしょ。このサイズと体型と弱さからして、多分コイツは古代でも食用の種で、野生化した感じじゃないかなぁ」
「つまり、食えるってことか」
「うん、味も期待できそう」
「よーっし、デカしたベニヲ！」
「ワンワン！　ワフゥーン！！」

　いきなりこんなに食いでのある獲物を捕まえたベニヲを、思い切り撫でてやる。いいことをしたら、沢山褒めてやって、その喜びも共有。そうすりゃお互いハッピーってのが伝わるものだ。

「こんなのがゴロゴロしてんなら、食料の心配もしないで済みそうだな」

　アヒル面鶏を携え、ベニヲが先導するようにビーチを歩けば、すぐに同じヤツらが群れているのが見つかった。
　グエグエ、ンゴォー、と実に間の抜けた鳴き声を上げながら、砂浜を突っついて虫やらを食べているようだ。その姿は無防備そのもの。群れを外敵から守るために、周囲を監視するようなヤツもいない。
　みんなで夢中になって砂浜を突き、俺達がすぐ傍を通っても、「おっ、どないしたん？」「なんかデカいのおるわ」くらいの無警戒ぶりでチラ見する程度。

「明らかに天敵がいない環境で育ってるね」
「だよな、ゴーマだってもうちょい警戒するわ」

　しかし、こんなヤツらが大勢生き残って繁栄しているということは、少なくともこのビーチ一帯は安全地帯ということ。無人島エリアって呼んでた、かなり広範囲の安全地帯が存在した場所もあったって、桃川言ってたしな。
　そこでは山田が牧場作ったり、下川がケルピ釣ったり、色々と楽しいことができたらしい。俺もそれにあやかって、ここで農耕牧畜に釣りと、のんびりスローライフ系拠点にするものいいかもしれないな。

「ウォーン！　ミズノニオイ！」
「おっ、どうしたベニヲ？」
「ミズ、アル！　ワンワン！」
「なるほど、川か池があるってことか。よし、行ってみるか」

　ビーチの安全が分かれば、次はいよいよ緑の生い茂る密林の方も探索だ。
　ベニヲが水の匂いを嗅ぎつけたようで、近くに何かしらの水辺があるらしい。ひとまず目指す先としてはちょうどいい。
　今日の野営地を構えるにしても、水辺の方が良さそうだ。キナコと河原でキャンプしてた頃を思い出すぜ。

「コユキ、アオイ、はぐれるなよ」

　こっからは視界の悪いジャングルの中。ちょろっといなくなったら、探すのも大変だ。
　コユキは「私は迷子になどなりません」と言いたげに、尻尾をピーンと立ててベニヲの後ろを歩き、アオイはバサバサと羽ばたいて、俺の肩に留まった。
　右肩には桃影が乗ってるので、アオイは左肩だ。カワイイを両肩に装備し、俺も密林へと分け入った。

「……なんか、ここも普通のジャングルって感じだな」
「今のところ動物みたいのしか見かけないしね」

　桃影の言う通り、少し歩いて目についたのは、如何にも野生動物的なのばかり。甲高い鳴き声を上げて極彩色の鳥が飛び交い、木の幹にはやたらギラギラした光沢のある甲虫やトカゲなんかがとまってる。
　凄い枝分かれしたヤシの木みたいな大樹からは、ナマケモノのようなのがノンビリとぶら下がっており、アヒル面鶏と同じように無防備な姿を晒していた。でも同じ木の枝に、大蛇が巻きついてた時はちょっとビビったが。
　けれど、その蛇も俺の方には一瞥すらせず、襲ってくることも無かった。

　他に強いて変わったことと言えば……精霊がやけに活発に見えることか。
　少し目を凝らせば、大抵どこでもその地の環境に合った微精霊を見つけることができるのだが、このジャングルには様々な属性の微精霊が自然と目に入って来る。ダンジョンの奥地に相応しい濃い魔力環境ってのは察していたが、ここはさらに精霊との相性もいい魔力の質のようだ。
　道理で、俺も清々しい気分になるわけだ。この森林浴でリフレッシュ効果みたいな感じは、気のせいじゃないぜ。

「ジャングルってより、もうこれサファリパークだろ。やたら歩きやすいし」
「ここが古代の庭園としての機能を維持してて、モンスターもいないし地形も調整されてるのかも」

　確かに、あの綺麗なビーチに、存分にジャングル感を味わえるこの密林は、レジャー施設としては満点だろう。人々が求める南国リゾートの形である。
　そして古代の魔法文明なら、そんなのも作ることができるし、滅んだ後もそのまま維持される可能性もある。
　俺としても、とんでもなく強いモンスターがうろついてるような危険地帯よりも、温くても安全な場所の方がありがたい。高難度ダンジョン攻略するなら、やっぱ頼れる仲間が揃ってないとな。

「おっ、何か見えてきたな。あれは遺跡か？」
「ワンワン、ミズゥーッ！」

　そうして、ダンジョンにありがちな石造りの遺跡みたいな構造物が木々の向こうから見えるのと、ベニヲが嗅ぎつけた水辺に辿り着いたのは同時であった。

「おおぉー、川だ！」

　密林が開けて現れたのは、川だった。大きくも小さくもない、ほどよいサイズ感で、底が見えるほど澄んだ水が流れている。
　そんなあつらえたように綺麗な川には、古代遺跡の大きな橋がかかっていた。
　川幅を超えて、高速道路のようにさらに先まで続いている。見える範囲でも、複数個所が崩落しており、上をそのまま通って行くのは無理そうだ。
　そしてこの橋と川辺に至っても、やはりモンスターが出てくる気配は無い。

「よし、今日はここをキャンプ地とする！」

　まだまだ陽は高いが、何も持ってないので準備は早いうちにやっておくべきだ。ダンジョン内でも、基本的に一日のサイクルは同じだし、ボーっとしてたからここもすぐに日が暮れてしまうだろう。
　そうして俺はホームレスのテンプレみたいに、橋の下に居を構えることとした。実際、水辺はすぐそこで、屋根もあるし、ついでに見通しもいいから警戒もしやすい。いいロケーションだ。
　てなワケで、いっちょ気合入れて設営すっぞ！

「確かこんな感じで……」
「そこ違うよ」
「えっ、こうだっけ？」
「こう」
「ああ、思い出した！　これでバッチシ完璧な『簡易錬成陣』の完成だぁ！」

　桃影にダメだしされながらも、俺は少々不格好ながらも『簡易錬成陣』を描くことに成功する。
　セントラルタワー攻略に向けて修行してた時、召喚術の習得にも苦労したが、錬成陣を覚えるのも苦労したもんだ。正直ちょっと諦めかけたけど……マジで『簡易錬成陣』だけでも、ギリ習得しといて良かったぜ。

「じゃあ、ベニヲはもう一羽くらい鳥を頼むぜ」
「ワン！」
「コユキとアオイはいい子で待ってるんだぞ」
「ナァーン」
「キュゥーイ」

　そして俺は焚き木拾いだ。
　このエリアはひとまず安全そうだし、多少バラけて行動しても大丈夫だろう。ベニヲだって一人の方が、いざって時さっさと逃げやすいだろうし。
　俺もキャンプ地のすぐ傍で、適当な枝を拾うだけ。薪に生木は厳禁だが、俺には『簡易錬成陣』があるからな。水分を抜いて薪に仕上げるのも簡単だ。

「てか暑ぃな。流石に脱いでくか」

　いざ薪拾い、と再び密林に分け入る前に、学ランを脱いでコユキ達の元に畳んでおいておく。
　ここまで我慢して着てきたけど、やっぱ南国風だけあって気温は高め。湿度はほどほどだから、カラっとしてるのはいいけど、流石に厚手の学ラン着込んで動くのには暑い環境である。
　俺はワイシャツに腕まくりをしたスタイルに切り替えて、桃影を肩に乗せて、密林に入る。

「シャドウエッジ」
「おおっ、めっちゃ便利！」

　闇精霊の桃影は、色々と闇属性魔法も使えるようだ。『シャドウエッジ』は影の刃を作り出すカッコいい攻撃魔法で、桃子ちゃんの得意技だった。
　俺も見知った魔法のせいか、桃影も桃子ちゃんほどではないけど、『シャドウエッジ』を使える。
　モンスターを相手にするにはちょっと不安な小さな刃だけど、程よく枝を切り取るには十分な切れ味は発揮してくれる。威力としてはナイフから手斧くらいの感じだ。

「ふぅー、とりあえず、こんなもんでいいだろ」
「鞄もないし、沢山は持ち運べないからね」

　ホントにな、空間魔法付きの学生鞄はマジで神アイテムだよ。桃川と再会するまでは、手に入ることもないだろう。
　どんだけ先になるんだよ、と溜息交じりに採取した枝を目一杯に抱えて、キャンプ地へと戻れば、

「フシャァアアアアアアアアアアアアアアアッ！」
「クエッ、クエッ！　キョァアアアアアアアア！」

　なにやらコユキとアオイが威嚇の声を上げて騒いでいる。
　まさか、モンスターが現れたのか！？
　そう思った俺は枝を放り出し、一目散にアイツらの元に全力疾走していけば、

「なっ、なんだ、あの娘……？」

　そこには一人の女の子が立っていた。
　足元には強く抗議するように威嚇するコユキとアオイがニャーニャーシャーシャー騒いでいるが、それを全く意に介さないように、腕を組んで堂々と向き合っている。

　長い髪は綺麗な桜色で、紫色の円らな瞳をした、日本人離れした容姿の可愛い子だ。いや髪と目の色以前に、側頭部からドラゴンみたいな角が生えてるし、耳はエルフのように細長い。日本人離れどころか、地球人からも離れた超ファンタジックな見た目である。

　そんな如何にも剣と魔法の異世界人らしい美少女が、駆け寄って来た俺に気づいてゆっくりと振り向く。
　茫洋とした表情で、人形のように整った愛らしい顔の少女と真っ向から相対して、俺は気づいてしまった。
　彼女が羽織っている黒い衣装、すげー見覚えあると思ったら、間違いない。あれ俺の学ランじゃん。

「俺の学ラン返して！？」
「これはクーの。拾った」

　こうして、俺は初めての異世界人と出会った。
　満を持して、リライト登場でした。来週も続いて、次回で第５章は完結となります。
　これでようやく、散ったクラスメイト達の再登場が完了し、それぞれの所在も明らかとなるので、次回にノア大陸の地図も掲載しますので、どうぞお楽しみに！
`

---

## 3. TOÀN BỘ PHẢN HỒI AI TRẢ VỀ (BAO GỒM SUMMARY)

`markdown
# [Hồi 528] Hòn Đảo Phía Nam (1)

“Hàààà…… Kinako không sao, may vãi chưởng thật sự……”
“Không hẳn là bình an vô sự đâu nhé.”

Sau khi mất kiểm soát bởi sức mạnh của hắc tinh linh và bị Souma đánh bại, tôi đã phải nếm mùi thất bại ê chề khi bị tống qua 『Thiên Tống Môn』 bắn đi phương trời nào không rõ, nhưng xem ra mọi chuyện không chỉ dừng lại ở một trận thua.
Kỹ năng độc nhất vô nhị của Dũng Giả 『Bạch Chi Bí Thạch』 mà Souma đã dùng để phong ấn sức mạnh hắc ám bạo tẩu, giờ đây đang ngự trị mu bàn tay trái của tôi dưới hình dạng một viên bảo ngọc lấp lánh như kim cương.
Và khi ghé mắt nhìn sâu vào khối bảo ngọc trắng muốt ấy, hình bóng một Kinako khoác trên mình bộ lông thuần trắng quả thực đang hiện rõ mồn một bên trong.

Dù đã đổi sang màu lông trắng, nhưng cái vóc dáng tròn ủm ục ịch như người mặc đồ mascot cùng đôi tai thỏ dài ngoằng kia thì không lẫn đi đâu được. Dáng vẻ cuộn tròn ngủ say sưa ấy là bộ dạng quen thuộc suốt chuỗi ngày cùng nhau sinh tồn. Kinako ngủ nết na cực kỳ, cuộn tròn một góc là nằm im thin thít không thèm cựa quậy. Nằm ôm nó ngủ chỉ thấy an tâm tuyệt đối chứ chẳng bao giờ lo bị đè bẹp dí.

“Cơ mà, sao Kinako lại chui tọt vào trong này thế?”
“Ừm, thì cũng phân nửa là phỏng đoán thôi nhưng mà――――”

Kẻ đang ngồi vắt vẻo trên vai tôi cất lời giải thích chính là một Momokawa phiên bản tí hon kích cỡ tiên tử. Đó là 『Momokage』, một hắc tinh linh ngụ nơi cánh tay phải và cũng là kẻ đã châm ngòi cho đợt bạo tẩu sức mạnh hắc ám. Cái tên này là do tôi vừa mới đặt cho ban nãy.

Momokage không phải phân thân của Momokawa, nên bản chất bên trong hoàn toàn là một người khác. Tôi tự suy diễn rằng nó cũng tương tự như 『Người Hầu』 Momoko-chan hay 『Thi Nhân Hình』 Remu-chan vậy.
Dẫu thế, khuôn mặt đúc cùng một khuôn với Momokawa này không phải để làm cảnh. Kể từ lúc tôi tỉnh lại ở chốn này, nó đã mạch lạc giải đáp rành rọt từng thắc mắc ngổn ngang trong đầu, giúp ích cho tôi nhiều vô kể. Giờ tôi tin cậy nó chẳng kém gì Momokawa bản gốc rồi. Từ giờ nhờ cả vào mày đấy nhé.
Mang theo tâm trạng ấy, tôi ngoan ngoãn lắng nghe nhận định của Momokage về hiện tượng Kinako xuất hiện trong viên bảo ngọc.

“Bị Dũng Giả chém trúng, Kinako đúng là đã chết. Lõi ma thạch bị tiêu hao sạch sành sanh để kích hoạt 『Thiên Tống Môn』, nên về mặt ma lực thì đã tan biến―――― thế nhưng linh hồn thì lại kỳ tích giữ lại được.”
“Đây là linh hồn của Kinako ư?”
“Là hình thái tinh linh lấy linh hồn làm hạch tâm đấy. Hắc tinh linh là tôi thì mô phỏng theo nguyên bản cánh tay phải. Còn Kinako đã trở thành quang tinh linh, nên hình dáng của bản thân nó mới được tái hiện.”
“Hở, Kinako biến thành quang tinh linh rồi á!?”
“Tôi nghĩ là nó đang trong quá trình nhảy vọt qua ngưỡng tinh linh để trở thành một linh thú thực thụ luôn rồi.”

Nhắc mới nhớ, Momokawa từng bảo 『Linh thú』 mà 『Tinh Linh Thuật Sư』 điều khiển vốn là thứ chỉ cần niệm một phát thuật triệu hồi là tưng tưng nhảy tót ra ngoài. Ayase-san cũng là một 『Tinh Linh Thuật Sư』 thao túng ba con linh thú hùng mạnh…… từng khiến nhóm Momokawa chật vật khốn đốn, và dẫn tới bi kịch hy sinh của Yamajun.
Dẫu đó là một sự việc đau lòng, nhưng dường như xét theo năng lực của 『Tinh Linh Thuật Sư』 thì Ayase-san mới là trường phái chính thống, còn cái ngữ chỉ biết kết thân làm bạn với quái vật như tôi lại thuộc dạng dị biệt khác người.
Cơ mà, đàn ông cỡ tôi là phải kiên định với phong cách nguyên bản độc nhất vô nhị không ai bắt chước nổi chứ nhỉ? Người ta gọi đây là phong cách của riêng tôi đấy nhé? Cứ đường ta ta bước thôi!

“Cả đám Beniwo ở cạnh Master lâu ngày cũng bị ảnh hưởng đấy thôi.”
“Chờ chút, mày vừa gọi tao là gì cơ!?”
“Bảo là nhóm Beniwo cũng bị ảnh hưởng.”
“Không phải chỗ đó!”
“Master?”
“Chuẩn nó đấy!”

Master cái nỗi gì chứ. Bộ xưng hô đó không phải chỉ dùng riêng cho ông chủ quán cà phê quen thuộc thôi sao trời.

“Vì cậu đã đặt tên cho tôi là Momokage mà. Từ giờ Hayama Ritsuki chính thức là chủ nhân của tôi rồi. Không thích à?”
“Bảo không thích thì cũng không hẳn…… nghe êm tai phết đấy chứ.”
“Tuyệt vời đúng không.”

Dù có hơi ngượng chín mặt một tí, nhưng cái cảm giác được tôn làm chủ nhân này phê pha khó cưỡng thật sự.
Tôi đây đường đường chính chính tự nhận là Master của Momokage luôn nhé!

“Rồi, nãy đang nói tới đâu rồi nhỉ.”
“Chuyện Kinako đang linh thú hóa là kết quả tất yếu. Vừa có 『Triệu Hồi Linh Thú』, lại vừa được bàn tay của 『Hiền Giả』 biến thành linh thú ánh sáng, nên nó mới tích tụ được sức mạnh quang thuộc tính hùng mạnh.”

Tóm lại, ngay tại thời điểm đó, Kinako đã là một linh thú ánh sáng đầy uy lực.
Bởi vậy nên khi thể xác mất đi, lõi ma thạch tiêu biến, ngay trước thời khắc linh hồn sắp sửa tan biến khỏi cõi đời, kỹ năng 『Bạch Chi Bí Thạch』 của Souma đã phát động.

“Nhờ trên tay Master có 『Bạch Chi Bí Thạch』, nên linh hồn của Kinako mới chui tọt vào đó trốn thoát và giữ được tính mạng.”
“Nói vậy, nếu lúc đó Souma không xài 『Bạch Chi Bí Thạch』 thì……”
“Không có bình chứa dung nạp, linh hồn của Kinako chắc chắn đã tan biến luôn rồi.”

Hóa ra là thế, thuật phong ấn của Dũng Giả đã thế chỗ cho lõi ma thạch, trở thành chiếc nôi che chở cho linh hồn.
Kẻ giết Kinako là Souma, nhưng cũng nhờ sức mạnh của nó mà Kinako mới ở lại được bên tôi. Thế nhưng chuyện đó cũng đồng nghĩa nếu tôi không nổi điên quậy phá tưng bừng bằng sức mạnh bóng tối, thì 『Bạch Chi Bí Thạch』 cũng đâu có được kích hoạt.

“Vậy là việc tao phát điên lên làm loạn cũng chẳng hề uổng phí công cốc nhỉ.”
“Đương nhiên rồi, Master đã dốc hết sức mình rồi mà. Mọi chuyện phía sau chắc chắn bản gốc sẽ giải quyết êm xuôi thôi.”
“Chuẩn luôn, có Momokawa ở đó thì kiểu gì chả xong xuôi.”

Bọn này đã chuẩn bị kỹ càng dường dặn ngần ấy thứ, lại còn gom góp sức mạnh của tất cả mọi người. Tôi tin chắc rằng cả nhóm đã đập cho Takanashi một trận tơi bời hoa lá, thoát khỏi dungeon an toàn và chạm tới một kết thúc có hậu rồi.
Thế nên tôi cũng phải cố gắng hết mình để còn ngày gặp lại mọi người nữa chứ.

Theo lời Momokage, Kinako hiện tại vẫn đang chìm vào giấc ngủ sâu trong 『Bạch Chi Bí Thạch』, chắc còn lâu mới tỉnh lại được. Và quan trọng nhất, trừ phi bản thân tôi phải trưởng thành hơn nữa, trở thành một 『Tinh Linh Thuật Sư』 đủ trình độ tự do sai khiến một linh thú ánh sáng, bằng không sẽ chẳng thể nào triệu hồi đưa nó ra ngoài được.

“Tức là, việc tôi cần làm lúc này là tiếp tục sinh tồn thêm lần nữa, và tăng cấp năng lực 『Tinh Linh Thuật Sư』!”
“Mà, công việc cần làm cũng chẳng khác mấy so với dạo trước nhỉ.”
“Công nhận thật…… Cơ mà này, chỗ này không lẽ vẫn còn nằm trong dungeon đấy chứ?”
“Chẳng cần 'không lẽ' đâu, đích thị là trong dungeon rồi.”

Biết ngay mà, tôi đã lờ mờ đoán được rồi.
Tôi không có khả năng cảm nhận khí tức ma lực nhạy bén như Tendou hay Futaba-san. Bù lại tôi có thể cảm nhận được sự hiện diện của tinh linh…… Dẫu vậy, ngay cả một đứa như tôi cũng thừa hiểu bãi cát trắng phau tuyệt đẹp mang đậm phong vị nhiệt đới này chẳng thể nào là thế giới bên ngoài thực sự được.
Cái cảm giác này giống hệt như tầng sâu nhất của dungeon mà tôi vừa đặt chân lúc nãy. Tức là một môi trường có mật độ ma lực cực kỳ đậm đặc.

“Thế tức là, chỗ này thực chất lại là một nơi nguy hiểm tột cùng sao trời……?”

Nhưng biết đâu bất ngờ, nơi này thực sự lại là một dungeon thiên đường y như vẻ bề ngoài của nó thì sao?
Tôi cũng là thành viên trong tổ đội Momokawa từng kinh qua bao đợt tu luyện khắc nghiệt để tiến đánh Central Tower cơ mà. Tôi luôn tự hào mình là một 『Tinh Linh Thuật Sư』 có thực lực trên mức bình thường…… nhưng mà bảo đi solo phá đảo thì bố ai mà không rét chứ!

“Tao trông cậy cả vào tụi mày đấy nhé!”
“Gâu gâu! Chủ nhân, cố lên!!”
“Meoong~”
“Khèèè-khẹc!”

Dù phải rơi vào cảnh đơn độc, tôi vẫn còn lũ nhỏ này bên cạnh. Tôi ôm chầm lấy Beniwo nay đã lớn phổng phao bằng cỡ một con sói to lớn, tận hưởng cái cảm giác lông lá mềm mại để nhắc nhở bản thân rằng mình không hề cô độc. Tiện tay xoa đầu Koyuki thì ả mèo gầm gừ trưng ra bộ mặt khó ở, còn xoa đầu Aoi thì bị chú rồng con ngoạm nhẹ vào ngón tay làm nũng.
Hức, tôi chọn làm 『Tinh Linh Thuật Sư』 đúng là sáng suốt nhất trần đời. Cho dù có mang cái 『Thiên Chức』 mạnh mẽ đến nhường nào đi chăng nữa, mà phải lủi thủi một thân một mình thì chắc tôi hóa điên mất.
Chính vì thế, vừa bị dịch chuyển vứt bỏ bơ vơ đã gặp được Kinako, quả thực là định mệnh an bài mà……

“Rồi, đã bình tĩnh lại chút nào chưa?”
“Rồi chứ, ai rảnh đâu mà ngồi sụt sùi mãi được.”

Solo thì lo thật đấy, nhưng tôi cũng từng có kinh nghiệm lăn lộn sinh tồn cùng Kinako suốt một thời gian, lại còn được nhồi nhét cả đống thuật pháp sau khi hội quân cùng Momokawa. Tôi đâu còn là thằng tay mơ chân ướt chân ráo nữa. Dù chỉ có một mình, tôi cũng sẽ phá đảo cái dungeon này cho xem.

“Trận chiến với Souma đã thổi bay sạch bách trang bị rồi. Giờ phải làm lại từ con số không thôi.”

Từ những món vũ khí ruột như 『Red Lance』, 『Liệt Phong Bọ Ngựa Hoàn』 cho đến toàn bộ set trang bị mà Momokawa đã cất công chuẩn bị cho tôi đều bay màu sạch sẽ. Khốn kiếp thật, biết thế cứ đeo khư khư cái cặp học sinh có gắn không gian ma pháp trên lưng cho rồi……
Thứ duy nhất còn sót lại trên người tôi lúc này chỉ là bộ đồng phục đang mặc cùng mấy món lặt vặt nhét trong túi quần áo. Một cái bật lửa Zippo và một chiếc smartphone. Khác quái gì trạng thái nhân vật khởi đầu game đâu cơ chứ.
Cảm giác như chơi một tựa game RPG sắp phá đảo tới nơi rồi thì bị lỗi bay sạch file save phải chơi lại từ đầu…… À không, nói đúng hơn thì với năng lực 『Tinh Linh Thuật Sư』 của tôi, lại còn có cả bầy Beniwo kề vai sát cánh, đây phải gọi là chế độ New Game Plus mang theo toàn bộ đồng đội thì đúng hơn.
Ơ kìa, nghĩ theo hướng đó tự dưng thấy nhẹ thở hẳn ra.

“Trước mắt thì nước uống cứ nhờ thủy tinh linh là giải quyết xong tuốt. Nên việc ưu tiên hàng đầu vẫn là kiếm lương thực cái đã!”
“Aooooon!”

Vừa dứt lời, Beniwo đã phi như bay trên bãi cát với khí thế như muốn hét lên “Cứ để đó cho tôi!”.
Thiệt tình, biết mình khỏe nhất hội nên cu cậu hăng máu gớm. Cơ mà công nhận, đụng chuyện đánh đấm sống còn thì Beniwo vừa chiến đấu được như một con hỏa lang đích thực, lại vừa có khả năng linh thú hóa, đúng chuẩn chủ lực gánh team còn gì.

Mất sạch trang bị rồi thì tôi trong giao tranh thông thường chỉ là cục pin sạc dự phòng cho việc linh thú hóa chứ làm ăn được tích sự gì, Koyuki thì vẫn là mèo con còn Aoi là rồng con, hai đứa này lo chân sỉ số đáng yêu. Momokage cỡ tí hon thì kiêm nhiệm cả chân quân sư lẫn chân dễ thương.
Tính theo tổ đội 5 người thì chỉ có đúng 1 đứa sở hữu sức chiến đấu đàng hoàng, 1 đứa làm việc vặt, còn 3 đứa kia chịu trách nhiệm bán manh…… Ơ ủa, thế nhường chức đội trưởng cho Beniwo luôn cho rồi chứ gì nữa?

“Không được, mình là chủ nhân thì phải nỗ lực lên chứ…… dẫu sao mình cũng biết bắn sét với xài thuật triệu hồi Golem các kiểu mà.”
“Chủ nhân, con mồi này!”
“Ối chà!?”

Trong lúc tôi còn đang mải suy nghĩ về nguy cơ lung lay địa vị của bản thân, Beniwo đã nhanh thoăn thoắt tha mồi quay trở lại. Trong miệng nó đang ngoạm một chiến lợi phẩm vừa tóm được.
Đó là một con chim mập mạp béo tốt tròn ủng như một con gà thiến. Lông vũ của nó có màu vàng ươm hệt như gà con, nhìn vóc dáng ục ịch cùng kích cỡ đôi cánh ngắn tũn kia thì chắc chắn là không bay nổi rồi. Mặt mũi nó ngơ ngác đần đần giống loài vịt, bị Beniwo cắn ngay cổ nên đang trợn trừng mắt làm bộ mặt thảm thương như đang trăn trối “Quạc…… toi mạng rồi nghẹn……”. Chân cẳng vẫn còn giật giật nên xem chừng vẫn chưa tắt thở hẳn.

“Này Momokage. Con chim này ăn được không mày?”
“Không có độc, cũng chẳng bị ký sinh trùng lạ bám vào, chắc ăn tốt đấy. Căn cứ vào kích thước, vóc dáng với độ yếu ớt này, nhiều khả năng nó là giống gia cầm nuôi lấy thịt từ thời cổ đại rồi sổng chuồng hóa dã thôi.”
“Tức là ăn ngon lành cành đào chứ gì.”
“Ừ, chắc vị cũng hứa hẹn lắm đấy.”
“Tốt lắm, làm tốt lắm Beniwo!”
“Gâu gâu! Oaf-oaf!!”

Bắt được ngay một con mồi béo mầm thế này, tôi không tiếc lời khen ngợi mà xoa đầu Beniwo lấy xoa đầu để. Cứ làm được việc tốt là phải khen thưởng nhiệt tình, cùng nhau chia sẻ niềm vui. Có như thế thì đôi bên mới cảm nhận được niềm hạnh phúc trọn vẹn chứ.

“Cứ cái đà này thì chẳng cần phải lo chết đói nữa rồi.”

Cắp theo con gà mặt vịt, tôi sải bước trên bãi biển theo sự dẫn đường của Beniwo, và chẳng mấy chốc đã phát hiện ra cả một bầy đàn y hệt đang tụ tập gần đó.
Bọn chúng phát ra những tiếng kêu ngáo ngơ đến tức cười kiểu “quạc quạc”, “nghẹeeen”, liên tục mổ lách cách xuống nền cát để tìm sâu bọ ăn. Dáng vẻ無 phòng bị đến mức thảm hại. Chẳng hề có lấy một con nào đứng ra làm nhiệm vụ canh gác xung quanh để bảo vệ bầy đàn trước kẻ thù ngoại lai.
Cả lũ cắm cúi mổ cát say sưa, dù bọn tôi có nghênh ngang đi sát sạt qua bên cạnh, chúng nó cũng chỉ liếc xéo một cái đầy vẻ lơ là, như thể muốn nói “Ủa, có biến gì hả?” hay “Có con gì to xác đi ngang qua kìa”.

“Rõ ràng là lớn lên trong môi trường hoàn toàn không có thiên địch rồi.”
“Chuẩn luôn, đến lũ Ouma còn biết đề phòng hơn tụi này nhiều.”

Thế nhưng, việc một bầy ngớ ngẩn thế này vẫn sống sót và sinh sôi nảy nở đông đúc chứng tỏ ít nhất toàn bộ dải bờ biển này là một khu vực an toàn. Momokawa từng kể rằng có những nơi tồn tại cả một khu vực an toàn rộng lớn bản đồ cỡ đại, được gọi là khu hoang đảo cơ mà.
Ở đó Yamada từng lập trang trại, Shimokawa từng câu được cả Kelpie, tha hồ tận hưởng đủ thứ chuyện vui vẻ. Tôi cũng nên học tập theo xem sao, biến nơi này thành một căn cứ kiểu làm nông, chăn nuôi, câu cá, sống một cuộc đời chậm rãi an nhàn cũng chẳng tồi chút nào.

“Gâuuu! Có mùi nước!”
“Ồ, sao thế Beniwo?”
“Có nước! Gâu gâu!”
“Ra vậy, tức là có sông hoặc ao hồ gần đây à. Được rồi, đi xem thử nào.”

Xác nhận bờ biển an toàn rồi thì bước tiếp theo hiển nhiên là thám hiểm khu rừng rậm xanh um tùm kia thôi.
Beniwo dường như đã đánh hơi thấy mùi nước, chứng tỏ gần đây có nguồn nước nào đó. Tạm thời lấy đó làm đích đến là quá chuẩn bài rồi.
Tính chuyện dựng trại nghỉ đêm nay thì ở gần mép nước bao giờ cũng tiện lợi hơn. Làm tôi nhớ lại những ngày tháng cắm trại bên bờ sông cùng Kinako ghê.

“Koyuki, Aoi, đừng có đi lạc đấy nhé.”

Từ đây trở đi là bước vào rừng rậm tầm nhìn hạn chế rồi. Sểnh một cái là lạc mất thì tìm mệt nghỉ luôn đấy.
Koyuki dựng đứng cái đuôi lên đi ngay sát phía sau Beniwo với vẻ mặt như muốn bảo “Tôi đây không bao giờ thèm lạc nhé”, còn Aoi thì vỗ cánh phần phật rồi đáp tọt xuống đậu trên vai tôi.
Vai phải đã có Momokage ngự trị, nên Aoi chiếm trọn vai trái. Trang bị xong hai cục cưng dễ thương trên hai vai, tôi bắt đầu rẽ cây tiến sâu vào cánh rừng rậm.

“……Cơ mà, chỗ này nhìn cũng như rừng nhiệt đới bình thường nhỉ.”
“Hiện tại thì tôi cũng chỉ thấy toàn mấy loài giống động vật thông thường thôi.”

Đúng như lời Momokage nhận xét, đi một đoạn ngắn thì thứ đập vào mắt tôi rặt là những loài mang dáng dấp động vật hoang dã. Những đàn chim rực rỡ sắc màu cất tiếng hót lảnh lót lượn lờ qua lại, trên các thân cây thì bám đầy lũ bọ cánh cứng bóng lộn cùng mấy con thằn lằn lấp lánh.
Trên một thân cây cổ thụ to lớn phân nhánh chằng chịt như cây dừa, có một con vật trông giống con lười đang nhởn nhơ đu mình lơ lửng, phơi bày bộ dạng mất cảnh giác chẳng khác gì lũ gà mặt vịt ngoài bãi biển. Cơ mà lúc thấy một con trăn khổng lồ quấn quanh cành cây cùng gốc đó, tôi cũng hơi giật thót tim một phen.
Dẫu vậy, con trăn kia thậm chí còn chẳng buồn liếc mắt nhìn tôi lấy một cái, tuyệt nhiên không có ý định tấn công.

Còn nếu cố vạch lá tìm sâu xem có điểm gì bất thường không…… thì chắc là việc các tinh linh ở đây hoạt động năng nổ khác thường chăng.
Chỉ cần căng mắt tập trung một chút là ở đâu tôi cũng có thể nhìn thấy vi tinh linh phù hợp với môi trường bản địa, thế nhưng tại khu rừng này, các loại vi tinh linh đủ mọi thuộc tính cứ thế tự nhiên đập thẳng vào mắt tôi. Tôi vốn đã đoán được đây là môi trường ma lực đậm đặc xứng tầm tầng sâu của dungeon, nhưng có vẻ chất lượng ma lực ở đây còn tương thích cực tốt với tinh linh nữa.
Hèn chi nãy giờ tâm trạng tôi cứ khoan khoái nhẹ nhõm lạ kỳ. Cái cảm giác như được thanh lọc tinh thần nhờ tắm mình trong bầu không khí rừng xanh này hóa ra chẳng phải ảo giác đâu nhé.

“Cái này gọi là công viên hoang dã safari thì đúng hơn là rừng rậm ấy chứ. Đường xá đi lại dễ thở vãi chưởng.”
“Có khi nơi này vẫn duy trì được chức năng của một khu vườn thượng uyển thời cổ đại đấy, không có quái vật mà địa hình cũng được gọt giũa bài bản rồi.”

Đúng thật, bãi biển cát trắng nước trong kia kết hợp với khu rừng rậm vừa đủ trải nghiệm hoang dã này thì làm khu nghỉ dưỡng giải trí là đạt điểm mười trọn vẹn. Đúng chuẩn hình mẫu thiên đường nhiệt đới mà con người luôn ao ước.
Và với nền văn minh ma pháp cổ đại, việc tạo ra một nơi như thế này và duy trì nó trường tồn ngay cả sau khi lụi tàn là điều hoàn toàn khả thi.
Về phần tôi, thay vì đâm đầu vào một vùng đất hiểm trở đầy rẫy quái vật khủng bố lảng vảng, thì một nơi êm đềm an toàn thế này đáng quý hơn nhiều. Chứ muốn công phá dungeon độ khó cao thì bắt buộc phải tập hợp đủ đồng đội đáng tin cậy cái đã.

“Ồ, thấy cái gì đằng kia kìa. Tàn tích à?”
“Gâu gâu, nướccc!”

Thế rồi, khoảnh khắc công trình kiến trúc bằng đá trông như tàn tích thường thấy trong dungeon lấp ló sau rặng cây cũng là lúc bọn tôi chạm tới mép nước mà Beniwo đánh hơi được.

“Ồ hố, một con sông này!”

Hiện ra sau khoảng rừng thưa là một dòng sông. Kích thước vừa vặn không quá lớn cũng chẳng quá nhỏ, nước chảy êm đềm trong vắt tới mức nhìn thấu tận đáy.
Bắc ngang qua dòng sông đẹp như tranh vẽ ấy là một cây cầu đá khổng lồ thuộc về tàn tích cổ đại.
Nó vượt qua cả bề rộng của con sông, kéo dài tít tắp về phía trước như một tuyến đường cao tốc trên cao. Trong tầm mắt nhìn thấy được, đã có nhiều đoạn bị sập gãy đổ nát, nên chắc không thể cứ thế đi bộ thẳng tưng bên trên được rồi.
Và ngay cả khi đã tới chân cầu bên bờ sông này, tuyệt nhiên vẫn chẳng có lấy một dấu hiệu nào cho thấy quái vật sẽ xuất hiện.

“Được rồi, hôm nay quyết định hạ trại ở đây!”

Trời vẫn còn đứng bóng nắng gắt, nhưng người không một mảnh trang bị thì phải chuẩn bị mọi thứ càng sớm càng tốt. Dù ở trong dungeon thì chu kỳ một ngày về cơ bản cũng tương tự bên ngoài, cứ thơ thẩn một lúc là trời tối mịt ngay cho xem.
Thế là tôi quyết định chọn gầm cầu làm nơi cư ngụ, hệt như khuôn mẫu của mấy người vô gia cư. Cơ mà thực tế thì nguồn nước ngay sát sườn, bên trên lại có mái che chắn mưa nắng, tầm nhìn xung quanh lại thoáng đãng dễ bề cảnh giới. Quá là đắc địa luôn.
Thế nên là, xốc lại tinh thần rồi bắt tay vào dựng trại thôi nào!

“Hình như vẽ thế này thì phải……”
“Chỗ đó sai rồi kìa.”
“Ủa, phải thế này à?”
“Thế này này.”
“A, nhớ ra rồi! Thế này là hoàn thành một 『Giản Dị Luyện Thành Trận』 chuẩn chỉnh không tì vết nhé!”

Dù liên tục bị Momokage bắt lỗi chỉnh đốn, cuối cùng tôi cũng vẽ thành công một 『Giản Dị Luyện Thành Trận』 dù đường nét có hơi méo mó vụng về một tẹo.
Hồi còn tu luyện để chuẩn bị tiến đánh Central Tower, việc học thuật triệu hồi đã trầy trật lắm rồi, học nhớ mấy cái trận đồ luyện thành này cũng khổ ải chẳng kém. Thú thật lúc đó suýt nữa thì tôi đã nản lòng buông xuôi…… nhưng may phước là chí ít cũng ráng học vẹt cho bằng được cái 『Giản Dị Luyện Thành Trận』 này, đúng là cứu cánh kịp thời mà.

“Beniwo, mày đi săn thêm một con chim nữa về đây nhé.”
“Gâu!”
“Koyuki với Aoi ngoan ngoãn ở đây chờ đấy.”
“Meoong~”
“Khẹccc~”

Giờ thì đến lượt tôi đi nhặt củi khô.
Khu vực này xem chừng an toàn tuyệt đối, nên tách nhau ra hành động một chút cũng không sao. Với lại để Beniwo đi một mình lỡ có biến gì thì nó tẩu thoát cũng nhanh hơn.
Tôi cũng chỉ lượn quanh sát cạnh trại nhặt mấy cành cây rụng thôi. Nhặt củi thì tối kỵ dùng cành cây tươi, nhưng tôi đã có 『Giản Dị Luyện Thành Trận』 bảo kê rồi. Rút sạch nước biến thành củi khô đốt lò chỉ là chuyện trong một nốt nhạc.

“Cơ mà nóng nực thật đấy. Cởi bớt ra thôi kẻo mồ hôi mồ kê nhễ nhại.”

Trước khi rẽ vào rừng nhặt củi, tôi cởi phăng chiếc áo khoác gakuran ra, gấp gọn gàng rồi đặt bên cạnh chỗ Koyuki và Aoi đang nằm.
Nãy giờ ráng chịu đựng mặc trên người, nhưng rốt cuộc đất nhiệt đới thì nhiệt độ vẫn khá là gay gắt. Độ ẩm thì vừa phải nên không khí thoáng đãng dễ chịu thật, nhưng mà khoác nguyên cái áo gakuran dày cộp này chạy nhảy thì đúng là bức tử bản thân.
Tôi chuyển sang phong cách mặc mỗi chiếc áo sơ mi trắng xắn tay áo lên tận bắp tay, để Momokage ngự trên vai rồi tiến vào rừng rậm.

“『Shadow Edge』.”
“Ồ ố, tiện vãi nồi!”

Momokage là hắc tinh linh nên dường như cũng thi triển được kha khá ma pháp thuộc tính bóng tối. 『Shadow Edge』 là một ma pháp tấn công cực ngầu tạo ra những lưỡi dao bóng đêm sắc lẹm, vốn là chiêu tủ của Momoko-chan.
Có lẽ do đây là ma pháp tôi đã quen mắt nhìn thấy, nên Momokage dù không đạt tới tầm cỡ của Momoko-chan nhưng vẫn xài được 『Shadow Edge』 ngon ơ.
Tuy lưỡi dao hắc ám này hơi nhỏ để mang đi chém quái vật, nhưng xét về độ sắc bén để chặt tỉa cành cây thì thừa thãi tiêu chuẩn. Uy lực của nó rơi vào khoảng từ một con dao găm cho tới một chiếc rìu tay nhỏ.

“Phùuu, ngần này chắc tạm đủ xài rồi nhỉ.”
“Không có balo nên cũng chẳng ôm thêm được nhiều đâu.”

Chuẩn cơm mẹ nấu rồi, cái cặp học sinh có đính kèm không gian ma pháp đúng là thần khí của các vị thần mà. Chắc phải đợi tới ngày tái ngộ Momokawa thì may ra mới kiếm lại được một cái như thế.
Biết đến bao giờ mới gặp lại nhau đây trời, tôi vừa thở dài thườn thượt vừa ôm trọn đống cành củi trong lòng sải bước quay về căn cứ gầm cầu, thế nhưng――――

“Khèèèèèèèèèèèèèèèèèèèèèèèèèè!!”
“Cụa, cụa! Khèèèèèèèèèèèèè!!”

Không hiểu sao tiếng rít gầm gừ đe dọa inh ỏi của Koyuki và Aoi lại vang lên ầm ĩ đằng kia.
Không lẽ nào, quái vật xuất hiện thật đấy à!?
Nghĩ vậy, tôi lập tức vứt phăng đống cành củi xuống đất, cắm đầu cắm cổ vắt chân lên cổ chạy thục mạng về phía tụi nhỏ. Để rồi――――

“C-Cái gì thế kia, nhỏ đó là ai vậy……?”

Đứng sừng sững ở đó là một cô bé gái.
Dưới chân cô bé, Koyuki và Aoi đang ra sức gầm gừ xù lông kêu meo meo khè khè kịch liệt như muốn phản đối gay gắt, nhưng đối phương lại hoàn toàn phớt lờ như không có chuyện gì, khoanh tay đứng nhìn với phong thái vô cùng đường hoàng bệ vệ.

Cô bé sở hữu mái tóc dài mang sắc hoa anh đào tuyệt đẹp cùng đôi mắt tròn xoe màu tím biếc, một dung mạo đáng yêu vượt xa quy chuẩn của người Nhật Bản. À không, chưa cần bàn tới màu tóc hay màu mắt, ngay từ hai bên thái dương của cô bé đã mọc ra cặp sừng như loài rồng, còn đôi tai thì nhọn hoắt dài thượt hệt như loài elf. Đâu chỉ có vượt xa người Nhật, cái vẻ ngoài đậm chất kỳ ảo fantasy này còn bay xa tít mù khơi khỏi người Trái Đất luôn rồi ấy chứ.

Một mỹ thiếu nữ đậm chất cư dân dị giới của thế giới gươm và ma thuật như bước ra từ tranh vẽ, nhận ra tiếng bước chân tôi lao tới liền chầm chậm quay đầu lại.
Đối mặt trực diện với thiếu nữ sở hữu gương mặt đượm vẻ ngơ ngác nhưng đường nét lại thanh tú xinh xắn hệt như một búp bê sứ, tôi bỗng nhận ra một sự thật động trời.
Cái bộ trang phục màu đen nhánh mà cô bé đang khoác hờ hững trên người, thảo nào nhìn thấy quen mắt dã man con ngan, đách sai đi đâu được. Kia chẳng phải là cái áo gakuran của tôi đấy sao.

“Trả lại áo gakuran cho tôi mau!?”
“Cái này của Kuu. Nhặt được rồi.”

Và cứ thế, tôi đã có cuộc tao ngộ đầu tiên với một cư dân dị giới đích thực.

***

[CHAPTER_SUMMARY]
• Hayama Ritsuki sau khi bị Souma đánh bại và ném qua 『Thiên Tống Môn』 thì tỉnh lại ở một bãi biển nhiệt đới ngập tràn ma lực bên trong dungeon; linh hồn của Kinako may mắn được bảo tồn bên trong 『Bạch Chi Bí Thạch』 gắn trên mu bàn tay trái của Ritsuki nhờ sự bạo tẩu trước đó.
• Ritsuki làm quen và nhận hắc tinh linh 『Momokage』 (phiên bản tí hon của Momokawa) làm tòng giả/quân sư, gọi cậu là Master.
• Ritsuki cùng bầy thú (Beniwo, Koyuki, Aoi) săn bắt gia cầm cổ đại không có thiên địch và dựng trại dưới chân một cây cầu đá tàn tích cổ bắc qua sông, dùng 『Giản Dị Luyện Thành Trận』 và chiêu 『Shadow Edge』 của Momokage để chuẩn bị củi lửa.
• Khi trở về trại, Ritsuki bắt gặp một thiếu nữ dị giới mang sừng rồng và tai elf (tự xưng là Kuu) đang thản nhiên khoác chiếc áo đồng phục gakuran mà cậu cởi ra.
• [NEW_ENTITIES] Kuu = クー
[/CHAPTER_SUMMARY]
`
