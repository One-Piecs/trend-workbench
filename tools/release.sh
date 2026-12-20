#!/usr/bin/env bash
set -euo pipefail

# Fork release helper for One-Piecs/trend-workbench (OpenBar version conventions).
# Default mode bumps work/chan-market/package*.json and CHANGELOG.fork.md, commits
# "Release v<version>", tags v<version>, and pushes to trigger .github/workflows/release.yml.
# --build-only packages a local macOS arm64 ZIP without modifying git state or metadata.

BASE_REF="main"
BASE_REF_EXPLICIT=false
TIMESTAMP="$(TZ=Asia/Shanghai date '+%Y%m%d%H%M')"
VERSION_OVERRIDE=""
DRY_RUN=false
WATCH=false
ALLOW_DIRTY=false
BUILD_ONLY=false

usage() {
  cat <<'EOF'
Usage: tools/release.sh [options]

Default mode triggers .github/workflows/release.yml by computing
<upstream-base>.<YYYYMMDDHHMM> (Asia/Shanghai), updating
work/chan-market/package.json, work/chan-market/package-lock.json and
CHANGELOG.fork.md, committing, tagging v<version>, and pushing atomically.

Options:
  --base-ref <ref>           Git ref used to read upstream base version (default: main)
  --timestamp <YYYYMMDDHHMM> Timestamp suffix for version (default: current Asia/Shanghai time)
  --version <version>        Explicit 4-segment version override (X.Y.Z.N)
  --dry-run                  Validate version, branch, and release notes without mutating files
  --watch                    Wait for the triggered GitHub Actions Release run
  --allow-dirty              Allow uncommitted changes on tracked files
  --build-only               Build and verify a local macOS arm64 ZIP without git/metadata changes
  -h, --help                 Show this help message
EOF
}

while [ $# -gt 0 ]; do
  case "$1" in
    --base-ref)
      BASE_REF="${2:?missing value for --base-ref}"
      BASE_REF_EXPLICIT=true
      shift 2
      ;;
    --timestamp)
      TIMESTAMP="${2:?missing value for --timestamp}"
      shift 2
      ;;
    --version)
      VERSION_OVERRIDE="${2:?missing value for --version}"
      shift 2
      ;;
    --dry-run)
      DRY_RUN=true
      shift
      ;;
    --watch)
      WATCH=true
      shift
      ;;
    --allow-dirty)
      ALLOW_DIRTY=true
      shift
      ;;
    --build-only)
      BUILD_ONLY=true
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      usage >&2
      exit 1
      ;;
  esac
done

ROOT_DIR="$(git rev-parse --show-toplevel)"
cd "$ROOT_DIR"

py=""
for candidate in python3.15 python3.14 python3.13 python3.12 python3.11 python3 python; do
  if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c 'import hashlib; hashlib.file_digest' 2>/dev/null; then
    py="$candidate"
    break
  fi
done
if [ -z "$py" ]; then
  echo "Error: Python 3.11 or newer is required." >&2
  exit 1
fi

if [ "$BASE_REF_EXPLICIT" = false ] && ! git rev-parse -q --verify "${BASE_REF}^{commit}" >/dev/null 2>&1; then
  if git rev-parse -q --verify "origin/main^{commit}" >/dev/null 2>&1; then
    BASE_REF="origin/main"
  fi
fi

BRANCH="$(git branch --show-current || true)"
if [ "$BUILD_ONLY" = false ]; then
  if [ "$BRANCH" = "main" ]; then
    if [ "$DRY_RUN" = true ]; then
      echo "Warning: current branch is 'main' (auto-synced with upstream); fork releases must run from a non-main branch." >&2
    else
      echo "Error: fork releases cannot run from 'main'. Switch to a fork release branch (e.g. release/fork)." >&2
      exit 1
    fi
  elif [ "$DRY_RUN" = false ] && [ -z "$BRANCH" ]; then
    echo "Error: detached HEAD is not supported when tagging/pushing a release." >&2
    exit 1
  fi
fi

BASE_VERSION="$("$py" tools/release_meta.py resolve-base --ref "$BASE_REF")"
VERSION="$("$py" tools/release_meta.py compute-version --base-version "$BASE_VERSION" --timestamp "$TIMESTAMP" --version "$VERSION_OVERRIDE")"
TAG="v${VERSION}"
REPO="$(git remote get-url origin 2>/dev/null | sed -E 's#^git@github\.com:##; s#^https://github\.com/##; s#\.git$##' || true)"
REPO="${REPO:-One-Piecs/trend-workbench}"

echo "==> Target repository : ${REPO}"
echo "==> Mode              : $(if [ "$BUILD_ONLY" = true ]; then echo "local (--build-only)"; else echo "cloud (GitHub Actions)"; fi)"
echo "==> Branch            : ${BRANCH:-<detached>}"
echo "==> Base ref / version: ${BASE_REF} (${BASE_VERSION})"
echo "==> Release version   : ${VERSION} (tag: ${TAG})"

if [ "$BUILD_ONLY" = false ] && [ "$ALLOW_DIRTY" = false ]; then
  if ! git diff --quiet || ! git diff --cached --quiet; then
    echo "Error: tracked working tree has uncommitted changes. Commit or stash first, or pass --allow-dirty." >&2
    exit 1
  fi
