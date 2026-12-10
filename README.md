# Zalo DATA cho macOS

Tạo một bản Zalo riêng để cảnh báo dung lượng đo ổ đĩa bạn chọn. Bộ công cụ gồm script `Zalo-Data.command` và launcher `Mở Zalo DATA.app`.

## Tương thích

| Yêu cầu | Phạm vi |
| --- | --- |
| Zalo chính thức | Phiên bản **26.11.10**, build **26.11.10.3400** |
| macOS | Cần Xcode Command Line Tools. Đã thử trên **macOS 15.1, Apple Silicon**. |
| Ổ đĩa | Ổ đã gắn, có thể ghi và còn ít nhất **2 GiB** để cài lần đầu. Hồ sơ chat cần thêm dung lượng. |

Công cụ kiểm tra chữ ký của VNG và SHA-256 của tệp nguồn trước khi vá. Khi Zalo phát hành build khác, công cụ sẽ báo chưa hỗ trợ. Launcher tiếp tục mở bản sao đã được cài trên ổ đã chọn.

## Cài đặt và mở Zalo

1. Tải mã nguồn từ **Code → Download ZIP** trên GitHub rồi giải nén. Cài Zalo bản chính thức và gắn ổ muốn dùng, ví dụ ổ `DATA`.
2. Mở `Zalo-Data.command`. Nếu máy thiếu Command Line Tools, bấm **Install** trong hộp thoại của macOS và xác nhận theo yêu cầu của Apple. Giữ cửa sổ Terminal mở, script sẽ tự tiếp tục khi cài xong. Sau đó chọn **1. Tạo hoặc cập nhật bản vá** và nhập đường dẫn khi được hỏi. [Hướng dẫn của Apple](https://developer.apple.com/documentation/xcode/installing-the-command-line-tools/)
3. Trong Finder, chọn **Go → Go to Folder** (`⌘⇧G`) và mở thư mục `.zalo-data-patcher` trên ổ đã chọn, ví dụ `/Volumes/DATA/.zalo-data-patcher`. Mở **Mở Zalo DATA.app** hoặc kéo launcher vào Dock. Thoát Zalo gốc trước khi mở bản vá.
4. Đăng nhập trong bản vá. Lần cài đầu tạo hồ sơ trống. Lịch sử có sẵn phụ thuộc vào tính năng đồng bộ hoặc khôi phục của Zalo.

Nếu Finder không chạy được file `.command` đã tải, mở Terminal tại thư mục vừa giải nén và dùng lệnh sau. Đổi đường dẫn theo máy của bạn.

```sh
zsh ./Zalo-Data.command install /Applications/Zalo.app /Volumes/DATA
```

## Quay lại bản trước

Thoát bản vá đang mở, chạy `Zalo-Data.command` và chọn **3. Quay lại bản trước**. Hoặc chạy:

```sh
zsh ./Zalo-Data.command rollback /Volumes/DATA
```

Khi công cụ hỗ trợ thêm build Zalo, nó sẽ sao chép hồ sơ của bản vá đang dùng sang phiên bản mới. Mỗi phiên bản tiếp tục lưu chat trong hồ sơ riêng. Tin nhắn phát sinh sau khi chuyển phiên bản có thể chưa có trong hồ sơ cũ khi quay lại. Tuỳ chọn này có hiệu lực sau khi đã cài hai phiên bản được công cụ hỗ trợ.

Bản vá, launcher và hồ sơ riêng nằm trong `.zalo-data-patcher` trên ổ đã chọn. Zalo gốc và hồ sơ chat gốc nằm tại vị trí cũ. Nếu bản sao tự cập nhật và thay đổi tệp đã xác minh, launcher sẽ báo lỗi. Dùng **Quay lại bản trước** nếu đã có bản dự phòng.

Bản sao dùng chữ ký ad hoc được tạo trên máy trong lúc cài. Công cụ giữ cấu hình sandbox của Electron.

## Kiểm tra và báo lỗi

Nếu thấy lỗi JavaScript `conversion failure from undefined` ở `bootstrap.js`, chạy lại `Zalo-Data.command` rồi chọn **Tạo hoặc cập nhật bản vá**. Bản sửa chuyển thao tác mở trực tiếp `Zalo DATA.app` sang launcher để nạp đúng hồ sơ. Dùng **Mở Zalo DATA.app** làm lối mở trong Dock.

Bản đầu đã thử tạo và mở cửa sổ Zalo bằng launcher với hồ sơ trống. Luồng quay lại đã được kiểm tra bằng cấu hình mô phỏng hai phiên bản. Việc đăng nhập và đồng bộ hội thoại bằng bộ cài này chưa được kiểm thử.

```sh
zsh ./Zalo-Data.command status /Volumes/DATA
```

Khi mở issue, hãy ghi phiên bản macOS, loại chip, build Zalo và thông báo lỗi của script. Hồ sơ chat, mã QR, token và dữ liệu đăng nhập cần được giữ riêng. [Báo lỗi trên GitHub](https://github.com/kzldev/zalo-data-patcher/issues)

## Giấy phép

Mã nguồn công cụ và tài liệu được phát hành theo [MIT](LICENSE). Copyright © 2026 Kzldev. Zalo thuộc về chủ sở hữu tương ứng. Mỗi người dùng công cụ trên bản Zalo chính thức đã cài trên máy mình.
