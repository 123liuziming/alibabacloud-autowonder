#!/usr/bin/env bash
# Use the existing deployment profile. The only cloud operations here are reads.
set +x
set -euo pipefail
umask 077
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
deploy="$here/../../deploying-autowonder-on-alibaba-cloud"
source "$deploy/scripts/lib.sh"

if [[ $# -lt 2 || ! -r $1 ]]; then
  echo "Usage: bash cms.sh MANIFEST list | MANIFEST prepare WORKSPACE [prepare.py options]" >&2
  exit 2
fi
manifest=$1
action=$2
shift 2
region=$(jq -er '.region | select(type == "string" and test("^[a-z][a-z0-9-]+$"))' "$manifest")
account=$(jq -er '.accountUid | tostring | select(test("^[0-9]+$"))' "$manifest")
jq -e '.cloudProfile == "auto-wonder"' "$manifest" >/dev/null || die "Unexpected cloud profile"
bind_auto_wonder_cloud_profile
load_alicloud_profile_credentials "$region"
# Bind both CLI and SDK credential names in this process, never in the caller.
export ALIBABA_CLOUD_ACCESS_KEY_ID="$ALICLOUD_ACCESS_KEY"
export ALIBABA_CLOUD_ACCESS_KEY_SECRET="$ALICLOUD_SECRET_KEY"
export ALIBABA_CLOUD_SECURITY_TOKEN="$ALICLOUD_SECURITY_TOKEN"
export ALIBABA_CLOUD_PROFILE="$AUTOWONDER_CLOUD_PROFILE"
actual=$(aliyun_cli sts GetCallerIdentity --region "$region" | jq -er '.AccountId | tostring')
[[ "$actual" == "$account" ]] || die "Account mismatch. Reconcile the deployment before continuing."
cms() {
  aliyun cms2 "$@" --profile "$AUTOWONDER_CLOUD_PROFILE" --region "$region" -o json \
    --user-agent "AutoWonder-Observability/1.0" </dev/null 2>/dev/null
}
case "$action" in
  list)
    [[ $# == 0 ]] || die "list takes no extra parameters"
    token=""
    for ((page_number=1; page_number<=100; page_number++)); do
      page=(workspace list)
      if [[ -n "$token" ]]; then page+=(--next-token "$token"); fi
      result=$(cms "${page[@]}") || die "Cannot list CMS workspaces"
      jq -cer --arg region "$region" '
        select(.success == true) | [.data.workspaces[]? | select(.regionId == $region) |
        {workspaceName, regionId}]' <<< "$result"
      next=$(jq -r '.data.nextToken // empty' <<< "$result")
      [[ -n "$next" ]] || break
      [[ "$next" != "$token" ]] || die "Repeated workspace page"
      [[ $page_number -lt 100 ]] || die "Incomplete workspace listing"
      token=$next
    done
    ;;
  prepare)
    [[ $# -ge 1 ]] || die "Specify a workspaceName"
    workspace=$1
    shift
    [[ "$workspace" =~ ^[a-zA-Z0-9][a-zA-Z0-9_.-]*$ ]] || die "Invalid workspace name"
    cms apm configuration get --workspace "$workspace" |
      "${AUTOWONDER_PYTHON:-python3}" "$here/prepare.py" "$@" --region "$region" --workspace "$workspace"
    ;;
  *) die "Expected list or prepare" ;;
esac
