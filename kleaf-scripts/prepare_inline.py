#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Lay out the ACK sources soc-repo modules build from, for plain Kbuild.

Kleaf copies these files into the soc-repo package (common_sources.bzl:
COPY_FILES, copy_file() and the patch genrules). A Kbuild build of soc-repo
as an external module tree needs them in place too, so this mirrors those
rules: plain copies become relative symlinks into common, patched sources
are written with patch(1). common_sources.bzl stays the single list.

Usage: prepare_inline.py <soc-repo dir> <common dir>
Run by soc-repo/Kbuild before Kbuild descends into the tree. Idempotent.
Prints the extra include directories (relative to soc-repo) on stdout.
"""

import os
import re
import subprocess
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
                if d not in own and d not in dirs and os.path.isdir(os.path.join(soc, d)):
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
        subprocess.run(
            ["patch", "--quiet", "--follow-symlinks", "-o", out, "-i", diff, src],
            check=True,
        )

    print(" ".join(header_dirs(soc)))


if __name__ == "__main__":
    main()
