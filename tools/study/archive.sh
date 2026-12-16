# Monthly reports archive (full route reports only). Source after store.sh.
# The PDFs live on the reports-archive branch, encrypted with the same study key, so nobody can read them
# from the public repo. Nothing is put on the live site unless tools/study/archive_public.txt says "on".
A="$RUNNER_TEMP/archive"
archive_open() {
  rm -rf "$A"
  if git ls-remote --exit-code --heads "https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git" reports-archive >/dev/null 2>&1; then
    git clone -q --depth 1 --branch reports-archive --single-branch "https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git" "$A"
  else
    mkdir -p "$A"; git -C "$A" init -q -b reports-archive; git -C "$A" remote add origin "https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git"
    printf 'Encrypted monthly run-time reports. Not for download. See tools/study/archive.sh on main.\n' > "$A/README.txt"
  fi
  git -C "$A" config user.name "Northern Beaches Bus Watch"; git -C "$A" config user.email "nbbuswatch@users.noreply.github.com"
}
archive_add() {  # $1 = YYYY-MM, $2 = route-reports.zip, $3 = first day, $4 = last day
  local t="$RUNNER_TEMP/arch_add"; rm -rf "$t"; mkdir -p "$t"
  unzip -q -o "$2" 'route-summary-report.pdf' 'routes/*-detailed.pdf' -d "$t"
  rm -rf "$A/$1"; mkdir -p "$A/$1"
  senc "$t/route-summary-report.pdf" "$A/$1/route-summary-report.pdf.enc"
  for f in "$t"/routes/*-detailed.pdf; do senc "$f" "$A/$1/$(basename "$f").enc"; done
  printf '{"month": "%s", "start": "%s", "end": "%s", "made": "%s"}\n' "$1" "$3" "$4" "$(TZ=Australia/Sydney date '+%Y-%m-%d %H:%M')" > "$t/month.json"
  senc "$t/month.json" "$A/$1/month.json.enc"
  local got=( "$A/$1"/*-detailed.pdf.enc ); echo "archived $1: ${#got[@]} route reports"
  rm -rf "$t"
}
archive_push() {  # $1 = message
  cd "$A"; git add -A; git commit -q -m "$1" || { cd - >/dev/null; return 0; }
  for t in 1 2 3 4 5; do git push -q origin HEAD:reports-archive && break; sleep $((t * 7)); git pull -q --rebase origin reports-archive; done
  cd - >/dev/null
}
archive_status() {  # month and file counts only, nothing from inside the reports
  local n=0
  for d in "$A"/20??-??; do
    n=$((n + 1)); local got=( "$d"/*-detailed.pdf.enc )
    echo "$(basename "$d"): ${#got[@]} route reports, summary $( [ -f "$d/route-summary-report.pdf.enc" ] && echo yes || echo no)"
  done
  echo "months archived: $n"
  echo "public switch: $(tr -d '[:space:]' < tools/study/archive_public.txt)"
}
archive_decrypt_all() {  # $1 = output folder: writes $1/YYYY-MM/*.pdf and month.json
  for d in "$A"/20??-??; do
    local m=$(basename "$d"); mkdir -p "$1/$m"
    for f in "$d"/*.enc; do local b=$(basename "$f"); sdec "$f" "$1/$m/${b%.enc}"; done
  done
}
site_clone() {  # light copy of main with only reports/ checked out
  git clone -q --depth 1 --filter=blob:none --sparse --branch main --single-branch "https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git" "$1"
  git -C "$1" sparse-checkout set reports
}
archive_is_public() { [ "$(tr -d '[:space:]' < tools/study/archive_public.txt 2>/dev/null)" = "on" ]; }
archive_publish() {  # decrypt everything and put it on main under reports/archive/ (only when the switch is on)
  archive_is_public || { echo "archive switch is off: nothing published"; return 0; }
  local site="$RUNNER_TEMP/site"; rm -rf "$site"
  site_clone "$site"
  git -C "$site" config user.name "Northern Beaches Bus Watch"; git -C "$site" config user.email "nbbuswatch@users.noreply.github.com"
  rm -rf "$site/reports/archive"; mkdir -p "$site/reports/archive"
  archive_decrypt_all "$site/reports/archive"
  python tools/study/archive_page.py "$site/reports/archive"
  find "$site/reports/archive" -name month.json -delete
  cd "$site"; git add -A reports/archive; git commit -q -m "Reports archive: publish monthly route reports" || { cd - >/dev/null; echo "no change"; return 0; }
  for t in 1 2 3 4 5 6; do git push -q origin HEAD:main && break; sleep $((t * 5)); git pull -q --rebase origin main; done
  cd - >/dev/null; echo "published"
}
archive_unpublish() {  # take reports/archive/ off the live site again (the encrypted copies stay)
  local site="$RUNNER_TEMP/site"; rm -rf "$site"
  site_clone "$site"
  git -C "$site" config user.name "Northern Beaches Bus Watch"; git -C "$site" config user.email "nbbuswatch@users.noreply.github.com"
  [ -d "$site/reports/archive" ] || { echo "nothing on the site"; return 0; }
  cd "$site"; git rm -q -r reports/archive; git commit -q -m "Reports archive: take off the site"
  for t in 1 2 3 4 5 6; do git push -q origin HEAD:main && break; sleep $((t * 5)); git pull -q --rebase origin main; done
  cd - >/dev/null; echo "taken off the site"
}
