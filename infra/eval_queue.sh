#!/usr/bin/env bash
# Eval queue (Days 10-12): runs the long answer evals one after another on the VM, unattended.
#
# Each line of the jobs file is one job (blank lines and # comments are skipped):
#   answers <run-id> <extra run_answers.py arguments...>     an answer run through the live API (backend:8000)
#   resume <run-id>                                          continue that run's newest unfinished folder
#   cache-replay <n>                                         evals/cache_check.py replay on the latest R7-fast run
#   cache-threshold                                          evals/cache_check.py threshold (dev + golden questions)
#
# What it does:
#   - turns the API's rate limits off for the runs (RATE_LIMIT_* = 0 in infra/.env, backend restarted) and back on
#     at the end, even when a job fails
#   - starts each run in its own container (name gw-q-<run-id>), on the compose network, repo mounted at /app
#   - a run that stops early (exit code 2: a daily rate limit, e.g. the judge's 1M tokens/day) is resumed every
#     30 minutes with --resume, up to 30 times (15 h), so it continues after the provider's daily reset
#   - writes one line per event to ~/eval-queue.status (what is running, finished, failed)
#
# Start (on the VM, inside ~/groundwork, one line):
#   nohup bash infra/eval_queue.sh infra/queue.txt > ~/eval-queue.log 2>&1 &
# Watch:  tail -n 20 ~/eval-queue.status     Stop:  pkill -f eval_queue.sh; docker rm -f $(docker ps -aq -f name=gw-q-)
set -u

