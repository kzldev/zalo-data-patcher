#!/bin/zsh
set -eu
script="${0:A:h}/src/patcher.py"
if ! /usr/bin/xcode-select -p >/dev/null 2>&1; then
  print -u2 'Cần Xcode Command Line Tools. Chạy xcode-select --install rồi thử lại.'
  exit 1
fi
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
