# Helpers for the private run-time study (sourced by the rt-* workflows).
# Study files live on the study-store branch of this repo, encrypted. The key is derived from a repo secret, so
# only these workflows can read them. Files sent in from outside are encrypted to the public key below instead.
set -e; shopt -s nullglob
: "${STUDY_SECRET:?missing}"
export SK=$(printf 'nbw-study-v1:%s' "$(echo "$STUDY_SECRET" | tr -d '[:space:]')" | sha256sum | cut -c1-64)
S="$RUNNER_TEMP/store"
store_open() {
  rm -rf "$S"
  if git ls-remote --exit-code --heads "https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git" study-store >/dev/null 2>&1; then
    git clone -q --depth 1 --branch study-store --single-branch "https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git" "$S"
  else
    mkdir -p "$S"; git -C "$S" init -q -b study-store; git -C "$S" remote add origin "https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git"
  fi
  git -C "$S" config user.name "Northern Beaches Bus Watch"; git -C "$S" config user.email "nbbuswatch@users.noreply.github.com"
}
store_push() {  # $1 = message
  cd "$S"; git add -A; git commit -q -m "$1" || { cd - >/dev/null; return 0; }
  for t in 1 2 3 4 5 6; do git push -q origin HEAD:study-store && break; sleep $((t * 7)); git pull -q --rebase origin study-store; done
  cd - >/dev/null
}
senc() { openssl enc -aes-256-cbc -pbkdf2 -iter 200000 -salt -in "$1" -out "$2" -pass env:SK; }
sdec() { openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -in "$1" -out "$2" -pass env:SK; }
key_pem() {  # writes the private key to $1
  sdec "$S/key.pem.enc" "$1"
}
hdec() {  # hybrid decrypt: $1.enc + $1.key -> $2
  local k="$RUNNER_TEMP/k.bin" p="$RUNNER_TEMP/priv.pem"
  key_pem "$p"; openssl pkeyutl -decrypt -inkey "$p" -pkeyopt rsa_padding_mode:oaep -in "$1.key" -out "$k"
  openssl enc -d -aes-256-cbc -pbkdf2 -in "$1.enc" -out "$2" -pass file:"$k"; rm -f "$k" "$p"
}
