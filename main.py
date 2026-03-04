import sys
import shutil
import subprocess
import os
import io
import threading
import shlex

try:
    import gnureadline as readline
except ImportError:
    import readline

os.environ["HISTCONTROL"] = ""


builtin_commands = ["echo", "exit", "type", "pwd", "cd", "history"]


def get_path_executables():
    executables = []
    paths = os.environ.get("PATH", "").split(":")

    for path in paths:
        if os.path.isdir(path):
            for file in os.listdir(path):
                full_path = os.path.join(path, file)
                if os.access(full_path, os.X_OK) and not os.path.isdir(full_path):
                    executables.append(file)

    return executables


def run_segment(parts, stdin=None, stdout=None):
    cmd = parts[0]
    if cmd in builtin_commands:
        # Capture builtin output in a pipe
        r, w = os.pipe()

        def run():
            with os.fdopen(w, "w") as out:
                if cmd == "echo":
                    out.write(" ".join(parts[1:]) + "\n")
                elif cmd == "pwd":
                    out.write(os.getcwd() + "\n")
                elif cmd == "type":
                    if len(parts) > 1:
                        target = parts[1]
                        if target in builtin_commands:
                            out.write(f"{target} is a shell builtin\n")
                        elif found := shutil.which(target):
                            out.write(f"{target} is {found}\n")
                        else:
                            out.write(f"{target}: not found\n")

        t = threading.Thread(target=run)
        t.start()

        # Return a fake object with stdout and wait()
        class FakeProc:
            def __init__(self, fd, thread):
                self.stdout = os.fdopen(fd, "rb")
                self._thread = thread

            def wait(self):
                self._thread.join()

        return FakeProc(r, t)
    else:
        return subprocess.Popen(parts, stdin=stdin, stdout=stdout)


path_executables = get_path_executables()
last_text = ""
tab_count = 0
last_written_index = 0


def completer(text, state):
    global last_text, tab_count

    commands = sorted(set(builtin_commands + path_executables))
    matches = [cmd for cmd in commands if cmd.startswith(text)]

    if not matches:
        return None

    if state != 0:
        return None

    # Single match → complete fully
    if len(matches) == 1:
        tab_count = 0
        return matches[0] + " "

    # Multiple matches → compute LCP
    lcp = os.path.commonprefix(matches)

    # If LCP extends text → complete immediately
    if lcp and lcp != text:
        tab_count = 0
        return lcp

    # If no further extension possible → handle double tab
    if text == last_text:
        tab_count += 1
    else:
        tab_count = 1
        last_text = text

    # First TAB → bell
    if tab_count == 1:
        sys.stdout.write("\x07")
        sys.stdout.flush()
        return None

    # Second TAB → print matches
    if tab_count == 2:
        print()
        print("  ".join(matches))
        print(f"$ {text}", end="", flush=True)
        tab_count = 0
        return None

    return None


readline.set_completer(completer)
readline.parse_and_bind("tab: complete")


