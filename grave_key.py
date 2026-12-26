#!/usr/bin/env python3
"""Use the grave key (`) to switch keyboard layouts on Linux (X11 / Wayland).

Single-file Python rewrite of https://github.com/tackleza/linux-grave-key
(Apache License 2.0). Changes: ported from shell to Python, patches the
installed XKB files instead of copying bundled ones, adds a menu and uninstall.
It adds the XKB option "grp:grave_switch" without replacing the distro's
rule files with a bundled copy. Requires Python 3.6+.
"""

import argparse
import glob
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

OPTION = "grp:grave_switch"
DESCRIPTION = "Grave key (`)"
MARKER = "linux-grave-key"
SYMBOLS_NAME = "linux_grave_key"
INCLUDE = "+%s(grave_switch)" % SYMBOLS_NAME
SYSTEM_XKB = Path("/usr/share/X11/xkb")
RULESETS = ("evdev", "base")

SYMBOLS = """// linux-grave-key
partial modifier_keys
xkb_symbols "grave_switch" {
    key <TLDE> { [ ISO_Next_Group ] };
};
"""

# Used for the per-user (Wayland) install: include the system rules, then add ours.
USER_RULES = """// linux-grave-key
! include %S/{name}

! option = symbols
  {option} = {include}
""" + "".join(
    """
! layout[%d] option = symbols
  *  {option} = {include}:%d
""" % (i, i) for i in range(1, 5)
)

XML_OPTION = """<!-- linux-grave-key begin -->
        <option>
          <configItem>
            <name>%s</name>
            <description>%s</description>
          </configItem>
        </option>
<!-- linux-grave-key end -->
""" % (OPTION, DESCRIPTION)

USER_XML = """<?xml version="1.0" encoding="UTF-8"?>
<!-- linux-grave-key -->
<!DOCTYPE xkbConfigRegistry SYSTEM "xkb.dtd">
<xkbConfigRegistry version="1.1">
  <optionList>
    <group allowMultipleSelection="true">
      <configItem>
        <name>grp</name>
        <description>Switching to another layout</description>
      </configItem>
      <option>
        <configItem>
          <name>%s</name>
          <description>%s</description>
        </configItem>
      </option>
    </group>
  </optionList>
</xkbConfigRegistry>
""" % (OPTION, DESCRIPTION)


def fail(message):
    sys.exit("Error: " + message)


def read(path):
    return path.read_text(encoding="utf-8")


def write(path, text):
    """Replace the file atomically and keep a one-time backup of the original."""
    mode = 0o644
    if path.exists():
        mode = path.stat().st_mode & 0o777
        backup = path.with_name(path.name + ".grave-bak")
        if not backup.exists() and MARKER not in read(path) and OPTION not in read(path):
            shutil.copy2(str(path), str(backup))
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".grave-tmp")
    temp.write_text(text, encoding="utf-8")
    temp.chmod(mode)
    os.replace(str(temp), str(path))


# ---------- system-wide (X11) ----------

def patch_rules(text):
    """Add our line after every "grp:toggle" rule, keeping its group suffix."""
    pattern = re.compile(
        r"^([ \t]*(?:\*[ \t]+)?)grp:toggle([ \t]*=[ \t]*)\+group\(toggle\)(:\S+)?[ \t]*$",
        re.MULTILINE)

    def add(m):
        return "%s\n%s%s%s%s%s" % (
            m.group(0), m.group(1), OPTION, m.group(2), INCLUDE, m.group(3) or "")

    return pattern.subn(add, text)


def patch_xml(text):
    pattern = re.compile(
        r"^[ \t]*<option>\s*<configItem>\s*<name>grp:toggle</name>", re.MULTILINE)
    return pattern.subn(lambda m: XML_OPTION + m.group(0), text, count=1)


def patch_lst(text):
    pattern = re.compile(r"^([ \t]*)grp:toggle[ \t]+.*$", re.MULTILINE)
    return pattern.subn(
        lambda m: "%s\n%s%-20s %s" % (m.group(0), m.group(1), OPTION, DESCRIPTION),
        text, count=1)


def system_files():
    for name in RULESETS:
        yield SYSTEM_XKB / "rules" / name, patch_rules, True
        yield SYSTEM_XKB / "rules" / (name + ".xml"), patch_xml, False
        yield SYSTEM_XKB / "rules" / (name + ".lst"), patch_lst, False


