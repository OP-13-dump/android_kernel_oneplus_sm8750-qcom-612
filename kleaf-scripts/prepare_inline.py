#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Lay out the ACK sources soc-repo modules build from, for plain Kbuild.

Kleaf copies these files into the soc-repo package (common_sources.bzl:
COPY_FILES, copy_file() and the patch genrules). A Kbuild build of soc-repo
as an external module tree needs them in place too, so this mirrors those
rules: plain copies become relative symlinks into common, patched sources
are written by apply_patch() (the Android build does not allow host patch). common_sources.bzl stays the single list.

Usage: prepare_inline.py <soc-repo dir> <common dir>
Run by soc-repo/Kbuild before Kbuild descends into the tree. Idempotent.
Prints the extra include directories (relative to soc-repo) on stdout.
"""

import os
import re
import sys


# common headers that soc-repo sources include by path and that in turn
# include a header soc-repo replaces ("cqhci.h"). Kleaf's sandbox hides
# common's private copy; here the header is linked next to soc-repo's
# replacement so its quoted include resolves there.
EXTRA_LINKS = [
    "drivers/mmc/host/sdhci-cqhci.h",
    "drivers/mmc/host/sdhci.h",
]


def parse(bzl):
    text = open(bzl).read()
    copy_files = re.findall(
        r'^\s+"([^"]+)",$',
        re.search(r"COPY_FILES = \[(.*?)\n\]", text, re.S).group(1),
        re.M,
    )
    copies = []  # (src, out), src "//common:x" or a soc-repo path
    for m in re.finditer(r"copy_file\(\s*(.*?)\n\s*\)", text, re.S):
        body = m.group(1)
        src = re.search(r'src = "([^"]+)"', body).group(1)
        out = re.search(r'out = "([^"]+)"', body)
        if out and not src.startswith("//common:{}"):
            copies.append((src, out.group(1)))
    patches = []  # (common file, diff, out)
    for m in re.finditer(r"native\.genrule\(\s*(.*?)\n\s*\)", text, re.S):
        body = m.group(1)
        srcs = re.findall(r'"(//common:[^"]+|:[^"]+\.diff)"', body)
        out = re.search(r'outs = \["([^"]+)"\]', body)
        if len(srcs) == 2 and out and "patch" in body:
            common = next(s for s in srcs if s.startswith("//common:"))
            diff = next(s for s in srcs if s.endswith(".diff"))
            patches.append((common[len("//common:"):], diff[1:], out.group(1)))
    return copy_files, copies, patches


def apply_patch(src, diff, out):
    """Apply a unified diff to src and write out, like `patch -o out -i diff src`.

    The Android build does not allow host patch(1) (path interposer), so this
    does it in Python: each hunk's context must match, near its line number.
    """
    lines = open(src).read().split("\n")
    hunks, cur, left = [], None, (0, 0)
    for line in open(diff).read().split("\n"):
        if cur is not None and (left[0] or left[1]):
            # an empty line inside a hunk is a blank context line whose
            # leading space was stripped
            kind, text = (line[:1], line[1:]) if line else (" ", "")
            if kind in " -":
                cur["old"].append(text)
                left = (left[0] - 1, left[1])
            if kind in " +":
                cur["new"].append(text)
                left = (left[0], left[1] - 1)
            continue
        m = re.match(r"^@@ -(\d+)(?:,(\d+))? \+\d+(?:,(\d+))? @@", line)
        if m:
            cur = {"start": int(m.group(1)) - 1, "old": [], "new": []}
            left = (int(m.group(2) or 1), int(m.group(3) or 1))
            hunks.append(cur)
    offset = 0
    for h in hunks:
        want = h["start"] + offset
        matched = False
        for fuzz in (0, 1, 2):
            old_h = h["old"][fuzz : len(h["old"]) - fuzz if fuzz else None]
            new_h = h["new"][fuzz : len(h["new"]) - fuzz if fuzz else None]
            if not old_h:
                continue
            for delta in sorted(range(-len(lines), len(lines)), key=abs):
                pos = want + fuzz + delta
                if 0 <= pos and lines[pos : pos + len(old_h)] == old_h:
                    lines[pos : pos + len(old_h)] = new_h
                    offset = (pos - fuzz) - h["start"] + len(h["new"]) - len(h["old"])
                    matched = True
                    break
            if matched:
                break
        if not matched:
            raise SystemExit(f"{diff}: hunk at line {h['start'] + 1} does not apply to {src}")
    with open(out, "w") as f:
        f.write("\n".join(lines))


def header_dirs(soc):
    """Directories Kleaf adds as includes for soc-repo modules.

    ddk_module() gets -I for every directory of a header in its srcs and for
    its includes. Kbuild has no per-module equivalent, so return the ones
    outside the module's own directory for a tree-wide include list.
    """
    dirs = []
    for root, _, files in os.walk(soc):
        if "modules.bzl" not in files:
            continue
        text = open(os.path.join(root, "modules.bzl")).read()
        for m in re.finditer(r"registry\.register\((.*?)\n    \)", text, re.S):
            body = m.group(1)
            srcs = re.findall(r'"([^"]+\.[ch])"', body)
            own = {os.path.dirname(x) for x in srcs if x.endswith(".c")}
            found = [os.path.dirname(h) for h in srcs if h.endswith(".h")]
            inc = re.search(r"includes\s*=\s*\[([^\]]*)\]", body)
            if inc:
                found += re.findall(r'"([^"]+)"', inc.group(1))
            for d in found:
                if d not in own and d not in dirs and d != "kernel/sched/walt" and os.path.isdir(os.path.join(soc, d)):
                    dirs.append(d)
    return sorted(dirs)


def link(target, path):
    """Make path a relative symlink to target, unless a real file is there."""
    if os.path.lexists(path):
        if not os.path.islink(path):
            return  # soc-repo carries its own copy
        if os.readlink(path) == os.path.relpath(target, os.path.dirname(path)):
            return
        os.unlink(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    os.symlink(os.path.relpath(target, os.path.dirname(path)), path)


def main():
    soc, common = (os.path.abspath(p) for p in sys.argv[1:3])
    copy_files, copies, patches = parse(os.path.join(soc, "common_sources.bzl"))

    for f in copy_files + EXTRA_LINKS:
        link(os.path.join(common, f), os.path.join(soc, f))

    for src, out in copies:
        if src.startswith("//common:"):
            target = os.path.join(common, src[len("//common:"):])
        else:
            target = os.path.join(soc, src)
        link(target, os.path.join(soc, out))

    for common_file, diff, out in patches:
        src = os.path.join(common, common_file)
        diff = os.path.join(soc, diff)
        out = os.path.join(soc, out)
        if os.path.exists(out) and not os.path.islink(out) and os.path.getmtime(out) >= max(
            os.path.getmtime(src), os.path.getmtime(diff)
        ):
            continue
        if os.path.lexists(out):
            os.unlink(out)
        apply_patch(src, diff, out)

    print(" ".join(header_dirs(soc)))


if __name__ == "__main__":
    main()
