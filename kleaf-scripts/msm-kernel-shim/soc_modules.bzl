# SPDX-License-Identifier: GPL-2.0-only
#
# soc_modules([...]) -> extra ddk_module deps for the sm8750 techpack/oplus modules.
#
#  - no argument / empty list   -> no extra deps
#  - full labels ("//...", ":") -> passed through unchanged
#  - bare module names          -> matched against the soc-repo module registry, by
#                                  ko name (without ".ko") or by the last component of
#                                  the registered path, "-" and "_" treated alike, and
#                                  mapped to //soc-repo:sun_perf/<path>
#  - names soc-repo does not build (GKI modules such as cfg80211) are dropped: their
#    symbols come from the base kernel's Module.symvers already.

load("//soc-repo:qcom_modules.bzl", "registry")

SOC_MODULES_TARGET_VARIANT = "sun_perf"

def _index():
    idx = {}
    for mods in registry.module_map.values():
        for m in mods:
            keys = [m.name.split("/")[-1]]
            if m.out:
                keys.append(m.out.removesuffix(".ko"))
            for k in keys:
                for alt in [k, k.replace("_", "-"), k.replace("-", "_")]:
                    if alt not in idx:
                        idx[alt] = m.name
    return idx

_INDEX = _index()

def soc_modules(names = None, target_variant = SOC_MODULES_TARGET_VARIANT):
    labels = []
    for n in names or []:
        if n.startswith("//") or n.startswith(":") or n.startswith("@"):
            labels.append(n)
            continue
        path = _INDEX.get(n)
        if path:
            labels.append("//soc-repo:{}/{}".format(target_variant, path))
    return labels

def soc_config(target_variant = SOC_MODULES_TARGET_VARIANT):
    """The soc-repo ddk_config, so the techpack sees the soc Kconfig symbols."""
    return ["//soc-repo:{}_config".format(target_variant)]
