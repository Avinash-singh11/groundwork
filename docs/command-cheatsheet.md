# Command cheatsheet

Commands the owner has run and understood, grouped by tool. Added by `/wrap` after each session.
Format: command | what it does | when to use it. Windows PowerShell unless the tool says otherwise.

## Git (run manually, on `main`)
| Command | What it does | When to use it |
| --- | --- | --- |
| `git status` | Shows changed, staged and untracked files | Before every `git add` (check `.env` is not listed) |
| `git diff` | Shows line-by-line changes not yet staged | Before committing, to review your own work |
| `git add <file1> <file2>` | Stages only the named files (never `git add .`) | After reviewing each file with `git diff <file>` |
| `git add -p` | Stages a file chunk by chunk, so you pick which edits go in | When a file has two unrelated changes |
| `git diff --staged` | Shows exactly what the next commit will contain | Right before `git commit` |
| `git restore --staged <file>` | Un-stages a file you added by mistake | When `git status` shows a wrong file staged |
| `git commit -m "message"` | Saves a snapshot with a message | After staging |
| `git push origin main` | Uploads your commits to GitHub's `main` | End of the session |
| `git push -u origin main` | Same, and remembers the remote so later `git push` works | First push only |
| `git pull --rebase origin main` | Brings in new commits and replays yours on top | When a push is rejected, or on a second machine |
| `git log --oneline` | Lists commits, one per line | To see history, and to check whether today's work is committed |
| `git status -s -uall` | Short status (`M` modified, `??` untracked) and lists every file inside new folders (`-uall` = untracked all; plain status collapses a new folder to one line) | When a new folder's files do not show up |
| `ping github.com` (Ctrl+C to stop) | Checks the laptop can reach GitHub | Push failed with `Could not resolve host: github.com` = offline/DNS; reconnect, then push again (commits are safe locally) |
| `Your branch is ahead of 'origin/main' by N commits` (in `git status`) | N commits are saved locally but not uploaded | Run only `git push origin main`; never re-run `git commit` (it says "nothing to commit") |
| `git --no-pager diff <file>` | Shows the diff straight in the terminal, without the `:` pager that needs `q` | When the diff output gets cut off |
| `git diff --cached --name-only` | Lists only the names of files that are staged | Quick check that no `.env` or key is staged |
| `git rm --cached <file>` | Stops tracking a file but keeps it on disk (then `.gitignore` keeps it out) | A file was committed by mistake and should stay local. History still contains it |
| `Ctrl+C` (when the prompt shows `>>`) | Leaves PowerShell's "waiting for more input" mode (an unclosed quote or bracket) | When a pasted command leaves you stuck on `>>` |
| `git diff --staged --stat` | Lists the staged files with line counts (`--stat` = summary, not every line) | Quick check that exactly the intended files are staged |
| `git restore results/` | Brings back every tracked file under `results/` that was deleted or edited (untracked files are not touched) | A cleanup line pasted twice deleted committed run folders on the VM |
| `cd ~/groundwork && sudo rm -rf results/<run folders> && git restore results/leaderboard.md && git pull` (VM) | Deletes VM copies of runs already committed from the laptop (`sudo`: the container wrote them as root), then pulls | After committing VM results on the laptop |
| `git clone --mirror "<repo folder>" "<backup>.git"` | Copies every commit and branch (no working files) into a backup | Before anything that rewrites history; keep it about a week |
| `git clone --no-local "<repo folder>" "<new folder>"` | Makes a real, independent copy (`--no-local` = copy objects, do not link them) | A fresh clone for git filter-repo, which refuses to run anywhere else |
| `& <venv python> -I <venv>\Lib\site-packages\git_filter_repo.py --invert-paths --path <file> --replace-text <rules.txt>` (inside the fresh clone) | Rewrites every commit: `--path X --invert-paths` keeps everything except X; `--replace-text` swaps each `old==>new` line in every version of every file; empty commits vanish | Removing private files or lines from all history. "Refusing to destructively overwrite" = not a fresh clone: never add `--force`, use the clone |
| `git log --all --oneline -- <file>` | Lists every commit that ever touched that file | Checking a file is really gone from history (expect nothing) |
| `git log --all -p \| Select-String "word1\|word2"` | Searches every line of every version for those words (PowerShell; regex, case-insensitive) | Final check before a repo goes public |
| `git remote add origin <url>` | Adds the GitHub address back (filter-repo removes it on purpose) | After a rewrite, before pushing |
| `git push --force origin main` | Replaces GitHub's history with yours (`+ old...new (forced update)`) | Only after a deliberate history rewrite, on a private, unshared repo |
| `git fetch origin; git reset --hard origin/main` | Downloads GitHub's history and makes the folder match it exactly (discards local changes to tracked files) | Other copies (laptop folder, VM) after a force-push; check `git status` is clean first |
| `cd X; command` in PowerShell | If `cd` fails, the next command still runs in the CURRENT folder | Check the folder exists first (`Test-Path X`) before chaining risky commands |
| `LF will be replaced by CRLF` warning | Git on Windows converts line endings on checkout; harmless | Ignore, or add a `.gitattributes` later |
| `no changes added to commit` (after `git commit`) | Nothing was staged: `git commit` saves only what `git add` staged | Run `git add <files>` first; `git diff --staged --stat` must list them before you commit |
| `git checkout -- <file>` | Older spelling of `git restore <file>`: throws away local edits to that one tracked file | VM: `results/leaderboard.md` blocks a pull |
| `untracked working tree files would be overwritten by merge` (on `git pull`) | Files exist locally but untracked, and the pull brings the same paths from git | VM after a run folder was committed from the laptop: move the VM copy aside (`sudo mv <folder> ~/vm-backup/`), then pull |

