#!/bin/zsh
set -eu
script="${0:A:h}/src/patcher.py"

have_tools() {
  /usr/bin/xcode-select -p >/dev/null 2>&1 &&
    /usr/bin/xcrun --find python3 >/dev/null 2>&1 &&
    /usr/bin/xcrun --find swiftc >/dev/null 2>&1
}

ensure_tools() {
  if have_tools; then
    return
  fi
  if [[ ! -t 0 ]]; then
    print -u2 'Hãy mở Zalo-Data.command trong Terminal trên Mac để cài Command Line Tools.'
    return 1
  fi

  print 'Đang mở trình cài đặt của Apple. Bấm Install trong hộp thoại macOS.'
  if ! /usr/bin/xcode-select --install; then
    if have_tools; then
      return
    fi
    print -u2 'Chưa mở được trình cài đặt. Nếu macOS đang cài công cụ, hãy đợi xong rồi mở lại file này.'
    return 1
  fi

  print 'Script sẽ tự tiếp tục khi cài xong. Nếu bạn hủy cài đặt, bấm Ctrl+C để thoát.'
  local -i deadline=$((SECONDS + 1800))
  until have_tools; do
    if (( SECONDS >= deadline )); then
      print -u2 'Chưa thấy Command Line Tools sau 30 phút. Mở lại file này khi macOS cài xong.'
      return 1
    fi
    /bin/sleep 5
  done
  print 'Đã tìm thấy Command Line Tools.'
}

ensure_tools
if (( $# )); then
  exec /usr/bin/python3 "$script" "$@"
fi

print 'Zalo DATA · Kzldev'
print '1. Tạo hoặc cập nhật bản vá'
print '2. Mở bản vá'
print '3. Quay lại bản trước'
print '4. Kiểm tra bản đang chọn'
read 'action?Chọn [1]: '
case "${action:-1}" in
  1) command=install ;;
  2) command=open ;;
  3) command=rollback ;;
  4) command=status ;;
  *) exit 2 ;;
esac
read 'volume?Đường dẫn ổ đĩa [/Volumes/DATA]: '
volume="${volume:-/Volumes/DATA}"
if [[ "$command" == install ]]; then
  read 'source?Đường dẫn Zalo gốc [/Applications/Zalo.app]: '
  /usr/bin/python3 "$script" install "${source:-/Applications/Zalo.app}" "$volume"
else
  /usr/bin/python3 "$script" "$command" "$volume"
fi
