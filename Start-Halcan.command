#!/bin/zsh
# Launch only this Django project on the Mac's loopback interface.
set -eu
cd "${0:A:h}"
if [[ -x .venv/bin/python3 ]]; then
  python_path="$PWD/.venv/bin/python3"
elif [[ -x /Library/Frameworks/Python.framework/Versions/3.14/bin/python3 ]]; then
  python_path=/Library/Frameworks/Python.framework/Versions/3.14/bin/python3
else
  python_path="$(command -v python3)"
fi
"$python_path" manage.py check
"$python_path" manage.py migrate --check || {
  printf '%s\n' 'Apply pending migrations before starting the site.'
  exit 1
}
printf '%s\n' 'Open http://127.0.0.1:8020/ in your browser. Press Control-C to stop.'
exec "$python_path" manage.py runserver 127.0.0.1:8020
