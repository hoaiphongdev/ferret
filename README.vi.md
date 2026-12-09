<div align="center">

<img src="docs/hero.svg" alt="ferret: dung lượng iPhone, ngay trong terminal" width="100%">

<br>

[![macOS](https://img.shields.io/badge/macOS-only-1a1b26?style=for-the-badge&logo=apple&logoColor=c0caf5)](#yêu-cầu)
[![Python](https://img.shields.io/badge/python-3.11%2B-7aa2f7?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org)
[![Textual](https://img.shields.io/badge/TUI-Textual-bb9af7?style=for-the-badge)](https://textual.textualize.io)
[![License: MIT](https://img.shields.io/badge/license-MIT-9ece6a?style=for-the-badge)](LICENSE)

[English](README.md) · **Tiếng Việt**

</div>

---

**Dữ liệu hệ thống** trên iPhone cứ phình to mà Cài đặt không có nút nào để dọn.
**ferret** kết nối với iPhone từ Mac và cho bạn thấy dung lượng thật sự đi đâu, trên một bảng điều khiển
terminal nhanh và đẹp. Sau đó nó dọn những gì dọn được, và dẫn bạn qua cách duy nhất thật sự xoá được
Dữ liệu hệ thống phình to. Bước nào cũng **dry-run trước** và hiện **trước → sau theo GB và %**.

```bash
curl -fsSL https://raw.githubusercontent.com/hoaiphongdev/ferret/main/install.sh | bash
```

Rồi [kết nối iPhone với Mac](#-kết-nối-iphone-với-mac) và chạy:

```bash
ferret
```

Lần đầu mở, ferret hỏi ngôn ngữ (Tiếng Việt / English) một lần rồi nhớ luôn. Muốn đổi thì bấm <kbd>l</kbd>.

<div align="center">
<img src="docs/screenshots/vi-overview.png" alt="Tổng quan: thanh dung lượng, app giữ nhiều dữ liệu, nhận định" width="100%">
</div>

## 🔌 Kết nối iPhone với Mac

<img src="docs/connect-vi.svg" alt="Cắm cáp, mở khoá, bấm Tin cậy, chạy ferret" width="100%">

1. **Cắm iPhone vào Mac** bằng cáp có truyền dữ liệu. Cáp đi kèm máy là dùng được; một số cáp rẻ chỉ sạc được thôi. USB‑C hay Lightning đều được, cắm cổng nào, qua hub cũng được.
2. **Mở khoá iPhone** và để màn hình sáng.
3. **Chỉ lần đầu**, iPhone hỏi **“Tin cậy máy tính này?”**. Bấm **Tin cậy** rồi nhập mật mã.
4. **Chạy `ferret`.** Tên iPhone hiện ở góc trên bên phải, thanh dung lượng hiện sau khoảng 1 giây.

> **Kiểm tra nhanh:** khi kết nối được, iPhone cũng hiện ở thanh bên trái của Finder.
> ferret cần cắm cáp; chưa hỗ trợ kết nối qua Wi‑Fi.

<details>
<summary><b>🩺 ferret không thấy iPhone?</b></summary>

<br>

| ferret báo | Cách xử lý |
|---|---|
| *Không thấy iPhone* | Mở khoá máy. Thử cáp khác hoặc cổng khác (cáp chỉ sạc không truyền dữ liệu). Xem iPhone có hiện trong thanh bên của Finder không. |
| *iPhone đang khoá* | Mở khoá màn hình rồi bấm <kbd>r</kbd>. |
| *iPhone chưa tin cậy máy Mac này* | Rút cáp, cắm lại, mở khoá, bấm **Tin cậy**. Lỡ bấm **Không tin cậy**? Trên iPhone: Cài đặt → Cài đặt chung → Chuyển hoặc đặt lại iPhone → Đặt lại → **Đặt lại vị trí & quyền riêng tư** (việc này cũng đặt lại quyền vị trí của các app), rồi cắm lại. |
| Cắm hai iPhone cùng lúc | ferret dùng máy đầu tiên. Chọn máy bằng `ferret --udid <UDID>`. Trong Finder, chọn iPhone rồi bấm vào dòng dưới tên máy cho tới khi hiện UDID. |
| iPhone hỏi mật mã trong lúc làm mới máy | Bình thường: bật mã hoá backup và khôi phục đều cần mật mã. |

</details>

## ✨ Có gì

<table>
<tr>
<td width="50%" valign="top">

**📊 Đo dung lượng thật**<br>
iOS, ứng dụng, ảnh & dữ liệu hệ thống, dung lượng trống, đọc thẳng từ iPhone trong khoảng 1 giây.
Dung lượng từng app được tính ở nền (~20 giây) và lưu lại cho lần sau.

</td>
<td width="50%" valign="top">

**🧹 Dọn có lưới an toàn**<br>
Crash log và log phân tích được kéo về Mac lưu trữ rồi mới xoá. App nặng có thể xoá & cài lại
(gỡ từ Mac), danh sách link App Store để cài lại được ghi ra *trước khi* gỡ.

</td>
</tr>
<tr>
<td><img src="docs/screenshots/vi-clean.png" alt="Tab Dọn dẹp"></td>
<td><img src="docs/screenshots/vi-dryrun.png" alt="Kết quả dry-run"></td>
</tr>
<tr>
<td width="50%" valign="top">

**🛠 Công cụ mạnh hơn**<br>
Khởi động lại iPhone từ Mac rồi tự đo lại. Ép iOS dọn cache (chưa chắc hiệu quả, có đo trước/sau) bằng file mồi tạm, file mồi *luôn*
được xoá. Hoặc chạy trình làm mới máy đầy đủ.

</td>
<td width="50%" valign="top">

**🌏 Hai ngôn ngữ, một phím**<br>
Tiếng Việt và tiếng Anh trên toàn bộ giao diện và dòng lệnh. Chọn một lần,
đổi bất cứ lúc nào bằng <kbd>l</kbd> hoặc `ferret lang`.

</td>
</tr>
<tr>
<td><img src="docs/screenshots/vi-tools.png" alt="Tab Công cụ"></td>
<td align="center"><img src="docs/screenshots/vi-lang.png" alt="Chọn ngôn ngữ" width="92%"></td>
</tr>
</table>

## 🧭 Cách hoạt động

<img src="docs/flow.svg" alt="iPhone → quét → chẩn đoán → chọn công cụ → trước/sau" width="100%">

1. **iPhone** cắm cáp, mở khoá, bấm “Tin cậy”. ferret nói chuyện qua giao thức của Apple, không cài gì lên máy.
2. **Quét**: dung lượng trong ~1 giây, dung lượng từng app tính ở nền.
3. **Chẩn đoán**: tách phần app với phần ảnh & dữ liệu hệ thống.
4. **Chọn công cụ**: dọn (an toàn · vừa), khởi động lại (an toàn), ép dọn cache (chưa chắc hiệu quả), làm mới máy (cách triệt để).
5. **Trước / sau**: GB và % cho mỗi lần chạy, lưu lịch sử thành biểu đồ.

## 🔁 Cách triệt để cho Dữ liệu hệ thống phình to

iOS không cho máy tính nào nhìn vào bên trong Dữ liệu hệ thống hay xoá từng phần, nên không app Mac nào
dọn lẻ được. Cách luôn hiệu quả là **xoá máy rồi khôi phục**: xoá máy vứt hết rác, khôi phục backup chỉ đưa
về dữ liệu của bạn. ferret biến chuỗi bước đáng sợ đó thành 7 bước có kiểm tra:

<img src="docs/refresh.svg" alt="Kiểm tra, mã hoá, backup, xác minh, bạn xoá máy, khôi phục, đo lại" width="100%">

- Backup bắt buộc **mã hoá** (đó là cách giữ Keychain, mật khẩu Wi‑Fi, dữ liệu Sức khoẻ).
- Backup phải qua **6 bước kiểm tra** và được **nhân bản APFS** tức thì thì bước xoá máy mới mở.
- **Bạn** tự xoá máy trong Cài đặt iPhone. ferret không bao giờ làm việc đó, nên Apple ID và Find My vẫn do bạn giữ.
- Dừng giữa chừng lúc nào cũng được, lần sau mở lại làm tiếp.

Mở bằng phím <kbd>w</kbd> hoặc tab **Công cụ**.

## ⌨️ Lệnh

| Lệnh | Làm gì |
|---|---|
| `ferret` | Mở giao diện ở chế độ **dry-run**: chỉ xem, không xoá gì. Bấm một thao tác sẽ hỏi mở lại ở `--apply` |
| `ferret --apply` | Cho phép thay đổi thật. Mỗi thao tác vẫn hỏi xác nhận |
| `ferret status` | In thanh dung lượng rồi thoát |
| `ferret --demo` | Thử giao diện với một iPhone giả lập bị phình |
| `ferret lang [vi\|en]` | Đổi ngôn ngữ (không ghi gì thì mở bảng chọn) |
| `ferret update` | Cập nhật bản mới nhất từ GitHub |
| `ferret uninstall` | Gỡ ferret (lịch sử và backup vẫn được giữ) |
| `ferret --version` | Xem phiên bản |

**Phím:** <kbd>r</kbd> quét lại · <kbd>d</kbd> dry-run · <kbd>a</kbd> dọn thật · <kbd>m</kbd> đo lại · <kbd>w</kbd> làm mới máy · <kbd>l</kbd> ngôn ngữ · <kbd>q</kbd> thoát · <kbd>Space</kbd> chọn

## 🛡 An toàn

- **Mặc định dry-run.** Thay đổi thật cần `--apply` *và* một hộp xác nhận, con trỏ mặc định nằm ở **Huỷ**.
- **Không chạy gì trên iPhone.** ferret nói chuyện qua cáp bằng giao thức của chính Apple (qua `pymobiledevice3`).
- **Crash log được lưu trữ** ở `~/Library/Application Support/ferret/crashlogs` trước khi xoá.
- **Xoá & cài lại app luôn ghi danh sách cài lại trước**, kèm link App Store. App chat giữ dữ liệu trên máy (Zalo, WeChat, WhatsApp, Telegram…) được đánh dấu *cẩn thận*.
- **File mồi khi ép dọn cache** nằm ở `/.ferret-purge-filler`, bị xoá khi xong, khi lỗi hay khi bấm dừng; lần quét sau tự dọn nếu còn sót.
- **Không bao giờ ghi đè hay xoá backup.** Backup cũ được đổi tên. Mật khẩu do bạn gõ và không được lưu.
- **Mạng:** ferret kiểm tra bản mới trên GitHub tối đa 1 lần/ngày. Không gửi thông tin gì về bạn hay iPhone.

## 🤔 Dữ liệu hệ thống gồm những gì?

Mọi thứ iOS không xếp được vào app, ảnh hay tin nhắn: cache đồng bộ iCloud bị kẹt, bản cập nhật iOS tải dở
hoặc cài lỗi, log chạy vô hạn, cache Safari / video / bàn phím, và phần rác mà một số bản iOS không tự dọn.
Vì iOS khoá vùng này, ferret hiện nó thành một con số trung thực (*đã dùng − iOS − app*) và chỉ cho bạn
các bước làm nó nhỏ lại, đo từng bước một.

## Yêu cầu

- Một máy Mac (Apple silicon hoặc Intel) và cáp cho iPhone.
- iPhone đã mở khoá và tin cậy máy Mac này.
- Không cần gì thêm: trình cài đặt tự lấy [uv](https://docs.astral.sh/uv/), uv tự lấy Python 3.13 riêng cho ferret.

## Gỡ cài đặt

```bash
ferret uninstall
```

hoặc, khi không còn lệnh ferret:

```bash
curl -fsSL https://raw.githubusercontent.com/hoaiphongdev/ferret/main/install.sh | bash -s -- --uninstall
```

Dữ liệu vẫn nằm ở `~/Library/Application Support/ferret` cho tới khi bạn xoá thư mục đó.

## Ghi công

Xây trên [pymobiledevice3](https://github.com/doronz88/pymobiledevice3), [Textual](https://github.com/Textualize/textual) và [Rich](https://github.com/Textualize/rich).
Tinh thần “dry-run trước” lấy từ [Mole](https://github.com/tw93/Mole), công cụ dọn Mac.
ferret không liên kết với Apple. iPhone và iOS là thương hiệu của Apple Inc.

<div align="center"><sub>MIT License · làm với ♥ cho những chiếc iPhone hết chỗ</sub></div>