fi

if [ "$BUILD_ONLY" = false ]; then
  if git rev-parse -q --verify "refs/tags/${TAG}" >/dev/null 2>&1; then
    echo "Error: local tag ${TAG} already exists." >&2
    exit 1
  fi
  if [ "$DRY_RUN" = false ]; then
    if [ -n "$(git ls-remote --tags origin "refs/tags/${TAG}")" ]; then
      echo "Error: remote tag ${TAG} already exists on origin." >&2
      exit 1
    fi
    if [ "$WATCH" = true ] && { ! command -v gh >/dev/null 2>&1 || ! gh auth status >/dev/null 2>&1; }; then
      echo "Error: GitHub CLI (gh) is missing or not authenticated." >&2
      exit 1
    fi
  fi
fi

TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/tw-release-XXXXXX")"
trap 'rm -rf "$TMP_DIR"' EXIT

# Validate CHANGELOG.fork.md using a temporary copy before mutating the repo.
cp "$ROOT_DIR/CHANGELOG.fork.md" "$TMP_DIR/CHANGELOG.fork.md"
"$py" tools/release_meta.py prepare-notes \
  --changelog "$TMP_DIR/CHANGELOG.fork.md" \
  --version "$VERSION" \
  --base-version "$BASE_VERSION" \
  --out "$TMP_DIR/release-notes.md" \
  --promote

if [ "$DRY_RUN" = true ]; then
  echo "==> Dry run OK: ready for ${TAG} (no files, commits, or tags were modified)."
  exit 0
fi

if [ "$BUILD_ONLY" = true ]; then
  if [ "$(uname -s)" != "Darwin" ] || [ "$(uname -m)" != "arm64" ]; then
    echo "Error: --build-only currently supports Apple silicon macOS hosts only." >&2
    exit 1
  fi
  if [ ! -d "$ROOT_DIR/work/chan-market/node_modules" ]; then
    echo "==> Installing chan-market dependencies..."
    npm ci --prefix work/chan-market --ignore-scripts --no-audit --no-fund
  fi
  node_dir="$ROOT_DIR/.build/node-mac"
  if [ ! -x "$node_dir/bin/node" ]; then
    echo "==> Fetching verified darwin-arm64 Node runtime..."
    "$py" work/local-workbench/fetch_runtime.py darwin-arm64 "$node_dir"
  fi
  echo "==> Building native macOS launcher..."
  bash work/local-workbench/macos/build-native.sh .build/TrendWorkbench
  output="dist/Trend-Workbench-v${VERSION}-macos-arm64.zip"
  echo "==> Packaging ${output}..."
  TREND_WORKBENCH_VERSION="$VERSION" "$py" work/local-workbench/macos/package_app.py \
    --launcher .build/TrendWorkbench \
    --node-dir "$node_dir" \
    --output "$output"
  echo "==> Verifying archive integrity and version..."
  "$py" work/local-workbench/macos/verify_archive.py "$output"
  "$py" tools/release_meta.py verify-archive-version --archive "$output" --version "$VERSION" --platform macos
  shasum -a 256 "$output"
  echo "==> Local build verified: ${output}"
  exit 0
fi

"$py" tools/release_meta.py bump-version --version "$VERSION" --root "$ROOT_DIR"
"$py" tools/release_meta.py prepare-notes \
  --changelog "$ROOT_DIR/CHANGELOG.fork.md" \
  --version "$VERSION" \
  --base-version "$BASE_VERSION" \
  --out "$TMP_DIR/release-notes.md" \
  --promote

echo "==> Committing ${TAG} metadata and pushing branch + tag atomically..."
git add work/chan-market/package.json work/chan-market/package-lock.json CHANGELOG.fork.md
git commit -m "Release ${TAG}"
git tag -a "${TAG}" -m "Trend Workbench ${TAG}"
git push --atomic origin "HEAD:refs/heads/${BRANCH}" "${TAG}"

HEAD_SHA="$(git rev-parse HEAD)"
echo "==> Pushed tag ${TAG}. GitHub Actions will build, verify, and publish:"
echo "    https://github.com/${REPO}/actions"

if [ "$WATCH" = true ]; then
  echo "==> Waiting for GitHub Actions Release run for ${TAG}..."
  RUN_ID=""
  for _ in $(seq 1 20); do
    RUN_ID="$(
      gh run list --repo "${REPO}" --commit "${HEAD_SHA}" --limit 10 --json databaseId,headSha,headBranch,workflowName | "$py" -c '
import json, sys
sha, tag = sys.argv[1], sys.argv[2]
for item in json.load(sys.stdin):
    if item.get("headSha") == sha and item.get("headBranch") == tag and item.get("workflowName") == "Release":
        print(item["databaseId"])
        break
' "$HEAD_SHA" "$TAG"
    )"
    if [ -n "$RUN_ID" ]; then
      break
    fi
    sleep 3
  done
  if [ -z "$RUN_ID" ]; then
    echo "Error: timed out waiting for GitHub Actions Release run for tag ${TAG}." >&2
    exit 1
  fi
  gh run watch "$RUN_ID" --repo "${REPO}" --exit-status
  gh release view "$TAG" --repo "${REPO}" --json url --jq .url
fi