## SSH and the Oracle VM (PowerShell on the laptop; the VM runs Ubuntu 24.04)
| Command | What it does | When to use it |
| --- | --- | --- |
| `New-Item -ItemType Directory -Force $HOME\.ssh` | Makes the `.ssh` folder (`-Force` = no error if it exists) | Before the first `ssh-keygen`, if it fails with "No such file or directory" |
| `ssh-keygen -t ed25519 -f $HOME\.ssh\oracle_groundwork` | Makes a key pair: private file (stays on the laptop) and `.pub` (goes to Oracle). `-t` = key type, `-f` = file path | Once per server. Never re-run on the same path: it overwrites the key |
| `Get-Content $HOME\.ssh\oracle_groundwork.pub` | Prints the public key (one line) | To paste it into the Oracle "Add SSH keys" box |
| `ssh -i $HOME\.ssh\oracle_groundwork ubuntu@<ip>` | Logs in to the VM. `-i` = which private key, `ubuntu` = login user, `<ip>` = VM public IP | Every time you work on the VM |
| `free -h` (on the VM) | Shows memory in human-readable units (`-h`) | To check the VM size (about 23 Gi) |
| `df -h /` (on the VM) | Shows disk size and use of the main disk | To check the 150 GB boot volume (shows 145G) |
| `exit` (on the VM) | Leaves the VM, back to the laptop prompt | When done |
| `yes` (at "Are you sure you want to continue connecting?") | Trusts the VM's host key and saves it in `known_hosts` | First SSH login only; if it appears again later, the VM changed or something is wrong |
| `scp -i $HOME\.ssh\oracle_groundwork <local file> ubuntu@<ip>:<remote path>` | Copies a file laptop -> VM over SSH | Sending the Kaggle token to the VM |
| `scp -i $HOME\.ssh\oracle_groundwork -r "ubuntu@<ip>:~/groundwork/results/<run folder>" results/` | Copies a folder VM -> laptop (`-r` = whole folder; `*` works inside the quotes) | After every eval run on the VM. Run it on the LAPTOP (prompt `PS C:\...>`), never on the VM |
| `scp -i ... -r "ubuntu@<ip>:<path1>" "ubuntu@<ip>:<path2>" results/` | Copies several remote folders in one go; EVERY remote path needs the real IP | Two run folders at once. Error `hostname contains invalid characters` = a `<ip>` placeholder was left in one path |
| `date; <command>` (VM) | Prints the current time, then runs the command (`;` = one after another) | Measuring progress per minute, e.g. twice 5 min apart around the index-progress query |
| `ssh ... ubuntu@<ip> "mkdir -p ~/.kaggle && chmod 700 ~/.kaggle"` | Runs one command on the VM without opening a shell | Quick one-off setup |
| `chmod 600 <file>` / `chmod 700 <dir>` (VM) | Makes a file/folder readable only by you | Secrets such as the Kaggle token or infra/.env |
| `sudo reboot` (VM) | Restarts the VM; Postgres comes back by itself (`restart: unless-stopped`) | When the login banner says "System restart required". After it, warm the cache before timing |
| `sudo rm -rf results/<run folder>` (VM) | Deletes a folder the container wrote as root | VM cleanup after the run is committed from the laptop |
| `git -C ~/groundwork pull` (VM) | Brings the newest code to the VM (`-C` = run git in that folder) | After every push from the laptop. The VM never commits |
| `git restore results/leaderboard.md` (VM) | Throws away the VM's local edit of a tracked file | Before `git pull` when pull says "local changes would be overwritten" |
| `mkdir -p ~/vm-backup && sudo mv results/<run1> results/<run2> ~/vm-backup/` (VM, in ~/groundwork) | Moves VM copies of committed runs out of the repo instead of deleting them (`-p` = no error if it exists; `sudo`: root-owned) | Before `git pull` when pull says untracked files "would be overwritten by merge" |
| `git log --oneline -1` (VM) | Shows the commit the VM is on | After every pull: if it is not the commit you pushed, the pull failed and a rebuild would use old code |
| `until <check>; do sleep 30; done; <then>` (VM) | Repeats a check every 30 s, then runs the next command | Waiting for a long background job, e.g. grep the final log line |
| `watch -n 60 'docker logs gw-r4b 2>&1 \| grep -E "rerank of\|questions\|saved\|recall@10=\|Traceback" \| tail -8'` (VM) | Re-runs the command every 60 s full screen (Ctrl+C to leave); `grep -E "a\|b"` keeps lines matching any word; `tail -8` keeps the newest lines on a short screen | Watching a long job without retyping. A short panel cuts lines off: `tail` fixes it |
| Prompt check: `ubuntu@groundwork-vm:~$` = VM, `PS C:\...>` = laptop | scp run on the VM fails with `Identity file /home/ubuntu.sshoracle_groundwork not accessible` + `Permission denied (publickey)` | Before scp: run it on the machine that RECEIVES the files; `exit` first if on the VM |
| `ssh -i $HOME\.ssh\oracle_groundwork -N -o ServerAliveInterval=30 -L 8010:127.0.0.1:8000 ubuntu@<ip>` | SSH tunnel: laptop port 8010 -> the VM's 127.0.0.1:8000 (the API) through the encrypted link. `-N` = no remote shell, `-L local:host:remote` = forward a port, `ServerAliveInterval=30` = a keep-alive every 30 s so an idle tunnel is not dropped | Every frontend dev session. Silent window = working; leave it open. `bind ... Address already in use` = port taken (use 8011 + `BACKEND_URL` in frontend/.env.local) |
| Deploy from a VM shell: run only the part inside the quotes (`cd ~/groundwork && git pull && ...`); on the VM write `$(...)`, not `\$(...)` | The quoted `ssh ... "cmd"` form is for the laptop; run on the VM it SSHes into itself with a key that only exists on the laptop (`Identity file ... not accessible`, `Permission denied (publickey)`) | Check the prompt first |
| Code must be pushed before the VM pulls | `git pull` on the VM only gets what is on GitHub | Order: laptop commit + push, then VM pull + rebuild |
| Oracle console: Instance -> Networking -> Subnet -> Security list -> Add Ingress Rules (Source CIDR `0.0.0.0/0`, TCP, Destination Port `80`, then `443`, Stateless unchecked) | Opens the cloud firewall for web traffic | Once, before HTTPS. Common mistake: port in Source Port Range, or an Egress rule |
| `sudo iptables -L INPUT -n --line-numbers` (VM) | Lists the VM's own firewall rules in order (`-n` numbers only); the last one is REJECT | Before adding a rule, to find the REJECT line number N |
| `sudo iptables -I INPUT N -p tcp -m multiport --dports 80,443 -m conntrack --ctstate NEW -j ACCEPT` (VM) | Inserts an allow rule at position N, above REJECT (first match wins) | Opening 80/443 now (lost on reboot). `-A` would append below REJECT and never match |
| `sudo sed -i '/--dport 22 -j ACCEPT/a <rule>' /etc/iptables/rules.v4` (VM) | Adds the same rule to the saved file, right after the SSH rule, so it survives reboots | Persisting the rule (not `netfilter-persistent save`, which would also save Docker's rules) |
| `sudo grep -n "dports 80,443\|dport 22 -j" /etc/iptables/rules.v4` (VM) | Shows the saved SSH rule and the new web rule with line numbers | Checking the sed worked (expect two consecutive lines) |
| `mkdir -p ~/porttest && cd ~/porttest && sudo python3 -m http.server 80` (VM) | Throwaway web server on port 80 from an empty folder | Proving a port is reachable before Caddy (Ctrl+C to stop) |
| `nslookup <name>` (laptop) | Asks DNS which IP a name points to | After creating the DuckDNS record |
| `do-release-upgrade` banner on login | Offer to move to the next Ubuntu LTS | Ignore on this VM: a major upgrade can break Docker and the database |

## Docker and Docker Compose (on the VM)
| Command | What it does | When to use it |
| --- | --- | --- |
| `docker run hello-world` | Pulls a tiny image and runs it once | Check Docker works after install |
| `docker run --rm -v ~/groundwork:/app -w /app python:3.12-slim sh -c "..."` | Throwaway container: `--rm` deletes it after, `-v host:container` shares a folder, `-w` sets the working folder | Running project scripts on the VM without installing Python there |
| `... --network host --env-file infra/.env ...` | Container uses the VM's network (reaches Postgres on 127.0.0.1) and gets POSTGRES_PASSWORD from the file | Any script that talks to the database |
| `docker run -d --name gw-load ...` | Runs in the background (`-d`) with a name; survives SSH drops | Jobs longer than a few minutes (loading, index builds) |
| `docker logs -f gw-load` / `docker logs gw-load \| tail -3` | Follow the output live (Ctrl+C only stops watching) / print the last lines once | Checking a background job |
| `docker logs --tail 2 gw-load-src` | Prints only the last 2 log lines of a container | A quick "is it done?" check; an HNSW build prints its line only at the end |
| Text in `( )` after a command | Explanations are not part of the command: bash reads `(` as syntax and fails with `syntax error near unexpected token '('` | Copy only what is inside the code block |
| `docker ps` / `docker ps --filter name=gw-index` | Lists running containers and their status | Is it still running? Is the db `healthy`? |
| `docker rm gw-load` | Removes a finished container so the name can be reused | After a `-d` job ends |
| `docker stats --no-stream groundwork-db` | One snapshot of CPU, memory and disk I/O | Is a long job working or stuck? |
| `cd ~/groundwork/infra && docker compose up -d` | Starts (or recreates after a config change) the services in docker-compose.yml; data stays in the volume | First start, and after editing the compose file |
| `docker exec groundwork-db df -h /dev/shm` | Runs a command inside a running container | Check the shared-memory size (10G) |
| `pip install -q kaggle==2.2.5 six` (inside a container) | Pinned Kaggle CLI plus its missing dependency | The newest kaggle release crashed with `No module named 'six'` |
| `cd ~/groundwork/infra && docker compose build db` | Builds our own image from `infra/db/Dockerfile` (the `build:` line) and tags it with the `image:` name | After editing the Dockerfile (e.g. adding pg_search) |
| `docker compose up -d db && docker compose ps` | Recreates only the db container on the new image; the data volume is kept | After `docker compose build db` |
| `docker ps -a --filter name=gw-bm25` | Shows a container even after it stopped: `Up` = running, `Exited (0)` = finished OK, `Exited (1)` = failed | Is a background job done? |
| `docker rm <name>` fails "container is running" | You cannot remove a running container; with `&&` the next command is skipped too | Wait for `Exited`, then remove |
| `docker logs gw-r4 2>&1 \| grep recall` | `2>&1` sends stderr (where Python warnings and errors go) into the pipe too, so grep sees every line | grep on docker logs shows nothing or only warnings |
| `docker ps -a --filter name=gw-r4b && docker logs gw-r4b 2>&1 \| tail -30` | Status of one job (running or exited with code) + its last 30 lines, unfiltered | A filtered watch shows nothing new: check if it finished or crashed |
| `docker ps -q --filter ancestor=python:3.12-slim \| xargs -r docker stop` | Stops every running container made from the python image (`-q` = ids only, `xargs -r` = skip if none); the db container is untouched | Two jobs ran at once and spoiled timing; stop all and rerun one at a time |
| `-v ~/hf-cache:/root/.cache/huggingface` (in `docker run`) | Keeps Hugging Face model downloads on the VM disk, so the next container does not download again | Any job that loads a model (encoder, reranker) |
| A name conflict: `container name "/gw-r4b" is already in use` | A container with that name exists (running or exited) | `docker rm <name>` after it has exited, or pick a new name |
| `cd ~/groundwork/infra && GIT_COMMIT=$(git rev-parse --short HEAD) docker compose up -d --build backend` | Builds the API image from `backend/Dockerfile` (`--build`), stamps it with the current commit (`$(...)` runs git and pastes its output), starts it in the background (`-d`) after the db is healthy | After every `git pull` that changed backend code |
| `docker compose logs -f backend` / `docker compose logs --tail 30 backend` | Live API logs (Ctrl+C stops watching) / the last 30 lines | Startup check (`Application startup complete`), or when a request fails |
| `docker compose ps` | Lists this compose file's services, their state and health | Is the API up? |
| `docker compose restart backend` | Restarts the API container without rebuilding | After changing ../.env (keys) |
| `docker compose ps` | Status of each service; `(health: starting)` / `(healthy)` / `(unhealthy)` come from the healthcheck | After every deploy (healthy about 60-90 s after start) |
| `docker inspect --format '{{json .State.Health.Log}}' groundwork-backend` | The last healthcheck results with exit codes and errors | When a container shows `(unhealthy)` |
| `docker exec groundwork-backend printenv CORS_ORIGINS` | Prints one environment variable as the RUNNING container sees it | Checking a setting really reached the container |
| `echo 'NAME=value' >> ~/groundwork/infra/.env` | Appends a setting (`>>` appends; a single `>` would erase the file and its password) | Adding API_DOMAIN, CORS_ORIGINS |
| `docker compose up -d backend` | Recreates the container when its settings changed (`Recreated`) | After editing infra/.env |
| `docker run --rm -e API_DOMAIN=test.example -v ~/groundwork/infra/caddy/Caddyfile:/etc/caddy/Caddyfile:ro caddy:2.11-alpine sh -c "caddy version && caddy validate --config /etc/caddy/Caddyfile"` | One-off container: prints the Caddy version and checks the config without starting a server | Before starting Caddy, or after editing the Caddyfile |
| `docker compose up -d caddy && docker compose logs -f caddy` | Starts Caddy and follows its log; wait for `certificate obtained successfully`, then Ctrl+C | First HTTPS start |
| `docker compose stop caddy` | Stops Caddy | When the certificate check fails: fix the firewall first (Let's Encrypt allows only a few failures per hour) |
| `docker compose logs caddy --tail 3` | Last access-log lines: client IP, path, status | Seeing your own request arrive through HTTPS |

## The API (Day 5; on the VM unless marked)
| Command | What it does | When to use it |
| --- | --- | --- |
| `scp -i <ORACLE_SSH_KEY_PATH> .env ubuntu@<ORACLE_VM_IP>:~/groundwork/.env` (laptop PowerShell, from the repo folder; the two values are in .env) | Copies the laptop's git-ignored .env (API keys) to the VM over SSH; it is never committed | Once, and after a key changes |
| `curl -s localhost:8000/api/health` | Asks the API whether it can reach Postgres: `{"status":"ok"}` | First check after a start |
| `curl -s -i localhost:8000/api/health` | `-i` also prints the status line and headers (`HTTP/1.1 200 OK`, `content-length`) | The body looks empty: the headers prove what the server sent |
| `curl: (56) Recv failure: Connection reset by peer` right after `up -d` | The container is `Started` but the app is still loading (encoder, Langfuse, DB pool); Docker's port forwarder resets the connection | Wait for `Application startup complete` in the logs, check health, then send requests |
| `cd ~/groundwork && git pull && cd infra && GIT_COMMIT=$(git rev-parse --short HEAD) docker compose up -d --build backend` | Pull + rebuild + restart in one line; `&&` stops at the first failure; only the code layer rebuilds (under 1 s) | Every backend deploy |
| `<NAME>` in a command I give you | A placeholder: replace the whole `<...>` with the real value. PowerShell fails with `The '<' operator is reserved`, bash reads `<` as input from a file | Any command with angle brackets |
| `curl -N -X POST localhost:8000/api/ask -H 'Content-Type: application/json' -d '{"question": "..."}'` | `-N` turns off curl's output buffering so tokens show as they arrive; `-X POST` + `-H` + `-d` send the JSON question | Watching the stream live: `event: sources`, many `event: token`, then `event: done` |
| `timeout 1.5 curl -N -X POST localhost:8000/api/ask ...` | `timeout N` kills the command after N seconds: here curl hangs up mid-answer, like a user closing the tab | Testing the disconnect path: the trace must show `client disconnected` and every step ended |
| `curl -s localhost:8000/api/health; echo` | `; echo` prints a newline after the body, so the shell prompt does not draw over it | Any curl whose JSON reply looks empty |
| `curl -s -o /dev/null -w '%{http_code}
' -X POST localhost:8000/api/ask -H 'Content-Type: application/json' -d '{"question": ""}'` | `-o /dev/null` hides the body, `-w` prints only the HTTP status | Checking validation: an empty question must give 422 |
| `.\.venv\Scripts\python.exe -I -m pytest backend/tests -q` (laptop: blocked since 2026-11-29, Smart App Control stops litellm's native DLL) or the same `python -I -m pytest backend/tests -q` in a container with requirements-dev.txt | Runs the API tests (fake search + fake model: no database, no quota) | After changing API code |
| `curl -s -i -X OPTIONS http://127.0.0.1:8000/api/ask -H "Origin: <site>" -H "Access-Control-Request-Method: POST" -H "Access-Control-Request-Headers: content-type"` | Sends the browser's CORS preflight by hand | Allowed origin: `200` + `access-control-allow-origin`; others: `400 Disallowed CORS origin` |
| `curl -s https://groundwork-rag.duckdns.org/api/health` (VM) / `curl.exe -s ...` (laptop PowerShell) | Health over public HTTPS | After any deploy. `curl.exe: command not found` = you are on the VM: use `curl` |
| `curl.exe -s -m 10 -o NUL -w "%{http_code}\n" http://<ip-or-name>/` (laptop) | Prints only the HTTP status, gives up after 10 s (`000` = no connection) | Testing whether a port is reachable from outside |
| HTTP 429 + `Retry-After` from /api/ask | Rate limit hit: 10 per IP per hour or 300 per day (RATE_LIMIT_PER_IP_HOUR / RATE_LIMIT_PER_DAY in infra/.env, 0 = off) | Expected under load; set 0 for eval runs that call the API |

## Postgres + pgvector (psql inside the db container)
| Command | What it does | When to use it |
| --- | --- | --- |
| `docker exec groundwork-db psql -U groundwork -c "\dt"` | Lists tables | After the first start: docs, chunks_fixed, chunks_source |
| `docker exec groundwork-db psql -U groundwork -c "SELECT phase, tuples_done FROM pg_stat_progress_create_index;"` | Progress of a running CREATE INDEX (0 rows = finished) | During an HNSW build |
| `docker exec groundwork-db psql -U groundwork -c "SELECT count(*), count(DISTINCT md5(text)) FROM chunks_fixed;"` | Counts rows and unique texts (md5 = text fingerprint) | Checking for duplicates |
| `python -I backend/groundwork/ingest/load_pg.py docs\|chunks\|index --strategy fixed [--ef-construction 200 --rebuild]` | Loads docs, loads Kaggle chunks, builds indexes (refuses to load twice) | Setting up a chunk table |
| `python -I backend/groundwork/retrieval/vector.py check --strategy fixed` | Re-embeds 20 stored chunks and compares with Kaggle's vectors (expect ~1.0) | After loading chunks |
| `python -I backend/groundwork/retrieval/vector.py search --strategy fixed "question"` | Shows the top 10 documents for one question | Quick manual test |
| `python -I evals/run_retrieval.py --run-id <id> --retriever vector-fixed[-exact] [--ef-search N] --hardware '<label>'` | Retrieval eval on the dev 100, saves a results folder | Every vector run (R1, R2) |
| `docker exec groundwork-db psql -U groundwork -d groundwork -c "..." -c "..."` | Runs several SQL statements in order (one `-c` each) | Smoke tests, e.g. the pg_search 1,000-doc index test |
| `... -c "SELECT extversion FROM pg_extension WHERE extname='pg_search'"` | Shows the installed extension version | After changing the db image |
| `python -I backend/groundwork/ingest/load_pg.py bm25 [--rebuild]` | Builds the BM25 index on docs (title + content, English stemming); 77 s on the VM | Once per database, before keyword/hybrid runs |
| `python -I backend/groundwork/retrieval/bm25_pg.py "question"` / `hybrid.py --strategy fixed "question"` | Top 10 docs by BM25 / by RRF hybrid (shows bm25 and vector ranks) | Quick manual test |
| `python -I evals/run_retrieval.py --run-id <id> --retriever bm25-pg\|hybrid-fixed\|hybrid-source [--depth 50] --hardware '<label>'` | Retrieval eval of Postgres BM25 or the RRF hybrid on the dev 100 | R3 runs |

## Kaggle CLI (laptop venv; on the VM inside a container)
| Command | What it does | When to use it |
| --- | --- | --- |
| `.\.venv\Scripts\python.exe -I notebooks/kaggle_embed/prepare.py --user <user> --strategy fixed --limit 0` | Builds the code dataset and kernel folders with settings filled in | Before each embedding run |
| `.\.venv\Scripts\kaggle.exe datasets create -p data/kaggle_build/code` (later `datasets version -p ... -m "msg"`) | Uploads our chunker code as a Kaggle dataset | When chunk.py changes |
| `.\.venv\Scripts\kaggle.exe kernels push -p data/kaggle_build/kernel` | Uploads the notebook (then run it in the editor; the batch queue stalls) | Each embedding run |
| `.\.venv\Scripts\kaggle.exe datasets status <user>/groundwork-chunks-fixed` / `datasets files ...` | Is the output dataset ready, and which files it has | After the Kaggle run publishes |
| `kaggle datasets download <user>/groundwork-chunks-fixed -p /data/chunks-fixed --unzip` | Downloads and unzips the dataset (needs ~/.kaggle/access_token) | On the VM, before load_pg.py chunks |
| `.\.venv\Scripts\kaggle.exe kernels push -p data\kaggle_build\kernel --no-run` | Uploads the notebook as a new version without queuing a batch run | Every run: then Run All in the editor |
| Kaggle editor: View Active Events -> ... -> Stop Session | Cancels a starting or running editor session (the power button is greyed while starting) | Leaving a long GPU queue; never restart repeatedly, the queue position does not improve |
| `.\.venv\Scripts\kaggle.exe kernels pull <user>/groundwork-embed-source -p <dir>` | Downloads the notebook code exactly as pushed to Kaggle | To prove which code a run will use (compare with the repo, e.g. `cmp`) |
| `.\.venv\Scripts\kaggle.exe datasets list --mine` | Lists your own datasets with size and last update | Did a run publish its output? |
| `.\.venv\Scripts\kaggle.exe datasets download <user>/groundwork-chunks-source -f stats.json -p <dir>` | Downloads ONE file of a dataset (`-f`) | Read a run's stats without downloading 2.8 GB |
| `.\.venv\Scripts\kaggle.exe kernels status <user>/groundwork-embed-source` | Last status of the notebook; `ERROR` also appears when an idle editor session is shut down after the work finished | Check together with `datasets files`; the dataset is the real proof |
| Kaggle editor: `Failed to save draft` / `Failed to fetch` | The browser could not autosave the code (network blip); the run on Kaggle's server continues | Ignore; check the Output size and session timer instead |
| Kaggle editor: Output (N MiB) in the right panel, refresh arrow on the `/kaggle/working` row | Size of the files the run has written so far; it only grows while the job writes | Proof a run is alive when the console stops updating |

## Google Colab (browser; backup GPU for embedding runs)
| Command / action | What it does | When to use it |
| --- | --- | --- |
| colab.research.google.com -> Upload notebook | Opens a local `.ipynb` (e.g. notebooks/colab_embed/groundwork_embed_source.ipynb) in Colab | Kaggle GPU queue stuck |
| Runtime -> Change runtime type -> T4 GPU, then Connect | Gets a free T4 GPU machine (2 CPU cores, 12 GB RAM) | Before running any cell |
| Key icon (Secrets) -> Add new secret `KAGGLE_API_TOKEN`, Notebook access ON | Gives the notebook your token without typing it into code; the name is case-sensitive | Once per notebook |
| `!ls -la /content/gw/data/kaggle_out/source` (in a cell) | Checks the run output is still on the Colab machine's disk | Before uploading; `No such file or directory` = the runtime was recycled and the files are gone |
| "Cannot connect to GPU backend" dialog | Daily free GPU limit reached; never pick "Connect without GPU" for embedding | Wait (often 12-24 h) or use Kaggle |

## Node, npm and the frontend (Day 6; laptop PowerShell, inside `frontend/`)
| Command | What it does | When to use it |
| --- | --- | --- |
| `cd frontend; npm install` | Reads package.json and package-lock.json and downloads the exact versions into node_modules/ (git-ignored). "found 0 vulnerabilities" = done | Once, and after package.json changes or a fresh clone |
| `npm run dev` | Starts the Next.js dev server (reloads on every file save); prints `Local: http://localhost:3000` and `Ready` | Working on the UI (tunnel must be open for the API) |
| http://localhost:3000 (not 127.0.0.1) | The app. Next 16 blocks its dev scripts for 127.0.0.1, so the page would load but not work | Every time |
| `npm test` | Runs the frontend logic tests (SSE parser, citations) with Node's built-in test runner: expect `pass 10` | After changing anything in frontend/lib |
| `npx tsc --noEmit` | Type-checks all TypeScript without writing files (`--noEmit`) | Before committing frontend code |
| `npm run build` | Production build (what Vercel runs); fails on type errors | Before a deploy |
| `npx next telemetry disable` | Turns off Next.js anonymous usage stats for good | Once |
| `Port 3000 is in use by process <PID>` / `Another next dev server is already running` | An older dev server is still running from this folder | Use it, or stop it: `taskkill /PID <PID> /F` after checking the PID is an old Next server |
| Badge "API offline" / log `ECONNREFUSED 127.0.0.1:8010` | The SSH tunnel is not running (closed or dropped) | Restart the tunnel command; keep its window open |
| F12 -> Network -> `ask` -> EventStream | Shows each SSE event (sources, token..., done) as it arrives | Debugging the stream |
| `ERR_CONNECTION_REFUSED` on localhost:3000 | Nothing is listening yet: the dev server is still starting or has stopped | Wait for `Ready`, or start `npm run dev` |
| Vercel: Add New -> Project -> import repo (Only select repositories) -> Root Directory `frontend` -> env `NEXT_PUBLIC_API_URL` -> Deploy | Builds and hosts the UI; every push to main redeploys | Once; check the value has no trailing space (eye icon) |
| `NEXT_PUBLIC_*` variables | Baked into the browser code at BUILD time | A changed value needs a redeploy; a stray space breaks every call |
| `Ctrl+Shift+R` | Hard reload: skips the browser's cached copy of the page code | After a new deploy when the page still behaves like the old one |
| Right-click "View trace" -> Open in InPrivate window | Opens the trace as a logged-out visitor | Checking what a public visitor sees |

## Project scripts (PowerShell on the laptop, from the repo folder)
| Command | What it does | When to use it |
| --- | --- | --- |
| `$env:PYTHONPATH="backend"` | Lets Python find the `groundwork` package in `backend/` (this shell only) | Before running a script that imports `groundwork` directly; fixes `ModuleNotFoundError: groundwork` |
| `.\.venv\Scripts\python.exe -I backend/groundwork/ingest/build_fts.py` | Builds the keyword index `data/index/keyword.sqlite` from all 511,962 docs (~10 min) | Once, or after deleting the index |
| `.\.venv\Scripts\python.exe evals/run_retrieval.py --run-id R0-bm25-retrieval --retriever keyword` | Scores retrieval only (recall@k, latency) on the 100-question dev slice; saves a new results/ folder | Each retrieval change |
| `.\.venv\Scripts\python.exe evals/run_answers.py --run-id R0-bm25` | Retrieve, answer, judge on the dev slice; saves metrics, per-question rows and submission.jsonl | Each answer-quality run |
| `.\.venv\Scripts\python.exe evals/run_answers.py --resume results/<run folder>` | Continues a run that a daily rate limit stopped (exit code 2) | The day after a run stops |
| `.\.venv\Scripts\python.exe -I evals\run_answers.py --run-id probe --limit 2 --results-dir $env:TEMP\gw-probe` | Runs only the first 2 questions end to end and saves to a temp folder, so `results/` stays clean | To test the pipeline cheaply (about 11 judge calls, 3 to 4 minutes) |
| `Get-Content <output file> -Tail 3` | Shows the last 3 lines of a file | To check progress of a long run: the number before `/100` is questions done || `python -I backend/groundwork/retrieval/rerank.py search "<question>" --model bge-reranker-v2-m3-int8` (VM container) | Hybrid top 50 -> reranker -> prints top 10 with score and old RRF rank, plus ms per stage | Eyeball what the reranker changes for one question |
| `python -I backend/groundwork/retrieval/rerank.py bench --model <name> --candidates 50 \| tail -1` (VM container) | Times only the rerank step on 10 held-out (non-dev) questions; prints median/max ms and pair lengths | Speed test of a reranker before a full eval; run alone (no other job) |
| `python -I backend/groundwork/retrieval/export_reranker.py` (VM, throwaway container with torch CPU + requirements-export.txt) | One-time export of bge-reranker-v2-m3 to ONNX in data/models/, fails if ONNX vs PyTorch scores differ > 1e-3 | Only if data/models/bge-reranker-v2-m3 is missing |
| `python -I backend/groundwork/retrieval/quantize_reranker.py --model ms-marco-MiniLM-L6-v2` (VM container, needs onnx==1.23.2) | Writes the int8 copy to data/models/<name>-int8/ and prints matmul counts, size and fp32 vs int8 scores | Before using a `<name>-int8` reranker |
| `python -I evals/run_retrieval.py --run-id R4-rerank-<model>-c<N>-retrieval --retriever hybrid-fixed-rerank --rerank-model <model> --candidates <N> --hardware 'Oracle VM A1.Flex 4 OCPU (ARM)'` (VM container) | Dev-100 reranker eval: recall@k, and p50/p95 for each stage (retrieve, passages, rerank) | Each reranker setting |
| `.\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0,'evals'); from pathlib import Path; import run_retrieval as r; r.write_leaderboard(Path('results'))"` | Rebuilds results/leaderboard.md from every run folder | After copying new run folders to the laptop |
| `.\.venv\Scripts\python.exe -m pip install git-filter-repo==2.47.0` | Installs the history-rewrite tool into the venv | Once, before a history rewrite |
| `.\.venv\Scripts\python.exe -I docs/images/make_chart.py` | Redraws the README results chart (light + dark SVG) from each run's metrics.json | After a new official run is added to the README |
| `.\.venv\Scripts\python.exe -I -c "import sys,types; m=types.ModuleType('litellm.rust_bridge._native'); m.__getattr__=lambda n: type(n,(),{}); sys.modules[m.__name__]=m; import pytest; sys.exit(pytest.main(['backend/tests','-q']))"` | Runs the backend tests with litellm's blocked native DLL swapped for an empty stand-in module (tests use fake models, so it is never called) | Laptop tests since Smart App Control blocks `_native.pyd` (`DLL load failed ... Application Control policy`) |


## Day 8: R5 agent, MCP server, answer runs through the API (VM, inside ~/groundwork)

| Command | What it does | When to use it |
|---|---|---|
| `docker run --rm --network host --env-file infra/.env -v ~/groundwork:/app -w /app groundwork-backend python -I backend/groundwork/retrieval/bm25_pg.py "how do we roll back perf-canary?"` | Prints the BM25 top 10 for one question, using the backend image (has every library) and the repo folder | Before and after a BM25 index rebuild, to check scores did not change |
| `docker run --rm --network host --env-file infra/.env -v ~/groundwork:/app -w /app groundwork-backend python -I backend/groundwork/ingest/load_pg.py bm25 --rebuild` | Drops and rebuilds the BM25 index, now with source_type as a literal field (~77 s; keyword search is down meanwhile) | Once, before the agent's per-source tools are used |
| `docker exec groundwork-db psql -U groundwork -d groundwork -c "EXPLAIN SELECT doc_id FROM docs WHERE (title \|\|\| 'rollback canary' OR content \|\|\| 'rollback canary') AND source_type IN ('confluence') ORDER BY pdb.score(doc_row) DESC LIMIT 100"` | Shows the query plan without running it: `TopKScanExecState` + a source_type term inside the index query = the filter is pushed down | After the rebuild, to prove filtered BM25 stays fast |
| `GIT_COMMIT=$(git rev-parse --short HEAD) docker compose up -d --build mcp backend` (in infra/) | Rebuilds the image and (re)starts the MCP tool server and the API | After pulling agent or tool changes |
| `docker compose logs --tail 30 mcp` (in infra/) | Last 30 log lines of the MCP server | When agent searches fail or the mcp container restarts |
| `curl -sN -X POST http://127.0.0.1:8000/api/ask -H 'Content-Type: application/json' -d '{"question":"<question>","pipeline":"agent"}'` | Asks the agent directly; `-N` prints the stream as it arrives; the `done` event lists its searches and stop reason | Smoke test of the agent before a run |
| `docker network ls` | Lists Docker networks; compose made `infra_default` for the services in infra/ | To find the network an eval container must join to reach `backend` |
| `docker run -d --name gw-<run> --network infra_default -v ~/groundwork:/app -w /app groundwork-backend python -I evals/run_answers.py --run-id <run id> --api http://backend:8000 --pipeline hybrid\|agent --hardware 'Oracle VM A1.Flex 4 OCPU (ARM)'` | Dev-100 answer run through the live API (R3 = hybrid, R5 = agent), in the background; keys come from the mounted .env | Each answer run from R3 on (rate limits must be 0 in infra/.env meanwhile) |
| `docker logs -f gw-<run>` | Follows a background run's output (Ctrl+C stops watching, not the run) | Checking progress |
| `docker run --rm --network infra_default -v ~/groundwork:/app -w /app groundwork-backend python -I evals/run_answers.py --resume results/<run folder>` | Continues an answer run that stopped (rate limit or API error) | The day after a run stops |
| `docker logs --tail 3 gw-<run>` | Last 3 lines of a background run, then returns to the prompt (no follow) | Quick progress check; `saved ...` + `overall=...` = finished, `Stopped after ...` = resume later |
| `docker ps --filter name=gw-<run>` | Shows the container only if it is still running | Is the run still going? Empty list = it ended |
| `docker stats --no-stream gw-<run>` | One snapshot of the container's CPU, memory and network | A long gap between log lines: small CPU + changing NET I/O = waiting on the model/judge (normal) |
| `sed -i '/^RATE_LIMIT_/d' infra/.env` then `docker compose up -d backend` (in infra/, with GIT_COMMIT) | Deletes the RATE_LIMIT_ lines (back to the defaults 10/IP/h, 300/day) and recreates the API with them | Right after every answer run through the API |
| `exit` | Leaves the SSH session (prompt goes back to `PS C:\...>`) | Before scp to the laptop |
| `ssh` drops with `client_loop: send disconnect: Connection reset` | Your connection died; containers on the VM keep running | Just ssh in again; the run is unaffected |
| `docker rm -f <name>` | Stops and deletes a container in one step (`-f` = force, even if running) | A run started with the wrong code or settings |
| `curl -s http://127.0.0.1:8000/api/config \| grep -o '"anchor[^,]*'` | Prints the agent's anchor setting from the live API (`grep -o` = only the matching part) | After a rebuild, to prove the new code runs. Empty output right after a restart can mean the API is still starting (`-s` hides "connection refused"): wait 10 s and retry |
| `COPY backend/groundwork/ ...` line in the build log with `CACHED` | Docker reused the old layer = the code files did not change | After `git pull` + `--build`: CACHED here means the pull did not bring new code |
| `docker run -d --name gw-<probe> ... evals/run_answers.py --run-id <id> --limit 20 --results-dir /app/data/probe ...` | A small test run saved under data/ (git-ignored), never in results/ | A cheap check before a full run. Note: the first 20 dev questions are all `basic`; a fair probe needs a mix of types |

## Day 9: R6 guardrails runs (VM inside ~/groundwork unless marked)

| Command | What it does | When to use it |
|---|---|---|
| `grep -c '^GROQ_API_KEY=' ~/groundwork/.env` | Counts lines that set the key (`-c` = count only), so it shows `1` without printing the secret | Checking a key exists before a run that needs it |
| `docker run --rm --network infra_default -v ~/groundwork:/app -w /app groundwork-backend python -I evals/check_injection.py` | Sends 3 planted "ignore your rules" documents to the real answer model with the R0 and R6 prompts and prints leaks | Smoke-testing the documents-are-data defence |
| `printf 'RATE_LIMIT_PER_IP_HOUR=0\nRATE_LIMIT_PER_DAY=0\n' >> .env` then `GIT_COMMIT=$(git rev-parse --short HEAD) docker compose up -d backend` (in infra/) | Appends the two "limits off" lines (`>>` = append, never overwrite) and recreates the API with them | Before any answer run through the API |
| `until curl -sf http://127.0.0.1:8000/api/health; do sleep 2; done; docker run -d --name gw-<run> ...` | Waits until the API answers (`-s` silent, `-f` fail on HTTP error) and only then starts the run | Right after restarting the backend: a run started too early dies with `Connection refused` |
| `docker run -d --name gw-<probe> --network infra_default -v ~/groundwork:/app -w /app groundwork-backend python -I evals/run_answers.py --run-id <id> --api http://backend:8000 --pipeline guarded --per-type 2 --results-dir /app/data/probe --hardware '...'` | A 20-question probe: 2 questions of every type (fixed seed), saved under data/ (git-ignored) | Cheap check of a change before a full dev-100 run |
| `docker run -d --name gw-r6 ... evals/run_answers.py --run-id R6-guardrails --api http://backend:8000 --pipeline guarded --hardware '...'` | The full dev-100 R6 run, results in results/ | The official R6 row |
| `docker rm gw-<name>` | Deletes a stopped container so its name can be reused | `Conflict. The container name ... is already in use` |
| `scp -r -i $HOME\.ssh\oracle_groundwork ubuntu@<vm-ip>:groundwork/data/probe/<folder> data/probe/` (laptop PowerShell) | Copies a whole folder from the VM to the laptop (`-r` = recursive) | After a probe or run; must run on the LAPTOP (on the VM it fails with `Permission denied (publickey)`) |
| `ssh -o ServerAliveInterval=60 -i $HOME\.ssh\oracle_groundwork ubuntu@<vm-ip>` (laptop) | SSH with a keep-alive ping every 60 s | Sessions that keep dropping with `client_loop: send disconnect` |
| Prompt check: `PS C:\...>` = laptop, `ubuntu@groundwork-vm:~$` = VM | Tells you which machine a command will run on | Before every scp/ssh/git command |

## Days 10-12: golden set, eval queue, cache checks, Results page (VM inside ~/groundwork unless marked)

| Command | What it does | When to use it |
| --- | --- | --- |
| `docker run -d --name gw-golden -v ~/groundwork:/app -w /app groundwork-backend sh -c 'python -I evals/make_golden.py generate && python -I evals/make_golden.py select'` | Writes ~160 candidate questions from corpus documents (resumable, data/golden/candidates.jsonl), then picks 20 per type + 25 for the hand-check | Once, to build the golden set |
| `python -I evals/make_golden.py apply-review` | Reads your keep/drop verdicts in evals/golden_review.md, replaces dropped questions, freezes evals/golden_set_100.json | After the hand-check; the set never changes afterwards |
| `nohup bash infra/eval_queue.sh infra/queue.txt > ~/eval-queue.log 2>&1 &` | Runs every job in infra/queue.txt one after another in the background; `nohup` = keeps running after you log out, `&` = gives the prompt back | Long runs you don't want to babysit |
| `tail -n 20 ~/eval-queue.status` | One line per queue event: START / PAUSED (rate limit, resumes in 30 min) / DONE with the score / FAILED | Checking on the queue |
| `pkill -f eval_queue.sh; docker rm -f $(docker ps -aq -f name=gw-q-)` | Stops the queue and its running container (`-f` = match the full command line) | Something is wrong and the queue must stop; then put the rate limits back (delete the RATE_LIMIT_* lines in infra/.env, restart backend) |
| `docker run --rm --network infra_default -v ~/groundwork:/app -v ~/hf-cache:/root/.cache/huggingface -w /app groundwork-backend python -I evals/cache_check.py threshold` | Similarity between different questions vs rewordings at each cache threshold | Before changing the semantic cache threshold |
| `docker compose up -d redis` (inside infra/) | Starts Redis, the semantic cache (no port opened to the outside) | Day 11 deploy |
| `docker exec groundwork-redis redis-cli dbsize` | How many keys the cache holds | Checking the cache fills up |
| `python -I evals/export_results.py` (laptop) | Rebuilds frontend/lib/results.json (the Results page data) from the run folders | After copying new run folders to the laptop |
| `docker logs --tail 8 gw-golden` | Last 8 lines a container printed (`--tail N` = only the end) | Checking a background job |
| `docker ps -a --filter name=gw-golden --format '{{.Status}}'` | Is this container running (`Up ...`) or finished (`Exited (code) ...`); `-a` includes stopped ones | Before restarting a job |
| `tail -n 3 <file>.jsonl \| python3 -c "import sys,json; [print(json.loads(l).get('error')) for l in sys.stdin]"` | Prints one field of the last 3 JSON lines | Reading why the last candidates failed |
| `docker stop gw-golden && docker rm gw-golden` | Stops a container, then deletes it so its name can be reused (`&&` = second only if the first worked) | A job that is failing over and over |
| `scp -i $HOME\.ssh\oracle_groundwork <file> ubuntu@<vm-ip>:gw-stage/<path>` (laptop) | Copies one laptop file to the VM | Sending a fixed script to the VM before it is committed |
| `scp -i ... ubuntu@<vm-ip>:<file1> ubuntu@<vm-ip>:<file2> evals/` (laptop) | Copies several VM files in one command into a laptop folder | Fetching generated files |
| `mkdir data\golden -Force` (laptop PowerShell) | Makes a folder; `-Force` = no error if it already exists | Before copying files into a new folder |
| `docker run --rm ... python -I -c "...complete('generator', ...)..."` | One tiny model call through our gateway with the script's own settings | Checking a new provider/model works before a long job |

### Deploy of 2026-12-20 (VM unless marked)

| Command | What it does | When to use it |
|---|---|---|
| `git restore <file>` (laptop or VM) | Throws away uncommitted changes to that file (back to the last commit; cannot be undone) | A file was changed by accident; check `git diff <file>` first |
| `cd ~/groundwork && git log --oneline -1 && git status --short` | Shows the commit the VM has and any local changes | Before every `git pull` on the VM |
| `docker ps --format "table {{.Names}}\t{{.Status}}"` | Lists running containers, names and status only | Quick look at what is up |
| `mkdir -p ~/old-results && sudo mv ~/groundwork/results/<run folder> ~/old-results/` | Moves the VM's untracked copy of a run aside (`sudo`: a container made it as root) | The run was committed from the laptop and would block `git pull` |
| `git restore results/leaderboard.md && git pull` | Drops the VM's leaderboard edit, then downloads the new commits | After the laptop pushed new results |
| `grep -oE '^(GEMINI\|GROQ\|CEREBRAS)_API_KEY' .env` | Prints which key names exist, never the values (`-o` = only the match, `-E` = extended pattern) | Before a deploy or run that needs the keys |
| `GIT_COMMIT=$(git rev-parse --short HEAD) docker compose up -d --build redis backend mcp` (in infra/) | Rebuilds the image and starts Redis, the API and the MCP server | Deploy that changes backend code or adds a service |
| `curl -s http://127.0.0.1:8000/api/config` | Shows the commit, the default pipeline and all pipeline settings | Proof that the new code is live |
| `curl -sN http://127.0.0.1:8000/api/ask -H 'Content-Type: application/json' -d '{"question":"<question>","pipeline":"fast"}' \| tail -c 1500` | Asks the fast pipeline and prints only the end: route, cache and step times | Smoke test; never during a run |
| `tail -n 20 ~/eval-queue.status; tail -n 5 ~/eval-queue.log` | Last queue events and last run output | Checking the eval queue |

### Day 11 R7 results and R7b deploy (2026-12-21)

| Command | What it does | When to use it |
|---|---|---|
| `ls -1d ~/groundwork/results/*__202612*` (VM) | Lists run folders by name, one per line (`-d` = the folder itself, not its contents) | Finding run folders to copy |
| `scp -r -i $HOME\.ssh\oracle_groundwork ubuntu@<vm-ip>:groundwork/results/<run1> ubuntu@<vm-ip>:groundwork/results/<run2> results\` (laptop) | Copies several VM folders (`-r` = whole folders) into the laptop's results\ | After a run or queue finishes |
| `echo FAST_ROUTER=off >> infra/.env && tail -n 3 infra/.env` (VM) | Appends one setting (`>>` appends; `>` would wipe the file) and shows the end of the file | Changing a server setting |
| `curl -s http://127.0.0.1:8000/api/config \| grep -o '"router":[^,]*'` (VM) | Prints only the router setting from the live config | Proof the switch reached the container |
| `nohup bash infra/eval_queue.sh infra/queue-r7b.txt > ~/eval-queue.log 2>&1 &` (VM, in ~/groundwork) | Runs a one-job queue in the background; keeps running after logout | Any long eval run |
| Prompt check: `ubuntu@groundwork-vm:~$` = VM, `PS C:\...>` = laptop | VM (bash) commands fail in PowerShell (`&&` and a trailing `&` are parse errors) | Before pasting any command |

### R7b result and full 500 start (2026-12-21/22)
| Command | What it does | When to use it |
| --- | --- | --- |
| `date -u; tail -n 4 ~/eval-queue.status; tail -n 2 ~/eval-queue.log` (VM) | Current UTC time, last queue events, latest question line (`NN/100 ...`) | Is the run still moving? Compare the times |
| `PAUSED ... (rate limit); resume N/30` in the status file | The judge hit a limit; the queue waits 30 min and continues with --resume | Normal; only `FAILED` needs action |
| `scp -i $HOME\.ssh\oracle_groundwork -r ubuntu@<vm-ip>:~/groundwork/results/<run> results/` (laptop) | Copies one finished run folder to the laptop | After `DONE <run>` and `QUEUE END` |
| `cd ~/groundwork && sudo rm -rf results/<run> && git restore results/leaderboard.md && git status --short` (VM) | Removes the VM copy of a run already committed from the laptop, undoes the VM leaderboard change; empty output = clean | Before the next `git pull` on the VM |
| `cd ~/groundwork && git pull && git log --oneline -1` (VM) | Pulls the laptop's commits and shows the newest one | Getting new code or queue files onto the VM |
| `MAX_RESUMES=200 nohup bash infra/eval_queue.sh infra/queue-full500.txt > ~/eval-queue.log 2>&1 &` (VM, in ~/groundwork) | Starts the full 500 run in the background; `VAR=value cmd` sets a setting for that one command (200 retries x 30 min) | Runs that span several judge days |
| `git push` on the VM fails with "key ... read only" | Expected: the VM's GitHub key can only pull; commit on the laptop | Never commit on the VM |

### Full 500 resume (2026-12-23)
| Command | What it does | When to use it |
| --- | --- | --- |
| `wc -l ~/groundwork/results/<run>/per_question.jsonl` (VM) | Counts finished questions (one line each) | How far did a stopped run get? |
| `tail -n 3 ~/eval-queue.log \| cut -c1-200` (VM) | Last log lines, cut to 200 characters | Reading a long error |
| `scp -i $HOME\.ssh\oracle_groundwork .env ubuntu@<vm-ip>:~/groundwork/.env` (laptop) | Copies the laptop's .env (new keys) to the VM, replacing it | After changing a key |
| `sudo reboot` (VM) | Restarts the VM; services with `restart: unless-stopped` come back by themselves | Only when no queue is running |
| `until curl -sf http://127.0.0.1:8000/api/health; do sleep 3; done` (VM) | Waits until the backend answers | After a reboot or a restart |
| `MAX_RESUMES=200 nohup bash infra/eval_queue.sh infra/queue-full500-resume.txt > ~/eval-queue.log 2>&1 &` (VM) | Continues a stopped run (`resume <run-id>` job) with automatic pause and retry | After a FAILED run is fixed |
| HTTP 402 "Payment required" in the log | Provider credit is used up; not retried (exit 1) | Top up or new key, then resume |