JOBS_FILE=${1:?usage: eval_queue.sh <jobs file>}
# Overridable for a dry run against a staging API (TOGGLE_LIMITS=0 leaves the live backend alone)
REPO=${REPO:-$HOME/groundwork}
STATUS=${STATUS:-$HOME/eval-queue.status}
IMAGE=${IMAGE:-groundwork-backend}
API=${API:-http://backend:8000}
HEALTH=${HEALTH:-http://127.0.0.1:8000/api/health}
TOGGLE_LIMITS=${TOGGLE_LIMITS:-1}
NETWORK=infra_default
HARDWARE='Oracle VM A1.Flex 4 OCPU (ARM)'
RESUME_WAIT_S=${RESUME_WAIT_S:-1800}
MAX_RESUMES=${MAX_RESUMES:-30}  # a full 500 run needs more (~2.5 judge days): MAX_RESUMES=200

log() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" | tee -a "$STATUS"; }

wait_healthy() {
  for _ in $(seq 1 90); do
    curl -sf "$HEALTH" >/dev/null && return 0
    sleep 2
  done
  log "ERROR backend not healthy after 3 minutes"
  return 1
}

restart_backend() {
  (cd "$REPO/infra" && GIT_COMMIT=$(git -C "$REPO" rev-parse --short HEAD) docker compose up -d backend >/dev/null 2>&1)
  wait_healthy
}

rate_limits_off() {
  [ "$TOGGLE_LIMITS" = 1 ] || { wait_healthy; return; }
  sed -i '/^RATE_LIMIT_PER_IP_HOUR=/d;/^RATE_LIMIT_PER_DAY=/d' "$REPO/infra/.env"
  printf 'RATE_LIMIT_PER_IP_HOUR=0\nRATE_LIMIT_PER_DAY=0\n' >> "$REPO/infra/.env"
  restart_backend && log "rate limits OFF for the runs"
}

rate_limits_on() {
  [ "$TOGGLE_LIMITS" = 1 ] || return 0
  sed -i '/^RATE_LIMIT_PER_IP_HOUR=/d;/^RATE_LIMIT_PER_DAY=/d' "$REPO/infra/.env"
  restart_backend && log "rate limits back ON (defaults 10/IP/hour, 300/day)"
}

container() {  # container <name> <command...>
  docker rm -f "$1" >/dev/null 2>&1
  docker run --name "$1" --network "$NETWORK" -v "$REPO":/app -v "$HOME/hf-cache":/root/.cache/huggingface \
    -w /app "$IMAGE" "${@:2}" >> "$HOME/eval-queue.log" 2>&1
  local code=$?
  docker rm "$1" >/dev/null 2>&1
  return $code
}

unfinished_folder() {  # newest results/<run-id>__* folder without metrics.json
  for d in $(ls -1d "$REPO"/results/"$1"__* 2>/dev/null | sort -r); do
    [ -f "$d/metrics.json" ] || { echo "results/$(basename "$d")"; return; }
  done
}

run_answers() {  # run_answers <run-id> <args...>
  local id=$1; shift
  log "START $id $*"
  container "gw-q-$id" python -I evals/run_answers.py --run-id "$id" --api "$API" --hardware "$HARDWARE" "$@"
  pause_and_resume "$id" $?
}

resume_answers() {  # resume_answers <run-id>: continue the newest unfinished results/<run-id>__* folder
  local id=$1 folder; folder=$(unfinished_folder "$id")
  if [ -z "$folder" ]; then log "SKIP resume $id: no unfinished folder"; return; fi
  log "RESUME $id: $folder"
  container "gw-q-$id" python -I evals/run_answers.py --resume "$folder"
  pause_and_resume "$id" $?
}

pause_and_resume() {  # pause_and_resume <run-id> <exit code>: on a rate limit (2) wait and resume, then log the result
  local id=$1 code=$2 tries=0
  while [ $code -eq 2 ] && [ $tries -lt $MAX_RESUMES ]; do
    local folder; folder=$(unfinished_folder "$id")
    [ -n "$folder" ] || break
    tries=$((tries + 1))
    log "PAUSED $id (rate limit); resume $tries/$MAX_RESUMES in $((RESUME_WAIT_S / 60)) min: $folder"
    sleep $RESUME_WAIT_S
    wait_healthy || break
    container "gw-q-$id" python -I evals/run_answers.py --resume "$folder"
    code=$?
  done
  if [ $code -eq 0 ]; then
    log "DONE $id: $(tail -n 1 "$HOME/eval-queue.log")"
  else
    log "FAILED $id (exit $code); see ~/eval-queue.log"
  fi
}

cache_replay() {  # cache_replay <n>
  local r7; r7=$(ls -1d "$REPO"/results/R7-fast__* 2>/dev/null | sort -r | while read -r d; do
    [ -f "$d/metrics.json" ] && { echo "results/$(basename "$d")"; break; }; done)
  if [ -z "$r7" ]; then log "SKIP cache-replay: no finished R7-fast run"; return; fi
  log "START cache-replay $1 questions from $r7"
  if container gw-q-cache-replay python -I evals/cache_check.py replay --api "$API" --r7 "$r7" --n "$1"; then
    log "DONE cache-replay"
  else
    log "FAILED cache-replay; see ~/eval-queue.log"
  fi
}

cache_threshold() {
  log "START cache-threshold"
  if container gw-q-cache-threshold python -I evals/cache_check.py threshold; then
    log "DONE cache-threshold"
  else
    log "FAILED cache-threshold; see ~/eval-queue.log"
  fi
}

log "QUEUE START $JOBS_FILE (commit $(git -C "$REPO" rev-parse --short HEAD))"
trap 'rate_limits_on; log "QUEUE END"' EXIT
rate_limits_off || exit 1
while read -r kind rest; do
  case "$kind" in
    ""|\#*) continue ;;
    answers) # shellcheck disable=SC2086
      run_answers $rest ;;
    resume) resume_answers "$rest" ;;
    cache-replay) cache_replay "$rest" ;;
    cache-threshold) cache_threshold ;;
    *) log "SKIP unknown job: $kind $rest" ;;
  esac
done < <(grep -v '^[[:space:]]*$' "$JOBS_FILE")
