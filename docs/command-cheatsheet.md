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
| `git --no-pager diff <file>` | Shows the diff straight in the terminal, without the `:` pager that needs `q` | When the diff output gets cut off |
| `git diff --cached --name-only` | Lists only the names of files that are staged | Quick check that no `.env` or key is staged |
| `git rm --cached <file>` | Stops tracking a file but keeps it on disk (then `.gitignore` keeps it out) | A file was committed by mistake and should stay local. History still contains it |
| `Ctrl+C` (when the prompt shows `>>`) | Leaves PowerShell's "waiting for more input" mode (an unclosed quote or bracket) | When a pasted command leaves you stuck on `>>` |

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

## Project scripts (PowerShell on the laptop, from the repo folder)
| Command | What it does | When to use it |
| --- | --- | --- |
| `$env:PYTHONPATH="backend"` | Lets Python find the `groundwork` package in `backend/` (this shell only) | Before running a script that imports `groundwork` directly; fixes `ModuleNotFoundError: groundwork` |
| `.\.venv\Scripts\python.exe -I backend/groundwork/ingest/build_fts.py` | Builds the keyword index `data/index/keyword.sqlite` from all 511,962 docs (~10 min) | Once, or after deleting the index |
| `.\.venv\Scripts\python.exe evals/run_retrieval.py --run-id R0-bm25-retrieval --retriever keyword` | Scores retrieval only (recall@k, latency) on the 100-question dev slice; saves a new results/ folder | Each retrieval change |
| `.\.venv\Scripts\python.exe evals/run_answers.py --run-id R0-bm25` | Retrieve, answer, judge on the dev slice; saves metrics, per-question rows and submission.jsonl | Each answer-quality run |
| `.\.venv\Scripts\python.exe evals/run_answers.py --resume results/<run folder>` | Continues a run that a daily rate limit stopped (exit code 2) | The day after a run stops |
| `.\.venv\Scripts\python.exe -I evals\run_answers.py --run-id probe --limit 2 --results-dir $env:TEMP\gw-probe` | Runs only the first 2 questions end to end and saves to a temp folder, so `results/` stays clean | To test the pipeline cheaply (about 11 judge calls, 3 to 4 minutes) |
| `Get-Content <output file> -Tail 3` | Shows the last 3 lines of a file | To check progress of a long run: the number before `/100` is questions done |