def clear_xkm_cache():
    for path in glob.glob("/var/lib/xkb/*.xkm"):
        os.remove(path)


def install_system():
    changes = []
    # Prepare every change first, so a failure leaves the system untouched.
    for path, patch, required in system_files():
        if not path.exists():
            if required and path.name == "evdev":
                fail("%s not found. Is xkeyboard-config installed?" % path)
            continue
        text = read(path)
        if OPTION in text:
            print("Already present: %s" % path)
            continue
        new_text, count = patch(text)
        if count:
            changes.append((path, new_text))
        elif required:
            fail("No 'grp:toggle' rule in %s; unsupported format." % path)
        else:
            print("Warning: skipped %s (unsupported format)" % path)

    write(SYSTEM_XKB / "symbols" / SYMBOLS_NAME, SYMBOLS)
    for path, text in changes:
        write(path, text)
        print("Patched: %s" % path)
    clear_xkm_cache()


def uninstall_system():
    block = re.compile(
        r"<!-- linux-grave-key begin -->.*?<!-- linux-grave-key end -->\n", re.DOTALL)
    for path, _, _ in system_files():
        if not path.exists():
            continue
        text = read(path)
        new_text = block.sub("", text)
        new_text = "".join(
            line for line in new_text.splitlines(True)
            if INCLUDE not in line
            and not (OPTION in line and DESCRIPTION in line))
        if new_text != text:
            write(path, new_text)
            print("Restored: %s" % path)
        backup = path.with_name(path.name + ".grave-bak")
        if backup.exists() and read(backup) == new_text:
            backup.unlink()

    symbols = SYSTEM_XKB / "symbols" / SYMBOLS_NAME
    if symbols.exists():
        symbols.unlink()
    clear_xkm_cache()


# ---------- per user (Wayland) ----------

def config_home():
    value = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    path = Path(value)
    if not path.is_absolute():
        fail("XDG_CONFIG_HOME must be an absolute path.")
    return path


def user_files():
    home = config_home()
    xkb = home / "xkb"
    files = {xkb / "symbols" / SYMBOLS_NAME: SYMBOLS}
    for name in RULESETS:
        files[xkb / "rules" / name] = (USER_RULES
                                       .replace("{name}", name)
                                       .replace("{option}", OPTION)
                                       .replace("{include}", INCLUDE))
        files[xkb / "rules" / (name + ".xml")] = USER_XML
    files[home / "environment.d" / "linux-grave-key.conf"] = (
        "# linux-grave-key\nXKB_CONFIG_EXTRA_PATH=%s\n" % xkb)
    return files


def install_user():
    files = user_files()
    for path in files:
        # environment.d file from the original script has no marker: safe to replace.
        if path.suffix != ".conf" and path.exists() and MARKER not in read(path):
            fail("%s already exists and was not created by this script.\n"
                 "Move it away first (the original script.sh leaves files here)." % path)
    for path, text in files.items():
        write(path, text)
        print("Written: %s" % path)


def uninstall_user():
    for path in user_files():
        if path.exists() and MARKER in read(path):
            path.unlink()
            print("Removed: %s" % path)


# ---------- main ----------

def detect_session():
    session = os.environ.get("XDG_SESSION_TYPE", "").lower()
    if session in ("wayland", "x11"):
        return session
    # Wayland sessions also set DISPLAY (XWayland), so check Wayland first.
    if os.environ.get("WAYLAND_DISPLAY"):
        return "wayland"
    if os.environ.get("DISPLAY"):
        return "x11"
    fail("Could not detect Wayland or X11. Use --wayland or --x11.")


def choose_from_menu():
    """Return the command line flags for the chosen menu item."""
    items = (("Auto", ["--auto"]), ("X11", ["--x11"]),
             ("Wayland", ["--wayland"]), ("Uninstall", ["--uninstall"]))
    print("Grave key (`) layout switcher\n")
    for number, (label, _) in enumerate(items, 1):
        print("  %d. %s" % (number, label))
    print("  0. Exit\n")
    while True:
        try:
            choice = input("Select [0-%d]: " % len(items)).strip()
        except (EOFError, KeyboardInterrupt):
            sys.exit("")
        if choice == "0":
            sys.exit(0)
        if choice in [str(n) for n in range(1, len(items) + 1)]:
            return items[int(choice) - 1][1]
        print("Invalid choice.")


