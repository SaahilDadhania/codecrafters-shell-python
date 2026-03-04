# PyShell 🐚

A custom Unix shell built from scratch in Python, developed as part of the [CodeCrafters](https://codecrafters.io) "Build Your Own Shell" challenge.

## Features

### Built-in Commands
- `echo` — print text to stdout
- `pwd` — print current working directory
- `cd` — change directory (supports `~` and `~/path`)
- `type` — show whether a command is a builtin or external executable
- `history` — view and manage command history
- `exit` — exit the shell

### Pipelines
- Two-command pipelines: `cat file | wc`
- Multi-command pipelines: `cat file | head -n 3 | wc`
- Pipelines with built-in commands: `ls | type exit`, `echo hello | wc`

### Redirections
- stdout redirect: `echo hello > file.txt`
- stderr redirect: `ls 2> err.txt`
- append: `echo hello >> file.txt`

### Tab Completion
- Command name completion with TAB
- Double TAB shows all matches
- Bell on first TAB when multiple matches exist
- Longest common prefix completion

### History
- Up/down arrow key navigation
- `history` — list all commands with line numbers
- `history N` — show last N commands
- `history -r <file>` — load history from file
- `history -w <file>` — write history to file
- `history -a <file>` — append new commands to file
- `HISTFILE` env variable — auto-load history on startup and save on exit

## Getting Started

### Requirements
- Python 3.10+
- `gnureadline` (required on macOS)

```bash
pip install gnureadline
```

### Run

```bash
python3 app/main.py
```

Or if using the CodeCrafters setup:

```bash
./your_program.sh
```

### Example Usage

```bash
$ echo hello world
hello world

$ pwd
/home/user

$ cd ~/projects

$ cat file.txt | grep "hello" | wc -l
3

$ history
  1  echo hello world
  2  pwd
  3  cd ~/projects
  4  cat file.txt | grep "hello" | wc -l
  5  history
```

## Project Structure

```
app/
└── main.py   # entire shell implementation
```

## Built With

- Python `readline` / `gnureadline` — line editing, tab completion, history
- `subprocess` — external command execution and pipelines
- `threading` — builtin commands in pipelines
- `shlex` — POSIX-compliant command parsing

## Acknowledgements

Built as part of the [CodeCrafters Shell Challenge](https://codecrafters.io/challenges/shell).