def main():
    histfile = os.environ.get("HISTFILE", "")
    if histfile and os.path.exists(histfile):
        with open(histfile, "r") as f:
            for line in f:
                line = line.strip()
                if line:
                    readline.add_history(line)

    while True:
        try:
            command = input("$ ")
        except EOFError:
            print()
            histfile = os.environ.get("HISTFILE", "")
            if histfile:
                with open(histfile, "w") as f:
                    total = readline.get_current_history_length()
                    for i in range(1, total + 1):
                        f.write(readline.get_history_item(i) + "\n")
            break
        parts = shlex.split(command)
        if not parts:
            continue
        cmd = parts[0]

        if (
            ">" in parts
            or "1>" in parts
            or "2>" in parts
            or ">>" in parts
            or "1>>" in parts
            or "2>>" in parts
        ):
            os.system(command)
            continue

        if cmd == "exit":
            histfile = os.environ.get("HISTFILE", "")
            if histfile:
                with open(histfile, "w") as f:
                    total = readline.get_current_history_length()
                    for i in range(1, total + 1):
                        f.write(readline.get_history_item(i) + "\n")
            break
        if "|" in parts:
            segments = []
            current = []
            for part in parts:
                if part == "|":
                    segments.append(current)
                    current = []
                else:
                    current.append(part)
            segments.append(current)

            processes = []
            prev_stdout = None

            def run_builtin_producer(seg, write_fd):
                with os.fdopen(write_fd, "w") as out:
                    c = seg[0]
                    if c == "echo":
                        out.write(" ".join(seg[1:]) + "\n")
                    elif c == "pwd":
                        out.write(os.getcwd() + "\n")
                    elif c == "type":
                        if len(seg) > 1:
                            target = seg[1]
                            if target in builtin_commands:
                                out.write(f"{target} is a shell builtin\n")
                            elif found := shutil.which(target):
                                out.write(f"{target} is {found}\n")
                            else:
                                out.write(f"{target}: not found\n")

            def run_builtin_consumer(seg, stdin_fd):
                try:
                    if stdin_fd:
                        stdin_fd.read()
                except (ValueError, OSError):
                    pass
                c = seg[0]
                if c == "echo":
                    print(" ".join(seg[1:]))
                elif c == "pwd":
                    print(os.getcwd())
                elif c == "type":
                    if len(seg) > 1:
                        target = seg[1]
                        if target in builtin_commands:
                            print(f"{target} is a shell builtin")
                        elif found := shutil.which(target):
                            print(f"{target} is {found}")
                        else:
                            print(f"{target}: not found")

            for i, segment in enumerate(segments):
                is_last = i == len(segments) - 1
                cmd = segment[0]

                if cmd in builtin_commands:
                    if is_last:
                        t = threading.Thread(
                            target=run_builtin_consumer, args=(segment, prev_stdout)
                        )
                        t.start()
                        prev_stdout = None
                        processes.append(("thread", t))
                    else:
                        r, w = os.pipe()
                        t = threading.Thread(
                            target=run_builtin_producer, args=(segment, w)
                        )
                        t.start()
                        if prev_stdout:
                            prev_stdout.close()
                        prev_stdout = os.fdopen(r, "rb")
                        processes.append(("thread", t))
                else:
                    stdout = None if is_last else subprocess.PIPE
                    proc = subprocess.Popen(segment, stdin=prev_stdout, stdout=stdout)
                    if prev_stdout:
                        prev_stdout.close()
                    prev_stdout = proc.stdout
                    processes.append(("proc", proc))

            for kind, p in processes:
                if kind == "thread":
                    p.join()
                else:
                    p.wait()
            continue
        elif cmd == "echo":
            print(" ".join(parts[1:]))
        elif cmd == "pwd":
            print(os.getcwd())
        elif cmd == "history":
            if len(parts) > 1 and parts[1] == "-r":
                if len(parts) < 3:
                    print("history: -r: missing filename")
                    continue
                filepath = parts[2]
                try:
                    with open(filepath, "r") as f:
                        for line in f:
                            line = line.strip()
                            if line:
                                readline.add_history(line)
                except FileNotFoundError:
                    print(f"history: {filepath}: No such file or directory")
            elif len(parts) > 1 and parts[1] == "-w":
                if len(parts) < 3:
                    print("history: -w: missing filename")
                    continue
                filepath = parts[2]
                try:
                    with open(filepath, "w") as f:
                        total = readline.get_current_history_length()
                        for i in range(1, total + 1):
                            f.write(readline.get_history_item(i) + "\n")
                except OSError as e:
                    print(f"history: {filepath}: {e.strerror}")
            elif len(parts) > 1 and parts[1] == "-a":
                global last_written_index
                if len(parts) < 3:
                    print("history: -a: missing filename")
                    continue
                filepath = parts[2]
                try:
                    total = readline.get_current_history_length()
                    with open(filepath, "a") as f:
                        for i in range(last_written_index + 1, total + 1):
                            f.write(readline.get_history_item(i) + "\n")
                    last_written_index = total
                except OSError as e:
                    print(f"history: {filepath}: {e.strerror}")
            else:
                total = readline.get_current_history_length()
                n = int(parts[1]) if len(parts) > 1 else total
                start = max(1, total - n + 1)
                for i in range(start, total + 1):
                    print(f"  {i}  {readline.get_history_item(i)}")
        elif cmd == "cd":
            if len(parts) < 2:
                print("cd: missing argument")
                continue

            path = parts[1]

            if path == "~":
                path = os.environ.get("HOME")

            elif path.startswith("~/"):
                home = os.environ.get("HOME")
                path = home + path[1:]

            try:
                os.chdir(path)
            except FileNotFoundError:
                print(f"cd: {path}: No such file or directory")
            except NotADirectoryError:
                print(f"cd: {path}: Not a directory")
            except PermissionError:
                print(f"cd: {path}: Permission denied")

        elif cmd == "type":
            if len(parts) < 2:
                continue
            target = parts[1]

            if target in builtin_commands:
                print(f"{target} is a shell builtin")
            elif path := shutil.which(target):
                print(f"{target} is {path}")
            else:
                print(f"{target}: not found")
        else:
            path = shutil.which(cmd)

            if path:
                subprocess.run(parts)
            else:
                print(f"{cmd}: command not found")


if __name__ == "__main__":
    main()