def run_system(uninstall):
    """Install or remove the system-wide files, re-running with sudo if needed."""
    if os.geteuid() != 0:
        if not shutil.which("sudo"):
            fail("sudo is required for the X11 system-wide installation.")
        command = ["sudo", "--", sys.executable, os.path.abspath(__file__),
                   "--x11", "--files-only"]
        if uninstall:
            command.append("--uninstall")
        sys.stdout.flush()
        # Keep this process: the logout prompt needs the user's session, not root's.
        status = subprocess.call(command)
        if status:
            sys.exit(status)
        return
    uninstall_system() if uninstall else install_system()


def logout_commands():
    """Return the logout commands to try, or an empty list outside a desktop session."""
    # As root (run via sudo) the desktop session is not reachable.
    if os.geteuid() == 0 or os.environ.get("XDG_SESSION_TYPE") not in ("x11", "wayland"):
        return []
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
    by_desktop = (
        ("cinnamon", [["cinnamon-session-quit", "--logout", "--no-prompt"]]),
        ("gnome", [["gnome-session-quit", "--logout", "--no-prompt"]]),
        ("mate", [["mate-session-save", "--logout"]]),
        ("xfce", [["xfce4-session-logout", "--logout"]]),
        ("lxqt", [["lxqt-leave", "--logout"]]),
        ("kde", [["dbus-send", "--session", "--print-reply", "--dest=org.kde.Shutdown",
                  "/Shutdown", "org.kde.Shutdown.logout"]]),
    )
    commands = []
    for name, entries in by_desktop:
        if name in desktop:
            commands = list(entries)
            break
    # Last resort: end the session through systemd.
    session = os.environ.get("XDG_SESSION_ID")
    if session:
        commands.append(["loginctl", "terminate-session", session])
    return commands


def offer_logout():
    """Tell the user a new login is needed and log out if they agree."""
    print("\nYou need to log out and log in again before using the grave key.")
    commands = logout_commands()
    if not commands:
        print("Please log out manually.")
        return
    try:
        answer = input("Save your work first. Log out now? [y/N]: ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        answer = ""
        print()
    if answer not in ("y", "yes"):
        print("Log out later to apply the change.")
        return
    for command in commands:
        if shutil.which(command[0]) and subprocess.call(
                command, stdout=subprocess.DEVNULL) == 0:
            return
    print("Could not log out automatically. Please log out manually.")


def uninstall_all():
    """Remove whichever installations are present."""
    found = False
    if os.geteuid() != 0 and any(
            path.exists() and MARKER in read(path) for path in user_files()):
        found = True
        uninstall_user()
    if (SYSTEM_XKB / "symbols" / SYMBOLS_NAME).exists():
        found = True
        run_system(True)
    if not found:
        print("Nothing to uninstall.")
        sys.exit(0)


def main():
    parser = argparse.ArgumentParser(
        description="Switch keyboard layouts with the grave key. "
                    "Run without options to get a menu.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--auto", action="store_true", help="detect the session")
    group.add_argument("--wayland", action="store_true", help="install for the current user")
    group.add_argument("--x11", action="store_true", help="install system-wide (uses sudo)")
    parser.add_argument("--uninstall", action="store_true", help="remove the option")
    # Internal: used by the sudo child process, which only changes the files.
    parser.add_argument("--files-only", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(sys.argv[1:] or choose_from_menu())

    mode = "wayland" if args.wayland else "x11" if args.x11 else None
    if mode is None and not args.uninstall:
        if os.environ.get("SUDO_USER") and os.geteuid() == 0:
            fail("Run auto mode without sudo so it can detect your desktop session.")
        mode = detect_session()
        print("Detected session: %s" % mode)

    if mode == "wayland":
        if os.geteuid() == 0:
            fail("Wayland installs per user. Run without sudo.")
        uninstall_user() if args.uninstall else install_user()
    elif mode == "x11":
        run_system(args.uninstall)
    else:
        uninstall_all()

    if args.files_only:
        return
    if args.uninstall:
        print("\nRemoved. Turn off the option in your keyboard settings, then log out and in.")
        return
    print("\nInstalled. After logging in again, enable the option '%s'." % OPTION)
    print("Keyboard settings > layout options > Switching to another layout > %s" % DESCRIPTION)
    if mode == "x11":
        print("To try it now (current session only):  setxkbmap -option %s" % OPTION)
    offer_logout()


if __name__ == "__main__":
    main()
