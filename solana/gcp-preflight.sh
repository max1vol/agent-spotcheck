#!/bin/sh
# Local checks only. Never print account IDs, project IDs or tokens.
set -eu

cli=${GCLOUD_BIN:-"$HOME/.local/opt/spotcheck-gcloud/bin/gcloud"}
if [ ! -x "$cli" ] && [ -z "${GCLOUD_BIN:-}" ]; then
    cli=$(command -v gcloud || true)
fi
if [ ! -x "$cli" ]; then
    echo "Google Cloud CLI unavailable. Set GCLOUD_BIN to the gcloud executable." >&2
    exit 2
fi

export CLOUDSDK_COMPONENT_MANAGER_DISABLE_UPDATE_CHECK=true
export CLOUDSDK_CORE_DISABLE_USAGE_REPORTING=true CLOUDSDK_CORE_DISABLE_PROMPTS=true
export CLOUDSDK_CORE_CHECK_GCE_METADATA=false CLOUDSDK_CORE_DISABLE_FILE_LOGGING=true
echo "Google Cloud CLI found."
active=
project=${CLOUDSDK_CORE_PROJECT:-}
# Avoid initialising a fresh user configuration just to report that it is empty.
if [ -d "${CLOUDSDK_CONFIG:-$HOME/.config/gcloud}" ]; then
    active=$("$cli" auth list --filter='status:ACTIVE' --format='value(status)' 2>/dev/null) ||
        { echo "Cannot read local account status." >&2; exit 2; }
    project=$("$cli" config get-value project 2>/dev/null) ||
        { echo "Cannot read local project selection." >&2; exit 2; }
fi
status=0
if [ "$active" = ACTIVE ]; then
    echo "A credentialed account is selected."
else
    echo "No active credentialed account."
    status=1
fi
case "$project" in
    ''|'(unset)') echo "No project selected."; status=1 ;;
    *) echo "A project is selected." ;;
esac
echo "Cloud access, billing, hardware and attestation remain unchecked."
exit "$status"
