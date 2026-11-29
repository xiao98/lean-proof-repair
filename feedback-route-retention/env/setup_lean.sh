#!/usr/bin/env bash
# Print the absolute path to the pinned Lean executable.
set -euo pipefail

project_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
toolchain=$(<"${project_root}/lean-toolchain")
version=${toolchain#leanprover/lean4:v}

fail() {
    printf 'Lean setup: %s\n' "$*" >&2
    exit 1
}

lean_matches() {
    local output
    [[ -x "$1" && ! -d "$1" ]] || return 1
    output=$("$1" --version 2>/dev/null) || return 1
    [[ "$output" == "Lean (version ${version},"* ]]
}

print_path() {
    local directory
    directory=$(cd -- "$(dirname -- "$1")" && pwd -P)
    printf '%s/%s\n' "$directory" "$(basename -- "$1")"
}

if [[ -n "${LEAN_BIN:-}" ]]; then
    lean_matches "$LEAN_BIN" || fail "LEAN_BIN must point to an executable Lean ${version} binary: $LEAN_BIN"
    print_path "$LEAN_BIN"
    exit 0
fi

cache_root=${XDG_CACHE_HOME:-${HOME:?HOME is unset; set XDG_CACHE_HOME}/.cache}/feedback-route-retention
release_dir="lean-${version}-linux"
installed_bin="${cache_root}/${release_dir}/bin/lean"

if lean_matches "$installed_bin"; then
    print_path "$installed_bin"
    exit 0
fi

path_lean=$(command -v lean || true)
if [[ -n "$path_lean" ]] && (cd -- "$project_root" && lean_matches "$path_lean"); then
    print_path "$path_lean"
    exit 0
fi

[[ "$(uname -s)" == Linux && "$(uname -m)" == x86_64 ]] ||
    fail "automatic installation requires Linux x86_64; set LEAN_BIN to your Lean ${version} executable"

case "$toolchain" in
    leanprover/lean4:v4.19.0)
        sha256=6fe3ce97a58f44e2b3567d455b994eacec5bfe9ae7774f2a573444480ba813fe
        ;;
    *) fail "no download checksum is configured for $toolchain" ;;
esac

for command in tar zstd sha256sum; do
    command -v "$command" >/dev/null || fail "install $command before using automatic setup"
done

mkdir -p -- "$cache_root"
staging_dir=$(mktemp -d "${cache_root}/.install.XXXXXXXX")
trap 'rm -rf -- "$staging_dir"' EXIT

archive_name="${release_dir}.tar.zst"
archive="${LEAN_ARCHIVE:-${staging_dir}/${archive_name}}"
if [[ -z "${LEAN_ARCHIVE:-}" ]]; then
    command -v curl >/dev/null || fail "install curl or set LEAN_ARCHIVE to an existing archive"
    url="https://github.com/leanprover/lean4/releases/download/v${version}/${archive_name}"
    curl --fail --location --silent --show-error --retry 3 --output "$archive" "$url"
fi

[[ -f "$archive" ]] || fail "archive not found: $archive"
actual_sha256=$(sha256sum < "$archive")
[[ "${actual_sha256%% *}" == "$sha256" ]] ||
    fail "SHA-256 mismatch for $archive (expected $sha256)"

tar --zstd -xf "$archive" -C "$staging_dir"
lean_matches "${staging_dir}/${release_dir}/bin/lean" ||
    fail "extracted Lean did not report version $version"

mv --no-clobber --no-target-directory -- "${staging_dir}/${release_dir}" "${cache_root}/${release_dir}"
lean_matches "$installed_bin" || fail "existing installation is invalid: ${cache_root}/${release_dir}"
print_path "$installed_bin"
